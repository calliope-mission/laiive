"""A room is neither the venue nor the source (owner, 2026-11-10): "BOLGIA LAB
ROOM" is Bolgia plus its Lab Room, "SALA 1" under Sabbie Mobili is a room of
Sabbie Mobili, "club" under Ink Club is Ink Club. Shown as "Venue - Room",
written as a stage inside the venue."""

from datetime import datetime

import pytest
from laiive_shared import EventDraft

from agent.pipeline import agendas, extract
from agent.tavily import SearchHit
from conftest import http_response

NOW = datetime(2026, 11, 10, 12, 0)


class TestSplitRoom:
    @pytest.mark.parametrize(
        ("venue", "source", "expected"),
        [
            ("BOLGIA LAB ROOM", "Bolgia", ("Bolgia", "Lab Room")),
            ("Bolgia Lab Room", "Bolgia", ("Bolgia", "Lab Room")),
            ("Bolgia - Lab Room", "Bolgia", ("Bolgia", "Lab Room")),
            ("SABBIE MOBILI SALA 1", "Sabbie Mobili", ("Sabbie Mobili", "Sala 1")),
            ("SALA 1", "Sabbie Mobili", ("Sabbie Mobili", "Sala 1")),
            ("Lab Room", "Bolgia", ("Bolgia", "Lab Room")),
            ("club", "Ink Club", ("Ink Club", None)),
            ("Club", "Ink Club", ("Ink Club", None)),
            ("Bolgia", "Bolgia", ("Bolgia", None)),
            ("BOLGIA", "Bolgia", ("BOLGIA", None)),  # the same place, as read
            # A real other place stays as read.
            ("Crotta", "Ink Club", ("Crotta", None)),
            ("Palazzo Moroni", "Ink Club", ("Palazzo Moroni", None)),
            ("Zero Club", "Bolgia", ("Zero Club", None)),
            ("", "Bolgia", ("", None)),
        ],
    )
    def test_the_place_and_its_room(self, venue, source, expected):
        assert extract.split_room(venue, source) == expected

    def test_a_promoter_is_not_the_place_of_a_bare_room(self):
        # Kendà Sound System posts nights all over; "SALA 1" alone names no place.
        assert extract.split_room("SALA 1", "Kendà Sound System", "collective") == (
            "SALA 1",
            None,
        )


class TestInTheFlyerStage:
    def test_the_caption_venue_with_a_room_becomes_venue_and_stage(
        self, bergamo_profile
    ):
        post = {
            "source_id": "instagram.com/bolgia.official",
            "source_name": "Bolgia",
            "source_kind": "venue",
            "town": "Osio Sopra",
            "handle": "bolgia.official",
            "shortcode": "x",
            "url": "https://www.instagram.com/p/x/",
            "caption": "Sabato 21 Novembre UBOA al Bolgia Lab Room",
            "timestamp": "2026-11-10T10:00:00+00:00",
            "images": [],
        }
        entries = [
            {
                "name": "UBOA",
                "start_at": "2026-11-21T23:30:00",
                "start_at_claim": "Sabato 21 Novembre",
                "venue": "Bolgia Lab Room",
            }
        ]
        merged = extract.merge(entries, None, post, bergamo_profile, NOW)
        assert merged is not None
        draft, record, _ = merged
        assert draft.venue == "Bolgia" and draft.stage == "Lab Room"
        assert (
            record["venue"]["origin"] == "code"
            and record["stage"]["value"] == "Lab Room"
        )


@pytest.fixture
def bergamo_profile():
    from agent.pipeline import city_profile

    return city_profile.load("bergamo")


class TestInTheWebStage:
    def test_club_under_ink_club_is_ink_club(self, mock_store_http, monkeypatch):
        rows = [
            {
                "domain": "inkclub.bergamo.it",
                "name": "Ink Club",
                "kind": "venue",
                "town": "Bergamo",
                "registry_status": "active",
                "channels": [
                    {
                        "type": "website",
                        "url": "https://www.inkclub.bergamo.it/calendario",
                        "method": "tavily_extract",
                        "chosen": True,
                    }
                ],
            }
        ]
        mock_store_http.get.side_effect = lambda url, *a, **k: http_response(
            200, rows if "search_sources" in url else []
        )
        monkeypatch.setattr(
            agendas.tavily,
            "extract",
            lambda urls, depth="basic": [
                SearchHit(url="https://inkclub.bergamo.it/calendario", raw_content="x")
            ],
        )
        monkeypatch.setattr(
            agendas.page_reader,
            "extract_events_from_page",
            lambda text, **kw: [
                EventDraft(
                    name="UBOA",
                    start_at="2026-11-18T22:00:00",
                    venue="club",
                    city="Bergamo",
                ),
                EventDraft(
                    name="Garden.exe",
                    start_at="2026-12-02T18:00:00",
                    venue="Crotta",
                    city="Bergamo",
                ),
                EventDraft(
                    name="Open consolle",
                    start_at="2026-11-21T21:30:00",
                    venue="Sala 2",
                    city="Bergamo",
                ),
            ],
        )
        agendas.read_agendas("bergamo", now=NOW)
        drafts = [
            c.kwargs["json"]["draft"]
            for c in mock_store_http.post.call_args_list
            if c.args and "/rest/v1/review_items" in c.args[0]
        ]
        by_name = {d["name"]: d for d in drafts}
        assert by_name["UBOA"]["venue"] == "Ink Club" and "stage" not in by_name["UBOA"]
        assert by_name["Garden.exe"]["venue"] == "Crotta"
        assert by_name["Open consolle"]["venue"] == "Ink Club"
        assert by_name["Open consolle"]["stage"] == "Sala 2"
