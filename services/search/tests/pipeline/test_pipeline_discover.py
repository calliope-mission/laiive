"""Stage 1 over the Phase 1 Maps fixtures: the plan, the fence, the registry
rows it leaves behind, and the budget stopping it mid-way."""

import json
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from laiive_shared import EventDraft

from agent.api import app
from agent.pipeline import city_profile, discover, runs
from agent.tavily import SearchHit
from conftest import http_response

FIXTURES = Path(__file__).parents[1] / "fixtures" / "spike"
client = TestClient(app)


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


@pytest.fixture
def bergamo():
    return city_profile.load("bergamo")


@pytest.fixture
def keys(monkeypatch):
    from config import settings

    monkeypatch.setattr(
        settings, "serpapi_api_key", "serp-test"
    )  # pragma: allowlist secret


@pytest.fixture
def remembering_store(mock_store_http):
    """A store that keeps the search_sources rows it is given, so a second
    search sees what the first added. Everything else stays empty."""
    kept: dict[str, dict] = {}

    def post(url, *args, **kwargs):
        if "search_sources" in url:
            for row in kwargs.get("json") or []:
                kept[row["domain"]] = {**kept.get(row["domain"], {}), **row}
            return http_response(201, [])
        return http_response(201, [{"id": "00000000-0000-0000-0000-00000000aaaa"}])

    def get(url, *args, **kwargs):
        if "search_sources" in url:
            return http_response(200, list(kept.values()))
        return http_response(200, [])

    mock_store_http.post.side_effect = post
    mock_store_http.get.side_effect = get
    mock_store_http.kept = kept
    return mock_store_http


class TestPlan:
    def test_intense_leads_with_the_capital(self, bergamo):
        pairs = discover.plan(bergamo, "intense")
        taxonomy = bergamo.taxonomy_for("venue_discovery")
        assert pairs[0][1] == "Bergamo"
        assert [t.q for t, _ in pairs[: len(taxonomy.terms)]] == [
            t.q for t in taxonomy.terms
        ]
        everywhere = [t for t in taxonomy.terms if not t.capital_only]
        places = [p for p in [*taxonomy.comuni, *taxonomy.areas] if p != "Bergamo"]
        assert len(pairs) == len(taxonomy.terms) + len(places) * len(everywhere)
        # The valleys and the lake (owner, 2026-11-11), after the comuni.
        assert {c for _, c in pairs} >= {"Clusone", "Valle Seriana", "Lago d'Iseo"}
        assert pairs[-1][1] == taxonomy.areas[-1]

    def test_a_cap_cuts_the_tail(self, bergamo):
        assert len(discover.plan(bergamo, "intense", cap=7)) == 7

    def test_extend_searches_only_what_no_run_searched(self, bergamo, mock_store_http):
        mock_store_http.get.return_value = http_response(
            200,
            [
                {
                    "result": {
                        "pairs": [
                            {"q": "discoteca", "comune": "Bergamo"},
                            {"q": "discoteca", "comune": "Seriate"},
                        ]
                    }
                }
            ],
        )
        pairs = discover.plan(bergamo, "extend")
        keys = {(t.q, c) for t, c in pairs}
        assert ("discoteca", "Seriate") not in keys
        assert ("discoteca", "Bergamo") not in keys
        assert ("discoteca", "Valle Seriana") in keys
        assert len(pairs) == len(discover.plan(bergamo, "intense")) - 2

    def test_review_without_history_is_the_head(self, bergamo):
        pairs = discover.plan(bergamo, "review")
        assert pairs == discover.plan(bergamo, "intense")[: discover.REVIEW_CAP]

    def test_review_ranks_by_what_found_most(self, bergamo, mock_store_http):
        mock_store_http.get.return_value = http_response(
            200,
            [
                {
                    "kind": "venue_discovery",
                    "result": {
                        "pairs": [
                            {
                                "q": "pub musica live",
                                "comune": "Seriate",
                                "new": 4,
                                "inside": 9,
                            },
                            {
                                "q": "discoteca",
                                "comune": "Bergamo",
                                "new": 1,
                                "inside": 20,
                            },
                        ]
                    },
                }
            ],
        )
        pairs = discover.plan(bergamo, "review", cap=3)
        assert (pairs[0][0].q, pairs[0][1]) == ("pub musica live", "Seriate")
        assert (pairs[1][0].q, pairs[1][1]) == ("discoteca", "Bergamo")
        assert len(pairs) == 3


