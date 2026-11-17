"""The classifier suite's pass rules, in one place.

pytest (tests/test_classifier_cases.py) and the prompt optimizer
(agent/scripts/optimize_classifier.py) score a case with the same function, so
a tuned prompt is read against exactly what the weekly run checks
(docs/plans/self-improvement-loop.md, part 1).

The dataset's vocabulary: `null` means the field stays empty, `"any"` means it
is filled, `today` / `tomorrow` are dates on the Europe/Madrid clock, any other
value is an equality, case-insensitive for strings.
"""

from datetime import timedelta

from agent.classifier import Classification, now_in

# Every case is read on this clock, so "tonight" and "tomorrow" are a fixed
# thing to assert rather than whatever zone the runner happens to sit in.
TIMEZONE = "Europe/Madrid"
TOP_FIELDS = ("query_type", "moment", "language", "clarification")


def matches(actual, expected, timezone: str = TIMEZONE) -> bool:
    if expected is None:
        return not actual
    if expected == "any":
        return bool(actual)
    if expected in ("today", "tomorrow"):
        if not actual:
            return False
        day = now_in(timezone).date()
        if expected == "tomorrow":
            day += timedelta(days=1)
        return str(actual).startswith(day.isoformat())
    if isinstance(expected, str) and isinstance(actual, str):
        return actual.strip().lower() == expected.strip().lower()
    return actual == expected


def classifier_checks(expect: dict) -> int:
    """How many things a case asserts: the denominator of a partial score."""
    return (
        sum(1 for field in TOP_FIELDS if field in expect)
        + ("sub_query_count" in expect)
        + len(expect.get("constraints", {}))
    )


def classifier_problems(
    result: Classification, expect: dict, timezone: str = TIMEZONE
) -> list[str]:
    """What the classification got wrong, one line each; empty when it passes.

    Collected rather than asserted one at a time: a case that gets the city
    right and the date wrong should say so in one line. Constraints are read
    against *any* sub-query, not the first: a two-city ask is one intent split
    in two, and which half comes back first is not something the label pins.
    """
    wrong: list[str] = []
    for field in TOP_FIELDS:
        if field in expect and not matches(
            getattr(result, field), expect[field], timezone
        ):
            wrong.append(f"{field}: {getattr(result, field)!r} != {expect[field]!r}")
    if (
        "sub_query_count" in expect
        and len(result.sub_queries) != expect["sub_query_count"]
    ):
        wrong.append(
            f"sub_queries: {len(result.sub_queries)} != {expect['sub_query_count']}"
        )
    for field, want in expect.get("constraints", {}).items():
        if not any(
            matches(getattr(c, field), want, timezone) for c in result.sub_queries
        ):
            got = [getattr(c, field) for c in result.sub_queries]
            wrong.append(f"{field}: {got!r} has no {want!r}")
    return wrong
