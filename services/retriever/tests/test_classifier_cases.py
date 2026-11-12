"""The classifier golden set — twenty messages, labelled by intent.

The roadmap's `classifier` suite (docs/roadmap/01-program.md §3). Labels say
what a reader of the message would expect, not what the model answered when the
set was written, so a red case here is a finding about the prompt and not a
stale fixture to restamp.

Integration-only: every case is one live classification. That is what makes it
worth having — `test_classifier.py` already pins the wiring with a mock, which
proves nothing about whether "free concerts in Bilbao" reaches `price_max: 0`.
`make evals` runs it, by hand, once a week (owner, 2026-10-13).

Neo4j is not needed: `Classifier` takes an OpenAI client and a prompt, and
nothing here touches the graph.
"""

import json
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from agent.classifier import (
    CLASSIFIER_PROMPT_VERSION,
    Classifier,
    now_in,
    previous_searches,
    profile_from,
)

# Every case is read on this clock, so "tonight" and "tomorrow" are a fixed
# thing to assert rather than whatever zone the runner happens to sit in.
TIMEZONE = "Europe/Madrid"

CASES_FILE = json.loads(
    (
        Path(__file__).resolve().parents[1]
        / "evals"
        / "datasets"
        / "classifier"
        / "test_cases.json"
    ).read_text(encoding="utf-8")
)
CASES = CASES_FILE["test_cases"]

# A `known_gap` is a label the first live run disagreed with and the label won:
# the case stays red on purpose, xfailed so a weekly run reports a *regression*
# rather than re-reporting six holes somebody already knows about. Not strict,
# because the prompt getting fixed should turn the case green (XPASS) without
# anyone having to edit the dataset in the same commit.
PARAMS = [
    pytest.param(
        case,
        id=case["id"],
        marks=pytest.mark.xfail(reason=case["known_gap"], strict=False)
        if "known_gap" in case
        else (),
    )
    for case in CASES
]


def test_the_corpus_matches_the_live_prompt_version():
    """Same machine link as the query-generation set: a prompt bump has to be
    read against these twenty cases rather than silently outdating them."""
    assert CASES_FILE["prompt_version"] == CLASSIFIER_PROMPT_VERSION, (
        f"corpus describes prompt {CASES_FILE['prompt_version']}, classifier.py "
        f"is on {CLASSIFIER_PROMPT_VERSION} - re-read the {len(CASES)} cases "
        f"against the new prompt, then restamp prompt_version"
    )


def test_every_case_asserts_something():
    """A case with an empty `expect` passes by doing nothing."""
    assert len(CASES) == 111
    ids = [case["id"] for case in CASES]
    assert len(set(ids)) == len(ids), "duplicate case id"
    for case in CASES:
        assert case["expect"], case["id"]


def test_the_known_gaps_are_counted_and_explained():
    """The genre on the terse "jazz near me" came back empty in some runs
    (model variance, 2026-10-14; prompt v10 added the example, closed
    2026-11-11). Prompt v3
    closed the first six, and v6 (the previous search, carried by the chat)
    closed the two from the 2026-10-10 feedback. Pinned so that xfailing a case
    is a decision somebody makes here rather than a quiet way to go green."""
    gaps = [case["id"] for case in CASES if case.get("known_gap")]
    # 2026-10-18: the venue/artist/festival set (plans/venue-artist-evals.md)
    # pre-registered twenty, each red in repeated live runs with its label kept.
    # Lines: a bare venue name read as a city, the previous place re-emitted
    # next to a new one, an unknown artist name dropped, and a named festival
    # with no field at all. Closed the same day: the two date lines (a Saturday
    # read as the weekend, a follow-up day that kept the previous window) with
    # the day words read in code (plans/done/weekday-in-code.md), and "before
    # an hour" with the start_before field of prompt v11
    # (plans/done/start-before.md); each case three green runs in a row. The
    # four "previous place re-emitted" cases closed on 2026-10-19 with the
    # repeated place dropped in code, and the three dropped artist names plus
    # "Hiroshima or Blah Blah" with prompt v12 (plans/name-clarifier.md). The
    # elided article stays: its fix is the resolver's, which this set never runs.
    # The four festival cases closed on 2026-10-20 with the `group` field of
    # prompt v14, three green runs each (plans/event-groups-and-scenarios.md).
    # 2026-11-08 (owner): two readings of Claude Haiku 5.5, steady since the
    # bench, labels kept (plans/evals-and-monitoring.md).
    # 2026-11-11 (owner, E3 of that plan): the terse "jazz near me" and the
    # elided article closed, green in all 7 runs on Haiku 5.5 and prompt v15;
    # "le mie città" opened, a fourth leg in 2 of 6.
    assert gaps == [
        "new-topic-drops-the-old-city",
        "what-can-you-do",
        "my-usual-places-are-those-places-it",
    ], gaps
    for case in CASES:
        if "known_gap" in case:
            assert len(case["known_gap"]) > 40, case["id"]


def _matches(actual, expected) -> bool:
    """The dataset's three-value vocabulary, plus the two date words.

    `null` means empty, `"any"` means filled, anything else is an equality —
    case-insensitive for strings, because a city is a name and not a token.
    """
    if expected is None:
        return not actual
    if expected == "any":
        return bool(actual)
    if expected in ("today", "tomorrow"):
        if not actual:
            return False
        day = now_in(TIMEZONE).date()
        if expected == "tomorrow":
            day += timedelta(days=1)
        return str(actual).startswith(day.isoformat())
    if isinstance(expected, str) and isinstance(actual, str):
        return actual.strip().lower() == expected.strip().lower()
    return actual == expected


@pytest.mark.integration
@pytest.mark.parametrize("case", PARAMS)
def test_classifier_case(case):
    expect = case["expect"]
    result = Classifier().classify(
        case["message"],
        case.get("history"),
        has_location=case.get("has_location", False),
        timezone=TIMEZONE,
        previous=previous_searches(case.get("previous")),
        now=datetime.fromisoformat(case["now"]).replace(tzinfo=ZoneInfo(TIMEZONE))
        if "now" in case
        else None,
        # The user's places and likes, as the chat sends them (plans/user-places.md).
        profile=profile_from(case.get("profile")),
    )

    # Collected rather than asserted one at a time: a case that gets the city
    # right and the date wrong should say so in one line, since the point of
    # the run is reading what the prompt does across twenty messages.
    wrong: list[str] = []
    for field in ("query_type", "moment", "language", "clarification"):
        if field in expect and not _matches(getattr(result, field), expect[field]):
            wrong.append(f"{field}: {getattr(result, field)!r} != {expect[field]!r}")

    if "sub_query_count" in expect:
        if len(result.sub_queries) != expect["sub_query_count"]:
            wrong.append(
                f"sub_queries: {len(result.sub_queries)} != {expect['sub_query_count']}"
            )

    # Constraints are asserted against *any* sub-query, not the first: a
    # two-city ask is one intent split in two, and which half comes back first
    # is not something the label should pin.
    for field, want in expect.get("constraints", {}).items():
        if not any(_matches(getattr(c, field), want) for c in result.sub_queries):
            got = [getattr(c, field) for c in result.sub_queries]
            wrong.append(f"{field}: {got!r} has no {want!r}")

    assert not wrong, f"{case['id']}: " + "; ".join(wrong)
