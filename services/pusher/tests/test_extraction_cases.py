"""The pusher's extraction set: promoter inputs with the truth written beside them.

Started small (owner, 2026-11-17: a few cases first, then enlarge), in the shape
of the eleven texts hand-checked when the pusher moved to GPT-6 Luna
(docs/plans/done/model-bench.md step 10). Labels say what a reader of the input
expects, never what the model answered, so a red case here is a finding about
the prompt and not a stale fixture to restamp. The labels are given in the admin
console and exported here (agent/scripts/extraction_cases.py,
docs/plans/admin-reviews.md part 2).

A text case is read as written. A flyer, voice note or document (`kind`, its
file under `media/`) goes through the pusher's own reader first, live, as
/ingest does: that reading is part of what the case measures.

Integration-only: every case is one live extraction on the production model
(`make evals-pusher`); the unit run deselects it and conftest's mock steps aside
for it. The pass rules sit beside the cases, as the retriever's did before its
optimizer needed them; they move to a shared module when something else scores
a draft.
"""

import json
import mimetypes
from datetime import date
from pathlib import Path

import pytest
from laiive_shared import EventDraft

from agent.converters import (
    EXTRACTION_PROMPT_VERSION,
    audio_to_text,
    document_to_text,
    extract_drafts_from_text,
    image_to_text,
)

DATASET = Path(__file__).resolve().parents[1] / "evals" / "datasets" / "extraction"
MEDIA = DATASET / "media"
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


def test_the_corpus_matches_the_live_prompt_version():
    assert CASES_FILE["prompt_version"] == EXTRACTION_PROMPT_VERSION, (
        f"corpus describes prompt {CASES_FILE['prompt_version']}, converters.py is "
        f"on {EXTRACTION_PROMPT_VERSION} - re-read the {len(CASES)} cases against "
        f"the new prompt, then restamp prompt_version"
    )


def test_every_case_asserts_something():
    assert len(CASES) >= 8
    ids = [case["id"] for case in CASES]
    assert len(set(ids)) == len(ids), "duplicate case id"
    for case in CASES:
        assert case["text"] and case["language"] and case["source"], case["id"]
        date.fromisoformat(case["today"])
        if case.get("kind", "text") != "text":
            assert case["kind"] in ("image", "audio", "document"), case["id"]
            assert (MEDIA / case["media"]).is_file(), (case["id"], case["media"])
        events = case["expect"]["events"]
        assert events and all(events), case["id"]
        assert case["expect"].get("count", len(events)) >= len(events), case["id"]
        for field in case["expect"]["events"][0]:
            assert field in EventDraft.model_fields or field in (
                "group_name",
                "group_kind",
            ), (case["id"], field)


def matches(actual, expected) -> bool:
    """The set's vocabulary (the classifier set's, in services/retriever/evals/
    checks.py): `null` means empty, `"any"` means filled, anything else an
    equality, case-insensitive for strings."""
    if expected is None:
        return not actual
    if expected == "any":
        return bool(actual)
    if isinstance(expected, str) and isinstance(actual, str):
        return actual.strip().lower() == expected.strip().lower()
    return actual == expected


def field_of(draft: EventDraft, field: str):
    if field in ("group_name", "group_kind"):
        return getattr(draft.group, field.removeprefix("group_"), None)
    return getattr(draft, field)


def extraction_problems(drafts: list[EventDraft], expect: dict) -> list[str]:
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


def test_problems_name_each_wrong_field_and_nothing_else():
    drafts = [
        EventDraft(
            artists=["Mira Tanaka Trio"],
            venue="Paprica Jazz Club",
            city="Alzano Lombardo",
            start_at="2026-12-04T21:00:00",
            price_min=10.0,
            group={"name": "Winter Jazz", "kind": "season"},
        )
    ]
    expect = {
        "count": 2,
        "events": [
            {
                "artists": ["Mira Tanaka"],
                "venue": "paprica jazz club",
                "start_at": "2026-12-04T21:00:00",
                "price_min": 10,
                "price_max": None,
                "genre": "jazz",
                "group_name": "Winter Jazz",
                "group_kind": "festival",
            },
            {"artists": ["The Low Tide Quartet"]},
        ],
    }
    assert extraction_problems(drafts, expect) == [
        "events: 1 != 2",
        "event 1 genre: None != 'jazz'",
        "event 1 group_kind: 'season' != 'festival'",
        "event 2: missing",
    ]
    expect["count"], expect["events"] = 1, expect["events"][:1]
    del expect["events"][0]["genre"]
    expect["events"][0]["group_kind"] = "season"
    assert extraction_problems(drafts, expect) == []
    assert extraction_problems([EventDraft()], {"events": [{"artists": ["X"]}]}) == [
        "event 1 artists: [] != ['X']"
    ]


def input_text(case: dict) -> str:
    """A text case as written; a file through the pusher's reader for its kind."""
    kind = case.get("kind", "text")
    if kind == "text":
        return case["text"]
    path = MEDIA / case["media"]
    data = path.read_bytes()
    if kind == "audio":
        return audio_to_text(data, path.name)
    if kind == "image":
        return image_to_text(data, mimetypes.guess_type(path.name)[0] or "image/jpeg")
    return document_to_text(data, path.name)


@pytest.mark.integration
@pytest.mark.parametrize("case", PARAMS)
def test_extraction_case(case):
    drafts = extract_drafts_from_text(
        input_text(case), today=date.fromisoformat(case["today"])
    )
    wrong = extraction_problems(drafts, case["expect"])
    assert not wrong, f"{case['id']}: " + "; ".join(wrong)
