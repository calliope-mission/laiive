"""The evaluation reads the owner's decisions and the run registry; every
number here is checked against a hand-counted window."""

from datetime import UTC, datetime

from fastapi.testclient import TestClient

from agent.api import app
from agent.pipeline import evaluate
from conftest import http_response

client = TestClient(app)
NOW = datetime(2026, 11, 17, 9, 0, tzinfo=UTC)


def item(status, source="s1", draft=None, decisions=None, reason=None):
    return {
        "id": f"{status}-{source}-{len(draft or {})}",
        "source_id": source,
        "status": status,
        "draft": draft
        or {
            "name": "N",
            "start_at": "2026-11-20T21:00:00",
            "venue": "V",
            "city": "Bergamo",
        },
        "decisions": decisions or {},
        "reject_reason": reason,
        "confidence": 0.9,
        "created_at": "2026-11-12T10:00:00+00:00",
        "dedup": {"status": "new"},
    }


ITEMS = [
    item("approved"),
    item(
        "approved",
        decisions={
            "start_at": {"verdict": "changed", "value": "2026-11-21T21:00:00"},
            "name": {"verdict": "ok"},
        },
    ),
    item(
        "approved",
        source="s2",
        decisions={"venue": {"verdict": "changed", "value": "Other"}},
    ),
    item("rejected", source="s2", reason="not_music"),
    item("rejected", source="s2", reason="not_music"),
    item("rejected", source="s2", reason="past"),
    item("duplicate"),
    item("pending"),
    item("missed", source=None, draft={"name": "Secret", "start_at": "2026-11-14"}),
]

RUNS = [
    {
        "provider": "apify",
        "kind": "instagram_posts",
        "stage": "collect",
        "status": "done",
        "units": 40,
        "usd": 0.09,
        "results": 40,
        "candidates": 8,
        "duplicates": 1,
        "started_at": "2026-11-12T09:00:00+00:00",
    },
    {
        "provider": "anthropic",
        "kind": "flyer_read",
        "stage": "extract",
        "status": "done",
        "units": 8,
        "usd": 0.11,
        "results": 8,
        "candidates": 0,
        "duplicates": 0,
        "started_at": "2026-11-12T09:01:00+00:00",
    },
    {
        "provider": "openai",
        "kind": "caption_read",
        "stage": "extract",
        "status": "budget_stop",
        "units": 8,
        "usd": 0.002,
        "results": 8,
        "candidates": 0,
        "duplicates": 0,
        "started_at": "2026-11-12T09:01:00+00:00",
    },
    {
        "provider": "code",
        "kind": "job",
        "stage": "collect",
        "status": "done",
        "units": 0,
        "usd": 0,
        "results": 0,
        "candidates": 0,
        "duplicates": 0,
        "started_at": "2026-11-12T09:00:00+00:00",
    },
]


class TestMetrics:
    def test_the_counts_and_rates(self):
        m = evaluate.metrics(ITEMS, RUNS)
        assert m["items"] == {
            "found": 8,
            "approved": 3,
            "rejected": 3,
            "duplicate": 1,
            "pending": 1,
            "missed": 1,
        }
        assert m["precision"] == 0.5
        assert m["recall"] == 0.75
        assert m["duplicate_rate"] == 0.125
        assert m["cost"]["usd"] == 0.202
        assert m["cost"]["per_accepted_event"] == round(0.202 / 3, 4)
        assert m["cost"]["runs"] == 3 and m["cost"]["budget_stops"] == 1
        assert m["cost"]["usd_by_provider"]["anthropic"] == 0.11
        assert m["reject_reasons"] == {"not_music": 2, "past": 1}

    def test_field_accuracy_counts_kept_against_changed(self):
        m = evaluate.metrics(ITEMS, RUNS)
        assert m["fields"]["start_at"] == {"kept": 2, "changed": 1, "accuracy": 0.667}
        assert m["fields"]["venue"] == {"kept": 2, "changed": 1, "accuracy": 0.667}
        assert m["fields"]["name"]["accuracy"] == 1.0
        # A field no approved item carried has no accuracy, not a zero.
        assert m["fields"]["price_min"]["accuracy"] is None

    def test_per_source(self):
        m = evaluate.metrics(ITEMS, RUNS)
        assert (
            m["sources"]["s1"]["approved"] == 2
            and m["sources"]["s1"]["precision"] == 1.0
        )
        assert m["sources"]["s2"]["precision"] == 0.25
        assert m["sources"]["s2"]["changed_fields"] == 1
        assert m["sources"]["manual"]["missed"] == 1

    def test_suggestions_name_the_worst_source_and_the_target(self):
        m = evaluate.metrics(ITEMS, RUNS)
        text = "\n".join(evaluate.suggestions(m))
        assert "source s2" in text
        assert "recall 75%" in text and "80%" in text
        assert "budget stop" in text
        # Two rejections for one reason are not yet a pattern (MIN_DECIDED).
        assert "not_music" not in text

    def test_nothing_decided_means_no_rates_and_no_noise(self):
        m = evaluate.metrics([item("pending")], [])
        assert m["precision"] is None and m["recall"] is None
        assert m["cost"]["per_accepted_event"] is None
        assert evaluate.suggestions(m) == []

    def test_render_is_a_readable_table(self):
        m = evaluate.metrics(ITEMS, RUNS)
        m["suggestions"] = evaluate.suggestions(m)
        lines = evaluate.render(m, city="bergamo", since=NOW, until=NOW, week=True)
        text = "\n".join(lines)
        assert "precision 50% · recall 75%" in text
        assert "| start_at | 2 | 1 | 67% |" in text
        assert "| s2 | 4 | 1 | 3 | 0 | 0 | 25% |" in text
        assert "## This week" in text and "- source s2" in text


class TestEvaluate:
    def test_reads_the_window_and_records_a_row(self, mock_store_http):
        def get(url, *args, **kwargs):
            if "review_items" in url:
                assert kwargs["params"]["created_at"].startswith("gte.2026-11-10")
                return http_response(200, ITEMS)
            if "discovery_runs" in url:
                return http_response(200, RUNS)
            return http_response(200, [])

        mock_store_http.get.side_effect = get
        m = evaluate.evaluate("bergamo", days=7, until=NOW, week=True)
        assert m["precision"] == 0.5 and m["run_id"]
        assert m["window"]["week"] is True
        recorded = mock_store_http.post.call_args.kwargs["json"]
        assert recorded["stage"] == "eval" and recorded["provider"] == "code"
        assert recorded["result"]["items"]["approved"] == 3
        assert "lines" not in recorded["result"]
        assert any(s["provider"] == "apify" for s in m["month"])

    def test_api(self, mock_store_http):
        response = client.get(
            "/discovery/eval?city=bergamo&days=30&week=true&record=false"
        )
        assert response.status_code == 200
        body = response.json()
        assert body["items"]["found"] == 0 and body["lines"][0].startswith("# bergamo")
        assert "run_id" not in body
        assert client.get("/discovery/eval?city=atlantis").status_code == 404
