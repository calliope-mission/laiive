"""The per-turn pipeline: moderation → classifier → router → executor → composer.

Stateless per request — the client sends history + location; the classifier
re-derives the resolved constraint state each turn. Yields shared-protocol
payload models; the API layer wraps them as named SSE events."""

import json
from collections.abc import Iterator
from dataclasses import dataclass, field

from laiive_shared import (
    DEFAULT_LANGUAGE,
    Error,
    EventCard,
    EventsResult,
    MessageDelta,
    SearchContext,
    Status,
)
from laiive_shared.geocode import NominatimGeocoder
from laiive_shared.geocode_store import RedisGeocodeStore
from laiive_shared.tracing import stage, start_child
from loguru import logger
from opentelemetry.trace import get_tracer, use_span

from config import settings

from .stages.classifier import (
    CLASSIFIER_PROMPT_VERSION,
    Classification,
    Classifier,
    Constraints,
    Profile,
    left_out_note,
    now_in,
    previous_searches,
    profile_from,
    search_name,
    widen_day,
    wider_ring,
)
from .stages.clarifier import CLARIFIER_PROMPT_VERSION, Clarifier
from .stages.composer import COMPOSER_PROMPT_VERSION, Composer
from .stages.executor import Executor
from .stages.resolver import Resolver
from .stages.router import PlanKind, route
from .tools.safety_guard import SafetyGuardTool
from .utils.llm_utils import get_openai_client

# A no-op tracer unless setup_tracing() registered a provider.
tracer = get_tracer("laiive.retriever")


@dataclass
class TurnResult:
    """Everything the JSON endpoint (and tests) need from one turn."""

    text: str = ""
    cards: list[EventCard] = field(default_factory=list)
    classification: Classification | None = None
    cyphers: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    unsafe: bool = False


def verified_first(cards: list[EventCard]) -> None:
    """Promoter submissions to the top of the turn's cards, in place.

    A pro_submission is the only card somebody who can actually make it true
    has vouched for — that is exactly what the card's green mark claims — so it
    should not sit below a swept listing because a sub-query happened to return
    first. `list.sort` is stable, so within each group the retrieval order
    survives untouched: the template leg stays by date, the nearby leg stays by
    distance with its centroid penalty intact.

    The trade this accepts: on a "near me" ask a promoter's event 20 km out now
    leads a swept one 500 m away, and the composer reads the same order. The
    distance is printed on every card, and provenance is the signal the product
    leads with, so the sort is unconditional rather than skipped for NEARBY.
    """
    cards.sort(key=lambda card: card.source != "pro_submission")


def known_context(
    location: dict | None, timezone: str | None, profile: Profile | None = None
) -> str:
    """Place, day and hour, which the composer must always know (owner,
    2026-10-10). Without it "do you have my location?" got a guess. The home
    place that stood in for a location, and the genres the user likes, are
    said too (docs/plans/done/user-places.md), so a suggestion can lean on them."""
    now = now_in(timezone)
    if location and location.get("home"):
        place = f"not shared; their home place, {location['city']}, stands in for it"
    elif location:
        place = "shared"
    else:
        place = (
            "not shared; if asked, say so and suggest typing a town (the chat"
            " offers a share button once, so never insist)"
        )
    context = f"the user's clock: {now:%A %Y-%m-%d %H:%M}; their location is {place}"
    if profile and profile.interests:
        context += f"; they like {', '.join(profile.interests)}"
    return context


def shown_uids(raw: list | None) -> list[str]:
    """The last answer's uids as the chat sent them back: strings only, capped
    at one answer's worth. Client input, like `previous`."""
    return [
        u[:64]
        for u in (raw or [])[: settings.fetch_results_limit]
        if isinstance(u, str)
    ]


