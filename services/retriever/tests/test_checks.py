"""The shared scorer (evals/checks.py) and the optimizer's split: the rules the
classifier suite and the prompt optimizer read a case with."""

import json
from pathlib import Path

from agent.classifier import Classification, Constraints
from agent.scripts.optimize_classifier import PLACEHOLDERS, template_problem
from evals.checks import classifier_checks, classifier_problems, matches

DATASETS = Path(__file__).resolve().parents[1] / "evals" / "datasets" / "classifier"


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


def test_the_split_files_every_case_once():
    cases = json.loads((DATASETS / "test_cases.json").read_text(encoding="utf-8"))
    split = json.loads((DATASETS / "split.json").read_text(encoding="utf-8"))
    ids = {case["id"] for case in cases["test_cases"]}
    listed = [cid for key in ("train", "val", "holdout") for cid in split[key]]
    assert len(listed) == len(set(listed)), "a case in two splits"
    assert set(listed) <= ids, set(listed) - ids
    # The held-out read is only honest while nothing it holds was tuned on.
    assert len(split["holdout"]) >= 20 and len(split["val"]) >= 20


def test_a_candidate_prompt_must_keep_the_template_shape():
    from agent.classifier import CLASSIFIER_SYSTEM_PROMPT

    assert template_problem(CLASSIFIER_SYSTEM_PROMPT) is None
    assert "exactly once" in template_problem("no placeholders at all")
    assert "exactly once" in template_problem(
        " ".join("{" + k + "}" for k in PLACEHOLDERS) + " {today}"
    )
    assert "valid template" in template_problem(
        " ".join("{" + k + "}" for k in PLACEHOLDERS) + " {stray"
    )
