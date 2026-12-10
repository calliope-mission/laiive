"""Playing a turns case: the real Pipeline over the frozen graph, a case's turns
the way the chat plays them, and the suite's verdict on what came back.

Two callers, and it lives here so neither imports the other: the turns suite
(tests/cases/test_turn_cases.py) and the prompt optimizer
(agent/scripts/evals/optimize_turns.py), which scores a candidate prompt with
the suite's own play and rules.
"""

from datetime import datetime

from laiive_shared import SearchContext
from laiive_shared.language import detect_language

from agent.pipeline import Pipeline, TurnResult
from config import settings
from evals.checks import turn_problems
from tests.support.eval_collector import (
    DETECTOR,
)  # the harness's own model, counted apart
from tests.support.graph_fixture import _FrozenGeocoder, event_start


def build_pipeline(client) -> Pipeline:
    """The real Pipeline over the fixture's graph client, with the fixture's
    geocoder in both places the real one sits and no shared geocode cache."""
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


def judge(
    case: dict, result: TurnResult, hint_of: dict[str, str], client, now: datetime
) -> list[str]:
    """The suite's verdict on a played case: the cards by their fixture hints,
    the reply's language read by the harness's own model (one cheap call, only
    when the case checks it and there is a reply)."""
    got = {hint_of.get(card.uid, card.uid) for card in result.cards}
    language = (
        detect_language(client, DETECTOR, result.text)
        if case.get("check_language", True) and result.text.strip()
        else None
    )
    return turn_problems(
        case,
        got,
        result.text,
        [card.name for card in result.cards],
        result.errors,
        now,
        lambda hint: event_start(hint, now),
        language,
    )
