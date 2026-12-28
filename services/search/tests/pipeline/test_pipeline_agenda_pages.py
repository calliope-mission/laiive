"""Backlog 5 (2026-11-10): a site's agenda is a sub-page more often than its
home page (22 of 33 dated sites gave the first web run nothing). Stage 2
finds it on the home page's own links, or in the hand list, tests the
candidates for dates, and points the channel at the dated one."""

from datetime import UTC, datetime

import pytest

from agent.pipeline import profiling, runs
from agent.pipeline.city_profile import Channel
from agent.tavily import SearchHit
from conftest import http_response, site_answer

NOW = datetime(2026, 11, 10, 12, 0, tzinfo=UTC)


@pytest.fixture
def open_runs(mock_store_http):
    with (
        runs.Run("bergamo", "profile", "source_probe", "tavily") as tavily_run,
        runs.Run("bergamo", "profile", "source_probe", "serpapi") as serpapi_run,
        runs.Run("bergamo", "profile", "instagram_check", "apify") as apify_run,
    ):
        yield tavily_run, serpapi_run, apify_run


HOME = """
<html><body>
<a href="/">Home</a>
<a href="/chi-siamo">Chi siamo</a>
<a href="https://www.example-club.it/event-list?utm_source=menu">Eventi</a>
<a href="/event-list/2026/11/una-serata">Una serata</a>
<a href="/event/brigade-loco-live">Brigade Loco live</a>
<a href="/archivio-eventi/">Archivio eventi</a>
<a href="/wp-content/plugins/events-calendar/public/css/events-calendar-public.css">x</a>
<a href="/programma.pdf">Programma</a>
<a href="/live/">Live</a>
<a href="https://www.instagram.com/drusobg/">Instagram</a>
<a href="mailto:info@example-club.it">Mail</a>
<a href="#top">Top</a>
</body></html>
"""


class TestAgendaLinks:
    def test_the_listing_beats_one_night_and_other_sites(self):
        links = profiling.agenda_links(HOME, "https://www.example-club.it/")
        assert links == [
            "https://www.example-club.it/event-list",
            "https://www.example-club.it/live/",
        ]

    def test_tracking_parameters_and_fragments_go(self):
        assert (
            profiling.clean_url(
                "https://x.it/eventi/?utm_source=google&utm_medium=organic#top"
            )
            == "https://x.it/eventi/"
        )
        assert profiling.clean_url("https://x.it/?p=12&utm_x=1") == "https://x.it/?p=12"


class TestAgendaCandidates:
    def test_the_hand_list_wins_and_no_page_is_fetched(self, mock_providers_http):
        pages = profiling.agenda_candidates("https://www.dastebergamo.com/")
        assert pages[0] == "https://www.dastebergamo.com/eventi/"
        assert pages[-1] == "https://www.dastebergamo.com/"
        mock_providers_http.site.assert_not_called()

    def test_an_unknown_site_is_read_for_its_links(self, mock_providers_http):
        mock_providers_http.site.side_effect = site_answer(HOME.encode())
        pages = profiling.agenda_candidates("https://www.example-club.it/?fbclid=abc")
        assert pages == [
            "https://www.example-club.it/event-list",
            "https://www.example-club.it/live/",
            "https://www.example-club.it/",
        ]

    def test_a_site_that_refuses_is_only_itself(self, mock_providers_http):
        mock_providers_http.site.side_effect = site_answer(status_code=403)
        assert profiling.agenda_candidates("https://closed.it/") == [
            "https://closed.it/"
        ]


class TestCheckWebsites:
    def test_the_dated_sub_page_is_the_answer(
        self, open_runs, mock_providers_http, monkeypatch
    ):
        tavily_run, _, _ = open_runs
        mock_providers_http.site.side_effect = site_answer(HOME.encode())
        asked: list[list[str]] = []

        def extract(urls, depth="basic"):
            asked.append(list(urls))
            return [
                SearchHit(
                    url="https://www.example-club.it/",
                    raw_content="Druso. Birra, musica.",
                ),
                SearchHit(
                    url="https://www.example-club.it/event-list",
                    raw_content="ven 14 nov Verdena. sab 15 nov UBOA. dom 16 nov Jazz.",
                ),
            ]

        monkeypatch.setattr(profiling.tavily, "extract", extract)
        dated = profiling.check_websites(["https://www.example-club.it/"], tavily_run)
        assert dated == {
            "https://www.example-club.it/": "https://www.example-club.it/event-list"
        }
        # Three pages asked in one call, one credit.
        assert asked == [
            [
                "https://www.example-club.it/event-list",
                "https://www.example-club.it/live/",
                "https://www.example-club.it/",
            ]
        ]
        assert tavily_run.units == 1

    def test_choose_points_the_channel_at_the_sub_page(self):
        channels = [Channel(type="website", url="https://www.example-club.it/")]
        dated = {
            "https://www.example-club.it/": "https://www.example-club.it/event-list"
        }
        chosen, status, reason = profiling.choose(channels, {}, dated, NOW)
        assert chosen[0].url == "https://www.example-club.it/event-list"
        assert chosen[0].chosen and chosen[0].method == "tavily_extract"
        assert status == "active" and "dated agenda at /event-list" in reason


class TestWebsitesOnly:
    def test_rechecks_the_known_sites_without_search_or_instagram(
        self, mock_store_http, mock_tavily, mock_providers_http, monkeypatch
    ):
        rows = [
            {
                "domain": "example-club.it",
                "name": "Druso",
                "town": "Ranica",
                "registry_status": "active",
                "channels": [
                    {
                        "type": "instagram",
                        "handle": "drusobg",
                        "chosen": True,
                        "checked_at": "2026-11-10",
                    },
                    {
                        "type": "website",
                        "url": "https://www.example-club.it/",
                        "method": "none",
                        "checked_at": "2026-11-10",
                    },
                ],
                "notes": "",
            },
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
        ]
        mock_store_http.get.side_effect = lambda url, *a, **k: http_response(
            200, rows if "search_sources" in url else []
        )
        mock_providers_http.site.side_effect = site_answer(HOME.encode())
        monkeypatch.setattr(
            profiling.tavily,
            "extract",
            lambda urls, depth="basic": [
                SearchHit(
                    url="https://www.example-club.it/event-list",
                    raw_content="ven 14 nov Verdena. sab 15 nov UBOA. dom 16 nov Jazz.",
                )
            ],
        )
        summary = profiling.profile_sources("bergamo", websites=True, now=NOW)
        assert summary["probed"] == 1, "only the source with a website"
        source = summary["sources"][0]
        assert source["status"] == "active" and "example-club.it" in source["chosen"]
        patch = next(
            c.kwargs["json"]
            for c in mock_store_http.patch.call_args_list
            if "search_sources" in c.args[0]
        )
        site = next(c for c in patch["channels"] if c["type"] == "website")
        assert (
            site["url"] == "https://www.example-club.it/event-list" and site["chosen"]
        )
        instagram = next(c for c in patch["channels"] if c["type"] == "instagram")
        assert instagram["chosen"], "the Instagram channel is left as it was"
        # No Tavily search, no SerpApi, no Apify.
        mock_tavily.post.assert_not_called()
        mock_providers_http.post.assert_not_called()