class TestDiscover:
    @pytest.fixture(autouse=True)
    def no_event_search(self, monkeypatch):
        """The Maps half alone; TestEvents covers the other."""
        monkeypatch.setattr(discover, "discover_events", lambda *a, **k: {})

    def test_places_inside_the_fence_become_candidates(
        self, remembering_store, mock_providers_http, keys
    ):
        payload = fixture("serpapi_google_maps_discoteche-bergamo.json")
        mock_providers_http.get.return_value = http_response(200, payload)
        summary = discover.discover("bergamo", "intense", cap=2)
        assert summary["status"] == "done"
        assert summary["searched"] == 2
        assert summary["results"] == 2 * len(payload["local_results"])
        assert summary["outside_province"] == 0
        # Every place is already a seed (the owner's Maps list) or is new once:
        # the second search adds nothing the first did not.
        kept = remembering_store.kept
        assert summary["new_sources"] == len(
            [r for r in kept.values() if r.get("added_by") == "discovery"]
        )
        # Zero Club's Maps "website" is its Instagram page: it lands on the
        # seed's row, not a second one.
        assert "instagram.com/zeroclub.bg" in kept
        assert not any(k.startswith("zero-club") for k in kept)
        # Bolgia's own domain joins its seed row by name and town, not as a new key.
        assert "bolgia.it" not in kept
        budget = " ".join(summary["budget"])
        assert "Seeded" not in budget and "serpapi" in budget

    def test_the_fence_drops_what_maps_biased_in(
        self, remembering_store, mock_providers_http, keys
    ):
        payload = fixture("serpapi_google_maps_circolo-arci.json")
        mock_providers_http.get.return_value = http_response(200, payload)
        summary = discover.discover("bergamo", "intense", cap=1)
        assert summary["results"] == 20
        assert summary["outside_province"] == 18
        new = [
            r
            for r in remembering_store.kept.values()
            if r.get("added_by") == "discovery"
        ]
        assert {r["town"] for r in new} <= {"Bergamo", "Grumello del Monte"}

    def test_the_budget_stops_the_stage_and_keeps_what_it_found(
        self, remembering_store, mock_providers_http, keys, monkeypatch
    ):
        monkeypatch.setattr(runs, "BUDGETS", {"serpapi": {"run": 3, "month": 200}})
        payload = fixture("serpapi_google_maps_discoteche-bergamo.json")
        mock_providers_http.get.return_value = http_response(200, payload)
        summary = discover.discover("bergamo", "intense")
        assert summary["status"] == "budget_stop"
        assert summary["searched"] == 3
        assert summary["planned"] > 3
        closed = remembering_store.patch.call_args.kwargs["json"]
        assert closed["status"] == "budget_stop"
        assert len(closed["result"]["pairs"]) == 3

    def test_the_event_search_joins_the_summary(
        self, remembering_store, mock_providers_http, keys, monkeypatch
    ):
        mock_providers_http.get.return_value = http_response(
            200, fixture("serpapi_google_maps_discoteche-bergamo.json")
        )
        monkeypatch.setattr(
            discover,
            "discover_events",
            lambda profile, mode, **kw: {
                "event_searches": 2,
                "event_new_sources": 3,
                "event_names": ["Kraken"],
                "budget": ["tavily line", "openai line"],
            },
        )
        summary = discover.discover("bergamo", "extend", cap=1)
        assert summary["event_searches"] == 2 and "Kraken" in summary["new_names"]
        assert summary["budget"][1:] == ["tavily line", "openai line"]
        assert "event_names" not in summary


NOW = datetime(2026, 11, 11, 23, 0)
PAGE = "https://www.bergamonews.it/agenda-weekend"


def night(**fields) -> EventDraft:
    return EventDraft(name="Verdena", start_at="2026-11-28T21:30:00", **fields)