def alternatives_note(count: int, found: list[str]) -> str:
    """What a thin answer could widen into, counted, so the reply suggests a
    way that has events and never one that has none (owner, 2026-10-10)."""
    matched = "nothing matched" if count == 0 else f"only {count} matched"
    return (
        f"{matched}; the graph was counted another way: {', '.join(found)}; "
        "suggest only a way that has events, with its count, and never one with none"
    )


def failed_note(c: Constraints) -> str:
    """A search that broke says nothing about what is on (owner, 2026-12-17):
    unsaid, the reply read "nothing on" for a fault of ours."""
    return (
        f"the search for {search_name(c)!r} broke and could not be checked; say so "
        "and suggest trying again in a moment; never say or hint that nothing is on"
    )


def many_results_note(
    count: int, capped: bool, ring: bool = False, one_day: bool = False
) -> str | None:
    """Tell the composer it reads only the first page of a longer list.

    The chat shows ten cards and a "show more" button for the rest; past two
    pages the list is too long to browse, so the reply suggests narrowing it:
    by genre or a start time (owner, 2026-10-14), by a day when the ask spans
    more than one (owner, 2026-11-12), and by a shorter distance when the
    search had a centre to measure from.
    """
    page = settings.max_results_limit
    if count <= page:
        return None
    total = f"{count}+" if capped else str(count)
    note = f"{total} events matched; you see the first {page}, the chat shows the rest on demand"
    if count > 2 * page:
        ways = ["genre", "a start time"]
        if not one_day:
            ways.append("dates (a day or a weekend)")
        if ring:
            ways.append("a shorter distance")
        note += (
            "; in one short sentence, suggest narrowing by "
            + ", ".join(ways[:-1])
            + f" or {ways[-1]}"
        )
    return note


def search_context(
    sub_queries: list[Constraints], shown: list[str] | None = None
) -> SearchContext:
    """What was searched, for the chat to send back with the next message.

    `found_within_km` is the ring a distance search answered from, which is
    what "further" and "closer" count from next turn. `wider_km` is the ring
    the chat may offer as a chip, present only while the reply offers it too
    (executor.offer_wider), so the chip and the sentence always agree.
    `shown` is what this answer showed, for "other ones?".
    """
    searches = []
    for q in sub_queries:
        item = q.model_dump(
            mode="json",
            exclude_none=True,
            exclude_defaults=True,
            exclude={
                "query_text",
                "when",
                "distance",
                "others",
                "exclude_uids",
            },
        )
        if q.found_within_km is not None:
            if (wider := wider_ring(q.found_within_km)) is not None:
                item["wider_km"] = wider
        searches.append(item)
    return SearchContext(searches=searches, shown=shown or [])


