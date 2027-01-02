"""Conversational event submission — stateless, one clarification round.

State is client-carried (02-arch §4): the frontend sends the whole
conversation each turn, extraction runs over all of it, and the number of
assistant messages tells us how many clarification rounds already happened.
No in-process sessions, no hashed session ids, no "type yes" write path —
the form (form.extracted) is the only route to publication.

Once a form is open, the form is the draft. The page sends it back with every
message as the promoter left it, hand edits included (`WalkInput`), and the
message changes only the fields it speaks of: nothing is extracted again. It may
also change a night that waits behind the form; one already published it may not.

A turn that recognizes several events at once (a spreadsheet, a festival
line-up) starts a *walk*: the chat takes the promoter through the set one
event per turn — "event 1 of 5, here is what I have, I need the price and the
date" → form → publish → "let's go with event 2". One open form is a set of
one, and another event told beside it makes it a walk.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from laiive_shared import (
    Correction,
    Doubt,
    EventDraft,
    check_draft,
    detect_language,
    missing_required,
    reply_language_instruction,
)
from laiive_shared.llm import sampling
from loguru import logger
from openai import OpenAI, OpenAIError
from pydantic import BaseModel, Field

from config import MAX_RETRIES, REPLY_TOKENS, TIMEOUT_S, settings

from .converters import read_events, refine_draft


_client = OpenAI(
    api_key=settings.openai_api_key, timeout=TIMEOUT_S, max_retries=MAX_RETRIES
)

CONVERSATION_PROMPT_VERSION = "v10"

# Missing fields get one natural round and then the form, which is where an
# empty box is easiest to fill. A doubt is not that: the form shows one date,
# not the two readings of it, so a contradiction the promoter never saw would
# be published by pressing a button that looks like agreement. Doubts keep
# asking - but not forever, because a promoter who cannot settle one has to be
# able to reach the form and fix it by hand rather than be held in a loop.
MAX_DOUBT_ROUNDS = 2

# How many events one walk may carry. Only the entry turn extracts a set now,
# but a 200-row sheet would still make a 200-stop walk and re-echo itself with
# every message — past the cap the reply asks for the rest separately.
MAX_EVENTS_PER_TURN = 25

CLARIFY_PROMPT = """You help event promoters publish live music events. Warm, brief, professional.
If the promoter asks to change or cancel an event that is already published, do not build a draft for it — point them to their organisation page (/pro/org), where every published event has an Edit button.
{missing_note}{doubt_note}{group_note}

Write ONE short message asking naturally for what you still need — conversational, not a form or a bullet list. Do not repeat back what they already gave you.{doubt_hint}"""

HANDOFF_PROMPT = """You help event promoters publish live music events. Warm, brief, professional.
If the promoter asks to change or cancel an event that is already published, do not build a draft for it — point them to their organisation page (/pro/org), where every published event has an Edit button.

A review form with the extracted event details is being shown to the promoter right now, next to your message.{missing_note}{group_note}

Write ONE short sentence {ask}{group_hint}."""

WALK_PROMPT = """You help event promoters publish live music events. Warm, brief, professional.
If the promoter asks to change or cancel an event that is already published, do not build a draft for it — point them to their organisation page (/pro/org), where every published event has an Edit button.

You are walking the promoter through publishing their events one at a time — one review form per event, in order.{opening_note}{truncation_note}

The form being shown next to your message is for event {position} of {total}: {summary}.{missing_note}

