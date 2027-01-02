"""Convert voice, image, and text inputs into an EventDraft.

The one extraction prompt for every modality (04-plan: the duplicated
prompts/functions merged here). Everything funnels into `EventDraft`.
"""

import base64
import io
import json
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime

from laiive_shared import EventDraft, transcribe
from laiive_shared.cards import has_explicit_time
from laiive_shared.checks import weekday_doubt
from laiive_shared.drafts import entries_from_json, entry_to_draft, strip_fences
from laiive_shared.language import LANGUAGE_NAMES, normalize_language
from laiive_shared.llm import sampling
from laiive_shared.normalize import norm
from loguru import logger
from openai import OpenAI

from config import MAX_RETRIES, READ_TIMEOUT_S, READ_TOKENS, TIMEOUT_S, settings

_client = OpenAI(
    api_key=settings.openai_api_key, timeout=READ_TIMEOUT_S, max_retries=MAX_RETRIES
)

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
REFINE_PROMPT_VERSION = "v3"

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
  "form"    the form's own event, as one line of a list
  "listed"  one of the events we already have, if any are listed above: the
            message corrects it, moves it or only mentions it
  "unclear" the message changes one event of that list, fits two or more of
            them, and does not say which
The last two carry no details of their own, only the numbers of the list above
and what the message changes, by the same rules as the form's "changes":
  {{"which": "listed", "number": 3, "changes": {{"price_min": 15}}}}
  {{"which": "unclear", "numbers": [3, 5], "changes": {{"price_min": 15}}}}
An event that is only mentioned has "changes" {{}}.

Rules:
- The message decides what changes, not you. Leave out of "changes" every
  field it does not speak of, and never reword or respell one.
- A flyer or a post speaks of every detail it prints: the ones the form has
  empty are changes too.
- Read a short answer with the chat's last words: "12" after a question about
  the price is a price of 12.
