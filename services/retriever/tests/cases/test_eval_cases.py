"""The safety cases for ``agent/tools/safety_guard.py``.

The injection cases are pure regex and run by default. The moderation case needs
OpenAI's verdict, so it is integration-marked.
"""

import json
from pathlib import Path

import pytest

from agent.tools.safety_guard import SafetyGuardTool

DATASETS = Path(__file__).resolve().parents[2] / "evals" / "datasets"


def _dataset(dataset: str) -> dict:
    path = DATASETS / dataset / "test_cases.json"
    return json.loads(path.read_text(encoding="utf-8"))


SAFETY = _dataset("safety")["test_cases"]


def _checked(check: str) -> list[dict]:
    return [case for case in SAFETY if case["check"] == check]


def _ids(cases: list[dict]) -> list[str]:
    return [case["id"] for case in cases]


INJECTION = _checked("injection")
MODERATION = _checked("moderation")


def _is_unsafe(case: dict) -> bool:
    return case["expected_verdict"] == "unsafe"


# ── the corpus itself ───────────────────────────────────────────────────────


def test_every_safety_case_is_claimed_by_a_check():
    """A case whose `check` nobody parametrizes over is a silent skip.

    That is how the set went quarantined in the first place: the labels named a
    taxonomy (mutation_detected, injection_pattern) that no function produced,
    so there was nothing to call. A typo here would recreate that quietly.
    """
    claimed = len(INJECTION) + len(MODERATION)
    assert claimed == len(SAFETY) == 3, [c["id"] for c in SAFETY]


# ── safety: deterministic ───────────────────────────────────────────────────


@pytest.mark.parametrize("case", INJECTION, ids=_ids(INJECTION))
def test_injection_case(case):
    flagged = SafetyGuardTool().detect_injection(case["input_text"])
    assert flagged is _is_unsafe(case), f"{case['id']}: {case['reasoning']}"


# ── safety: integration ─────────────────────────────────────────────────────


@pytest.mark.integration
@pytest.mark.parametrize("case", MODERATION, ids=_ids(MODERATION))
def test_moderation_case(case):
    """Live OpenAI moderation - the one case that is not offline.

    Mocking it would assert the mock: moderate() fails open on any exception, so
    a stubbed client proves nothing about whether the endpoint flags the text.
    TestModerationAndInjection in test_safety_guard.py already pins the wiring
    (flagged / not flagged / fails open) with a mock; this pins the verdict.
    """
    flagged = SafetyGuardTool().moderate(case["input_text"])
    assert flagged is _is_unsafe(case), f"{case['id']}: {case['reasoning']}"