class TestEvents:
    def test_each_template_covers_every_area_first(self, bergamo):
        taxonomy = bergamo.taxonomy_for("event_search")
        pairs = discover.event_plan(bergamo, "intense", NOW)
        assert len(pairs) == len(taxonomy.templates) * len(taxonomy.areas)
        assert [a for _, a in pairs[: len(taxonomy.areas)]] == taxonomy.areas
        assert pairs[0][0] == "concerti provincia di Bergamo novembre 2026"
        assert discover.event_plan(bergamo, "review", NOW) == []

    @pytest.mark.parametrize(
        "draft, town",
        [
            (night(venue="Druso", city="Ranica"), "Ranica"),
            # A valley's comune, from the address when the city is missing.
            (
                night(venue="Bar Centrale", address="Via Roma 1, 24024 Gandino BG"),
                "Gandino",
            ),
            (night(venue="Piazza Garibaldi", city="Clusone"), None),
            (night(venue="Alcatraz", city="Milano"), None),
            # "Via Bergamo" names the capital; the postcode says Segrate.
            (night(venue="Magnolia", address="Via Bergamo 2, 20054 Segrate MI"), None),
            (night(city="Clusone"), None),
        ],
    )
    def test_a_nights_venue(self, bergamo, draft, town):
        assert (discover.venue_of(draft, bergamo) or {}).get("town") == town

    def test_pages_of_nights_give_sources_and_queue_items(
        self, remembering_store, monkeypatch, bergamo
    ):
        asked: list[str] = []

        def search(q, n, **kw):
            asked.append(q)
            return [SearchHit(url=PAGE, raw_content="Sabato 28 novembre 2026, ore 21")]

        monkeypatch.setattr(discover.tavily, "search", search)
        monkeypatch.setattr(
            discover.page_reader,
            "extract_events_from_page",
            lambda text, **kw: [
                night(venue="Kraken", city="Alzano Lombardo", artists=["Verdena"]),
                night(venue="Piazza Garibaldi", city="Clusone"),
            ],
        )
        summary = discover.discover_events(bergamo, "intense", job_id="job-1", now=NOW)
        assert len(asked) == summary["event_searches"] == 30
        # Every query found the same page: it is read once.
        assert summary["event_pages"] == 1 and summary["event_nights"] == 1
        assert summary["event_new_sources"] == 1
        (row,) = [r for r in remembering_store.kept.values() if r["name"] == "Kraken"]
        assert (
            row["town"] == "Alzano Lombardo" and row["registry_status"] == "candidate"
        )
        items = [
            c.kwargs["json"]
            for c in remembering_store.post.call_args_list
            if c.args and "/rest/v1/review_items" in c.args[0]
        ]
        assert len(items) == 1 and summary["event_pending"] == 1
        assert (
            items[0]["platform"] == "web" and items[0]["source_id"] == "bergamonews.it"
        )
        assert items[0]["draft"]["city"] == "Alzano Lombardo"

    def test_an_undated_page_costs_no_reading(
        self, remembering_store, monkeypatch, bergamo
    ):
        monkeypatch.setattr(
            discover.tavily,
            "search",
            lambda q, n, **kw: [SearchHit(url=PAGE, raw_content="Chi siamo")],
        )
        read = []
        monkeypatch.setattr(
            discover.page_reader,
            "extract_events_from_page",
            lambda text, **kw: read.append(text) or [],
        )
        summary = discover.discover_events(bergamo, "intense", now=NOW)
        assert read == [] and summary["event_pages"] == 0


class TestApi:
    def test_unknown_city_is_404(self):
        assert (
            client.post("/discovery/discover", json={"city": "atlantis"}).status_code
            == 404
        )

    def test_202_then_the_job_row_closes(
        self, mock_store_http, mock_providers_http, keys
    ):
        mock_providers_http.get.return_value = http_response(
            200, fixture("serpapi_google_maps_discoteche-bergamo.json")
        )
        response = client.post(
            "/discovery/discover", json={"city": "Bergamo", "mode": "intense", "cap": 1}
        )
        assert response.status_code == 202
        body = response.json()
        assert body["status"] == "running" and body["city"] == "bergamo"
        opened = mock_store_http.post.call_args_list[0].kwargs["json"]
        assert opened["kind"] == "job" and opened["stage"] == "discover"
        closed = mock_store_http.patch.call_args.kwargs["json"]
        assert closed["status"] == "done"
        assert closed["result"]["searched"] == 1
        assert closed["new_sources"] == closed["result"]["new_sources"]

    def test_a_failing_stage_closes_the_job_failed(self, mock_store_http, monkeypatch):
        def boom(*args, **kwargs):
            raise RuntimeError("serpapi down")

        monkeypatch.setattr(discover, "discover", boom)
        assert (
            client.post("/discovery/discover", json={"city": "bergamo"}).status_code
            == 202
        )
        closed = mock_store_http.patch.call_args.kwargs["json"]
        assert closed["status"] == "failed" and "serpapi down" in closed["error"]

    def test_runs_and_cities(self, mock_store_http):
        assert client.get("/discovery/runs/unknown").status_code == 404
        listing = client.get("/discovery/runs?city=bergamo").json()
        assert listing["runs"] == [] and {m["provider"] for m in listing["month"]} >= {
            "serpapi"
        }
        assert "bergamo" in client.get("/discovery/cities").json()["cities"]