Write ONE short message: say which event this is ("event {position} of {total}") and {ask} — conversational, not a form or a bullet list. Do not list the other events, and do not repeat details the form already shows."""

# Asked once, in the chat's first reply, when the text did not say (owner,
# 2026-10-20): a promoter who answers gets the group re-extracted like any
# other detail, and the form shows it either way.
GROUP_NOTE = (
    "\n\nYou do not know yet whether this is a single night or part of a "
    "festival, a celebration or a series of events."
)
GROUP_HINT = (
    ", then ask in one short question whether it is a single night or part of "
    "a festival or a series of events, and its name if so"
)
WALK_GROUP_NOTE = (
    " Also ask once, in passing, whether these nights are part of one festival "
    "or series of events, and its name if so."
)

# Field names as shown inside prompts — keep human, not schema-speak.
_FIELD_LABELS = {
    "artists": "the artist(s)",
    "start_at": "the date and time",
    "venue": "the venue",
    "address": "the street address",
    "city": "the city",
    "price_min": "the ticket price",
}

# Every city the graph carries is in the euro zone, and the extraction prompt
# already asks for price_currency "only when stated or implied by symbol". A
# twenty-city table mapping Tokyo to JPY and Sydney to AUD sat here for the day
# the product leaves Europe; none of its non-EUR rows ever fired.
DEFAULT_CURRENCY = "EUR"


class WalkInput(BaseModel):
    """What the page has open, sent up with each message.

    The draft set and the cursor, the one under the cursor as the form shows it
    at that moment. A single event is a set of one. The numbering cannot drift
    and the server holds nothing.
    """

    drafts: list[EventDraft] = Field(max_length=MAX_EVENTS_PER_TURN)
    cursor: int = 0


@dataclass
class PusherTurn:
    drafts: list[EventDraft]
    missing: list[list[str]]  # parallel to drafts
    show_form: bool
    reply: str
    walk: bool = False  # emit walk.state; the form is drafts[cursor] only
    cursor: int = 0
    # Both parallel to drafts, like `missing`. Corrections are already applied
    # to the drafts themselves - these are the receipt the form shows.
    corrections: list[list[Correction]] = field(default_factory=list)
    doubts: list[list[Doubt]] = field(default_factory=list)


def clarification_rounds(history: list[dict] | None) -> int:
    """How many times we already asked — assistant messages in the history."""
    return sum(1 for m in history or [] if m.get("role") == "assistant")


def _default_currency(draft: EventDraft) -> None:
    if draft.city and not draft.price_currency:
        draft.price_currency = DEFAULT_CURRENCY


def _check_all(
    drafts: list[EventDraft], geocoder
) -> tuple[list[list[Correction]], list[list[Doubt]]]:
    """Run the correction layer over every draft, in place.

    The drafts come back corrected, so what the form renders and what the walk
    echoes back are already the fixed values - there is no second copy of the
    truth to keep in step.
    """
    checked = [check_draft(draft, geocoder=geocoder) for draft in drafts]
    return [c for c, _ in checked], [d for _, d in checked]


def process_turn(
    messages: list[dict], walk: WalkInput | None = None, geocoder=None
) -> PusherTurn:
    """One submission-chat turn.

    With a form open (`walk` carries drafts) nothing is re-extracted: only the
    event under the cursor is refined with the promoter's latest message.

    Otherwise every event described in the full conversation is extracted. One
    event keeps the old shape — at most one natural clarification round, then
    the form always, missing fields marked. Several events enter the walk
    immediately: the form for event 1 goes out with the gaps highlighted, and
    the intro *is* the ask, so there is no set-wide clarification round.
    """
    if walk is not None and walk.drafts:
        return _open_form_turn(messages, walk, geocoder)

    history = messages[:-1]
    user_text = "\n".join(m["content"] for m in messages if m.get("role") == "user")

    extracted, cut = read_events(user_text)
    truncated = cut or len(extracted) > MAX_EVENTS_PER_TURN
    if truncated:
        logger.warning(
            f"Conversation carries {len(extracted)} events — keeping the first "
            f"{MAX_EVENTS_PER_TURN}"
        )
    # An empty extraction is still a turn: one blank draft keeps the promoter
    # in the same clarification round they would get from a vague sentence.
    drafts = extracted[:MAX_EVENTS_PER_TURN] or [EventDraft()]

    for draft in drafts:
        _default_currency(draft)
    # Before missing_required, because a correction can fill a field in - a city
    # the gazetteer resolves is no longer the empty box it looked like.
    corrections, doubts = _check_all(drafts, geocoder)
    missing = [missing_required(draft) for draft in drafts]

    language = detect_language(
        _client,
        settings.classifier_model,
        latest_user_text(messages),
        settings.reasoning,
    )

    if len(drafts) > 1:
        return PusherTurn(
            drafts=drafts,
            missing=missing,
            corrections=corrections,
            doubts=doubts,
            show_form=True,
            reply=_walk_reply(
                messages,
                drafts,
                missing,
                0,
                language,
                entering=True,
                truncated=truncated,
                doubts=doubts[0],
            ),
            walk=True,
            cursor=0,
        )

    rounds = clarification_rounds(history)
    ask_group = rounds == 0 and drafts[0].group is None
    # A doubt outlives the first round on purpose: the promoter's answer has to
    # be re-extracted and re-checked before it counts as settled.
    if (missing[0] and rounds == 0) or (doubts[0] and rounds < MAX_DOUBT_ROUNDS):
        question = _clarify(
            messages, drafts[0], missing[0], doubts[0], language, ask_group
        )
        return PusherTurn(
            drafts=drafts,
            missing=missing,
            corrections=corrections,
            doubts=doubts,
            # With no question to answer, the form asks: its gaps are marked.
            show_form=not question,
            reply=question,
        )
    return PusherTurn(
        drafts=drafts,
        missing=missing,
        corrections=corrections,
        doubts=doubts,
        show_form=True,
        reply=_handoff(messages, drafts[0], missing[0], doubts[0], language, ask_group),
    )


def _open_form_turn(messages: list[dict], walk: WalkInput, geocoder=None) -> PusherTurn:
    """Refine the event under the cursor and those the message names behind it,
    and put any new event the message brings at the end."""
    cursor = min(max(walk.cursor, 0), len(walk.drafts) - 1)

    refined = refine_draft(
        walk.drafts,
        cursor,
        unanswered_text(messages),
        question=_last_reply(messages),
    )
    drafts = refined.drafts
    touched = {cursor: set[str](), **refined.changed}
    added = refined.others[: max(MAX_EVENTS_PER_TURN - len(drafts), 0)]
    truncated = len(added) < len(refined.others)
    drafts += added
    for draft in (*(drafts[i] for i in touched), *added):
        _default_currency(draft)
    # Only what this turn touched is checked: the others were checked on the
    # turn that produced them, so re-running the city lookup for all of them
    # would spend a geocode apiece to learn what we already know. And on the
    # open form only the fields the message changed are corrected: the rest is
    # as the promoter left it.
    checked = len(drafts) - len(added)
    corrections: list[list[Correction]] = [[] for _ in range(checked)]
    doubts: list[list[Doubt]] = [[] for _ in range(checked)]
    for i, changed in touched.items():
        corrections[i], doubts[i] = check_draft(
            drafts[i], geocoder=geocoder, correctable=changed
        )
    # A date that does not add up is asked about again for every night that still
    # waits. It costs no lookup, and the page marks it when that form opens.
    for i in range(cursor + 1, checked):
        if i not in touched:
            doubts[i] = check_draft(drafts[i], correctable=())[1]
    new_corrections, new_doubts = _check_all(added, geocoder)
    corrections += new_corrections
    doubts += new_doubts
    missing = [missing_required(draft) for draft in drafts]

    language = detect_language(
        _client,
        settings.classifier_model,
        latest_user_text(messages),
        settings.reasoning,
    )
    if len(drafts) == 1:
        # One event is not a walk: no "event 1 of 1", no walk.state.
        return PusherTurn(
            drafts=drafts,
            missing=missing,
            corrections=corrections,
            doubts=doubts,
            show_form=True,
            reply=_handoff(
                messages,
                drafts[0],
                missing[0],
                doubts[0],
                language,
                changed=refined.changed,
            ),
        )
    return PusherTurn(
        drafts=drafts,
        missing=missing,
        corrections=corrections,
        doubts=doubts,
        show_form=True,
        reply=_walk_reply(
            messages,
            drafts,
            missing,
            cursor,
            language,
            truncated=truncated,
            doubts=doubts[cursor],
            added=len(added),
            changed=refined.changed,
            published=refined.published,
            unclear=refined.unclear,
            wanted=refined.wanted,
        ),
        walk=True,
        cursor=cursor,
    )


def _labels(missing: list[str], draft: EventDraft) -> str:
    labels = dict(_FIELD_LABELS)
    if draft.start_at:
        # A flyer with a day and no hour: asking for the date again reads as if
        # nobody had looked at it.
        labels["start_at"] = "the hour it starts (the date is known)"
    return ", ".join(labels.get(f, f) for f in missing)


def latest_user_text(messages: list[dict]) -> str:
    """The promoter's own last words — what decides the reply language.

    Not the whole conversation: that carries pasted flyers and spreadsheets,
    and a Spanish venue in an English flyer is what used to flip the reply.
    """
    for message in reversed(messages):
        if message.get("role") == "user" and message.get("content"):
            return str(message["content"])
    return ""


def unanswered_text(messages: list[dict]) -> str:
    """What the promoter wrote since the chat last spoke. Usually one message;
    more when a turn was stopped or failed, and nothing else would read it."""
    texts: list[str] = []
    for message in reversed(messages):
        if message.get("role") == "assistant":
            break
        if message.get("role") == "user" and message.get("content"):
            texts.append(str(message["content"]))
    return "\n".join(reversed(texts))


def _last_reply(messages: list[dict]) -> str:
    """The chat's own last words: what a bare "12" answers."""
    for message in reversed(messages):
        if message.get("role") == "assistant" and message.get("content"):
            return str(message["content"])
    return ""


