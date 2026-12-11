"""The pipeline's flows are thin HTTP clients: tests exercise the plain
functions (`task.fn`, the poller, the renderer, the CLI) with httpx mocked."""

from unittest.mock import MagicMock

import pytest

from flows import city_discovery


@pytest.fixture(autouse=True)
def env(monkeypatch):
    monkeypatch.setenv("GATEWAY_URL", "http://gw.test:8000/")
    monkeypatch.setattr(city_discovery, "get_admin_jwt", lambda: "jwt-9")


def http_response(status_code=200, payload=None):
    response = MagicMock()
    response.status_code = status_code
    response.json.return_value = payload or {}
    if status_code >= 400:
        import httpx

        response.raise_for_status.side_effect = httpx.HTTPStatusError(
            f"{status_code}", request=MagicMock(), response=response
        )
    return response


class TestWaitForRun:
    def _gets(self, monkeypatch, payloads):
        get = MagicMock(side_effect=[http_response(payload=p) for p in payloads])
        monkeypatch.setattr(city_discovery.httpx, "get", get)
        monkeypatch.setattr(city_discovery.time, "sleep", MagicMock())
        return get

    def test_polls_until_a_terminal_status(self, monkeypatch):
        get = self._gets(
            monkeypatch,
            [
                {"id": "j1", "status": "running"},
                {"id": "j1", "status": "budget_stop", "result": {}},
            ],
        )
        run = city_discovery.wait_for_run("http://gw.test:8000", "j1", "jwt")
        assert run["status"] == "budget_stop" and get.call_count == 2
        assert (
            get.call_args.args[0]
            == "http://gw.test:8000/api/admin/search/discovery/runs/j1"
        )

    def test_failed_raises_with_the_error(self, monkeypatch):
        self._gets(
            monkeypatch, [{"id": "j1", "status": "failed", "error": "serpapi down"}]
        )
        with pytest.raises(RuntimeError, match="serpapi down"):
            city_discovery.wait_for_run("http://gw.test:8000", "j1", "jwt")

    def test_a_transient_500_or_wire_error_is_retried(self, monkeypatch):
        import httpx

        get = MagicMock(
            side_effect=[
                http_response(500),
                httpx.ConnectError("ssl cut"),
                http_response(payload={"id": "j1", "status": "done", "result": {}}),
            ]
        )
        monkeypatch.setattr(city_discovery.httpx, "get", get)
        monkeypatch.setattr(city_discovery.time, "sleep", MagicMock())
        run = city_discovery.wait_for_run("http://gw.test:8000", "j1", "jwt")
        assert run["status"] == "done" and get.call_count == 3

    def test_a_4xx_is_not_retried(self, monkeypatch):
        import httpx

        self._gets(monkeypatch, [])
        monkeypatch.setattr(
            city_discovery.httpx, "get", MagicMock(return_value=http_response(404))
        )
        with pytest.raises(httpx.HTTPStatusError):
            city_discovery.wait_for_run("http://gw.test:8000", "j1", "jwt")

    def test_too_many_failed_polls_give_up(self, monkeypatch):
        import httpx

        monkeypatch.setattr(
            city_discovery.httpx, "get", MagicMock(return_value=http_response(503))
        )
        monkeypatch.setattr(city_discovery.time, "sleep", MagicMock())
        with pytest.raises(httpx.HTTPStatusError):
            city_discovery.wait_for_run("http://gw.test:8000", "j1", "jwt")

    def test_deadline(self, monkeypatch):
        self._gets(monkeypatch, [{"id": "j1", "status": "running"}] * 3)
        with pytest.raises(TimeoutError):
            city_discovery.wait_for_run(
                "http://gw.test:8000", "j1", "jwt", interval=10.0, deadline=15.0
            )


