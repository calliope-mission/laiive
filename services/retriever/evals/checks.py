"""The classifier and turns suites' pass rules, in one place.

pytest (tests/cases/test_classifier_cases.py, tests/cases/test_turn_cases.py) and the prompt
optimizer (agent/scripts/evals/optimize_classifier.py, optimize_turns.py) score a case
with the same function, so a tuned prompt is read against exactly what the
weekly run checks (docs/plans/self-improvement-loop.md, part 1).

The classifier dataset's vocabulary: `null` means the field stays empty, `"any"`
means it is filled, `today` / `tomorrow` are dates on the Europe/Madrid clock,
any other value is an equality, case-insensitive for strings. A turns case names
the fixture events the answer must show or hide, and the reply's rules.
"""

import re
from collections.abc import Callable
from datetime import datetime, timedelta

from agent.stages.classifier import Classification, now_in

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


# ── the turns suite ─────────────────────────────────────────────────────────

NIGHT_END = 6  # a night out runs to 06:00, as in the classifier
MAX_SENTENCES = 3


def window(when: str, now: datetime) -> tuple[datetime, datetime]:
    """The classifier's rule restated, not imported: a check that borrowed the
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


def expected_cards(
    expect: dict, now: datetime, start_of: Callable[[str], datetime]
) -> tuple[set[str], set[str]]:
    """`shows` and `hides` on the day the suite runs. A named time keeps the
    shows inside its window and moves the rest to hides; nothing inside, and
    the pipeline may offer the nearest days instead, which is designed, so only
    the inside set is judged."""
    shows, hides = set(expect.get("shows", [])), set(expect.get("hides", []))
    if "when" in expect:
        start, end = window(expect["when"], now)
        inside = {h for h in shows if start <= start_of(h) < end}
        hides |= shows - inside if inside else set()
        shows = inside
    return shows, hides


def turn_checks(case: dict) -> int:
    """How many things a turns case asserts: each event to show or hide, `only`,
    `no_cards`, `asks_back`, and the reply's rules (its length, no card names,
    the language when the case checks it)."""
    expect = case["expect"]
    return (
        len(expect.get("shows", []))
        + len(expect.get("hides", []))
        + bool(expect.get("only"))
        + bool(expect.get("no_cards"))
        + bool(expect.get("asks_back"))
        + 2
        + bool(case.get("check_language", True))
    )


def reply_problems(
    case: dict, text: str, card_names: list[str], language: str | None
) -> list[str]:
    """The composer's rules: at most three sentences, the cards carry the names
    (a name the person typed may come back; that is answering, not listing),
    and the asker's language. `language` is the detected one, None when the
    case does not check it."""
    if not text.strip():
        return ["empty reply"]
    wrong = []
    sentences = [s for s in re.split(r"[.!?…]+", text) if s.strip()]
    if len(sentences) > MAX_SENTENCES:
        wrong.append(f"{len(sentences)} sentences > {MAX_SENTENCES}")
    asked = " ".join(case["turns"]).lower()
    leaked = [
        name
        for name in card_names
        if name and name.lower() in text.lower() and name.lower() not in asked
    ]
    if leaked:
        wrong.append(f"names the cards: {leaked}")
    if language is not None and language != case["language"]:
        wrong.append(f"answered in {language}, not {case['language']}")
    return wrong


def turn_problems(
    case: dict,
    got: set[str],
    text: str,
    card_names: list[str],
    errors: list[str],
    now: datetime,
    start_of: Callable[[str], datetime],
    language: str | None,
) -> list[str]:
    """What the last turn got wrong, one line each; empty when it passes. `got`
    are the fixture hints of the cards shown, `start_of` a hint's start on the
    seed clock, `language` the reply's detected language or None."""
    expect = case["expect"]
    wrong = [f"error: {e}" for e in errors]
    shows, hides = expected_cards(expect, now, start_of)
    wrong += [f"missing {hint}" for hint in sorted(shows - got)]
    wrong += [f"shows {hint}" for hint in sorted(hides & got)]
    if expect.get("only"):
        wrong += [f"also shows {hint}" for hint in sorted(got - shows)]
    if (expect.get("no_cards") or expect.get("asks_back")) and got:
        wrong.append(f"shows {len(got)} events")
    if expect.get("asks_back") and "?" not in text:
        wrong.append("asks nothing back")
    return wrong + reply_problems(case, text, card_names, language)
