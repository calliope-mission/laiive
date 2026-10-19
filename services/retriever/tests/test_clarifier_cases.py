"""The clarifier golden set — the names code could not settle, one live call each.

Each case is a doubt as the resolver records it (the name as filed, the nearest
names the graph holds) and what a reader of the message expects the search to
carry afterwards. Labels are what a reader expects, not what the model answers;
a case the model fails carries a `known_gap` and is xfailed, as in the
classifier set. No graph is read: the candidates are part of the case.
"""

import json
from pathlib import Path

import pytest

from agent.clarifier import CLARIFIER_PROMPT_VERSION, Clarifier
from agent.classifier import Classification, Constraints
from agent.utils.llm_utils import get_openai_client

CASES_FILE = json.loads(
    (
        Path(__file__).resolve().parents[1]
        / "evals"
        / "datasets"
        / "clarifier"
        / "test_cases.json"
    ).read_text(encoding="utf-8")
)
CASES = CASES_FILE["test_cases"]
FIELDS = ("venue", "artist", "city", "free_text")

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
    assert CASES_FILE["prompt_version"] == CLARIFIER_PROMPT_VERSION, (
        f"corpus describes prompt {CASES_FILE['prompt_version']}, clarifier.py is "
        f"on {CLARIFIER_PROMPT_VERSION} - re-read the {len(CASES)} cases, then "
        f"restamp prompt_version"
    )


def test_every_case_asserts_something():
    assert len(CASES) == 8
    ids = [case["id"] for case in CASES]
    assert len(set(ids)) == len(ids), "duplicate case id"
    for case in CASES:
        assert case["expect"], case["id"]
        assert case["doubt"]["field"] in FIELDS, case["id"]


def test_the_known_gaps_are_counted_and_explained():
    """None open; pinned so xfailing a case is a decision taken here."""
    gaps = [case["id"] for case in CASES if case.get("known_gap")]
    assert gaps == [], gaps


def _matches(actual, expected) -> bool:
    if expected is None:
        return not actual
    if isinstance(expected, str) and isinstance(actual, str):
        return actual.strip().lower() == expected.strip().lower()
    return actual == expected


@pytest.mark.integration
@pytest.mark.parametrize("case", PARAMS)
def test_clarifier_case(case):
    doubt = case["doubt"]
    q = Constraints(**case["sub_query"], doubts=[doubt])
    c = Classification(
        query_type="event_search",
        moment="refinement" if case.get("history") else "first_query",
        sub_queries=[q],
    )
    before = [doubt["note"]] if doubt.get("note") else []
    notes = Clarifier(get_openai_client()).clarify(
        case["message"], case.get("history"), c, before
    )

    wrong: list[str] = []
    for field, want in case["expect"].items():
        if not _matches(getattr(q, field), want):
            wrong.append(f"{field}: {getattr(q, field)!r} != {want!r}")
    settled = any(getattr(q, f) != case["sub_query"].get(f) for f in FIELDS)
    if settled and before and before[0] in notes:
        wrong.append("the resolver's note survived a settled doubt")
    if settled and not notes:
        wrong.append("no note says how the name was read")
    if not settled and notes != before:
        wrong.append(f"the notes changed on an unsettled doubt: {notes!r}")
    assert not wrong, f"{case['id']}: " + "; ".join(wrong)
