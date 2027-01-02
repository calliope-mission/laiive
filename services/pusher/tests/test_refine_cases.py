"""The refine set: one chat message against a form that is already open.

The promoter corrects the form by hand and goes on talking. What the next message
may touch is the whole question (docs/plans/promoter-form-keeps-edits.md): the
fields it speaks of change, every other one comes back exactly as it was. The
cases and how to read them are in evals/datasets/refine/test_cases.json, the pass
rules in evals/checks.py.

Integration-only, as the extraction set beside it: every case is one live call on
the production model (`make evals-pusher`).
"""

import json
from datetime import date
from pathlib import Path

import pytest
from laiive_shared import EventDraft

from agent.converters import REFINE_PROMPT_VERSION, Refined, refine_draft
from evals.checks import GROUP_FIELDS, refine_problems, set_problems

DATASET = Path(__file__).resolve().parents[1] / "evals" / "datasets" / "refine"
CASES_FILE = json.loads((DATASET / "test_cases.json").read_text(encoding="utf-8"))
CASES = CASES_FILE["test_cases"]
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


def the_set(case: dict) -> tuple[list[EventDraft], int]:
    """A case's events in their order, and which of them is on the form."""
    published = case.get("published", [])
    entries = [*published, case["draft"], *case.get("known", [])]
    for entry in entries:
        assert set(entry) <= set(EventDraft.model_fields), case["id"]
    return [EventDraft(**entry) for entry in entries], len(published)


def test_the_corpus_matches_the_live_prompt_version():
    assert CASES_FILE["prompt_version"] == REFINE_PROMPT_VERSION, (
        f"corpus describes prompt {CASES_FILE['prompt_version']}, converters.py is "
        f"on {REFINE_PROMPT_VERSION} - re-read the {len(CASES)} cases against the "
        f"new prompt, then restamp prompt_version"
    )


def test_every_case_can_be_read():
    ids = [case["id"] for case in CASES]
    assert len(set(ids)) == len(ids), "duplicate case id"
    assert {case["language"] for case in CASES} == {"en", "es", "it", "ca", "fr"}
    for case in CASES:
        assert case["message"] and case["source"], case["id"]
        date.fromisoformat(case["today"])
        drafts, cursor = the_set(case)
        expect = case["expect"]
        assert set(expect) <= {
            *("changes", "either", "doubt", "added", "waiting", "asks")
        }, case["id"]
        assert expect.get("asks") in (None, "published", "which"), case["id"]
        waiting = expect.get("waiting", {})
        behind = {str(i + 1) for i in range(cursor + 1, len(drafts))}
        assert set(waiting) <= behind, case["id"]
        named = {*expect["changes"], *expect.get("either", ())}.union(*waiting.values())
        assert named <= {*EventDraft.model_fields, *GROUP_FIELDS}, case["id"]


def test_a_problem_is_named_and_nothing_else():
    before = EventDraft(
        artists=["the ferrymen"],
        venue="la casa di alex",
        start_at="2027-01-14T21:00:00",
        start_at_claim="Friday 14 January",
        price_min=12,
    )
    expect = {"changes": {"price_min": None}}
    after = before.model_copy(update={"price_min": None})
    assert refine_problems(before, after, expect) == []

    reworded = after.model_copy(update={"venue": "La Casa Di Alex"})
    assert refine_problems(before, reworded, expect) == [
        "venue: 'La Casa Di Alex', and the message left it at 'la casa di alex'"
    ]
    assert refine_problems(before, before, expect) == ["price_min: 12.0 != None"]

    # A date that moved beside the old wording is the doubt the chat would ask
    # about a second time.
    moved = {"changes": {"start_at": "2027-01-16T21:00:00"}}
    stale = before.model_copy(update={"start_at": "2027-01-16T21:00:00"})
    assert refine_problems(before, stale, moved) == [
        "start_at_claim: 'Friday 14 January' beside 2027-01-16T21:00:00"
    ]
    dropped = stale.model_copy(update={"start_at_claim": None})
    assert refine_problems(before, dropped, moved) == []
    assert refine_problems(before, stale, {**moved, "doubt": True}) == []

    another = {"changes": {}, "added": [{"artists": ["Clara Roca"]}]}
    assert refine_problems(before, before, another) == [
        "added events: 0 != 1",
        "added event 1: missing",
    ]
    clara = EventDraft(artists=["Clara Roca"])
    assert refine_problems(before, before, another, [clara]) == []
    assert refine_problems(before, before, {"changes": {}}, [clara]) == [
        "added events: 1 != 0"
    ]


def test_a_night_that_waits_is_read_as_strictly():
    form, clara = EventDraft(artists=["A"]), EventDraft(artists=["Clara Roca"])
    dearer = clara.model_copy(update={"price_min": 15.0})
    expect = {"changes": {}, "waiting": {"2": {"price_min": 15}}}
    done = Refined([form, dearer])
    assert set_problems([form, clara], 0, done, expect) == []
    assert set_problems([form, clara], 0, done, {"changes": {}}) == [
        "event 2 price_min: 15.0, and the message left it at None"
    ]
    asks = {"changes": {}, "asks": "which"}
    assert set_problems([form, clara], 0, Refined([form, clara]), asks) == [
        "asks which: False"
    ]


@pytest.mark.integration
@pytest.mark.parametrize("case", PARAMS)
def test_refine_case(case):
    before, cursor = the_set(case)
    refined = refine_draft(
        before,
        cursor,
        case["message"],
        question=case.get("asked", ""),
        today=date.fromisoformat(case["today"]),
    )
    wrong = set_problems(before, cursor, refined, case["expect"])
    assert not wrong, f"{case['id']}: " + "; ".join(wrong)
