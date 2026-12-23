"""The review queue: the owner's decisions, the one write an approve makes,
the missed events, and the source edits."""

from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from agent.api import app
from agent.pipeline import review
from conftest import http_response

client = TestClient(app)
ITEM_ID = "00000000-0000-0000-0000-00000000bbbb"
ADMIN = "00000000-0000-0000-0000-00000000c0de"

ITEM = {
    "id": ITEM_ID,
    "city_profile": "bergamo",
    "source_id": "instagram.com/bolgia.official",
    "platform": "instagram",
    "post_id": "DfZuXEsIVlQ",
    "source_url": "https://www.instagram.com/p/DfZuXEsIVlQ/",
    "image_sha256": "abc123",
    "raw_text": "Sabato 21 Novembre UBOA",
    "extraction": {"name": {"value": "UBOA", "confidence": 0.9, "origin": "caption"}},
    "draft": {
        "name": "UBOA",
        "artists": ["KOMATSU SAN"],
        "start_at": "2026-11-21T23:30:00",
        "venue": "Bolgia Lab Room",
        "city": "Osio Sopra",
        "price_min": 20,
    },
    "missing": [],
    "dedup": {"status": "new"},
    "confidence": 0.9,
    "status": "pending",
    "decisions": {},
}


@pytest.fixture
def stored(mock_store_http):
    """The store answers the item, and its image path."""

    def get(url, *args, **kwargs):
        if "review_items" in url:
            return http_response(200, [ITEM])
        if "flyer_images" in url:
            return http_response(
                200, [{"sha256": "abc123", "path": "bergamo/DfZuXEsIVlQ.jpg"}]
            )
        return http_response(200, [])

    mock_store_http.get.side_effect = get
    mock_store_http.patch.return_value = http_response(200, [{"id": ITEM_ID}])
    return mock_store_http


class TestApplyDecisions:
    def test_changed_fields_overwrite_and_coerce(self):
        draft = {"name": "UBOA", "artists": ["A"], "price_min": 20}
        decisions = {
            "name": {"verdict": "ok"},
            "artists": {"verdict": "changed", "value": "Komatsu San, Lux Aeterna"},
            "price_min": {"verdict": "changed", "value": "25,5"},
            "venue": {"verdict": "changed", "value": "Lab Room"},
            "description": {"verdict": "changed", "value": ""},
        }
        out = review.apply_decisions(draft, decisions)
        assert out["name"] == "UBOA"
        assert out["artists"] == ["Komatsu San", "Lux Aeterna"]
        assert out["price_min"] == 25.5
        assert out["venue"] == "Lab Room"
        assert "description" not in out


class TestDecide:
    def test_approve_writes_the_corrected_draft(self, stored, monkeypatch):
        from agent import graph

        written = []

        def write_event(draft, source_url=""):
            written.append((draft, source_url))
            return MagicMock(
                status="created", uid="ev-9", name=draft.name, message="", warnings=[]
            )

        monkeypatch.setattr(graph, "write_event", write_event)
        result = review.decide(
            ITEM_ID,
            "approved",
            {"venue": {"verdict": "changed", "value": "Bolgia, Lab Room"}},
            None,
            ADMIN,
        )
        assert result["status"] == "approved" and result["uid"] == "ev-9"
        draft, url = written[0]
        assert draft.venue == "Bolgia, Lab Room" and url == ITEM["source_url"]
        patch = stored.patch.call_args
        assert patch.kwargs["params"]["status"] == "in.(pending,duplicate)"
        assert patch.kwargs["json"]["status"] == "approved"
        assert patch.kwargs["json"]["written_uid"] == "ev-9"
        assert patch.kwargs["json"]["draft"]["venue"] == "Bolgia, Lab Room"
        assert patch.kwargs["json"]["reviewed_by"] == ADMIN

    def test_the_writers_duplicate_marks_the_item_duplicate(self, stored, monkeypatch):
        from agent import graph

        monkeypatch.setattr(
            graph,
            "write_event",
            lambda d, u="": MagicMock(
                status="duplicate", uid="ev-old", name="UBOA", message="", warnings=[]
            ),
        )
        result = review.decide(ITEM_ID, "approved", {}, None, ADMIN)
        assert result["status"] == "duplicate"
        assert stored.patch.call_args.kwargs["json"]["dedup"]["matched_uid"] == "ev-old"

    def test_the_writers_refusal_is_an_error_and_no_patch(self, stored, monkeypatch):
        from agent import graph

        monkeypatch.setattr(
            graph,
            "write_event",
            lambda d, u="": MagicMock(
                status="invalid", uid=None, name=None, message="no venue", warnings=[]
            ),
        )
        with pytest.raises(review.ReviewError, match="writer refused"):
            review.decide(ITEM_ID, "approved", {}, None, ADMIN)
        stored.patch.assert_not_called()

    def test_reject_needs_a_known_reason(self, stored):
        with pytest.raises(ValueError, match="reject_reason"):
            review.decide(ITEM_ID, "rejected", {}, "because", ADMIN)
        result = review.decide(
            ITEM_ID, "rejected", {"name": {"verdict": "ok"}}, "not_music", ADMIN
        )
        assert result["status"] == "rejected"
        assert stored.patch.call_args.kwargs["json"]["reject_reason"] == "not_music"

    def test_a_decided_item_cannot_be_decided_again(self, stored):
        stored.get.side_effect = lambda url, *a, **k: http_response(
            200, [{**ITEM, "status": "approved"}] if "review_items" in url else []
        )
        with pytest.raises(review.ReviewError, match="already approved"):
            review.decide(ITEM_ID, "rejected", {}, "other", ADMIN)

    def test_items_carry_their_image_url(self, stored):
        item = review.get_item(ITEM_ID)
        assert item["image_url"].endswith(
            "/storage/v1/object/public/flyers/bergamo/DfZuXEsIVlQ.jpg"
        )


