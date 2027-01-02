"""Convert voice, image, and text inputs into an EventDraft.

The one extraction prompt for every modality (04-plan: the duplicated
prompts/functions merged here). Everything funnels into `EventDraft`.
"""

import base64
import io
import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime

from laiive_shared import EventDraft, transcribe
from laiive_shared.drafts import entries_from_json, entry_to_draft, strip_fences
from laiive_shared.language import LANGUAGE_NAMES, normalize_language
from laiive_shared.llm import sampling
from laiive_shared.normalize import norm
from loguru import logger
from openai import OpenAI

from config import settings

_client = OpenAI(api_key=settings.openai_api_key)

# Bumped on a reviewed change of the words below; the extraction set
# (evals/datasets/extraction/test_cases.json) is read against this version.
EXTRACTION_PROMPT_VERSION = "v1"

# What an event is made of, as the extraction and the refine prompt both ask it.
EVENT_FIELDS = """{
  "name": string,            // event title if stated (do NOT invent one)
  "artists": [string, ...],  // performing artists/bands/DJs
  "start_at": "YYYY-MM-DDTHH:MM:SS",  // resolve relative dates using today's date
  "start_at_claim": string,  // the date EXACTLY as the text words it, verbatim, when it names a weekday or writes the date out ("Wednesday 15 September", "sábado 3 de mayo"). Copy it; do not translate, reformat or resolve it. Omit when the text words no date.
  "venue": string,
  "address": string,         // street address if stated
  "city": string,
  "venue_type": "club" | "bar" | "concert_hall" | "arena" | "festival_site" | "open_air" | "other",  // only when the text says so — omit rather than guessing "other"
  "price_min": number,       // 0 for free events
  "price_max": number,       // only when a range is stated
  "price_currency": string,  // ISO code (EUR, USD...) only when stated or implied by symbol
  "description": string,     // short description in the text's own words
  "genre": string,           // lowercase-hyphenated slug, e.g. "indie-rock"
  "ticket_url": string,
  "group": {"name": string, "kind": "festival" | "town_celebration" | "convention" | "season" | "other"},  // only when the text says the night is part of a NAMED festival, celebration, convention or series of events; the name without its year
}"""

EXTRACTION_PROMPT = """Extract live music events from this text. Today is {today}.

The text may describe ONE event or MANY — a spreadsheet of gigs, a festival
line-up, a promoter listing their season. Return every event you find.

Return JSON of the form {{"events": [ ... ]}}, where each entry carries ONLY
the fields you can actually identify:
{fields}

Rules:
- One entry per event; a single event is a list of one.
- Keep the events in the order they appear in the text, and keep that order
  stable — the same text must always produce the same events in the same
  order, because the promoter refers to them by position ("the third one").
- A detail stated once for the whole set ("all of these are at Sala Clamores")
  belongs on every event it covers.
- Omit any field that is not present. NEVER invent data.
- Numbers for prices — no currency symbols.
- start_at_claim is a QUOTE, not a conclusion. If the text says "Wednesday 15
  September" and the 15th is a Tuesday, still copy "Wednesday 15 September"
  and still resolve start_at to the 15th. Do NOT quietly fix either one: the
  disagreement is the point, and a human is asked about it downstream.
- JSON only. No explanation, no markdown fences.

Text to extract from:
{text}"""


# Same rule, for the refine set (evals/datasets/refine/test_cases.json).
REFINE_PROMPT_VERSION = "v2"

REFINE_PROMPT = """A promoter has the form of ONE live music event open and writes to us beside it. Today is {today}.

The form as it stands now (JSON). They may have typed any of it by hand:
{draft}
{known}
The chat's last words to them:
{question}

Their new message:
{text}

Say what the message does, as one JSON object:
{{"changes": {{ ... }}, "other_events": [ ... ]}}

"changes" carries ONLY the fields of the form that the message itself adds,
corrects or takes away, each with its new value. "other_events" carries the
events the message describes that are NOT the form's event, one entry each.
Both use these fields:
{fields}

Every entry of "other_events" also says which event it is, in "which":
  "new"     an event we have nowhere yet
  "listed"  one of the events we already have, if any are listed above: the
            message corrects it, moves it or only mentions it
  "form"    the form's own event, as one line of a list

Rules:
- The message decides what changes, not you. Leave out of "changes" every
  field it does not speak of, and never reword or respell one.
- A flyer or a post speaks of every detail it prints: the ones the form has
  empty are changes too.
- Read a short answer with the chat's last words: "12" after a question about
  the price is a price of 12.
- To empty a field the message takes away ("take the price off", "there is no
  ticket link"), give it null. No price means price_min and price_max null;
  free means price_min 0.
- "artists" is the whole list as it must read now: the names on the form spelled
  as they are there, plus or minus what the message says.
- The form's night moved to another day or hour is a change of start_at, not
  another event. Keep the hour when only the day moves, and the day when only
  the hour does.
- start_at_claim is a QUOTE of the date as this message words it, even when its
  weekday and its date disagree: never fix either one.
- When the chat asked which is right, the weekday or the date, and the message
  keeps the date the form has, the old quote was the mistake: start_at_claim
  null, and start_at left out.
- When the message is a list, a sheet or a flyer with several events, write every
  one of them in "other_events", the form's own event too.
- Another event takes a detail from the form only when the message says it is
  the same: "same place" copies venue, address and city, "same price" the
  prices, "we also play" the artists.
- A greeting, a thank you, "looks good", or the news that an event was
  published changes nothing: {{"changes": {{}}, "other_events": []}}.
- NEVER invent data. Numbers for prices — no currency symbols.
- JSON only. No explanation, no markdown fences."""


