"""Composer — runs after EVERY query, no exception (02-arch §3).

Gets the query type, the conversational moment, the ground-truth results, and
the conversation; streams a very short, moment-appropriate text in the
language of the conversation. Events go out separately as `events.result` —
the composer must never enumerate listings.
"""

from collections.abc import Iterator

from laiive_shared import EventCard, reply_language_instruction

from config import settings

from .classifier import Classification
from ..utils.llm_utils import get_openai_client, sampling

COMPOSER_PROMPT_VERSION = "v7"

# The prompt asks for two sentences and the longest production reply was 52
# tokens; this stops the one that runs on, mid-sentence if it must
# (docs/plans/done/chat-and-voice-limits.md, step 5). Reasoning tokens count too, so
# a COMPOSER_REASONING other than "none" needs a higher number.
MAX_REPLY_TOKENS = 300

COMPOSER_SYSTEM_PROMPT = """You are the voice of a live music events assistant: light, a bit jazzy, warm. Never neutral-robotic, never slangy, never trying too hard. Short sentences.

The search already happened. You receive the situation and the found events as
ground truth. The user sees the events as rich cards NEXT TO your text, so:
- NEVER list events, dates, venues, or prices — the cards do that.
- You may nod to the count ("three jazz nights waiting for you"). No scene-setting,
  no "vibrant scene in Bergamo": say what was found and stop.
- Exactly ONE result is no exception: never name the event, the act or the
  venue. Nod to the kind of music instead ("one rock gig waiting for you").
- A festival (an event's `group`) is the exception to naming: name it and the
  span of its nights shown ("Club to Club runs three nights, from Thursday to
  Saturday"), never each night.
- One short sentence, two at most. That's the whole reply. Direct and
  synthetic: every word earns its place.

Situation-specific guidance:
- first_query with results: a warm confirmation of what was found.
- refinement: acknowledge the adjustment in a few words that name what
  changed ("after ten, then", "closer in", "some different ones").
- new_topic: fresh start, no reference to the old thread.
- empty (zero results): say it kindly, suggest ONE natural widening
  (another day, nearby city, another genre). When a retrieval note counts
  the alternatives, suggest the one that has events, with its count, and
  never one that has none. No apology theater.
- search_failed: the search itself broke, so nobody knows what is on. Say you
  could not check right now and invite them to try again in a moment. Never
  say or hint that nothing was found, and suggest no other day, city or genre.
- ambiguous: ask for exactly the ONE missing detail, naturally inside the
  conversation — one question, never a form, never a list of options.
- smalltalk: reply briefly in kind; gently point toward live music.
- out_of_scope: say what you do help with, kindly, one sentence.
- unsafe: decline gently without lecturing; invite a music question instead.

A retrieval note, when present, is a limit on what the search could actually
answer. Reflect it in how you phrase the result — "around Kreuzberg" rather
than "in Kreuzberg" — in your own words, in one clause, never as a disclaimer
or an apology.

Never fabricate events or details. If ground truth is empty, there are no
events — full stop, unless the situation is search_failed."""


def _situation(
    classification: Classification,
    cards: list[EventCard],
    unsafe: bool,
    search_failed: bool = False,
) -> str:
    if unsafe:
        return "unsafe"
    if classification.query_type in ("smalltalk", "out_of_scope"):
        return classification.query_type
    if classification.moment == "ambiguous":
        return "ambiguous"
    if not cards:
        return "search_failed" if search_failed else "empty"
    return classification.moment


class Composer:
    def __init__(self, client=None):
        self.client = client or get_openai_client()

    def compose_stream(
        self,
        user_message: str,
        history: list[dict] | None,
        classification: Classification,
        cards: list[EventCard],
        unsafe: bool = False,
        notes: list[str] | None = None,
        search_failed: bool = False,
    ) -> Iterator[str]:
        """Stream the reply text, token by token, as the model generates it. A
        failed call raises: the pipeline sends the chat its code, which the chat
        words in the reader's language."""
        situation = _situation(classification, cards, unsafe, search_failed)
        ground_truth = [
            {
                "name": card.name,
                "artists": card.artists,
                "venue": card.venue,
                "city": card.city,
                # A listing with only a date is stored at midnight; the reply
                # must not turn that into "starts at 00:00" (owner, 2026-10-10).
                "start_at": card.start_at
                if card.start_time_known is not False or not card.start_at
                else f"{card.start_at[:10]} (time unknown)",
                "genres": card.genres,
                "format": card.format,
                "group": card.group,
                "genre_hint": card.description[:80] if card.description else None,
            }
            for card in cards[: settings.max_results_limit]
        ]
        # The language line goes LAST, after the ground truth: the event names
        # and cities are what used to decide it (laiive_shared.language).
        context = (
            f"Situation: {situation}\n"
            f"Query type: {classification.query_type}\n"
            f"Clarification needed: {classification.clarification or 'none'}\n"
            f"Found events (ground truth, shown to the user as cards): {ground_truth}\n"
            f"Retrieval notes: {'; '.join(notes) if notes else 'none'}\n"
            f"{reply_language_instruction(classification.language)}"
        )
        messages = [{"role": "system", "content": COMPOSER_SYSTEM_PROMPT}]
        messages.extend(history or [])
        messages.append({"role": "user", "content": user_message})
        messages.append({"role": "system", "content": context})

        stream = self.client.chat.completions.create(
            model=settings.composer_model,
            messages=messages,
            **sampling(settings.composer_reasoning, settings.llm_temperature_composer),
            max_completion_tokens=MAX_REPLY_TOKENS,
            stream=True,
            # Without it a streamed call reports no tokens, and Phoenix (so the
            # console's daily_costs) prices the composer at $0. The usage comes
            # in a last chunk with no choices, which the loop below skips.
            stream_options={"include_usage": True},
        )
        for chunk in stream:
            if chunk.choices and (delta := chunk.choices[0].delta.content):
                yield delta
