"""SerpApi and Apify wrappers over the Phase 1 fixtures: the shapes the
providers actually answered, read into the models the stages consume."""

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from agent.pipeline import providers
from conftest import http_response

FIXTURES = Path(__file__).parents[1] / "fixtures" / "spike"


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


@pytest.fixture
def keys(monkeypatch):
    from config import settings

    monkeypatch.setattr(
        settings, "serpapi_api_key", "serp-test"
    )  # pragma: allowlist secret
    monkeypatch.setattr(
        settings, "apify_token", "apify-test"
    )  # pragma: allowlist secret


class TestSerpApi:
    def test_maps_search_reads_places(self, mock_providers_http, keys):
        payload = fixture("serpapi_google_maps_discoteche-bergamo.json")
        mock_providers_http.get.return_value = http_response(200, payload)
        places = providers.maps_search("discoteca Bergamo", "@45.6983,9.6773,11z")
        assert len(places) == len(payload["local_results"])
        first = places[0]
        assert first.name and first.address
        params = mock_providers_http.get.call_args.kwargs["params"]
        assert params["engine"] == "google_maps"
        assert params["ll"] == "@45.6983,9.6773,11z"
        assert params["api_key"] == "serp-test"  # pragma: allowlist secret

    def test_web_search_reads_links(self, mock_providers_http, keys):
        payload = fixture(
            "serpapi_google_punto-di-fuga-motociclette-bergamo-concerti.json"
        )
        mock_providers_http.get.return_value = http_response(200, payload)
        hits = providers.web_search("punto di fuga motociclette bergamo")
        assert hits and all(h.url.startswith("http") for h in hits)

    def test_no_key_refuses_before_calling(self, mock_providers_http, monkeypatch):
        from config import settings

        monkeypatch.setattr(settings, "serpapi_api_key", "")
        with pytest.raises(providers.ProviderError, match="SERPAPI_API_KEY"):
            providers.maps_search("x", "@0,0,11z")
        mock_providers_http.get.assert_not_called()

    def test_provider_error_in_payload_raises(self, mock_providers_http, keys):
        mock_providers_http.get.return_value = http_response(
            200, {"error": "Google hasn't returned any results for this query."}
        )
        with pytest.raises(providers.ProviderError, match="hasn't returned"):
            providers.maps_search("x", "@0,0,11z")

    def test_account_counter(self, mock_providers_http, keys):
        mock_providers_http.get.return_value = http_response(
            200, {"this_month_usage": 11, "plan_searches_left": 239}
        )
        assert providers.serpapi_used_this_month() == 11

    def test_account_counter_unreadable_is_none(self, mock_providers_http, keys):
        mock_providers_http.get.side_effect = RuntimeError("dns")
        assert providers.serpapi_used_this_month() is None


