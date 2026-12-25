"""Prefect flows are thin HTTP clients — tests exercise the plain functions
(`task.fn`, the pure renderer) with httpx mocked; no Prefect runtime, no
network. The flow bodies themselves are wiring and run live in 5b's verify."""

from unittest.mock import MagicMock

import pytest

from flows import auth, backfill, city_sweep, polling, serve


@pytest.fixture(autouse=True)
def env(monkeypatch):
    monkeypatch.setenv("GATEWAY_URL", "http://gw.test:8000/")
    monkeypatch.setenv("SUPABASE_URL", "https://supa.test")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "pk-test")
    monkeypatch.setenv("SUPABASE_ADMIN_EMAIL", "bot@test")
    monkeypatch.setenv("SUPABASE_ADMIN_PASSWORD", "pw")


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


class TestAuth:
    def test_env_beats_prefect(self):
        # env is set by the fixture — no Prefect API involved at all
        assert auth.gateway_url() == "http://gw.test:8000"

    def test_password_grant(self, monkeypatch):
        post = MagicMock(return_value=http_response(payload={"access_token": "jwt-1"}))
        monkeypatch.setattr(auth.httpx, "post", post)
        assert auth.get_admin_jwt() == "jwt-1"
        call = post.call_args
        assert call.args[0] == "https://supa.test/auth/v1/token"
        assert call.kwargs["params"] == {"grant_type": "password"}
        assert call.kwargs["headers"]["apikey"] == "pk-test"  # pragma: allowlist secret
        assert call.kwargs["json"] == {
            "email": "bot@test",
            "password": "pw",  # pragma: allowlist secret
        }

    def test_grant_without_token_raises(self, monkeypatch):
        monkeypatch.setattr(
            auth.httpx, "post", MagicMock(return_value=http_response(payload={}))
        )
        with pytest.raises(RuntimeError, match="no access_token"):
            auth.get_admin_jwt()


class TestSweepTask:
    def test_posts_then_polls_the_report(self, monkeypatch):
        monkeypatch.setattr(city_sweep, "get_admin_jwt", lambda: "jwt-2")
        post = MagicMock(
            return_value=http_response(
                202, payload={"report_id": "r1", "city": "Madrid", "status": "running"}
            )
        )
        monkeypatch.setattr(city_sweep.httpx, "post", post)
        poll = MagicMock(
            return_value={
                "id": "r1",
                "city": "Madrid",
                "status": "dry_run",
                "stats": {"candidates": 2},
                "candidates": [{"dedup_status": "new"}, {"dedup_status": "exists"}],
            }
        )
        monkeypatch.setattr(city_sweep, "wait_for_report", poll)

        result = city_sweep.sweep_city.fn("Madrid", max_pages=3)

        assert result["report_id"] == "r1"
        assert result["stats"] == {"candidates": 2}
        assert len(result["candidates"]) == 2
        call = post.call_args
        assert call.args[0] == "http://gw.test:8000/api/admin/search/sweep"
        assert call.kwargs["json"] == {"city": "Madrid", "max_pages": 3}
        assert call.kwargs["headers"]["Authorization"] == "Bearer jwt-2"
        assert poll.call_args.args == ("http://gw.test:8000", "r1", "jwt-2")

    def test_max_pages_omitted_when_none(self, monkeypatch):
        monkeypatch.setattr(city_sweep, "get_admin_jwt", lambda: "jwt")
        post = MagicMock(return_value=http_response(202, payload={"report_id": "r"}))
        monkeypatch.setattr(city_sweep.httpx, "post", post)
        monkeypatch.setattr(city_sweep, "wait_for_report", MagicMock(return_value={}))
        city_sweep.sweep_city.fn("Berlin")
        assert post.call_args.kwargs["json"] == {"city": "Berlin"}

    def test_gateway_error_raises(self, monkeypatch):
        import httpx

        monkeypatch.setattr(city_sweep, "get_admin_jwt", lambda: "jwt")
        monkeypatch.setattr(
            city_sweep.httpx, "post", MagicMock(return_value=http_response(503))
        )
        with pytest.raises(httpx.HTTPStatusError):
            city_sweep.sweep_city.fn("Madrid")


