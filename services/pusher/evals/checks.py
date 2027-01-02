"""The pass rules of the pusher's two live sets, in one place.

`extraction` (tests/test_extraction_cases.py) asks what the model reads out of a
text. `refine` (tests/test_refine_cases.py) asks what one message does to a form
that is already open. Both speak the classifier set's vocabulary
(services/retriever/evals/checks.py): `null` means empty, `"any"` means filled,
anything else is an equality, case-insensitive for strings.
"""

from collections.abc import Sequence

from laiive_shared import EventDraft
from laiive_shared.checks import weekday_doubt

GROUP_FIELDS = ("group_name", "group_kind")


def matches(actual, expected) -> bool:
    if expected is None:
        return not actual
    if expected == "any":
        return bool(actual)
    if isinstance(expected, str) and isinstance(actual, str):
        return actual.strip().lower() == expected.strip().lower()
    return actual == expected


def field_of(draft: EventDraft, field: str):
    if field in GROUP_FIELDS:
        return getattr(draft.group, field.removeprefix("group_"), None)
    return getattr(draft, field)


def extraction_problems(drafts: Sequence[EventDraft], expect: dict) -> list[str]:
    """What the extraction got wrong, one line each; empty when it passes.
    Events are read by position: the prompt asks for text order."""
    wrong: list[str] = []
    if "count" in expect and len(drafts) != expect["count"]:
        wrong.append(f"events: {len(drafts)} != {expect['count']}")
    for i, want in enumerate(expect["events"], start=1):
        if i > len(drafts):
            wrong.append(f"event {i}: missing")
            continue
        draft = drafts[i - 1]
        for field, value in want.items():
            if field == "artists":
                got = [name.lower() for name in draft.artists]
                missing = [
                    name for name in value if not any(name.lower() in g for g in got)
                ]
                if missing or len(got) != len(value):
                    wrong.append(f"event {i} artists: {draft.artists!r} != {value!r}")
            elif not matches(field_of(draft, field), value):
                wrong.append(
                    f"event {i} {field}: {field_of(draft, field)!r} != {value!r}"
                )
    return wrong


def refine_problems(
    before: EventDraft,
    after: EventDraft,
    expect: dict,
    added: Sequence[EventDraft] = (),
) -> list[str]:
    """What one message did to the open form and should not have, or did not do.

    Stricter than the extraction's: a field the label does not name must come
    back exactly as it was, because a value the promoter typed is lost just as
    surely by a rewording as by a wrong one.
    """
    changes = expect["changes"]
    free = set(expect.get("either", ()))
    if any(field in changes for field in GROUP_FIELDS):
        free.add("group")
    if "start_at" in changes:
        free.add("start_at_claim")

    wrong: list[str] = []
    for field, want in changes.items():
        got = field_of(after, field)
        if field == "artists":
            same = [n.lower() for n in got] == [n.lower() for n in want]
        else:
            same = matches(got, want)
        if not same:
            wrong.append(f"{field}: {got!r} != {want!r}")
    for field in EventDraft.model_fields:
        if field in changes or field in free:
            continue
        was, got = getattr(before, field), getattr(after, field)
        if got != was:
            wrong.append(f"{field}: {got!r}, and the message left it at {was!r}")
    if ("start_at" in changes or "doubt" in expect) and after.start_at:
        doubt = weekday_doubt(after.start_at, after.start_at_claim or "") is not None
        if doubt != expect.get("doubt", False):
            wrong.append(
                f"start_at_claim: {after.start_at_claim!r} beside {after.start_at}"
            )

    others = expect.get("added", [])
    wrong += [
        f"added {line}"
        for line in extraction_problems(added, {"count": len(others), "events": others})
    ]
    return wrong


def set_problems(
    before: Sequence[EventDraft], cursor: int, refined, expect: dict
) -> list[str]:
    """`refine_problems` over a whole set: the form at `cursor`, every other
    night as strictly (`expect.waiting`, by its number in the set), and what the
    chat was left to say (`expect.asks`)."""
    wrong = refine_problems(
        before[cursor], refined.drafts[cursor], expect, refined.others
    )
    waiting = expect.get("waiting", {})
    for i, was in enumerate(before):
        if i == cursor:
            continue
        want = {"changes": waiting.get(str(i + 1), {})}
        wrong += [
            f"event {i + 1} {line}"
            for line in refine_problems(was, refined.drafts[i], want)
        ]
    asked = {"published": refined.published, "which": bool(refined.unclear)}
    for what, got in asked.items():
        if got != (expect.get("asks") == what):
            wrong.append(f"asks {what}: {got}")
    return wrong
