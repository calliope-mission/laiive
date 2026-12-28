"""Stage 3 over the Phase 1 Apify fixture: incremental since the last seen
post, seen posts skipped, every image saved once to the dataset."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from agent.api import app
from agent.pipeline import collect, dataset
from conftest import http_response, site_answer

FIXTURES = Path(__file__).parents[1] / "fixtures"
NOW = datetime(2026, 11, 10, 12, 0, tzinfo=UTC)
JPEG = b"\xff\xd8\xff\xe0" + b"flyer-bytes"
client = TestClient(app)

ITEMS = json.loads(
    (
        FIXTURES
        / "apify_instagram-scraper_bolgia-official-kendasoundsystem-circoloalbafo.json"
    ).read_text(encoding="utf-8")
)["items"]

ACTIVE = [
    {
        "domain": "instagram.com/bolgia.official",
        "name": "Bolgia",
        "town": "Osio Sopra",
        "registry_status": "active",
        "channels": [
            {"type": "instagram", "handle": "bolgia.official", "chosen": True}
        ],
    },
    {
        "domain": "kenda-sound-system-bergamo",
        "name": "Kendà Sound System",
        "town": "Bergamo",
        "registry_status": "active",
        "channels": [
            {"type": "instagram", "handle": "kendasoundsystem", "chosen": True}
        ],
    },
    {
        "domain": "dastebergamo.com",
        "name": "Daste",
        "town": "Bergamo",
        "registry_status": "active",
        "channels": [
            {
                "type": "website",
                "url": "https://www.dastebergamo.com/eventi/",
                "chosen": True,
            }
        ],
    },
]


@pytest.fixture
def keys(monkeypatch, tmp_path):
    from config import settings

    monkeypatch.setattr(
        settings, "apify_token", "apify-test"
    )  # pragma: allowlist secret
    monkeypatch.setattr(settings, "data_dir", str(tmp_path))


@pytest.fixture
def world(mock_store_http, mock_providers_http):
    """The registry holds ACTIVE; seen_posts holds what a test puts in
    `seen`; the actor answers the fixture; the CDN answers JPEG bytes."""
    seen: list[dict] = []

    def store_get(url, *args, **kwargs):
        if "search_sources" in url:
            return http_response(200, ACTIVE)
        if "seen_posts" in url:
            return http_response(200, seen)
        return http_response(200, [])

    mock_store_http.get.side_effect = store_get
    run = {
        "id": "run-1",
        "status": "SUCCEEDED",
        "defaultDatasetId": "ds-1",
        "chargedEventCounts": {"actor-start": 1, "post": len(ITEMS)},
        "pricingInfo": {
            "pricingPerEvent": {
                "actorChargeEvents": {
                    "actor-start": {"eventPriceUsd": 0.005},
                    "post": {"eventPriceUsd": 0.0018},
                }
            }
        },
    }
    mock_providers_http.post.return_value = http_response(201, {"data": run})

    def providers_get(url, *args, **kwargs):
        return http_response(200, ITEMS if "datasets" in url else {})

    mock_providers_http.get.side_effect = providers_get
    mock_providers_http.site.side_effect = site_answer(JPEG, content_type="image/jpeg")
    mock_providers_http.seen = seen
    return mock_providers_http


def upserted(mock_http, table):
    rows = []
    for call in mock_http.post.call_args_list:
        if call.args and f"/rest/v1/{table}" in call.args[0]:
            rows.extend(call.kwargs["json"])
    return rows


class TestNewerThan:
    def test_first_look_back(self):
        assert collect.newer_than({}, ["a"], NOW) == "2026-10-27"

    def test_a_day_before_the_oldest_newest_seen(self):
        newest = {"a": "2026-11-08T20:00:00+00:00", "b": "2026-11-05T20:00:00+00:00"}
        assert collect.newer_than(newest, ["a", "b"], NOW) == "2026-11-04"

    def test_a_source_never_read_pulls_the_lookback(self):
        newest = {"a": "2026-11-08T20:00:00+00:00"}
        assert collect.newer_than(newest, ["a", "new"], NOW) == "2026-10-27"


class TestExpectedPosts:
    def test_the_measured_rates_over_the_days_asked(self):
        rows = [
            {
                "channels": [
                    {
                        "type": "instagram",
                        "handle": "a",
                        "chosen": True,
                        "posts_per_month": 60,
                    }
                ]
            },
            {
                "channels": [
                    {
                        "type": "instagram",
                        "handle": "b",
                        "chosen": True,
                        "posts_per_month": 15,
                    }
                ]
            },
            {"channels": [{"type": "website", "url": "https://x.it/"}]},
        ]
        assert collect.expected_posts(rows, "2026-11-06", NOW) == pytest.approx(10.0)

    def test_a_source_never_probed_counts_nothing(self):
        rows = [{"channels": [{"type": "instagram", "handle": "a", "chosen": True}]}]
        assert collect.expected_posts(rows, "2026-11-09", NOW) == 0.0

    def test_a_heavy_poster_counts_no_more_than_its_ceiling(self):
        # Daste: 150 a month is 75 over 15 days, and the actor brings 10.
        daste = {
            "channels": [
                {
                    "type": "instagram",
                    "handle": "d",
                    "chosen": True,
                    "posts_per_month": 150,
                }
            ]
        }
        start = (NOW - timedelta(days=15)).date().isoformat()
        assert collect.expected_posts([daste], start, NOW) == 10
        assert collect.expected_posts([daste], start, NOW, ceiling=3) == 3


class TestCollect:
    def test_the_actor_gets_the_per_source_ceiling(self, world, mock_store_http, keys):
        collect.collect("bergamo", now=NOW)
        assert world.post.call_args.kwargs["json"]["resultsLimit"] == 10
        collect.collect("bergamo", cap=4, now=NOW)
        assert world.post.call_args.kwargs["json"]["resultsLimit"] == 2

    def test_new_posts_are_saved_with_their_images(
        self, world, mock_store_http, keys, tmp_path
    ):
        summary = collect.collect("bergamo", now=NOW)
        assert summary["status"] == "done"
        # Only the Instagram sources are asked; the website one is the sweep's.
        body = world.post.call_args.kwargs["json"]
        assert body["directUrls"] == [
            "https://www.instagram.com/bolgia.official/",
            "https://www.instagram.com/kendasoundsystem/",
        ]
        assert body["onlyPostsNewerThan"] == "2026-10-27"
        # circoloalbafo's posts are in the fixture but not asked for here: dropped.
        kept = [p for p in ITEMS if "circoloalbafo" not in (p.get("inputUrl") or "")]
        assert summary["posts"] == len(ITEMS)
        assert summary["new_posts"] == len(kept) == len(summary["posts_list"])
        # Stage 4 marks a post once it is read; a collected one is not seen yet.
        assert upserted(mock_store_http, "seen_posts") == []
        assert {(p["source_id"], p["shortcode"]) for p in summary["posts_list"]} == {
            (
                "instagram.com/bolgia.official"
                if "bolgia" in p["inputUrl"]
                else "kenda-sound-system-bergamo",
                p["shortCode"],
            )
            for p in kept
        }
        images = upserted(mock_store_http, "flyer_images")
        assert summary["images"] == len(images) > 0
        first = images[0]
        assert (
            first["city_profile"] == "bergamo" and first["media_type"] == "image/jpeg"
        )
        assert first["path"].startswith("bergamo/") and first["path"].endswith(".jpg")
        assert (tmp_path / "flyers" / first["path"]).read_bytes() == JPEG
        uploads = [
            c
            for c in mock_store_http.post.call_args_list
            if "/storage/v1/object/flyers/" in c.args[0]
        ]
        assert len(uploads) == len(images)
        post = summary["posts_list"][0]
        assert post["images"][0]["sha256"] == first["sha256"]
        assert post["caption"] and post["timestamp"] and post["source_name"]

    def test_seen_posts_are_skipped_and_the_date_moves(
        self, world, mock_store_http, keys
    ):
        bolgia = [p for p in ITEMS if "bolgia" in p["inputUrl"]]
        world.seen.extend(
            {
                "source_id": "instagram.com/bolgia.official",
                "post_id": p["shortCode"],
                "posted_at": p["timestamp"],
            }
            for p in bolgia
        )
        world.seen.append(
            {
                "source_id": "kenda-sound-system-bergamo",
                "post_id": "old",
                "posted_at": "2026-10-30T10:00:00+00:00",
            }
        )
        summary = collect.collect("bergamo", now=NOW)
        assert summary["new_posts"] == len(ITEMS) - len(bolgia) - len(
            [p for p in ITEMS if "circoloalbafo" in p["inputUrl"]]
        )
        assert all(p["handle"] == "kendasoundsystem" for p in summary["posts_list"])
        assert summary["since"] == "2026-10-29"

    def test_no_active_instagram_source_costs_nothing(
        self, mock_store_http, world, keys
    ):
        mock_store_http.get.side_effect = lambda url, *a, **k: http_response(
            200, [ACTIVE[2]] if "search_sources" in url else []
        )
        summary = collect.collect("bergamo", now=NOW)
        assert summary["sources"] == 0 and summary["posts_list"] == []
        world.post.assert_not_called()

    def test_a_lost_image_does_not_lose_the_post(self, world, mock_store_http, keys):
        world.get.side_effect = lambda url, *args, **kwargs: http_response(
            200, ITEMS[:1] if "datasets" in url else {}
        )
        world.site.side_effect = site_answer(status_code=403)
        summary = collect.collect("bergamo", now=NOW)
        assert summary["new_posts"] == 1 and summary["images"] == 0
        assert summary["posts_list"][0]["images"] == []

    def test_api_202_then_the_job_closes(self, world, mock_store_http, keys):
        response = client.post("/discovery/collect", json={"city": "bergamo"})
        assert response.status_code == 202
        closed = mock_store_http.patch.call_args.kwargs["json"]
        assert closed["status"] == "done"
        assert closed["result"]["new_posts"] > 0
        assert "posts_list" not in closed["result"]
        extracted = closed["result"]["extract"]
        seen = upserted(mock_store_http, "seen_posts")
        assert len(seen) == extracted["posts"] - extracted["unread"] > 0


class TestDataset:
    def test_a_reposted_image_is_one_file(self, mock_store_http, keys, tmp_path):
        meta = dict(
            city_profile="bergamo",
            source_id="s",
            post_id="A1",
            post_url="https://www.instagram.com/p/A1/",
            posted_at="2026-11-01T10:00:00+00:00",
            caption="c",
            location_name="",
        )
        first = dataset.save_image(JPEG, "image/jpeg", **meta)
        second = dataset.save_image(JPEG, "image/jpeg", **{**meta, "post_id": "B2"})
        assert first["sha256"] == second["sha256"]
        assert first["url"].endswith("/storage/v1/object/public/flyers/bergamo/A1.jpg")
        assert (tmp_path / "flyers" / "bergamo" / "A1.jpg").exists()
        assert dataset.load_local("bergamo/A1.jpg") == JPEG

    def test_a_failed_upload_keeps_the_local_copy(
        self, mock_store_http, keys, tmp_path
    ):
        def post(url, *args, **kwargs):
            if "/storage/" in url:
                return http_response(500, {}, text="storage down")
            return http_response(201, [])

        mock_store_http.post.side_effect = post
        row = dataset.save_image(
            JPEG,
            "image/webp",
            city_profile="bergamo",
            source_id="s",
            post_id="C3",
            post_url="u",
            posted_at="",
            caption="",
            location_name="",
            index=2,
        )
        assert row["path"] == "bergamo/C3-2.webp"
        assert (tmp_path / "flyers" / "bergamo" / "C3-2.webp").exists()
