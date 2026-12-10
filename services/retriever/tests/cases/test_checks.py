"""The shared scorer (evals/checks.py) and the optimizer's split: the rules the
classifier suite and the prompt optimizer read a case with."""

import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from agent.stages.classifier import Classification, Constraints
from agent.scripts.evals.optimize_classifier import PLACEHOLDERS, template_problem
from evals.checks import (
    classifier_checks,
    classifier_problems,
    expected_cards,
    matches,
    turn_checks,
    turn_problems,
)

DATASETS = Path(__file__).resolve().parents[2] / "evals" / "datasets" / "classifier"


def test_matches_reads_the_dataset_vocabulary():
    assert matches(None, None) and matches("", None) and not matches("Madrid", None)
    assert matches("Madrid", "any") and not matches(None, "any")
    assert matches("madrid ", "Madrid") and not matches("Bilbao", "Madrid")
    assert matches(2, 2) and not matches(True, False)


def test_problems_name_each_wrong_field_and_nothing_else():
    result = Classification(
        query_type="event_search",
        moment="first_query",
        language="en",
        sub_queries=[Constraints(city="Madrid", genre="jazz")],
    )
    expect = {
        "query_type": "event_search",
        "moment": "refinement",
        "sub_query_count": 2,
        "constraints": {"city": "Madrid", "genre": "rock", "venue": None},
    }
    problems = classifier_problems(result, expect)
    assert problems == [
        "moment: 'first_query' != 'refinement'",
        "sub_queries: 1 != 2",
        "genre: ['jazz'] has no 'rock'",
    ]
    assert classifier_checks(expect) == 6
    expect["moment"], expect["sub_query_count"], expect["constraints"]["genre"] = (
        "first_query",
        1,
        "jazz",
    )
    assert classifier_problems(result, expect) == []


@pytest.mark.parametrize(("suite", "at_least"), [("classifier", 20), ("turns", 8)])
def test_the_split_files_every_case_once(suite, at_least):
    folder = DATASETS.parent / suite
    cases = json.loads((folder / "test_cases.json").read_text(encoding="utf-8"))
    split = json.loads((folder / "split.json").read_text(encoding="utf-8"))
    ids = {case["id"] for case in cases["test_cases"]}
    listed = [cid for key in ("train", "val", "holdout") for cid in split[key]]
    assert len(listed) == len(set(listed)), "a case in two splits"
    assert set(listed) <= ids, set(listed) - ids
    # The held-out read is only honest while nothing it holds was tuned on.
    assert len(split["holdout"]) >= at_least and len(split["val"]) >= at_least


def test_turn_problems_name_each_miss_and_the_reply_rules():
    now = datetime(2026, 11, 17, 15, 0)
    start_of = {
        "bgm-rock-1": now + timedelta(hours=6),  # tonight
        "bgm-jazz-1": now + timedelta(days=3),  # not tonight
        "bgm-ink-1": now + timedelta(days=1),
    }
    case = {
        "turns": ["rock in Bergamo tonight?"],
        "language": "en",
        "expect": {
            "shows": ["bgm-rock-1", "bgm-jazz-1"],
            "hides": ["bgm-ink-1"],
            "when": "tonight",
            "only": True,
        },
    }
    # The named time keeps the shows inside its window and hides the rest.
    assert expected_cards(case["expect"], now, start_of.__getitem__) == (
        {"bgm-rock-1"},
        {"bgm-ink-1", "bgm-jazz-1"},
    )
    assert turn_checks(case) == 7  # 2 shows, 1 hide, only, 3 reply rules
    problems = turn_problems(
        case,
        got={"bgm-ink-1", "bgm-metal-1"},
        text="Here you go. Three nights. Loud ones. Enjoy Druso Night!",
        card_names=["Druso Night", "Metal Monday"],
        errors=["cypher timed out"],
        now=now,
        start_of=start_of.__getitem__,
        language="it",
    )
    assert problems == [
        "error: cypher timed out",
        "missing bgm-rock-1",
        "shows bgm-ink-1",
        "also shows bgm-ink-1",
        "also shows bgm-metal-1",
        "4 sentences > 3",
        "names the cards: ['Druso Night']",
        "answered in it, not en",
    ]
    assert (
        turn_problems(
            case,
            got={"bgm-rock-1"},
            text="One rock night tonight. Want more?",
            card_names=["Druso Night"],
            errors=[],
            now=now,
            start_of=start_of.__getitem__,
            language=None,
        )
        == []
    )
    asks = {
        "turns": ["concerts near me"],
        "language": "en",
        "expect": {"asks_back": True},
    }
    assert turn_problems(asks, set(), "", [], [], now, start_of.__getitem__, "en") == [
        "asks nothing back",
        "empty reply",
    ]
    assert turn_problems(
        asks, {"x"}, "Bergamo has nights.", [], [], now, start_of.__getitem__, "en"
    ) == ["shows 1 events", "asks nothing back"]


def test_a_candidate_prompt_must_keep_the_template_shape():
    from agent.stages.classifier import CLASSIFIER_SYSTEM_PROMPT

    assert template_problem(CLASSIFIER_SYSTEM_PROMPT) is None
    assert "exactly once" in template_problem("no placeholders at all")
    assert "exactly once" in template_problem(
        " ".join("{" + k + "}" for k in PLACEHOLDERS) + " {today}"
    )
    assert "valid template" in template_problem(
        " ".join("{" + k + "}" for k in PLACEHOLDERS) + " {stray"
    )