class TestApify:
    def _actor(self, mock_http, items, run_extra=None):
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
            **(run_extra or {}),
        }
        mock_http.post.return_value = http_response(201, {"data": run})
        mock_http.get.return_value = http_response(200, items)
        return run

    def test_posts_keyed_on_the_profile_asked_for(self, mock_providers_http, keys):
        items = fixture(
            "apify_instagram-scraper_bolgia-official-kendasoundsystem-circoloalbafo.json"
        )["items"]
        self._actor(mock_providers_http, items)
        posts, accounting = providers.instagram_posts(
            ["bolgia.official", "kendasoundsystem", "circoloalbafo"], limit=10
        )
        assert len(posts) == len(items)
        handles = {p.source_handle for p in posts}
        assert handles == {"bolgia.official", "kendasoundsystem", "circoloalbafo"}
        # A collab post is filed under the profile asked for, not its author.
        collab = [p for p in posts if p.owner and p.owner != p.source_handle]
        assert collab, "the fixture holds Kendà's collab posts"
        assert all(p.shortcode and p.timestamp for p in posts)
        body = mock_providers_http.post.call_args.kwargs["json"]
        assert body["directUrls"][0] == "https://www.instagram.com/bolgia.official/"
        assert "onlyPostsNewerThan" not in body
        assert accounting["posts"] == len(items)
        assert accounting["usd"] == pytest.approx(0.005 + 0.0018 * len(items))

    def test_bio_links_from_the_profile_details(self, mock_providers_http, keys):
        items = [
            {"username": "Druso_Bergamo", "externalUrl": "https://linktr.ee/druso"},
            {
                "username": "zeroclub.bg",
                "externalUrls": [{"url": "https://zeroclub.it/lista"}],
            },
            {"username": "nolink", "externalUrl": None},
        ]
        self._actor(mock_providers_http, items)
        links, accounting = providers.instagram_bio_links(
            ["druso_bergamo", "zeroclub.bg", "nolink"]
        )
        assert links == {
            "druso_bergamo": "https://linktr.ee/druso",
            "zeroclub.bg": "https://zeroclub.it/lista",
        }
        body = mock_providers_http.post.call_args.kwargs["json"]
        assert body["resultsType"] == "details"
        assert accounting["profiles"] == 3
        assert providers.instagram_bio_links([]) == ({}, {"usd": 0.0, "profiles": 0})

    def test_newer_than_is_passed(self, mock_providers_http, keys):
        self._actor(mock_providers_http, [])
        providers.instagram_posts(["bolgia.official"], newer_than="2026-11-01")
        assert mock_providers_http.post.call_args.kwargs["json"][
            "onlyPostsNewerThan"
        ] == ("2026-11-01")

    def test_a_failed_run_raises(self, mock_providers_http, keys):
        self._actor(mock_providers_http, [], {"status": "FAILED"})
        with pytest.raises(providers.ProviderError, match="FAILED"):
            providers.instagram_posts(["x"])

    def test_no_token_refuses(self, mock_providers_http, monkeypatch):
        from config import settings

        monkeypatch.setattr(settings, "apify_token", "")
        with pytest.raises(providers.ProviderError, match="APIFY_TOKEN"):
            providers.instagram_posts(["x"])

    def test_run_usd_falls_back_to_the_estimate(self):
        assert providers.run_usd({}, 10) == pytest.approx(
            10 * providers.APIFY_USD_PER_POST
        )

    def test_month_usd(self, mock_providers_http, keys):
        mock_providers_http.get.return_value = http_response(
            200, {"data": {"current": {"monthlyUsageUsd": 0.1756}}}
        )
        assert providers.apify_usd_this_month() == pytest.approx(0.1756)


class TestImages:
    def test_download_reads_type_from_bytes_when_header_is_blank(
        self, mock_providers_http
    ):
        response = MagicMock()
        response.content = b"\xff\xd8\xff\xe0" + b"0" * 10
        response.headers = {}
        response.raise_for_status = MagicMock()
        mock_providers_http.get.return_value = response
        data, media = providers.download("https://cdn.example/x.jpg")
        assert media == "image/jpeg" and data == response.content
        assert mock_providers_http.get.call_args.kwargs["headers"]["User-Agent"] == (
            providers.IMAGE_USER_AGENT
        )

    def test_download_retries_a_wire_error(self, mock_providers_http, monkeypatch):
        import httpx

        monkeypatch.setattr(providers.time, "sleep", MagicMock())
        response = MagicMock()
        response.content = b"\x89PNG\r\n\x1a\n" + b"0" * 10
        response.headers = {"content-type": "image/png"}
        mock_providers_http.get.side_effect = [httpx.ConnectError("dns"), response]
        data, media = providers.download("https://cdn.example/x.png")
        assert media == "image/png" and mock_providers_http.get.call_count == 2

    def test_download_gives_up_after_the_attempts(
        self, mock_providers_http, monkeypatch
    ):
        import httpx

        monkeypatch.setattr(providers.time, "sleep", MagicMock())
        mock_providers_http.get.side_effect = httpx.ConnectError("dns")
        with pytest.raises(httpx.ConnectError):
            providers.download("https://cdn.example/x.png")
        assert mock_providers_http.get.call_count == providers.DOWNLOAD_ATTEMPTS

    def test_download_refuses_a_huge_file(self, mock_providers_http):
        response = MagicMock()
        response.content = b"0" * 100
        response.headers = {"content-type": "image/png"}
        mock_providers_http.get.return_value = response
        with pytest.raises(providers.ProviderError, match="over the"):
            providers.download("https://cdn.example/x.png", max_bytes=10)

    def test_media_type(self):
        assert providers.media_type(b"RIFF\x00\x00\x00\x00WEBPVP8 ") == "image/webp"
        assert providers.media_type(b"\x89PNG\r\n\x1a\n") == "image/png"
        assert providers.media_type(b"nope") == "application/octet-stream"
