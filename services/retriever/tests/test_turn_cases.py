"""End-to-end turns: a real ask through the whole Pipeline, over the frozen graph.

Every other suite tests one stage with the others held still. This one runs
`Pipeline.run_turn` as the API does (classify, resolve, route, execute,
compose) and judges what the person would get: which events came back, and
whether the reply keeps the composer's rules. It is the number that moves when
a model or a prompt changes (docs/plans/evals-and-monitoring.md).

Live models, frozen everything else: the graph is the throwaway Neo4j the
retrieval suite seeds, and the geocoder is the fixture's, so a place resolves
the same way on every run. Models come from settings (CLASSIFIER_MODEL,
COMPOSER_MODEL, QUERY_BUILDER_MODEL), which is how two setups are compared.

A case with several turns is played the way the chat plays it: the history
grows, and the last answer's search goes back as `previous` and `shown`.

The dates cannot be frozen: every query filters on the database's own clock.
So a case that names a time ("tonight", "this weekend") lists every candidate,
and the test keeps the ones that fall inside the window on the day it runs.
"""

import json
import re
from datetime import datetime, timedelta

import pytest
from laiive_shared import SearchContext
from laiive_shared.language import detect_language

from agent.pipeline import Pipeline, TurnResult
from config import settings
from tests.graph_fixture import DATASET as RETRIEVAL, GRAPH, _FrozenGeocoder

# The harness checks the reply language with its own model: not a model under
# test, so it stays put when CLASSIFIER_MODEL moves to a model OpenAI lacks.
DETECTOR = "gpt-4o-mini-2024-07-18"

CASES = json.loads(
    (RETRIEVAL.parent / "turns" / "test_cases.json").read_text(encoding="utf-8")
)["test_cases"]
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
EVENTS = {event["uid_hint"]: event for event in GRAPH["events"]}
NIGHT_END = 6  # a night out runs to 06:00, as in the classifier
MAX_SENTENCES = 3


# ── the corpus, offline ─────────────────────────────────────────────────────


def test_the_corpus_is_well_formed():
    ids = [case["id"] for case in CASES]
    assert len(ids) == len(set(ids)), "duplicate ids"
    for case in CASES:
        expect = case["expect"]
        assert case["turns"] and case["language"] and case["timezone"], case["id"]
        assert case["source"], case["id"]
        assert (
            expect.get("shows") or expect.get("no_cards") or expect.get("asks_back")
        ), f"{case['id']} asserts nothing"
        for hint in expect.get("shows", []) + expect.get("hides", []):
            assert hint in EVENTS, f"{case['id']}: no fixture event {hint!r}"
        assert expect.get("when") in (None, "tonight", "this_weekend"), case["id"]


# Pinned, in file order: a new gap is a decision, not a side effect of a run.
# A fix turns its case green (XPASS) and its id leaves this list.
KNOWN_GAPS = [
    "venue-branch-in-town",
    "named-event",
    "towns-around-not-the-city",
    "follow-up-city-keeps-the-genre",
    "follow-up-leaves-a-genre-out",
    "electronic-asked-in-italian",
    "djs-mean-electronic",
    "clubbing-means-a-club-night",
    "jazz-after-an-hour",
    "a-garbled-word",
]


def test_the_known_gaps_are_pinned_and_explained():
    gaps = [case for case in CASES if "known_gap" in case]
    assert [case["id"] for case in gaps] == KNOWN_GAPS
    assert all(len(case["known_gap"]) > 40 for case in gaps)


# ── the window a named time covers, on the day the suite runs ───────────────


def _start(hint: str, now: datetime) -> datetime:
    event = EVENTS[hint]
    day = (now + timedelta(days=event["in_days"])).date()
    hour, minute = map(int, event["at"].split(":"))
    return datetime(day.year, day.month, day.day, hour, minute)


def _window(when: str, now: datetime) -> tuple[datetime, datetime]:
    """The classifier's rule restated, not imported: a test that borrowed the
    code's window would agree with any bug in it."""
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if when == "tonight":
        return max(now, today.replace(hour=18)), today + timedelta(
            days=1, hours=NIGHT_END
        )
    friday = (
        today if today.weekday() >= 4 else today + timedelta(days=4 - today.weekday())
    )
    monday = today + timedelta(days=7 - today.weekday())
    return friday, monday + timedelta(hours=NIGHT_END)


