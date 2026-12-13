"""End-to-end turns: a real ask through the whole Pipeline, over the frozen graph.

Every other suite tests one stage with the others held still. This one runs
`Pipeline.run_turn` as the API does (classify, resolve, route, execute,
compose) and judges what the person would get: which events came back, and
whether the reply keeps the composer's rules. It is the number that moves when
a model or a prompt changes (docs/plans/done/evals-and-monitoring.md).

Live models, frozen everything else: the graph is the throwaway Neo4j the
retrieval suite seeds, and the geocoder is the fixture's, so a place resolves
the same way on every run. Models come from settings (CLASSIFIER_MODEL,
COMPOSER_MODEL, QUERY_BUILDER_MODEL), which is how two setups are compared.

A case with several turns is played the way the chat plays it: the history
grows, and the last answer's search goes back as `previous` and `shown`.

The dates cannot be frozen: every query filters on the database's own clock.
So a case that names a time ("tonight", "this weekend") lists every candidate,
and the test keeps the ones that fall inside the window on the day it runs.

The pass rules live in evals/checks.py and the playing of a case in
tests/support/turns.py, both shared with the prompt optimizer
(agent/scripts/evals/optimize_turns.py).
"""

import json
from datetime import datetime

import pytest

from evals.checks import NIGHT_END
from tests.support.graph_fixture import DATASET as RETRIEVAL, EVENTS
from tests.support.turns import build_pipeline, judge, play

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
    "follow-up-leaves-a-genre-out",
    "djs-mean-electronic",
    "clubbing-means-a-club-night",
    "a-garbled-word",
]


def test_the_known_gaps_are_pinned_and_explained():
    gaps = [case for case in CASES if "known_gap" in case]
    assert [case["id"] for case in gaps] == KNOWN_GAPS
    assert all(len(case["known_gap"]) > 40 for case in gaps)


# ── playing a case ──────────────────────────────────────────────────────────


@pytest.fixture(scope="module")
def pipeline(frozen_graph):
    client, _ = frozen_graph
    return build_pipeline(client)


@pytest.mark.integration
@pytest.mark.graph
@pytest.mark.parametrize("case", PARAMS)
def test_turn_case(case, pipeline, frozen_graph):
    now = datetime.now()
    if case["expect"].get("when") == "tonight" and now.hour < NIGHT_END:
        pytest.skip(
            "before 06:00 'tonight' is the night before, which the fixture lacks"
        )

    _, uids = frozen_graph
    hint_of = {uid: hint for hint, uid in uids.items()}
    result = play(pipeline, case)
    wrong = judge(case, result, hint_of, pipeline.client, now)

    assert not wrong, f"{case['id']}: " + "; ".join(wrong) + f"\nreply: {result.text!r}"
