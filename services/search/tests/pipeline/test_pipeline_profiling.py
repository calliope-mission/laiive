"""Stage 2 over the Phase 1 fixtures: the handle found by one Tavily search,
the SerpApi fallback, the Instagram check, the agenda check, and the choice."""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from agent.api import app
from agent.pipeline import city_profile, profiling, runs
from agent.pipeline.city_profile import Channel
from conftest import http_response

FIXTURES = Path(__file__).parents[1] / "fixtures" / "spike"
NOW = datetime(2026, 11, 10, 12, 0, tzinfo=UTC)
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
    monkeypatch.setattr(
        settings, "apify_token", "apify-test"
    )  # pragma: allowlist secret


@pytest.fixture
def open_runs(mock_store_http):
    """Three runs a test can hand to the stage's functions."""
    with (
        runs.Run("bergamo", "profile", "source_probe", "tavily") as tavily_run,
        runs.Run("bergamo", "profile", "source_probe", "serpapi") as serpapi_run,
        runs.Run("bergamo", "profile", "instagram_check", "apify") as apify_run,
    ):
        yield tavily_run, serpapi_run, apify_run


def actor(mock_http, items):
    run = {
        "id": "run-1",
        "status": "SUCCEEDED",
        "defaultDatasetId": "ds-1",
        "chargedEventCounts": {"actor-start": 1, "post": len(items)},
        "pricingInfo": {
            "pricingPerEvent": {
                "actorChargeEvents": {
                    "actor-start": {"eventPriceUsd": 0.005},
                    "post": {"eventPriceUsd": 0.0018},
                }
            }
        },
    }
    mock_http.post.return_value = http_response(201, {"data": run})
    mock_http.get.return_value = http_response(200, items)


class TestHandles:
    def test_from_urls_with_query_strings_and_reserved_paths(self):
        text = (
            "https://www.instagram.com/bobadillafeelingclub?hl=en "
            "https://www.instagram.com/p/DfZuXEsIVlQ/ https://instagram.com/explore/ "
            "https://www.instagram.com/instagram/"
        )
        assert profiling.handles_in(text) == ["bobadillafeelingclub"]

    def test_priority_active_then_music_then_bars_then_dropped(self, bergamo):
        rows = [
            {
                "name": "D",
                "registry_status": "candidate",
                "added_by": "discovery",
                "notes": "Municipio · Via z",
            },
            {
                "name": "C",
                "registry_status": "candidate",
                "added_by": "discovery",
                "notes": "Bar · Via x",
            },
            {
                "name": "B",
                "registry_status": "candidate",
                "added_by": "discovery",
                "notes": "Discoteca · Via y",
            },
            {
                "name": "S",
                "registry_status": "candidate",
                "added_by": "seed",
                "notes": "",
            },
            {"name": "A", "registry_status": "active", "added_by": "seed", "notes": ""},
        ]
        ordered = [
            r["name"]
            for r in sorted(rows, key=lambda r: profiling.priority(r, bergamo))
        ]
        assert ordered == ["A", "B", "S", "C", "D"]

    def test_name_tokens_skip_comuni_and_generic_words(self, bergamo):
        assert profiling._name_tokens("Divina Bergamo", bergamo) == ["divina"]
        assert profiling._name_tokens("Circolo Arci", bergamo) == []
        assert profiling._name_tokens("Bobadilla Feeling Club", bergamo) == [
            "bobadilla",
            "feeling",
        ]
        assert profiling._name_tokens("Druso Ranica", bergamo) == ["druso"]

    def test_needs_probe_until_a_channel_is_checked(self):
        assert profiling.needs_probe(
            {"channels": [{"type": "instagram", "handle": "x"}]}
        )
        assert not profiling.needs_probe(
            {
                "channels": [
                    {"type": "instagram", "handle": "x", "checked_at": "2026-11-10"}
                ]
            }
        )

    def test_a_search_that_found_nothing_waits_before_the_next(self):
        row = {
            "channels": [],
            "notes": "Bar | probe 2026-11-10: no handle or site found by search; ",
        }
        assert not profiling.needs_probe(row, NOW)
        assert profiling.needs_probe(row, datetime(2027, 1, 9, tzinfo=UTC))
        assert profiling.needs_probe({"channels": [], "notes": "Bar"}, NOW)