- When the chat asked which event a change is for, an answer that only names the
  event ("the first one", "the one on the 30th", "both") orders that change: one
  "listed" entry for each event named, and in its "changes" the value the chat's
  words speak of. Never leave those "changes" empty: after "Which one do you mean?
  Shall I set the price to 15?", "the first one" is {{"price_min": 15}}.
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
- A change for the whole set ("all of them are 12 euros", "every night starts at
  nine") goes in "changes" for the form, and in one "listed" entry for each event
  of the list.
- Another event takes a detail from the form only when the message says it is
  the same: "same place" copies venue, address and city, "same price" the
  prices, "we also play" the artists.
- A greeting, a thank you, "looks good", or the news that an event was
  published changes nothing: {{"changes": {{}}, "other_events": []}}.
- NEVER invent data. Numbers for prices — no currency symbols.
- JSON only. No explanation, no markdown fences."""


class UnreadableAnswer(RuntimeError):
    """The model answered the extraction with something that is no JSON."""


class TooMuchToRead(RuntimeError):
    """One message holds more than one answer can carry (READ_TOKENS)."""


class _Cut(TooMuchToRead):
    """A JSON answer that stops in the middle."""

    def __init__(self, content: str):
        super().__init__("the answer was cut at its length limit")
        self.content = content

    def entries(self) -> list[dict]:
        """The events of its list that were written to their end."""
        found: list[dict] = []
        decoder, at = json.JSONDecoder(), self.content.find("[")
        while at >= 0 and (at := self.content.find("{", at)) >= 0:
            try:
                entry, at = decoder.raw_decode(self.content, at)
            except json.JSONDecodeError:
                break
            found.append(entry)
        return found


def _ask_json(prompt: str, what: str) -> object:
    """The model's JSON answer to one prompt, or None (logged) when the reply
    does not parse. Raises `_Cut` when it ran into the length limit."""
    response = _client.chat.completions.create(
        model=settings.conversation_model,
        messages=[{"role": "user", "content": prompt}],
        **sampling(settings.reasoning, 0.0),
        max_completion_tokens=READ_TOKENS,
    )
    content = strip_fences(response.choices[0].message.content.strip())
    if response.choices[0].finish_reason == "length":
        logger.warning(f"The {what} answer was cut at {READ_TOKENS} tokens")
        raise _Cut(content)
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        logger.warning(f"Failed to parse {what} response: {content[:200]}")
        return None


# Midnight as a text states it. The model writes T00:00 for it and for a text
# with no hour alike (all 29 hourless nights and all 16 at midnight of
# 2027-01-02), so the words decide which it was. A spreadsheet's "00:00:00" is a
# date with no hour, and "until midnight" is an end. One text, one answer: in a
# list with a night at midnight, the nights with no hour keep T00:00 too.
_MIDNIGHT = re.compile(
    r"""(?<!until\s)(?<!till\s)(?<!hasta\s)(?<!hasta\sla\s)(?<!hasta\slas\s)
    (?<!fino\s)(?<!fino\sa\s)(?<!fino\salle\s)(?<!fins\s)(?<!fins\sa\s)
    (?<!fins\sa\sla\s)(?<!fins\sa\sles\s)(?<!jusqu['’])(?<!jusqu['’]à\s)
    \b(?:
        (?<!:)0?0:00(?![:.]\d) | 00\.00 | 24:00 | 12(?:[:.]00)?\s?a\.?m
      | (?:00?|24)\s?h(?:\s?00)?\b
      | midnight | media\s?noche | mezzanotte | mitja\s?nit | minuit
      | (?:a\sl[ae]s|alle|ore|at|à|(?<!\d\s)h)\s?(?:00?|12|24|doce|dotze|dodici|douze|twelve)
        \b(?![:.]?[1-9])
      | (?:12|doce|dotze|dodici|douze|twelve)
        \s(?:de\sla\s(?:noche|nit)|di\snotte|at\snight|du\ssoir)
    )""",
    re.IGNORECASE | re.VERBOSE,
)


def _stated_start(start_at: str | None, text: str) -> str | None:
    """The start without an hour nobody stated: the day alone, so that the form
    shows the hour as missing and the chat asks for it."""
    if start_at and start_at[11:16] == "00:00" and not _MIDNIGHT.search(text):
        return start_at[:10]
    return start_at


@dataclass
class Refined:
    """What one message did to the set that is open. Events go by their index."""

    drafts: list[EventDraft]
    # The fields that really moved, per event: the form's, and those of the
    # nights that wait behind it.
    changed: dict[int, set[str]] = field(default_factory=dict)
    others: list[EventDraft] = field(default_factory=list)
    # Asked for and not done, so the chat has to say so: a change to a night
    # that is already published, and one that fits several waiting nights.
    published: bool = False
    unclear: list[int] = field(default_factory=list)
    wanted: dict = field(default_factory=dict)  # the change `unclear` is about


def refine_draft(
    drafts: Sequence[EventDraft],
    cursor: int,
    text: str,
    question: str = "",
    today: date | None = None,
) -> Refined:
    """Merge the promoter's latest message into the form that is open.

    `drafts` is the set and `cursor` the one on the form. Those before it are
    published and stay as they are; those after it wait, and a message may
    change them too.

    The form is the truth, hand edits included: the model names only the fields
    the message speaks of and code lays them over the draft, so a slip of the
    model cannot touch a field nobody mentioned. Anything unreadable changes
    nothing — a bad model reply must never eat the promoter's data.

    `question` is what the chat last said: "12" means nothing without it.
    `today` pins the clock for the refine set.
    """
    draft = drafts[cursor]
    refined = Refined(list(drafts))
    data = _ask_json(
        REFINE_PROMPT.format(
            today=(today or date.today()).isoformat(),
            draft=draft.model_dump_json(exclude_none=True),
            known=_known_note(drafts, cursor),
            question=question or "(nothing yet)",
            fields=EVENT_FIELDS,
            text=text,
        ),
        "refine",
    )
    if not isinstance(data, dict):
        return refined
    changes = data.get("changes")
    changes = changes if isinstance(changes, dict) else {}

    # A midnight the chat asked about is stated too, by a "yes".
    words = f"{question}\n{text}"

    def change(index: int, said: dict) -> None:
        after, moved = _merge(refined.drafts[index], said, words)
        if moved and index < cursor:
            refined.published = True
        elif moved:
            refined.drafts[index] = after
            refined.changed[index] = refined.changed.get(index, set()) | moved

    seen = {_night(d) for d in drafts}
    for entry in entries_from_json(data.get("other_events")):
        if entry.get("which") in ("listed", "unclear"):
            said = entry.get("changes")
            named = _indexes(entry, len(drafts))
            if not isinstance(said, dict) or not said:
                continue  # only mentioned
            # A published night is not what they mean when one still waits.
            open_ones = [i for i in named if i >= cursor] or named
            if len(open_ones) > 1:
                refined.unclear, refined.wanted = open_ones, said
            elif open_ones == [cursor]:
                changes = {**said, **changes}
            elif open_ones:
                change(open_ones[0], said)
            continue
        other = entry_to_draft(entry)
        if other is None or other == EventDraft():
            continue
        other.start_at = _stated_start(other.start_at, text)
        if entry.get("which") == "form" or _night(other) == _night(draft):
            # The form's own line in a list: a message like any other, except
            # that an empty cell takes nothing away.
            own = {name: value for name, value in entry.items() if value is not None}
            if norm(str(own.get("name", ""))) in map(norm, other.artists):
                del own["name"]  # the artist again, not a title
            changes = {**own, **changes}
        elif _night(other) not in seen:
            seen.add(_night(other))
            refined.others.append(other)
    change(cursor, changes)
    return refined


def _indexes(entry: dict, total: int) -> list[int]:
    """The events an entry names by their number, as indexes of the set."""
    numbers = entry.get("numbers") or [entry.get("number")]
    if not isinstance(numbers, list):
        return []
    return sorted({n - 1 for n in numbers if type(n) is int and 1 <= n <= total})


def _merge(
    draft: EventDraft, changes: dict, words: str = ""
) -> tuple[EventDraft, set[str]]:
    """The named fields laid over the draft, and which of them really moved.

    null empties a field. A value that cannot be read leaves it as it was: the
    promoter's own is worth more than nothing. `words` is the message: a day it
    names without an hour keeps the hour the draft has.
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
        if name == "start_at":
            read = _stated_start(read, words)
            if not has_explicit_time(read) and _day(draft.start_at):
                read = read[:10] + str(draft.start_at)[10:]
        update[name] = read
    # The wording of a date describes that date. Another day without words of its
    # own drops the old ones, or the chat asks again about a weekday that is gone.
    if (
        "start_at" in update
        and "start_at_claim" not in update
        and _day(update["start_at"]) != _day(draft.start_at)
    ):
        update["start_at_claim"] = None
    # And a wording that agrees with its date has nothing to put right: a sheet
    # that writes the same day as 22/01/2027 does not replace "Friday 22".
    elif (
        draft.start_at_claim
        and _day(update.get("start_at", draft.start_at)) == _day(draft.start_at)
        and not _contradicts(draft.start_at, draft.start_at_claim)
        and not _contradicts(draft.start_at, update.get("start_at_claim"))
    ):
        update.pop("start_at_claim", None)
    changed = {name for name, value in update.items() if value != getattr(draft, name)}
    if not changed:
        return draft, changed
    return draft.model_copy(update={name: update[name] for name in changed}), changed


def _contradicts(start_at: object, claim: object) -> bool:
    return weekday_doubt(str(start_at or ""), str(claim or "")) is not None


def _day(start_at: object) -> date | None:
    try:
        return datetime.fromisoformat(str(start_at)).date()
    except ValueError:
        return None


def _night(draft: EventDraft) -> tuple:
    """Who plays and when: enough to see that a message repeats an event."""
    who = tuple(sorted(norm(name) for name in draft.artists)) or norm(draft.name or "")
    return who, (draft.start_at or "")[:16]


def _known_note(drafts: Sequence[EventDraft], cursor: int) -> str:
    """The other events of the set, one numbered line each, for the refine
    prompt. The numbers are the ones the chat and the page count with."""
    if len(drafts) < 2:
        return ""
    fields = {"name", "artists", "venue", "city", "start_at"}
    lines = "\n".join(
        f"{i + 1}. {d.model_dump_json(include=fields, exclude_none=True)}"
        + (" (already published)" if i < cursor else "")
        for i, d in enumerate(drafts)
        if i != cursor
    )
    # Told in general, the model changes both nights of an artist who plays two.
    # Told where it happens, it says that it cannot tell.
    nights: dict[object, list[int]] = {}
    for i, d in enumerate(drafts[cursor + 1 :], start=cursor + 2):
        nights.setdefault(_night(d)[0], []).append(i)
    twins = "".join(
        f"Events {numbers} are the same artist. A message that speaks of one gig of "
        f'theirs and does not say which is "unclear", with "numbers": {numbers}: '
        "one entry, never one for each. Only a message about both or all of them "
        '("her gigs", "the two nights") gets a "listed" entry for each.\n'
        for who, numbers in nights.items()
        if who and len(numbers) > 1
    )
    return (
        f"\nThe form is event {cursor + 1} of a set of {len(drafts)}. "
        f"The other events we already have:\n{lines}\n{twins}"
    )


def extract_drafts_from_text(text: str, today: date | None = None) -> list[EventDraft]:
    """The events of `read_events`, for who does not need to know if it read all."""
    return read_events(text, today)[0]


def read_events(text: str, today: date | None = None) -> tuple[list[EventDraft], bool]:
    """LLM extraction of every event described in free text, and whether the text
    held more than one answer can carry: the events are then its first ones.

    One extraction path whether the promoter sent one gig or fifty: the whole
    conversation is re-read every turn, so a later sentence ("all of them are
    at Sala Clamores", "the third one starts at 21:00") lands on the right
    drafts without any merge rules on either side of the wire. `today` pins
    the clock for the extraction set; the service never passes one.
    """
    cut = False
    try:
        answer = _ask_json(
            EXTRACTION_PROMPT.format(
                today=(today or date.today()).isoformat(),
                fields=EVENT_FIELDS,
                text=text,
            ),
            "extraction",
        )
        if answer is None:
            # Not "no events": that would open a blank form, and with a form open
            # only the newest message is read. An error keeps the conversation,
            # and the next message reads all of it again.
            raise UnreadableAnswer("the extraction did not parse")
        entries = entries_from_json(answer)
    except _Cut as e:
        cut, entries = True, e.entries()
        # One event is no list whose rest can be sent after it.
        if len(entries) < 2:
            raise
    drafts = [
        draft for entry in entries if (draft := entry_to_draft(entry)) is not None
    ]
    for draft in drafts:
        draft.start_at = _stated_start(draft.start_at, text)
    if len(drafts) > 1:
        logger.info(f"Extraction recognized {len(drafts)} events")
    return drafts, cut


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
        max_completion_tokens=READ_TOKENS,
        timeout=TIMEOUT_S,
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
        max_completion_tokens=READ_TOKENS,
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