class Pipeline:
    def __init__(self, neo4j_client):
        self.client = get_openai_client()
        # The classifier's model may be Claude; the clarifier shares it.
        chat = get_openai_client(settings.classifier_model)
        self.classifier = Classifier(chat)
        self.composer = Composer(self.client)
        self.safety = SafetyGuardTool(self.client)
        # Read-only use: the named-place fallback resolves a neighbourhood to a
        # bounding box. Same store as the writers, so it mostly answers from
        # cache and shares their one-request-per-second gate rather than adding
        # a second one.
        self.executor = Executor(
            neo4j_client,
            self._embed,
            geocoder=NominatimGeocoder(
                cache_path=settings.geocode_cache_path,
                store=RedisGeocodeStore(settings.redis_url)
                if settings.redis_url
                else None,
            ),
        )
        # The names in the ask, checked against the graph before routing; the
        # clarifier only for what that leaves in doubt.
        self.resolver = Resolver(neo4j_client, geocoder=self.executor.geocoder)
        self.clarifier = Clarifier(chat)

    def _embed(self, text: str) -> list[float]:
        response = self.client.embeddings.create(
            model=settings.embeddings_model, input=text
        )
        return response.data[0].embedding

    def run_turn(
        self,
        user_message: str,
        history: list[dict] | None = None,
        location: dict | None = None,
        result: TurnResult | None = None,
        timezone: str | None = None,
        request_id: str = "",
        previous: list[dict] | None = None,
        shown: list[str] | None = None,
        profile: dict | None = None,
        session_id: str = "",
        ui_language: str | None = None,
    ) -> Iterator[MessageDelta | EventsResult | SearchContext | Status | Error]:
        """Stream one turn. Pass a TurnResult to collect side data as it runs.

        `timezone` is the asker's IANA zone; it decides what "today" means.
        `request_id` is the gateway's, and is what joins this turn's trace to
        its `eval_records` row and to the gateway's own log line.
        `previous` is the last answer's search.context, sent back by the chat,
        and `shown` the uids that answer showed. `profile` is the user's home
        place, usual places and likes, as the account page saved them.
        `session_id` is the chat conversation's, as the gateway checked it; on
        the turn span it is what Phoenix groups a conversation's traces by.
        `ui_language` is the page's: the reply's when the message has none.
        """
        result = result if result is not None else TurnResult()
        places = profile_from(profile)

        turn = tracer.start_span(
            "turn",
            attributes={
                # Phoenix reads these three to show the span as a chain with a
                # question and an answer rather than an unnamed block.
                "openinference.span.kind": "CHAIN",
                "input.value": user_message,
                "laiive.request_id": request_id,
                "laiive.timezone": timezone or "",
                "laiive.has_location": bool(location),
                "laiive.has_profile": places is not None,
                "laiive.history_turns": len(history or []),
                "laiive.model.classifier": settings.classifier_model,
                "laiive.model.composer": settings.composer_model,
                "laiive.prompt.classifier": CLASSIFIER_PROMPT_VERSION,
                "laiive.prompt.clarifier": CLARIFIER_PROMPT_VERSION,
                "laiive.prompt.composer": COMPOSER_PROMPT_VERSION,
                # OpenInference's attribute. Phoenix 20.15 links a trace to a
                # session from any one span, and this is the root, so the
                # stages need no copy. Absent rather than "" when there is none.
                **({"session.id": session_id} if session_id else {}),
            },
        )
        try:
            yield from self._traced_turn(
                turn,
                user_message,
                history,
                location,
                result,
                timezone,
                previous,
                shown,
                places,
                ui_language,
            )
        except Exception as e:
            turn.record_exception(e)
            raise
        finally:
            # Also the path a client disconnect takes (GeneratorExit), which is
            # why the span is ended here and not after the last yield.
            turn.set_attributes(
                {
                    "output.value": result.text,
                    "laiive.unsafe": result.unsafe,
                    "laiive.card_count": len(result.cards),
                    "laiive.errors": result.errors,
                    "laiive.notes": result.notes,
                }
            )
            turn.end()

    def _traced_turn(
        self,
        turn,
        user_message: str,
        history: list[dict] | None,
        location: dict | None,
        result: TurnResult,
        timezone: str | None,
        previous: list[dict] | None = None,
        shown: list[str] | None = None,
        places: Profile | None = None,
        ui_language: str | None = None,
    ) -> Iterator[MessageDelta | EventsResult | SearchContext | Status | Error]:
        """The turn itself. Every stage names `turn` as its parent explicitly —
        see the span-shape note in `laiive_shared.tracing`."""
        if not location and places and places.home_place:
            # Nobody shared a position: the home place stands in for it, so
            # "what's on tonight?" runs there instead of asking where (owner,
            # 2026-10-18, docs/plans/done/user-places.md). A shared position wins.
            location = self.executor.home_location(places.home_place)
        if settings.enable_moderation:
            with stage(tracer, turn, "moderate"):
                result.unsafe = self.safety.detect_injection(user_message)
                if not result.unsafe:
                    flagged = self.safety.moderate(user_message)
                    result.unsafe = bool(flagged)
                    if flagged is None:
                        # The turn goes on unchecked; the trace says so.
                        turn.set_attribute("laiive.moderation_failed", True)

        if result.unsafe:
            result.classification = Classification(
                query_type="out_of_scope",
                moment="first_query",
                language=ui_language or DEFAULT_LANGUAGE,
            )
        else:
            yield Status(state="classifying")
            try:
                with stage(tracer, turn, "classify") as span:
                    result.classification = self.classifier.classify(
                        user_message,
                        history,
                        has_location=bool(location),
                        timezone=timezone,
                        previous=previous_searches(previous),
                        profile=places,
                        ui_language=ui_language,
                    )
                    span.set_attributes(
                        {
                            "laiive.query_type": result.classification.query_type,
                            "laiive.moment": result.classification.moment,
                            "laiive.language": result.classification.language,
                            "laiive.sub_queries": json.dumps(
                                [
                                    c.model_dump(mode="json", exclude_none=True)
                                    for c in result.classification.sub_queries
                                ],
                                ensure_ascii=False,
                            ),
                        }
                    )
            except Exception as e:  # noqa: BLE001 - said in the chat, by its code
                logger.error(f"Classifier failed: {e}")
                result.errors.append(f"classifier: {e}")
                yield Error(
                    code="question_unread", message="The question could not be read."
                )
                return
            left_out = left_out_note(result.classification)
            if left_out:
                result.notes.append(left_out)
            if result.classification.sub_queries:
                with stage(tracer, turn, "resolve") as span:
                    read = self.resolver.resolve(
                        result.classification, places, user_message
                    )
                    span.set_attribute("laiive.resolved", read)
                result.notes.extend(read)
                doubts = [
                    d for q in result.classification.sub_queries for d in q.doubts
                ]
                if doubts:
                    # The names code could not settle: one small model call,
                    # only now (owner, 2026-10-18).
                    with stage(tracer, turn, "clarify") as span:
                        span.set_attribute(
                            "laiive.doubts", json.dumps(doubts, ensure_ascii=False)
                        )
                        result.notes[:] = self.clarifier.clarify(
                            user_message, history, result.classification, result.notes
                        )
                        span.set_attribute("laiive.clarified", result.notes)
            uids = shown_uids(shown)
            if uids and any(q.others for q in result.classification.sub_queries):
                # "Other ones?" leaves out what the last answer showed; the
                # reply says these are different ones (feedback thread
                # conversation-issues: the same list came back).
                for q in result.classification.sub_queries:
                    if q.others:
                        q.exclude_uids = uids
                result.notes.append(
                    f"the user asked for events other than the {len(uids)} already "
                    f"shown; these are different ones, or none are left"
                )
            if not location and any(
                q.near_me for q in result.classification.sub_queries
            ):
                # The reply asks for a city; the chat also offers a button that
                # shares the browser's location and asks the same question again.
                yield Status(state="needs_location")
            with stage(tracer, turn, "route") as span:
                plans = route(result.classification, has_location=bool(location))
                span.set_attribute(
                    "laiive.plan_kinds", [str(plan.kind) for plan in plans]
                )
            if plans:
                yield Status(state="searching")
                seen: set = set()
                unreachable = 0
                capped = False
                for plan in plans:
                    with stage(
                        tracer, turn, "execute", {"laiive.plan_kind": str(plan.kind)}
                    ) as span:
                        outcome = self.executor.execute(plan, location)
                        # The ring that answered, for the chat and the next turn.
                        plan.constraints.found_within_km = outcome.within_km
                        span.set_attributes(
                            {
                                "laiive.row_count": len(outcome.cards),
                                # Which events, not just how many: a red eval
                                # case or a thumbs down reads what came back.
                                "laiive.uids": [c.uid for c in outcome.cards if c.uid],
                                "laiive.cypher": outcome.cypher or "",
                                "laiive.note": outcome.note or "",
                                "laiive.error": outcome.error or "",
                            }
                        )
                    if outcome.cypher:
                        result.cyphers.append(outcome.cypher)
                    if outcome.note:
                        result.notes.append(outcome.note)
                    if outcome.error:
                        result.errors.append(outcome.error)
                        result.notes.append(failed_note(plan.constraints))
                        logger.warning(f"Sub-query failed: {outcome.error}")
                    unreachable += outcome.unavailable
                    capped |= len(outcome.cards) >= settings.fetch_results_limit
                    for card in outcome.cards:
                        key = card.uid or (card.name, card.start_at)
                        if key not in seen:
                            seen.add(key)
                            result.cards.append(card)
                # An unreachable graph is an outage, not an empty city: left to
                # the composer it read as "a quiet spell, try another city"
                # while Aura was paused. The client words it in the UI language.
                if unreachable == len(plans) and not result.cards:
                    # The context still goes out, so a retry keeps the search;
                    # the error stays the last frame.
                    yield search_context(result.classification.sub_queries)
                    yield Error(
                        code="graph_unavailable",
                        message="The events database cannot be reached.",
                    )
                    return
                # Cards go out the moment results exist, before any prose.
                verified_first(result.cards)
                # Not after a failed search: "nothing matched" is not known.
                if (
                    not result.errors
                    and len(result.cards) < settings.location_min_events
                    and all(
                        plan.kind in (PlanKind.TEMPLATE, PlanKind.NEARBY)
                        for plan in plans
                    )
                ):
                    # A thin answer counts its ways out, so the suggestion is
                    # one the graph can keep (retrieval-accuracy's ladder, first
                    # rung). The first sub-query's: a split ask is rare.
                    with stage(tracer, turn, "probe") as span:
                        found = self.executor.alternatives(
                            plans[0].constraints, plans[0].kind, location, places
                        )
                        span.set_attribute("laiive.alternatives", found)
                    if found:
                        result.notes.append(alternatives_note(len(result.cards), found))
                ring = any(
                    q.found_within_km is not None
                    for q in result.classification.sub_queries
                )
                one_day = all(
                    widen_day(q.date_from, q.date_to)
                    for q in result.classification.sub_queries
                )
                note = many_results_note(len(result.cards), capped, ring, one_day)
                if note is not None:
                    result.notes.append(note)
                yield EventsResult(events=result.cards, capped=capped)
            if result.classification.sub_queries:
                # Sent back with the next message, so a follow-up keeps what it
                # does not change (classifier.merge_previous). After the search,
                # because it also says how far a distance search reached and
                # what it showed.
                yield search_context(
                    result.classification.sub_queries,
                    shown=[card.uid for card in result.cards if card.uid],
                )

        result.notes.append(known_context(location, timezone, places))
        yield Status(state="composing")
        yield from self._compose(turn, user_message, history, result)

    def _compose(
        self,
        turn,
        user_message: str,
        history: list[dict] | None,
        result: TurnResult,
    ) -> Iterator[MessageDelta | Error]:
        """Compose, one token per yield.

        The only stage that outlives a `yield`, so its span cannot be held open
        with a `with` block: it is made current around each `next()` instead,
        which is what nests the composer's OpenAI span under it.
        """
        span = start_child(tracer, turn, "compose")
        try:
            deltas = self.composer.compose_stream(
                user_message,
                history,
                result.classification,
                result.cards,
                unsafe=result.unsafe,
                notes=result.notes,
                search_failed=bool(result.errors),
            )
            while True:
                with use_span(span, end_on_exit=False):
                    try:
                        delta = next(deltas)
                    except StopIteration:
                        break
                result.text += delta
                yield MessageDelta(text=delta)
        except Exception as e:  # noqa: BLE001 - the cards stand; the chat says the rest
            logger.error(f"Composer failed: {e}")
            span.record_exception(e)
            result.errors.append(f"composer: {e}")
            yield Error(code="reply_failed", message="The reply could not be written.")
        finally:
            span.set_attribute("laiive.text_length", len(result.text))
            span.end()