class TestFindChannels:
    def test_tavily_names_the_handle_and_the_site(
        self, bergamo, open_runs, mock_tavily
    ):
        tavily_run, serpapi_run, _ = open_runs
        mock_tavily.post.return_value = http_response(
            200, fixture("tavily_search_bobadilla-dalmine-programma-serate-eventi.json")
        )
        row = {
            "domain": "x",
            "name": "Bobadilla Feeling Club",
            "town": "Dalmine",
            "channels": [],
        }
        channels, notes = profiling.find_channels(row, bergamo, tavily_run, serpapi_run)
        kinds = {c.type: c for c in channels}
        assert kinds["instagram"].handle == "bobadillafeelingclub"
        assert kinds["website"].url == "https://bobadilla.it/"
        # facebook.com/p/... is a post path, not a page.
        assert "facebook" not in kinds
        assert tavily_run.units == 1 and serpapi_run.units == 0
        assert any("@bobadillafeelingclub" in n for n in notes)
        body = mock_tavily.post.call_args.kwargs["json"]
        assert body["query"] == "Bobadilla Feeling Club Dalmine instagram"
        assert body["country"] == "italy"

    def test_serpapi_only_when_tavily_names_no_handle(
        self, bergamo, open_runs, mock_tavily, mock_providers_http, keys
    ):
        tavily_run, serpapi_run, _ = open_runs
        mock_tavily.post.return_value = http_response(200, {"results": []})
        mock_providers_http.get.return_value = http_response(
            200,
            fixture("serpapi_google_punto-di-fuga-motociclette-bergamo-concerti.json"),
        )
        row = {
            "domain": "x",
            "name": "Punto di Fuga Motociclette",
            "town": "Bergamo",
            "channels": [],
        }
        channels, notes = profiling.find_channels(row, bergamo, tavily_run, serpapi_run)
        assert tavily_run.units == 1 and serpapi_run.units == 1
        assert any(c.type == "facebook" for c in channels)

    def test_a_row_with_handle_and_site_costs_nothing(
        self, bergamo, open_runs, mock_tavily
    ):
        tavily_run, serpapi_run, _ = open_runs
        row = {
            "domain": "x",
            "name": "Ink Club",
            "town": "Bergamo",
            "channels": [
                {"type": "instagram", "handle": "inkclub_bergamo"},
                {"type": "website", "url": "https://www.inkclub.bergamo.it/"},
            ],
        }
        channels, _ = profiling.find_channels(row, bergamo, tavily_run, serpapi_run)
        assert len(channels) == 2 and tavily_run.units == 0
        mock_tavily.post.assert_not_called()


class TestChecks:
    def test_instagram_check_reads_rate_and_last_post(
        self, open_runs, mock_providers_http, keys
    ):
        _, _, apify_run = open_runs
        items = fixture(
            "apify_instagram-scraper_bolgia-official-kendasoundsystem-circoloalbafo.json"
        )["items"]
        actor(mock_providers_http, items)
        stats = profiling.check_instagram(
            ["bolgia.official", "kendasoundsystem", "circoloalbafo", "nobody"],
            apify_run,
            NOW,
        )
        assert stats["bolgia.official"]["posts"] == 10
        assert stats["bolgia.official"]["posts_per_month"] > 0
        assert stats["bolgia.official"]["last_post_at"].startswith("2026-11")
        assert stats["nobody"] == {
            "last_post_at": None,
            "posts_per_month": 0.0,
            "posts": 0,
        }
        # The guard was charged the estimate; the run's own price replaced it.
        assert apify_run.usd == pytest.approx(0.005 + 0.0018 * len(items))
        assert apify_run.units == len(items)

    def test_website_check_uses_the_dated_gate(self, open_runs, mock_tavily):
        tavily_run, _, _ = open_runs
        dated = profiling.check_websites(
            ["https://www.dastebergamo.com/eventi/", "https://bobadilla.it/"],
            tavily_run,
        )
        # The dated page itself, or None: the agenda sub-page when there is one.
        assert dated == {
            "https://www.dastebergamo.com/eventi/": "https://www.dastebergamo.com/eventi/",
            "https://bobadilla.it/": None,
        }
        # One extract call of two pages: a credit charged, one page failed, so
        # the units read what Tavily bills, never more.
        assert tavily_run.units == 1


