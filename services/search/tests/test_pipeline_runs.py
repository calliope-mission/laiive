"""The run registry is the budget guard: a call over a cap is the call not
made, and the row records what was spent either way."""

import json

import pytest

from agent.pipeline import runs
from conftest import http_response


def rows_inserted(mock_http, table):
    return [
        c.kwargs["json"]
        for c in mock_http.post.call_args_list
        if c.args and table in c.args[0]
    ]


def last_patch(mock_http):
    return mock_http.patch.call_args.kwargs["json"]


@pytest.fixture(autouse=True)
def no_env_override(monkeypatch):
    """The owner's .env sets SEARCH_BUDGETS (the Apify month cap); it outranks
    a patched BUDGETS and must not reach these tests."""
    from config import settings

    monkeypatch.setattr(settings, "budgets", {})


class TestRun:
    def test_opens_a_row_and_closes_it_done(self, mock_store_http):
        with runs.Run(
            "bergamo", "discover", "venue_discovery", "serpapi", {"q": "x"}
        ) as run:
            run.charge(1)
            run.charge(1)
            run.found(results=40, new_sources=3)
            run.result = {"terms": ["discoteca"]}
        opened = rows_inserted(mock_store_http, "discovery_runs")[0]
        assert opened["status"] == "running"
        assert opened["request"] == {"q": "x"}
        closed = last_patch(mock_store_http)
        assert closed["status"] == "done"
        assert closed["units"] == 2
        assert closed["results"] == 40
        assert closed["new_sources"] == 3
        assert closed["result"] == {"terms": ["discoteca"]}
        assert closed["finished_at"]

    def test_the_run_cap_stops_before_the_call(self, mock_store_http, monkeypatch):
        monkeypatch.setattr(runs, "BUDGETS", {"serpapi": {"run": 2, "month": 100}})
        calls = 0
        with runs.Run("bergamo", "discover", "venue_discovery", "serpapi") as run:
            for _ in range(5):
                run.charge(1)
                calls += 1
        assert calls == 2, "the third search would have crossed the cap"
        closed = last_patch(mock_store_http)
        assert closed["status"] == "budget_stop"
        assert "cap 2" in closed["error"]
        assert closed["units"] == 2

    def test_the_month_cap_counts_what_the_table_already_holds(
        self, mock_store_http, monkeypatch
    ):
        monkeypatch.setattr(runs, "BUDGETS", {"serpapi": {"run": 60, "month": 10}})
        mock_store_http.get.return_value = http_response(
            200, [{"units": 6, "usd": 0}, {"units": 3, "usd": 0}]
        )
        with runs.Run("bergamo", "discover", "venue_discovery", "serpapi") as run:
            run.charge(1)  # 10 of 10
            with pytest.raises(runs.BudgetStop):
                run.charge(1)  # 11 of 10
            run.found(results=1)
        assert last_patch(mock_store_http)["month_units_after"] == 10

    def test_the_provider_counter_outranks_the_table(
        self, mock_store_http, monkeypatch
    ):
        """Apify charged $0.18 while the table knew of $0 (Phase 1): the account's
        own reading is the month's truth when it is higher."""
        monkeypatch.setattr(runs, "BUDGETS", {"apify": {"run": 1.0, "month": 1.0}})
        reached = False
        with runs.Run(
            "bergamo", "collect", "instagram_posts", "apify", counter_usd=0.95
        ) as run:
            run.charge(usd=0.1)
            reached = True
        assert not reached, "the charge should have stopped the run"
        assert last_patch(mock_store_http)["status"] == "budget_stop"

    def test_money_providers_are_capped_on_dollars(self, mock_store_http, monkeypatch):
        monkeypatch.setattr(
            runs, "BUDGETS", {"anthropic": {"run": 60, "month": 1.0, "money": "usd"}}
        )
        with runs.Run("bergamo", "extract", "flyer_read", "anthropic") as run:
            run.charge(1, usd=0.4)
            run.charge(1, usd=0.4)
            with pytest.raises(runs.BudgetStop):
                run.charge(1, usd=0.4)
        assert last_patch(mock_store_http)["usd"] == pytest.approx(0.8)

    def test_a_failure_marks_the_row_failed_and_propagates(self, mock_store_http):
        with pytest.raises(RuntimeError, match="actor down"):
            with runs.Run("bergamo", "collect", "instagram_posts", "apify"):
                raise RuntimeError("actor down")
        closed = last_patch(mock_store_http)
        assert closed["status"] == "failed"
        assert closed["error"] == "actor down"

    def test_env_budgets_override_the_defaults(self, monkeypatch):
        from config import settings

        monkeypatch.setattr(settings, "budgets", {"serpapi": {"run": 5}})
        assert runs.budget("serpapi")["run"] == 5
        assert runs.budget("serpapi")["month"] == runs.BUDGETS["serpapi"]["month"]

    def test_the_line_names_used_and_left(self, mock_store_http):
        with runs.Run("bergamo", "discover", "venue_discovery", "serpapi") as run:
            run.charge(3)
        line = run.line()
        assert "serpapi" in line and "this run 3" in line and "left" in line


class TestMonthSummary:
    def test_per_provider_with_caps(self, mock_store_http):
        mock_store_http.get.return_value = http_response(
            200,
            [
                {
                    "provider": "serpapi",
                    "units": 4,
                    "usd": 0,
                    "month_units_after": 11,
                    "month_usd_after": 0,
                    "started_at": "2026-11-10T10:00:00+00:00",
                },
                {
                    "provider": "serpapi",
                    "units": 6,
                    "usd": 0,
                    "month_units_after": 7,
                    "month_usd_after": 0,
                    "started_at": "2026-11-09T10:00:00+00:00",
                },
            ],
        )
        summary = {s["provider"]: s for s in runs.month_summary("bergamo")}
        serp = summary["serpapi"]
        assert serp["runs"] == 2
        assert serp["units"] == 10
        # The latest run's provider reading (11) beats the table's own sum (10).
        assert serp["month_used"] == 11
        assert serp["month_left"] == runs.BUDGETS["serpapi"]["month"] - 11
        # Providers with no run yet still show their cap.
        assert summary["apify"]["runs"] == 0
        assert json.dumps(summary)  # the payload is JSON for the API