class TestRenderReport:
    def test_new_candidates_tabled_others_counted(self):
        results = [
            {
                "city": "Barcelona",
                "report_id": "r-abc",
                "stats": {
                    "pages_searched": 4,
                    "pages_with_events": 2,
                    "drafts_extracted": 10,
                    "skipped_past": 3,
                    "candidates": 7,
                    "new": 1,
                    "exists": 5,
                    "similar": 1,
                },
                "candidates": [
                    {
                        "dedup_status": "new",
                        "missing": ["price_min"],
                        "draft": {
                            "name": "Rock Fest",
                            "start_at": "2026-09-01T20:00:00",
                            "venue": "Poble Espanyol",
                        },
                    },
                    {"dedup_status": "exists", "draft": {"name": "Old One"}},
                ],
            }
        ]
        md = city_sweep.render_report(results, {})
        assert "## Barcelona — report `r-abc`" in md
        assert "new 1, exists 5, similar 1" in md
        assert "| Rock Fest | 2026-09-01T20:00:00 | Poble Espanyol | price_min |" in md
        assert "Old One" not in md  # only "new" rows need review
        assert "reports/r-abc/approve" in md
        assert "Failed cities" not in md

    def test_failures_listed(self):
        md = city_sweep.render_report([], {"Madrid": "503 Service Unavailable"})
        assert "## Failed cities" in md
        assert "**Madrid**: 503" in md


class TestProvinceCoverage:
    """The province lists are coverage data, not code — a duplicate or a
    stray-whitespace town is a silently wasted sweep, so it is worth a guard."""

    @pytest.mark.parametrize(
        ("province", "capital"),
        [
            (city_sweep.BERGAMO_PROVINCE, "Bergamo"),
            (city_sweep.TORINO_PROVINCE, "Torino"),
            (city_sweep.MARSEILLE, "Marseille"),
            (city_sweep.SAN_FRANCISCO, "San Francisco"),
            (city_sweep.LONDON, "London"),
            (city_sweep.GIRONA, "Girona"),
            (city_sweep.MADRID, "Madrid"),
            (city_sweep.BARCELONA, "Barcelona"),
            (city_sweep.MILANO, "Milano"),
            (city_sweep.LISBOA, "Lisboa"),
            (city_sweep.PORTO, "Porto"),
        ],
    )
    def test_list_is_clean_and_led_by_its_capital(self, province, capital):
        assert province, "an empty province list would schedule a sweep of nothing"
        assert province[0] == capital
        assert len(set(province)) == len(province), "a duplicate town sweeps twice"
        assert all(town == town.strip() and town for town in province)

    @pytest.mark.parametrize(
        ("towns", "language"),
        [
            (city_sweep.MARSEILLE, "fr"),
            (city_sweep.SAN_FRANCISCO, "en"),
            (city_sweep.LONDON, "en"),
            (city_sweep.GIRONA, "ca"),
            (city_sweep.MADRID, "es"),
            (city_sweep.BARCELONA, "es"),
            (city_sweep.LISBOA, "pt"),
            (city_sweep.PORTO, "pt"),
        ],
    )
    def test_a_foreign_list_is_swept_in_its_language(self, towns, language):
        """The phrasings come from sweep.FOREIGN_CITIES; a town on one of
        these lists that is not in there would be swept in Italian."""
        from agent.sweep import FOREIGN_CITIES

        for town in towns:
            assert FOREIGN_CITIES[town][1] == language

    def test_the_calendar_sweeps_each_default_town_once(self):
        """DEFAULT_CITIES is what a bare city_sweep() run uses, serve.py's
        table is the calendar. From 2026-11-12 to 2026-12-13 the calendar held
        one list and the default four, so an ad-hoc run swept towns the owner
        had taken off, and nothing here said so. Sorted lists, not sets: a town
        on two lists would be swept twice a week."""
        scheduled = [town for _, towns, _, _ in serve.WEEKLY_SWEEPS for town in towns]
        assert sorted(scheduled) == sorted(city_sweep.DEFAULT_CITIES)
        assert len(set(scheduled)) == len(scheduled)

    def test_no_two_sweeps_share_a_name_or_a_slot(self):
        """Two schedules of one name are one schedule to Prefect, and two
        sweeps in one hour stack Tavily, OpenAI and the search container."""
        names = [name for name, _, _, _ in serve.WEEKLY_SWEEPS]
        slots = [(day, hour) for _, _, day, hour in serve.WEEKLY_SWEEPS]
        assert len(set(names)) == len(names)
        assert len(set(slots)) == len(slots)
        assert all(0 <= day <= 6 and 0 <= hour <= 23 for day, hour in slots)

    def test_the_calendar_fits_prefect_clouds_free_plan(self):
        """Twelve deployments were asked of a plan that holds five, and
        `serve()` stopped at the second: nothing ran (2026-12-24)."""
        deployments = serve.deployments()
        assert len(deployments) <= serve.DEPLOYMENT_LIMIT
        names = [deployment.name for deployment in deployments]
        assert len(set(names)) == len(names)

    def test_every_sweep_is_a_schedule_of_the_one_deployment(self):
        """Each line of the table is one schedule carrying its own towns, at
        its own hour: a schedule without them would sweep every city."""
        (weekly,) = [d for d in serve.deployments() if d.name == "weekly"]
        assert [
            (s.slug, s.parameters["cities"], s.schedule.cron, s.schedule.timezone)
            for s in weekly.schedules
        ] == [
            (name, towns, f"0 {hour} * * {day}", "Europe/Madrid")
            for name, towns, day, hour in serve.WEEKLY_SWEEPS
        ]

    def test_the_swept_cities_carry_no_province_suffix(self):
        """ "Ponteranica, BG" is a second City node holding events the plain
        name never returns. The writer strips the suffix now; the sweep must
        not be asking for it in the first place."""
        from laiive_shared.normalize import clean_city_name

        for town in city_sweep.DEFAULT_CITIES:
            assert clean_city_name(town) == town