def _ask_json(prompt: str, what: str) -> object:
    """The model's JSON answer to one prompt, or None (logged) when the reply
    does not parse."""
    response = _client.chat.completions.create(
        model=settings.conversation_model,
        messages=[{"role": "user", "content": prompt}],
        **sampling(settings.reasoning, 0.0),
    )
    content = strip_fences(response.choices[0].message.content.strip())
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        logger.warning(f"Failed to parse {what} response: {content[:200]}")
        return None


@dataclass
class Refined:
    """What one message did to the open form."""

    draft: EventDraft
    changed: set[str] = field(default_factory=set)
    others: list[EventDraft] = field(default_factory=list)
    # The message would change a night of the set that is not on the form. It
    # does not, and the chat has to say so.
    elsewhere: bool = False


def refine_draft(
    draft: EventDraft,
    text: str,
    question: str = "",
    known: Sequence[EventDraft] = (),
    today: date | None = None,
) -> Refined:
    """Merge the promoter's latest message into the form that is open.

    The form is the truth, hand edits included: the model names only the fields
    the message speaks of and code lays them over the draft, so a slip of the
    model cannot touch a field nobody mentioned. Anything unreadable changes
    nothing — a bad model reply must never eat the promoter's data.

    `question` is what the chat last said: "12" means nothing without it.
    `known` is the rest of the set, so a message that names one of them does not
    add it twice. `today` pins the clock for the refine set.
    """
    data = _ask_json(
        REFINE_PROMPT.format(
            today=(today or date.today()).isoformat(),
            draft=draft.model_dump_json(exclude_none=True),
            known=_known_note(known),
            question=question or "(nothing yet)",
            fields=EVENT_FIELDS,
            text=text,
        ),
        "refine",
    )
    if not isinstance(data, dict):
        return Refined(draft)
    changes = data.get("changes")
    changes = changes if isinstance(changes, dict) else {}

    seen = {_night(d) for d in known}
    others = []
    elsewhere = False
    for entry in entries_from_json(data.get("other_events")):
        other = entry_to_draft(entry)
        if other is None or other == EventDraft():
            continue
        # An empty cell of a sheet takes nothing away.
        said = {name: value for name, value in entry.items() if value is not None}
        if entry.get("which") == "listed":
            # A night of the set that is not on the form: added here it would be
            # there twice. Its title and the wording of its date are how a
            # message names it, not a change to it.
            elsewhere = elsewhere or any(
                _merge(d, said)[1] - {"name", "start_at_claim"}
                for d in known
                if _night(d)[0] == _night(other)[0]
            )
        elif entry.get("which") == "form" or _night(other) == _night(draft):
            # The form's own line in a list: a message like any other.
            changes = {**said, **changes}
        elif _night(other) not in seen:
            seen.add(_night(other))
            others.append(other)
    merged, changed = _merge(draft, changes)
    return Refined(merged, changed, others, elsewhere)


def _merge(draft: EventDraft, changes: dict) -> tuple[EventDraft, set[str]]:
    """The named fields laid over the draft, and which of them really moved.

    null empties a field. A value that cannot be read leaves it as it was: the
    promoter's own is worth more than nothing.
    """
    update: dict[str, object] = {}
    for name, value in changes.items():
        if name not in EventDraft.model_fields:
            continue
        if value is None or value == []:
            update[name] = [] if name == "artists" else None
            continue
        entry = entry_to_draft({name: value})
        read = getattr(entry, name) if entry else None
        if read in (None, "", []) or (name == "start_at" and _day(read) is None):
            logger.warning(f"Refine gave an unreadable {name}: {str(value)[:80]}")
            continue
        update[name] = read
    # The wording of a date describes that date. Another day without words of its
    # own drops the old ones, or the chat asks again about a weekday that is gone.
    if (
        "start_at" in update
        and "start_at_claim" not in update
        and _day(update["start_at"]) != _day(draft.start_at)
    ):
        update["start_at_claim"] = None
    changed = {name for name, value in update.items() if value != getattr(draft, name)}
    if not changed:
        return draft, changed
    return draft.model_copy(update={name: update[name] for name in changed}), changed


def _day(start_at: object) -> date | None:
    try:
        return datetime.fromisoformat(str(start_at)).date()
    except ValueError:
        return None


def _night(draft: EventDraft) -> tuple:
    """Who plays and when: enough to see that a message repeats an event."""
    who = tuple(sorted(norm(name) for name in draft.artists)) or norm(draft.name or "")
    return who, (draft.start_at or "")[:16]