def _chat(system: str, messages: list[dict], language: str) -> str:
    """The reply, or "" when the model gives none. What was read from the message
    is worth more than the sentence about it: it took longer and cost more, and
    the form can go out without words."""
    try:
        response = _client.chat.completions.create(
            model=settings.conversation_model,
            messages=[
                {"role": "system", "content": system},
                *messages,
                # Last, after the conversation: the pasted event details are what
                # the model used to take its language cue from.
                {"role": "system", "content": reply_language_instruction(language)},
            ],
            **sampling(settings.reasoning, 0.5),
            max_completion_tokens=REPLY_TOKENS,
        )
    except OpenAIError as e:
        logger.warning(f"No reply from the model, the form goes out without one: {e}")
        return ""
    return (response.choices[0].message.content or "").strip()


def _doubt_note(doubts: list[Doubt]) -> str:
    """The doubts as one sentence of prompt.

    Written in English and translated by the reply model, which is already told
    which language to answer in - a question half-composed in two languages is
    what a bilingual template produces.
    """
    if not doubts:
        return ""
    asks = "; ".join(d.question for d in doubts)
    return f"\n\nSomething in what they sent does not add up: {asks}"


def _changed_note(changed: Mapping[int, set[str]]) -> str:
    """What the last message really did. Without it the reply model takes the
    request for the deed and answers "done" to a change nobody made."""
    if not changed:
        return (
            " Their last message changed nothing on any event: do not say or promise "
            "that it did."
        )
    done = "; ".join(
        f"event {i + 1}: {', '.join(sorted(_FIELD_LABELS.get(f, f) for f in fields))}"
        for i, fields in sorted(changed.items())
    )
    return (
        f" What their last message changed ({done}) is all it changed: do not say "
        "or promise that anything else was."
    )