class TestMissedAndSources:
    def test_a_missed_event_is_a_row_the_eval_can_count(self, mock_store_http):
        review.add_missed(
            "bergamo",
            {
                "name": "Secret gig",
                "date": "2026-11-14",
                "venue": "Druso",
                "town": "Ranica",
                "url": "x",
                "note": "saw the poster",
            },
            ADMIN,
        )
        row = mock_store_http.post.call_args.kwargs["json"]
        assert row["status"] == "missed" and row["city_profile"] == "bergamo"
        assert row["draft"] == {
            "name": "Secret gig",
            "start_at": "2026-11-14",
            "venue": "Druso",
            "city": "Ranica",
        }
        assert row["raw_text"] == "saw the poster" and row["platform"] == "manual"

    def test_only_the_registry_columns_can_be_edited(self, mock_store_http):
        out = review.update_source(
            "instagram.com/bolgia.official",
            {"trusted": True, "domain": "evil", "status": "trusted"},
        )
        assert out == {"domain": "instagram.com/bolgia.official", "trusted": True}
        patched = mock_store_http.patch.call_args.kwargs["json"]
        assert patched["trusted"] is True and "status" not in patched
        with pytest.raises(ValueError):
            review.update_source("x", {"domain": "y"})

    def test_a_review_alone_stamps_the_row(self, mock_store_http):
        out = review.update_source("instagram.com/bolgia.official", {"reviewed": True})
        assert set(out) == {"domain", "last_reviewed_at"}
        patched = mock_store_http.patch.call_args.kwargs["json"]
        assert patched["last_reviewed_at"] == out["last_reviewed_at"]
        assert "reviewed" not in patched
        with pytest.raises(ValueError):
            review.update_source("x", {"reviewed": False})


class TestApi:
    def test_queue_and_item(self, stored):
        listing = client.get(
            "/discovery/review?city=bergamo&status=pending,duplicate"
        ).json()
        assert listing["items"][0]["id"] == ITEM_ID
        assert client.get(f"/discovery/review/{ITEM_ID}").json()["image_url"]
        assert (
            client.get("/discovery/review/reasons").json()["reasons"][0] == "not_music"
        )
        stored.get.side_effect = lambda url, *a, **k: http_response(200, [])
        assert client.get(f"/discovery/review/{ITEM_ID}").status_code == 404

    def test_decide_statuses(self, stored, monkeypatch):
        from agent import graph

        monkeypatch.setattr(
            graph,
            "write_event",
            lambda d, u="": MagicMock(
                status="created", uid="ev-1", name="UBOA", message="", warnings=[]
            ),
        )
        response = client.post(
            f"/discovery/review/{ITEM_ID}",
            json={"status": "approved", "decisions": {"name": {"verdict": "ok"}}},
            headers={"X-User-Id": ADMIN},
        )
        assert response.status_code == 200 and response.json()["uid"] == "ev-1"
        bad = client.post(
            f"/discovery/review/{ITEM_ID}",
            json={"status": "rejected", "reject_reason": "meh"},
        )
        assert bad.status_code == 422
        stored.get.side_effect = lambda url, *a, **k: http_response(
            200, [{**ITEM, "status": "rejected"}] if "review_items" in url else []
        )
        again = client.post(
            f"/discovery/review/{ITEM_ID}",
            json={"status": "rejected", "reject_reason": "other"},
        )
        assert again.status_code == 409

    def test_prune_endpoint(self, mock_store_http):
        assert client.post("/discovery/prune", json={"city": "bergamo"}).json() == {
            "pruned": 0,
            "domains": [],
        }
        assert (
            client.post("/discovery/prune", json={"city": "atlantis"}).status_code
            == 404
        )

    def test_missed_and_sources(self, mock_store_http):
        created = client.post(
            "/discovery/review/missed",
            json={
                "city": "bergamo",
                "name": "Secret gig",
                "date": "2026-11-14",
                "venue": "Druso",
            },
        )
        assert created.status_code == 201
        assert client.get("/discovery/review/sources?city=bergamo").json() == {
            "sources": []
        }
        updated = client.post(
            "/discovery/review/sources/instagram.com/bolgia.official",
            json={"registry_status": "dropped", "notes": "closed"},
        )
        assert updated.status_code == 200
        assert updated.json() == {
            "domain": "instagram.com/bolgia.official",
            "registry_status": "dropped",
            "notes": "closed",
        }
        assert client.post("/discovery/review/sources/x", json={}).status_code == 422
