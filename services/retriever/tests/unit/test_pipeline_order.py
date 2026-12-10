"""Card ordering inside a turn — no Neo4j, no OpenAI, just the sort."""

from laiive_shared import EventCard

from agent.stages.classifier import Constraints
from agent.pipeline import (
    known_context,
    many_results_note,
    search_context,
    verified_first,
)


def card(uid: str, source: str) -> EventCard:
    return EventCard(uid=uid, name=uid, artists=[], source=source)


def test_promoter_submissions_lead():
    cards = [card("a", "admin_search"), card("b", "pro_submission"), card("c", "seed")]
    verified_first(cards)
    assert [c.uid for c in cards] == ["b", "a", "c"]


def test_the_sort_is_stable_inside_each_group():
    """Each leg's own ORDER BY has to survive: only the two groups move."""
    cards = [
        card("a", "admin_search"),
        card("b", "seed"),
        card("c", "pro_submission"),
        card("d", "admin_search"),
        card("e", "pro_submission"),
    ]
    verified_first(cards)
    assert [c.uid for c in cards] == ["c", "e", "a", "b", "d"]


def test_it_sorts_in_place():
    """run_turn yields the same list object it filled, and api.py reads it after."""
    cards = [card("a", "seed"), card("b", "pro_submission")]
    same = cards
    verified_first(cards)
    assert same is cards
    assert same[0].uid == "b"


def test_a_long_list_is_counted_and_a_very_long_one_suggests_narrowing():
    assert many_results_note(10, capped=False) is None
    assert many_results_note(14, capped=False).startswith("14 events matched")
    assert "narrowing" not in many_results_note(14, capped=False)
    note = many_results_note(50, capped=True)
    assert note.startswith("50+ events matched")
    assert "narrowing by genre, a start time or dates (a day or a weekend)" in note
    assert "shorter distance" not in note  # no centre to measure from
    assert many_results_note(50, capped=True, ring=True).endswith(
        "a start time, dates (a day or a weekend) or a shorter distance"
    )
    # Owner, 2026-11-12: dates too, unless the ask is already one day.
    assert many_results_note(50, capped=True, one_day=True).endswith(
        "narrowing by genre or a start time"
    )


def test_the_composer_always_knows_place_day_and_hour():
    shared = known_context({"latitude": 45.7, "longitude": 9.7}, "Europe/Rome")
    assert "location is shared" in shared and ":" in shared
    assert "not shared" in known_context(None, None)


def test_the_context_carries_the_ring_and_offers_the_next_one_while_close():
    close = search_context([Constraints(near_me=True, found_within_km=3.0)]).searches[0]
    assert close == {"near_me": True, "found_within_km": 3.0, "wider_km": 5.0}
    far = search_context([Constraints(near_me=True, found_within_km=15.0)]).searches[0]
    assert far == {"near_me": True, "found_within_km": 15.0}
    # A direction is resolved before the search and never goes back out.
    plain = search_context([Constraints(city="Bergamo", distance="wider")]).searches[0]
    assert plain == {"city": "Bergamo"}