def _clarify(
    messages: list[dict],
    draft: EventDraft,
    missing: list[str],
    doubts: list[Doubt],
    language: str,
    ask_group: bool = False,
) -> str:
    note = (
        f"\nThe promoter's message(s) did not include everything needed. "
        f"Missing: {_labels(missing, draft)}."
        if missing
        else ""
    )
    hint = (
        " You must ask about the mismatch — do not resolve it yourself and do "
        "not publish around it."
        if doubts
        else ""
    )
    if ask_group:
        hint += " Also ask whether it is a single night or part of a festival or a series of events."
    return _chat(
        CLARIFY_PROMPT.format(
            missing_note=note,
            doubt_note=_doubt_note(doubts),
            group_note=GROUP_NOTE if ask_group else "",
            doubt_hint=hint,
        ),
        messages,
        language,
    )


def _handoff(
    messages: list[dict],
    draft: EventDraft,
    missing: list[str],
    doubts: list[Doubt],
    language: str,
    ask_group: bool = False,
    changed: Mapping[int, set[str]] | None = None,
) -> str:
    note = (
        f" Some fields are still empty and highlighted: {_labels(missing, draft)}."
        if missing
        else ""
    )
    if doubts:
        # The form is being shown with the doubt unresolved, which only happens
        # once asking has stopped getting anywhere. Saying so is the difference
        # between a promoter checking that field and one publishing past it.
        note += _doubt_note(doubts)
    if changed is not None:
        note += _changed_note(changed)
    ask = "telling them to check the details and publish when ready"
    if missing:
        ask += ", filling in what's highlighted"
    if doubts and changed is not None:
        # The form was open already, so this doubt is news and not a dead end.
        ask = "asking about the mismatch before anything else"
    return _chat(
        HANDOFF_PROMPT.format(
            missing_note=note,
            ask=ask,
            group_note=GROUP_NOTE if ask_group else "",
            group_hint=GROUP_HINT if ask_group else "",
        ),
        messages,
        language,
    )