def _known_note(known: Sequence[EventDraft]) -> str:
    """The other events of the set, one line each, for the refine prompt."""
    if not known:
        return ""
    lines = "\n".join(
        "- "
        + d.model_dump_json(
            include={"name", "artists", "venue", "start_at"}, exclude_none=True
        )
        for d in known
    )
    return f"\nThe events we already have beside it:\n{lines}\n"


def extract_drafts_from_text(text: str, today: date | None = None) -> list[EventDraft]:
    """LLM extraction of every event described in free text.

    One extraction path whether the promoter sent one gig or fifty: the whole
    conversation is re-read every turn, so a later sentence ("all of them are
    at Sala Clamores", "the third one starts at 21:00") lands on the right
    drafts without any merge rules on either side of the wire. `today` pins
    the clock for the extraction set; the service never passes one.
    """
    data = _ask_json(
        EXTRACTION_PROMPT.format(
            today=(today or date.today()).isoformat(), fields=EVENT_FIELDS, text=text
        ),
        "extraction",
    )
    # An unparseable reply (None) has no entries, so it gives no drafts.
    drafts = [
        draft
        for entry in entries_from_json(data)
        if (draft := entry_to_draft(entry)) is not None
    ]
    if len(drafts) > 1:
        logger.info(f"Extraction recognized {len(drafts)} events")
    return drafts


TRANSLATE_PROMPT = """Rewrite the text below in {language} ({code}).

If it is in another language, translate it. If it is already in {language}, keep
it and correct its grammar and spelling. Keep the meaning, the tone and the
length. Keep every name as written: people, bands, venues, cities, events,
products, and anything in quotes. Return the rewritten text only.

Text:
{text}"""


def translate(text: str, to: str) -> str:
    """The admin console's review boxes (docs/plans/admin-reviews.md, part 2):
    the owner writes a note in their own language, the set reads another, and
    this answers the note in the set's. The extraction model, one small call;
    an error is the caller's to report, since the owner is waiting on it."""
    code = normalize_language(to)
    response = _client.chat.completions.create(
        model=settings.conversation_model,
        messages=[
            {
                "role": "user",
                "content": TRANSLATE_PROMPT.format(
                    language=LANGUAGE_NAMES.get(code, code),
                    code=code,
                    text=text.strip(),
                ),
            }
        ],
        **sampling(settings.reasoning, 0.0),
    )
    return (response.choices[0].message.content or "").strip()


def audio_to_text(audio_bytes: bytes, filename: str = "audio.webm") -> str:
    """Transcribe audio using OpenAI Whisper (shared with the retriever)."""
    return transcribe(_client, audio_bytes, filename, settings.whisper_model)


def image_to_text(image_bytes: bytes, mime_type: str = "image/png") -> str:
    """Describe event information found in an image (poster, flyer, ...)."""
    b64 = base64.b64encode(image_bytes).decode()
    response = _client.chat.completions.create(
        model=settings.conversation_model,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            "Extract all live music event information from this image. "
                            "Include: event name, artist names, date and time, venue, "
                            "address, city, price, description, genre, and ticket URL "
                            "if visible. Return the information as plain text."
                        ),
                    },
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{mime_type};base64,{b64}"},
                    },
                ],
            }
        ],
        **sampling(settings.reasoning, 0.0),
    )
    return response.choices[0].message.content.strip()


class UnreadableDocument(ValueError):
    """The document carries no text we can extract."""


def document_to_text(doc_bytes: bytes, filename: str) -> str:
    """Extract text from a document (PDF, DOCX, or plain text).

    PDFs are read through their text layer. A scanned flyer has none, and
    OCR-ing it would mean rendering pages to images (pymupdf, ~40 MB of
    dependency) — the vision path already handles flyers well, so we ask for
    the image instead of carrying the renderer.
    """
    name = filename.lower()

    if name.endswith((".txt", ".csv", ".md", ".json")):
        return doc_bytes.decode("utf-8", errors="replace")

    if name.endswith(".pdf"):
        from pypdf import PdfReader

        try:
            reader = PdfReader(io.BytesIO(doc_bytes))
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        except Exception as e:
            # A file the user picked badly is their problem to fix, not a 5xx.
            logger.warning(f"Could not parse PDF {filename}: {e}")
            raise UnreadableDocument(
                "Could not read that PDF. Send the flyer as an image instead."
            ) from e
        if not text.strip():
            raise UnreadableDocument(
                "This PDF has no text layer (it looks scanned). "
                "Send the flyer as an image instead."
            )
        return text.strip()

    if name.endswith(".docx"):
        from docx import Document

        try:
            document = Document(io.BytesIO(doc_bytes))
        except Exception as e:
            logger.warning(f"Could not parse DOCX {filename}: {e}")
            raise UnreadableDocument("Could not read that document.") from e
        return "\n".join(p.text for p in document.paragraphs).strip()

    raise UnreadableDocument(
        f"Unsupported document type: {filename}. Send a PDF, DOCX, TXT, or an image."
    )
