"""Stage 1 over the Phase 1 Maps fixtures: the plan, the fence, the registry
rows it leaves behind, and the budget stopping it mid-way."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from agent.api import app
from agent.pipeline import discover, profile, runs
from conftest import http_response

FIXTURES = Path(__file__).parent / "fixtures" / "spike"
client = TestClient(app)


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


@pytest.fixture
def bergamo():
    return profile.load("bergamo")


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
        assert len(pairs) == len(taxonomy.terms) + (len(taxonomy.comuni) - 1) * len(
            everywhere
        )
        assert len(pairs) <= runs.BUDGETS["serpapi"]["run"], "the plan must fit one run"

    def test_a_cap_cuts_the_tail(self, bergamo):
        assert len(discover.plan(bergamo, "intense", cap=7)) == 7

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
        assert "Seeded" not in summary["budget"] and "serpapi" in summary["budget"]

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