class TestTasks:
    def test_run_stage_posts_then_polls(self, monkeypatch):
        post = MagicMock(
            return_value=http_response(202, {"run_id": "j2", "status": "running"})
        )
        monkeypatch.setattr(city_discovery.httpx, "post", post)
        monkeypatch.setattr(
            city_discovery,
            "wait_for_run",
            MagicMock(return_value={"id": "j2", "status": "done", "result": {"x": 1}}),
        )
        run = city_discovery.run_stage.fn("collect", {"city": "bergamo"})
        assert run["result"] == {"x": 1}
        call = post.call_args
        assert call.args[0] == "http://gw.test:8000/api/admin/search/discovery/collect"
        assert call.kwargs["json"] == {"city": "bergamo"}
        assert call.kwargs["headers"]["Authorization"] == "Bearer jwt-9"

    def test_run_eval_gets_with_params(self, monkeypatch):
        get = MagicMock(
            return_value=http_response(200, {"lines": ["# bergamo"], "precision": 0.5})
        )
        monkeypatch.setattr(city_discovery.httpx, "get", get)
        result = city_discovery.run_eval.fn("bergamo", 7, True)
        assert result["precision"] == 0.5
        assert (
            get.call_args.args[0]
            == "http://gw.test:8000/api/admin/search/discovery/eval"
        )
        assert get.call_args.kwargs["params"] == {
            "city": "bergamo",
            "days": 7,
            "week": "true",
        }


class TestRenderAndCli:
    RUN = {
        "city_profile": "bergamo",
        "status": "done",
        "result": {
            "sources": 12,
            "posts": 30,
            "new_posts": 9,
            "images": 9,
            "budget": "apify [instagram_posts] done: this run 30 usd $0.070; this month 0.25 of 4.5, left 4.25",
            "extract": {
                "items": 7,
                "pending": 6,
                "duplicates": 1,
                "budget": ["openai ...", "anthropic ..."],
            },
        },
    }

    def test_render_names_the_budget_and_the_counts(self):
        text = city_discovery.render("collect", self.RUN)
        assert text.startswith("# collect — bergamo — done")
        assert "- apify [instagram_posts] done" in text and "- anthropic ..." in text
        assert "| new_posts | 9 |" in text and "| items | 7 |" in text

    def test_render_lists_new_sources_and_probed_sources(self):
        run = {
            "city_profile": "bergamo",
            "status": "budget_stop",
            "error": "serpapi: cap",
            "result": {
                "new_names": ["Druso", "HYPE Club"],
                "sources": [
                    {
                        "name": "Bolgia",
                        "status": "active",
                        "chosen": ["bolgia.official"],
                        "reason": "12 posts/month",
                    }
                ],
            },
        }
        text = city_discovery.render("profile", run)
        assert "new sources: Druso, HYPE Club" in text
        assert "| Bolgia | active | bolgia.official | 12 posts/month |" in text
        assert "error: serpapi: cap" in text

    def test_cli_runs_a_stage_and_prints_the_summary(self, monkeypatch, capsys):
        monkeypatch.setattr(
            city_discovery.run_stage,
            "fn",
            lambda path, body: {**self.RUN, "path": path, "body": body},
        )
        assert city_discovery.main(["collect", "--city", "bergamo", "--cap", "20"]) == 0
        out = capsys.readouterr().out
        assert "# collect — bergamo — done" in out

    def test_cli_discover_passes_the_mode(self, monkeypatch, capsys):
        seen = {}

        def fake(path, body):
            seen.update(path=path, body=body)
            return {"city_profile": "bergamo", "status": "done", "result": {}}

        monkeypatch.setattr(city_discovery.run_stage, "fn", fake)
        city_discovery.main(["discover", "--mode", "intense"])
        assert seen == {
            "path": "discover",
            "body": {"city": "bergamo", "mode": "intense"},
        }

    def test_cli_eval_prints_the_lines(self, monkeypatch, capsys):
        monkeypatch.setattr(
            city_discovery.run_eval,
            "fn",
            lambda city, days, week: {"lines": ["# bergamo", "precision 50%"]},
        )
        assert city_discovery.main(["eval", "--days", "14", "--week"]) == 0
        assert "precision 50%" in capsys.readouterr().out