def _expected(expect: dict, now: datetime) -> tuple[set[str], set[str]]:
    shows, hides = set(expect.get("shows", [])), set(expect.get("hides", []))
    if "when" in expect:
        start, end = _window(expect["when"], now)
        inside = {h for h in shows if start <= _start(h, now) < end}
        # Nothing inside: the pipeline may offer the nearest days instead, which
        # is designed, so only the inside set is judged.
        hides |= shows - inside if inside else set()
        shows = inside
    return shows, hides


# ── playing a case ──────────────────────────────────────────────────────────


@pytest.fixture(scope="module")
def pipeline(frozen_graph):
    client, _ = frozen_graph
    real_redis = settings.redis_url
    settings.redis_url = ""  # no shared geocode cache from a test
    try:
        built = Pipeline(client)
    finally:
        settings.redis_url = real_redis
    built.executor.geocoder = built.resolver.geocoder = _FrozenGeocoder()
    return built


def play(pipeline: Pipeline, case: dict) -> TurnResult:
    history: list[dict] = []
    previous = shown = None
    for message in case["turns"]:
        result = TurnResult()
        for frame in pipeline.run_turn(
            message,
            history or None,
            case.get("location"),
            result=result,
            timezone=case["timezone"],
            request_id=f"eval-{case['id']}",
            previous=previous,
            shown=shown,
        ):
            if isinstance(frame, SearchContext):
                previous, shown = frame.searches, frame.shown
        history += [
            {"role": "user", "content": message},
            {"role": "assistant", "content": result.text},
        ]
    return result


def _reply_problems(case: dict, result: TurnResult, client) -> list[str]:
    text = result.text
    if not text.strip():
        return ["empty reply"]
    wrong = []
    sentences = [s for s in re.split(r"[.!?…]+", text) if s.strip()]
    if len(sentences) > MAX_SENTENCES:
        wrong.append(f"{len(sentences)} sentences > {MAX_SENTENCES}")
    # The composer's rule: the cards carry the names, the text does not. A name
    # the person typed may come back; that is answering, not listing.
    asked = " ".join(case["turns"]).lower()
    leaked = [
        card.name
        for card in result.cards
        if card.name
        and card.name.lower() in text.lower()
        and card.name.lower() not in asked
    ]
    if leaked:
        wrong.append(f"names the cards: {leaked}")
    if not case.get("check_language", True):
        return wrong
    language = detect_language(client, DETECTOR, text)
    if language != case["language"]:
        wrong.append(f"answered in {language}, not {case['language']}")
    return wrong


@pytest.mark.integration
@pytest.mark.graph
@pytest.mark.parametrize("case", PARAMS)
def test_turn_case(case, pipeline, frozen_graph):
    expect = case["expect"]
    now = datetime.now()
    if expect.get("when") == "tonight" and now.hour < NIGHT_END:
        pytest.skip(
            "before 06:00 'tonight' is the night before, which the fixture lacks"
        )

    _, uids = frozen_graph
    hint_of = {uid: hint for hint, uid in uids.items()}
    result = play(pipeline, case)
    got = {hint_of.get(card.uid, card.uid) for card in result.cards}

    wrong = [f"error: {e}" for e in result.errors]
    shows, hides = _expected(expect, now)
    if missing := shows - got:
        wrong.append(f"missing {sorted(missing)}")
    if shown := hides & got:
        wrong.append(f"shows {sorted(shown)}")
    if expect.get("only") and (extra := got - shows):
        wrong.append(f"also shows {sorted(extra)}")
    if (expect.get("no_cards") or expect.get("asks_back")) and got:
        wrong.append(f"shows {len(got)} events")
    if expect.get("asks_back") and "?" not in result.text:
        wrong.append("asks nothing back")
    wrong += _reply_problems(case, result, pipeline.client)

    assert not wrong, f"{case['id']}: " + "; ".join(wrong) + f"\nreply: {result.text!r}"