class TestBackfillTask:
    def test_posts_then_polls_for_stats(self, monkeypatch):
        monkeypatch.setattr(backfill, "get_admin_jwt", lambda: "jwt-3")
        post = MagicMock(return_value=http_response(202, payload={"report_id": "r9"}))
        monkeypatch.setattr(backfill.httpx, "post", post)
        poll = MagicMock(
            return_value={"id": "r9", "status": "done", "stats": {"embedded": 4}}
        )
        monkeypatch.setattr(backfill, "wait_for_report", poll)

        result = backfill.run_backfill.fn(50)

        assert result == {"embedded": 4}
        call = post.call_args
        assert call.args[0] == "http://gw.test:8000/api/admin/search/backfill"
        assert call.kwargs["json"] == {"max_venues": 50}
        assert call.kwargs["headers"]["Authorization"] == "Bearer jwt-3"
        assert poll.call_args.kwargs["deadline"] == backfill.BACKFILL_DEADLINE


class TestWaitForReport:
    def _get_sequence(self, monkeypatch, payloads):
        responses = [http_response(payload=p) for p in payloads]
        get = MagicMock(side_effect=responses)
        monkeypatch.setattr(polling.httpx, "get", get)
        monkeypatch.setattr(polling.time, "sleep", MagicMock())
        return get

    def test_polls_until_terminal(self, monkeypatch):
        get = self._get_sequence(
            monkeypatch,
            [
                {"id": "r1", "status": "running"},
                {"id": "r1", "status": "running"},
                {"id": "r1", "status": "dry_run", "candidates": []},
            ],
        )
        report = polling.wait_for_report("http://gw.test:8000", "r1", "jwt")
        assert report["status"] == "dry_run"
        assert get.call_count == 3
        assert (
            get.call_args.args[0] == "http://gw.test:8000/api/admin/search/reports/r1"
        )

    def test_failed_report_raises_with_error(self, monkeypatch):
        self._get_sequence(
            monkeypatch, [{"id": "r1", "status": "failed", "error": "tavily down"}]
        )
        with pytest.raises(RuntimeError, match="tavily down"):
            polling.wait_for_report("http://gw.test:8000", "r1", "jwt")

    def test_deadline_raises(self, monkeypatch):
        self._get_sequence(monkeypatch, [{"id": "r1", "status": "running"}] * 3)
        with pytest.raises(TimeoutError, match="still 'running'"):
            polling.wait_for_report(
                "http://gw.test:8000", "r1", "jwt", interval=10.0, deadline=15.0
            )
