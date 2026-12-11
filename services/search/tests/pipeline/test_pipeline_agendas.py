"""Stage 3b: the dated web agendas of the active sources into the review
queue, through the same writer as the flyers."""

from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from laiive_shared import EventDraft

from agent.api import app
from agent.pipeline import agendas, extract
from agent.tavily import SearchHit
from conftest import http_response

client = TestClient(app)
NOW = datetime(2026, 11, 10, 12, 0)

ACTIVE = [
    {
        "domain": "drusobg.com",
        "name": "Druso",
        "town": "Ranica",
        "registry_status": "active",
        "trusted": False,
        "channels": [
            {
                "type": "website",
                "url": "https://www.drusobg.com/",
                "method": "tavily_extract",
                "chosen": True,
            },
            {"type": "instagram", "handle": "drusobg", "chosen": True},
        ],
    },
    {
        "domain": "loftbergamo.com",
        "name": "LOFT",
        "town": "Bergamo",
        "registry_status": "active",
        "channels": [
            {"type": "website", "url": "https://loftbergamo.com/", "method": "none"}
        ],
    },
    {
        "domain": "instagram.com/bolgia.official",
        "name": "Bolgia",
        "town": "Osio Sopra",
        "registry_status": "active",
        "channels": [
            {"type": "instagram", "handle": "bolgia.official", "chosen": True}
        ],
    },
]

DRAFTS = [
    EventDraft(
        name="Verdena",
        start_at="2026-11-28T21:30:00",
        venue="Druso",
        city="Ranica",
        artists=["Verdena"],
    ),
    EventDraft(
        name="Jazz night",
        start_at="2026-11-02T21:00:00",  # past
        venue="Druso",
        city="Ranica",
    ),
    EventDraft(name="Undated night", venue="Druso", city="Ranica"),
]


@pytest.fixture
def world(mock_store_http, monkeypatch):
    def get(url, *args, **kwargs):
        params = kwargs.get("params") or {}
        if "search_sources" in url:
            return http_response(200, ACTIVE)
        if "review_items" in url and params.get("status") == "eq.pending":
            return http_response(200, world.pending)
        return http_response(200, [])

    world.pending = []
    mock_store_http.get.side_effect = get
    fetched: list[list[str]] = []

    def fake_extract(urls, depth="basic"):
        fetched.append(list(urls))
        return [SearchHit(url="https://drusobg.com/", raw_content="Sab 28 Nov Verdena")]

    monkeypatch.setattr(agendas.tavily, "extract", fake_extract)
    monkeypatch.setattr(
        agendas.page_reader,
        "extract_events_from_page",
        lambda text, **kw: [d.model_copy() for d in DRAFTS],
    )
    world.fetched = fetched
    return world


def inserted(mock_store_http):
    return [
        c.kwargs["json"]
        for c in mock_store_http.post.call_args_list
        if c.args and "/rest/v1/review_items" in c.args[0]
    ]


class TestAgendaPages:
    def test_only_the_dated_sites_are_read(self):
        pages = agendas.agenda_pages(ACTIVE)
        assert [(r["domain"], u) for r, u in pages] == [
            ("drusobg.com", "https://www.drusobg.com/")
        ]

    def test_the_same_page_twice_is_one_fetch(self):
        twice = ACTIVE[:1] + [{**ACTIVE[0], "domain": "druso-ranica"}]
        assert len(agendas.agenda_pages(twice)) == 1


class TestReadAgendas:
    def test_a_dated_page_makes_pending_web_items(self, world, mock_store_http):
        summary = agendas.read_agendas("bergamo", job_id="job-9", now=NOW)
        assert world.fetched == [["https://www.drusobg.com/"]]
        assert summary["pages"] == 1 and summary["fetched"] == 1
        assert summary["items"] == 1 and summary["pending"] == 1
        assert summary["skipped_past"] == 1 and summary["undated"] == 1
        rows = inserted(mock_store_http)
        assert len(rows) == 1
        row = rows[0]
        assert row["platform"] == "web" and row["run_id"] == "job-9"
        assert row["source_id"] == "drusobg.com"
        assert row["source_url"] == "https://drusobg.com/"
        assert row["image_sha256"] is None and row["post_id"] is None
        assert row["draft"]["city"] == "Ranica"
        assert row["extraction"]["venue"] == {
            "value": "Druso",
            "confidence": 0.9,
            "origin": "page",
        }
        assert row["confidence"] == 0.9 and row["dedup"]["status"] == "new"
        assert len(summary["budget"]) == 2

    def test_a_night_already_queued_is_a_duplicate(self, world, mock_store_http):
        world.pending = [
            {
                "draft": {
                    "name": "VERDENA",
                    "start_at": "2026-11-28T22:00:00",
                    "city": "Ranica",
                }
            }
        ]
        summary = agendas.read_agendas("bergamo", now=NOW)
        assert summary["items"] == 1 and summary["duplicates"] == 1
        row = inserted(mock_store_http)[0]
        assert row["status"] == "duplicate"
        assert row["dedup"]["matched_name"] == "already queued"

    def test_a_town_the_city_does_not_know_falls_back_to_the_source(
        self, world, mock_store_http, monkeypatch
    ):
        monkeypatch.setattr(
            agendas.page_reader,
            "extract_events_from_page",
            lambda text, **kw: [DRAFTS[0].model_copy(update={"city": "Milano"})],
        )
        agendas.read_agendas("bergamo", now=NOW)
        assert inserted(mock_store_http)[0]["draft"]["city"] == "Ranica"

    def test_no_dated_site_costs_nothing(self, world, mock_store_http):
        mock_store_http.get.side_effect = lambda url, *a, **k: http_response(
            200, ACTIVE[1:] if "search_sources" in url else []
        )
        summary = agendas.read_agendas("bergamo", now=NOW)
        assert summary["pages"] == 0 and world.fetched == []
        assert inserted(mock_store_http) == []

    def test_api_202_then_the_job_closes(self, world, mock_store_http, monkeypatch):
        # The route passes no clock, so the reader's own is pinned: on the real
        # one Verdena's night (28 Nov) is past and the stage finds nothing,
        # which turned this test red on 2026-11-29.
        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return NOW

        monkeypatch.setattr(agendas, "datetime", Clock)
        response = client.post("/discovery/agendas", json={"city": "bergamo"})
        assert response.status_code == 202
        closed = mock_store_http.patch.call_args.kwargs["json"]
        assert closed["status"] == "done"
        assert closed["result"]["items"] == 1


class TestPendingKeys:
    def test_the_queue_keys_by_name_day_and_city(self, mock_store_http):
        mock_store_http.get.return_value = http_response(
            200,
            [
                {
                    "draft": {
                        "name": "Verdena",
                        "start_at": "2026-11-28T21:30:00",
                        "city": "Ranica",
                    }
                },
                {"draft": {"name": "No date"}},
            ],
        )
        assert extract.pending_keys("bergamo") == {("verdena", "2026-11-28", "ranica")}