class TestChoose:
    def test_instagram_that_posts_is_chosen_and_active(self):
        channels = [Channel(type="instagram", handle="bolgia.official")]
        stats = {
            "bolgia.official": {
                "last_post_at": "2026-11-09T18:00:00+00:00",
                "posts_per_month": 12.0,
                "posts": 6,
            }
        }
        chosen, status, reason = profiling.choose(channels, stats, {}, NOW)
        assert chosen[0].chosen and chosen[0].checked_at and status == "active"
        assert "12 posts/month" in reason

    def test_a_quiet_instagram_makes_the_source_silent(self):
        channels = [Channel(type="instagram", handle="old")]
        stats = {
            "old": {
                "last_post_at": "2026-01-01T18:00:00+00:00",
                "posts_per_month": 0.1,
                "posts": 1,
            }
        }
        chosen, status, _ = profiling.choose(channels, stats, {}, NOW)
        assert not chosen[0].chosen and status == "silent"

    def test_an_agenda_site_is_chosen(self):
        channels = [
            Channel(type="website", url="https://www.dastebergamo.com/eventi/"),
            Channel(type="website", url="https://bobadilla.it/"),
        ]
        dated = {
            "https://www.dastebergamo.com/eventi/": "https://www.dastebergamo.com/eventi/",
            "https://bobadilla.it/": None,
        }
        chosen, status, _ = profiling.choose(channels, {}, dated, NOW)
        assert chosen[0].chosen and chosen[0].method == "tavily_extract"
        assert not chosen[1].chosen and chosen[1].method == "none"
        assert status == "active"

    def test_nothing_checked_stays_candidate(self):
        chosen, status, _ = profiling.choose(
            [Channel(type="facebook", url="x")], {}, {}, NOW
        )
        assert status == "candidate"

    def test_a_bar_whose_posts_are_elsewhere_is_not_chosen(self, bergamo):
        """ "Bar sole" in Zogno took @bar.sole.livorno (2026-11-12)."""
        stats = {
            "bar.sole.livorno": {
                "last_post_at": "2026-11-09T18:00:00+00:00",
                "posts_per_month": 3.0,
                "posts": 6,
                "places": ["Livorno, Italy"],
                "captions": ["Aperitivo sul lungomare stasera"],
            }
        }

        def here(s):
            return profiling.posts_are_here(s, "Zogno", bergamo)

        chosen, status, reason = profiling.choose(
            [Channel(type="instagram", handle="bar.sole.livorno")],
            stats,
            {},
            NOW,
            here,
        )
        assert not chosen[0].chosen and status == "candidate"
        assert "no post is from its town" in reason

    @pytest.mark.parametrize(
        "places, captions",
        [
            (["Zogno"], [""]),
            (["Piazza Italia, 24019 Zogno BG"], [""]),
            ([], ["Venerdì live music al bar! #zogno"]),
            ([], ["Stasera a Bergamo alta"]),
        ],
    )
    def test_a_geotag_in_the_province_or_the_town_named_keeps_it(
        self, bergamo, places, captions
    ):
        stats = {"places": places, "captions": captions}
        assert profiling.posts_are_here(stats, "Zogno", bergamo)

    def test_a_bar_with_nothing_local_in_its_posts_is_not_here(self, bergamo):
        stats = {"places": ["Fabriano"], "captions": ["Buongiorno!"]}
        assert not profiling.posts_are_here(stats, "Lovere", bergamo)


class TestStage:
    def test_end_to_end_updates_the_registry(
        self, bergamo, mock_store_http, mock_tavily, mock_providers_http, keys
    ):
        registry_rows = [
            {
                "domain": "instagram.com/bolgia.official",
                "name": "Bolgia",
                "town": "Osio Sopra",
                "registry_status": "active",
                "channels": [
                    {"type": "instagram", "handle": "bolgia.official", "chosen": True}
                ],
                "notes": "",
            },
            {
                "domain": "bobadilla-feeling-club-dalmine",
                "name": "Bobadilla Feeling Club",
                "town": "Dalmine",
                "registry_status": "candidate",
                "channels": [],
                "notes": "Discoteca",
            },
            {
                "domain": "done.example",
                "name": "Done",
                "town": "Bergamo",
                "registry_status": "active",
                "channels": [
                    {"type": "instagram", "handle": "done", "checked_at": "2026-11-01"}
                ],
            },
        ]

        def get(url, *args, **kwargs):
            if "search_sources" in url:
                return http_response(200, registry_rows)
            return http_response(200, [])

        mock_store_http.get.side_effect = get
        mock_tavily.post.return_value = http_response(
            200, fixture("tavily_search_bobadilla-dalmine-programma-serate-eventi.json")
        )
        items = fixture(
            "apify_instagram-scraper_bolgia-official-kendasoundsystem-circoloalbafo.json"
        )["items"]
        actor(mock_providers_http, items)

        summary = profiling.profile_sources("bergamo", now=NOW)

        assert summary["probed"] == 2, "the checked source is left alone"
        by_domain = {s["domain"]: s for s in summary["sources"]}
        assert by_domain["instagram.com/bolgia.official"]["status"] == "active"
        assert by_domain["instagram.com/bolgia.official"]["chosen"] == [
            "bolgia.official"
        ]
        bobadilla = by_domain["bobadilla-feeling-club-dalmine"]
        # Its handle was found, but the actor fixture holds no posts of it and
        # its site is no agenda: candidate, with the reasons on the note.
        assert bobadilla["status"] == "candidate"
        assert "@bobadillafeelingclub" in bobadilla["reason"]
        patches = [
            c
            for c in mock_store_http.patch.call_args_list
            if "search_sources" in c.args[0]
        ]
        assert len(patches) == 2
        bob_patch = next(
            c for c in patches if "bobadilla" in c.kwargs["params"]["domain"]
        )
        assert bob_patch.kwargs["json"]["notes"].startswith(
            "Discoteca | probe 2026-11-10"
        )
        assert {c["type"] for c in bob_patch.kwargs["json"]["channels"]} == {
            "instagram",
            "website",
        }
        assert len(summary["budget"]) == 3 and summary["statuses"] == {
            "active": 1,
            "candidate": 1,
        }

    def test_api_202_then_the_job_closes(self, mock_store_http):
        response = client.post("/discovery/profile", json={"city": "bergamo", "cap": 5})
        assert response.status_code == 202
        closed = mock_store_http.patch.call_args.kwargs["json"]
        assert closed["status"] == "done"
        assert closed["result"]["probed"] == 0