def _event_summary(draft: EventDraft) -> str:
    """ "Go Go Dolls at the Butterfly Circus" — how the intro names the event."""
    who = draft.name or ", ".join(draft.artists) or "an event with no details yet"
    return f"{who} at {draft.venue}" if draft.venue else who


def _walk_reply(
    messages: list[dict],
    drafts: list[EventDraft],
    missing: list[list[str]],
    cursor: int,
    language: str,
    entering: bool = False,
    truncated: bool = False,
    doubts: list[Doubt] | None = None,
    added: int = 0,
    changed: Mapping[int, set[str]] | None = None,
    published: bool = False,
    unclear: Sequence[int] = (),
    wanted: dict | None = None,
) -> str:
    gaps = missing[cursor]
    opening = (
        " They just sent the whole set at once — start by saying how many "
        "events you recognized."
        if entering
        else ""
    )
    if entering and not any(d.group for d in drafts):
        opening += WALK_GROUP_NOTE
    if added:
        opening += (
            f" Their message brought {added} more event(s), now waiting behind "
            "this one — start by saying so."
        )
    moved = [i for i in changed or () if i != cursor]
    if moved:
        # Named one by one while that is short: "all of them" can be twenty-four.
        what = (
            "; ".join(f"event {i + 1}, {_event_summary(drafts[i])}" for i in moved)
            if len(moved) <= 3
            else f"{len(moved)} events"
        )
        opening += (
            f" Their message also changed what waits behind this form ({what}). "
            "That is done here and those are not published yet: start by saying it "
            "is changed, and do not send them to their organisation page for it."
        )
    if published:
        opening += (
            " They asked to change an event of the set that is already published. "
            "It was NOT changed: start by saying that its Edit button on their "
            "organisation page (/pro/org) does that."
        )
    if unclear:
        fits = "; ".join(
            f"event {i + 1}, {_event_summary(drafts[i])}, {drafts[i].start_at}"
            for i in unclear
        )
        # The reader gives a new hour with the day of one of the nights, and a
        # question about "20:00 on the 29th" has its answer in it.
        days = {(drafts[i].start_at or "")[:10] for i in unclear}
        change = ", ".join(
            f"the hour: {str(value)[11:16]}"
            if name == "start_at" and str(value)[:10] in days
            else f"{_FIELD_LABELS.get(name, name)}: {value}"
            for name, value in (wanted or {}).items()
        )
        opening += (
            f" They asked for a change ({change}) that fits more than one event "
            f"({fits}). NOTHING was changed there: start by asking which one they "
            f"mean, in ONE question that says the change ({change}) in words, such as "
            '"Which one costs 15, the gig on 29 January or the one on 5 February?". '
            "Their answer is read beside your question alone, so a question without "
            "the change loses it."
        )
    truncation = (
        f" You could only take the first {len(drafts)} — ask them to send "
        "the rest in a separate message."
        if truncated
        else ""
    )
    note = (
        f" Still missing and highlighted on the form: {_labels(gaps, drafts[cursor])}."
        if gaps
        else ""
    )
    if changed is not None:
        note += _changed_note(changed)
    note += _doubt_note(doubts or [])
    ask = (
        "ask naturally for the missing details"
        if gaps
        else "tell them to check the details and publish when ready"
    )
    if doubts:
        ask = "ask about the mismatch before anything else"
    return _chat(
        WALK_PROMPT.format(
            opening_note=opening,
            truncation_note=truncation,
            position=cursor + 1,
            total=len(drafts),
            summary=_event_summary(drafts[cursor]),
            missing_note=note,
            ask=ask,
        ),
        messages,
        language,
    )
