"""The extraction set's road between the dataset file and the console: a case
becomes a row with the pusher's reading beside it, a labelled row becomes a
case again with its known gap kept, a file's kind comes from its name."""

from pathlib import Path

from laiive_shared import EventDraft

from agent.scripts.extraction_cases import case_of, kind_of, row_of, slug

CASE = {
    "id": "en-saturday-club-night",
    "source": "written for the set",
    "language": "en",
    "today": "2026-11-17",
    "text": "Saturday 28 November at Druso: THE SLOW DRIFT live.",
    "expect": {"count": 1, "events": [{"venue": "Druso"}]},
}


def test_a_case_becomes_a_row_with_what_the_pusher_read():
    drafts = [EventDraft(artists=["The Slow Drift"], venue="Druso", price_min=12)]
    row = row_of(CASE, drafts)
    assert row["id"] == "en-saturday-club-night"
    assert row["kind"] == "text"
    assert row["media_path"] is None
    assert row["drafts"] == [
        {"artists": ["The Slow Drift"], "venue": "Druso", "price_min": 12.0}
    ]
    assert row["read_with"]["prompt_version"] == "v1"
    assert row["expect"] == CASE["expect"]


def test_a_labelled_row_becomes_a_case_and_keeps_its_known_gap():
    row = {
        **CASE,
        "kind": "image",
        "media_path": "en-saturday-club-night/flyer.jpg",
        "media_type": "image/jpeg",
        "note": "the price is at the door",
    }
    case = case_of(row, {"en-saturday-club-night": "red on Luna: the weekday"})
    assert case["known_gap"] == "red on Luna: the weekday"
    assert case["kind"] == "image"
    assert case["media"] == "flyer.jpg"
    assert case["note"] == "the price is at the door"
    assert case["expect"] == CASE["expect"]
    # A text case carries no media keys at all.
    plain = case_of(
        {**CASE, "kind": "text", "media_path": None, "media_type": None}, {}
    )
    assert "kind" not in plain and "media" not in plain and "known_gap" not in plain


def test_a_files_kind_comes_from_its_name():
    assert kind_of(Path("note.webm")) == "audio"
    assert kind_of(Path("Flyer.JPG")) == "image"
    assert kind_of(Path("programme.pdf")) == "document"
    assert slug("Druso's December programme!") == "druso-s-december-programme"
