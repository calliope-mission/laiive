"""tests/support/eval_collector.py and agent/scripts/evals/eval_runs.py: a run becomes one row per
suite, the worse of two verdicts on a case stands, and the post is the plain
PostgREST insert with `_http` as the seam."""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from agent.scripts.evals import eval_runs as script
from config import settings
from tests.support import eval_collector


def _report(
    when="call", passed=False, failed=False, skipped=False, xfail=None, duration=0.5
):
    report = SimpleNamespace(
        when=when, passed=passed, failed=failed, skipped=skipped, duration=duration
    )
    if xfail is not None:
        report.wasxfail = xfail
    return report


def _item(nodeid, case=None):
    callspec = SimpleNamespace(params={"case": case}) if case is not None else None
    return SimpleNamespace(nodeid=nodeid, callspec=callspec)


def test_a_nodeid_names_its_suite_and_case():
    assert (
        eval_collector.suite_of(
            "tests/cases/test_classifier_cases.py::test_classifier_case[jazz]"
        )
        == "classifier"
    )
    assert (
        eval_collector.suite_of(
            "tests/cases/test_eval_cases.py::test_injection_case[drop]"
        )
        == "safety"
    )
    assert (
        eval_collector.suite_of(
            "tests/cases/test_eval_cases.py::test_generated_cypher_returns_the_right_events[q1]"
        )
        == "query_generation"
    )
    assert (
        eval_collector.suite_of(
            "tests/cases/test_resolver_cases.py::test_a_misspelled_city_and_artist"
        )
        == "resolver"
    )
    assert (
        eval_collector.suite_of(
            "tests/cases/test_turn_cases.py::test_turn_case[named-event]"
        )
        == "turns"
    )
    assert (
        eval_collector.suite_of(
            "tests/cases/test_turn_cases.py::test_the_corpus_is_well_formed"
        )
        is None
    )
    # The corpus-shape tests are not cases.
    assert (
        eval_collector.suite_of(
            "tests/cases/test_classifier_cases.py::test_every_case_asserts_something"
        )
        is None
    )
    assert eval_collector.suite_of("tests/unit/test_router.py::test_x") is None
    assert (
        eval_collector.case_id("tests/x.py::test_case[jazz-near-me]") == "jazz-near-me"
    )
    assert eval_collector.case_id("tests/x.py::test_plain") == "test_plain"


def test_outcomes_read_pass_fail_xfail_and_skip():
    assert eval_collector.outcome_of(_report(passed=True)) == "passed"
    assert eval_collector.outcome_of(_report(failed=True)) == "failed"
    assert (
        eval_collector.outcome_of(_report(skipped=True, xfail="known gap")) == "xfailed"
    )
    assert (
        eval_collector.outcome_of(_report(passed=True, xfail="known gap")) == "xpassed"
    )
    assert eval_collector.outcome_of(_report(when="setup", skipped=True)) == "skipped"
    assert eval_collector.outcome_of(_report(when="setup", failed=True)) == "failed"
    assert eval_collector.outcome_of(_report(when="setup", passed=True)) is None
    assert eval_collector.outcome_of(_report(when="teardown", passed=True)) is None


def test_the_collector_keeps_the_worse_verdict_and_tags_the_case():
    collector = eval_collector.Collector()
    multi = {
        "history": [{"role": "user", "content": "jazz"}],
        "expect": {"clarification": "any"},
        "request_id": "r1",
    }
    collector.record(
        _item("tests/cases/test_classifier_cases.py::test_classifier_case[a]", multi),
        _report(passed=True),
    )
    collector.record(
        _item(
            "tests/cases/test_eval_cases.py::test_generated_cypher_avoids_forbidden_shapes[q]",
            {},
        ),
        _report(passed=True),
    )
    collector.record(
        _item(
            "tests/cases/test_eval_cases.py::test_generated_cypher_returns_the_right_events[q]",
            {},
        ),
        _report(failed=True),
    )
    collector.record(
        _item(
            "tests/cases/test_classifier_cases.py::test_every_case_asserts_something"
        ),
        _report(passed=True),
    )
    collector.record(
        _item("tests/cases/test_classifier_cases.py::test_classifier_case[gap]", {}),
        _report(skipped=True, xfail="x"),
    )
    collector.record(
        _item(
            "tests/cases/test_retrieval_cases.py::test_recall_case[r1]",
            {"leg": "nearby"},
        ),
        _report(passed=True),
    )

    with (
        patch.object(eval_collector, "git_sha", return_value="abc1234"),
        patch.object(
            eval_collector,
            "suite_versions",
            return_value={"classifier": {"prompt_version": "v14", "model": "mini"}},
        ),
    ):
        rows = collector.rows()

    assert [row["suite"] for row in rows] == [
        "classifier",
        "query_generation",
        "retrieval",
    ]
    classifier, query_gen, retrieval = rows
    assert retrieval["cases"] == [
        {"id": "r1", "outcome": "passed", "tags": ["leg:nearby"], "ms": 500}
    ]
    assert (
        classifier["passed"] == 1
        and classifier["xfailed"] == 1
        and classifier["failed"] == 0
    )
    assert classifier["prompt_version"] == "v14" and classifier["model"] == "mini"
    assert classifier["git_sha"] == "abc1234"
    assert classifier["cases"][0] == {
        "id": "a",
        "outcome": "passed",
        "tags": ["multi_turn", "clarification", "user"],
        "ms": 500,
    }
    assert classifier["duration_ms"] == 1000
    assert all(row["experiment_id"] == collector.run_id for row in rows)
    # Three of the nine suites ran: a point, not a whole run.
    assert collector.partial(interrupted=False)
    # Two tests on one case: the worse verdict, both bodies' time.
    assert query_gen["failed"] == 1 and query_gen["cases"] == [
        {"id": "q", "outcome": "failed", "tags": [], "ms": 1000}
    ]
    assert query_gen["prompt_version"] is None


def test_the_run_is_written_as_json_and_the_script_finds_the_newest(tmp_path):
    first = eval_collector.write([{"suite": "a"}], tmp_path)
    second = tmp_path / "99991231T000000Z.json"
    second.write_text('[{"suite": "b"}]', encoding="utf-8")
    assert first.exists() and first.suffix == ".json"
    assert script.newest(tmp_path) == second
    assert script.newest(tmp_path / "missing") is None


ROWS = [
    {
        "suite": "classifier",
        "passed": 105,
        "failed": 1,
        "xfailed": 2,
        "skipped": 0,
        "prompt_version": "v14",
        "model": "mini",
    },
    {
        "suite": "retrieval",
        "passed": 29,
        "failed": 0,
        "xfailed": 0,
        "skipped": 0,
        "prompt_version": None,
        "model": None,
    },
]


def test_the_summary_reads_one_line_per_suite():
    lines = script.summary(ROWS).splitlines()
    assert (
        lines[0]
        == "classifier: 105 passed, 1 failed, 2 known gaps, 0 skipped (v14, mini)"
    )
    assert lines[1] == "retrieval: 29 passed, 0 failed, 0 known gaps, 0 skipped (-, -)"


def test_the_post_is_the_plain_insert_and_a_refusal_exits(tmp_path):
    with (
        patch.object(settings, "supabase_url", "https://sb.test"),
        patch.object(settings, "supabase_service_role_key", "sk"),
        patch.object(script, "_http") as http,
    ):
        http.post.return_value = MagicMock(status_code=201)
        script.post(ROWS)
        (url,), kwargs = http.post.call_args
        assert url == "https://sb.test/rest/v1/eval_runs"
        assert kwargs["headers"]["Authorization"] == "Bearer sk"
        assert kwargs["json"] == ROWS

        http.post.return_value = MagicMock(status_code=400, text="bad column")
        with pytest.raises(SystemExit, match="400"):
            script.post(ROWS)

    with patch.object(settings, "supabase_url", ""):
        with pytest.raises(SystemExit, match="SUPABASE_URL"):
            script.post(ROWS)


def test_a_post_with_a_unique_key_skips_the_rows_already_stored():
    with (
        patch.object(settings, "supabase_url", "https://sb.test/"),
        patch.object(settings, "supabase_service_role_key", "sk"),
        patch.object(script, "_http") as http,
    ):
        http.post.return_value = MagicMock(status_code=201)
        script.post(ROWS, table="model_bench_runs", on_conflict="bench,role")
        (url,), kwargs = http.post.call_args
    assert url == "https://sb.test/rest/v1/model_bench_runs?on_conflict=bench,role"
    assert kwargs["headers"]["Prefer"] == "return=minimal,resolution=ignore-duplicates"


def test_a_dry_run_prints_and_posts_nothing(tmp_path, capsys):
    path = eval_collector.write(ROWS, tmp_path)
    with patch.object(script, "post") as post:
        script.main(["--file", str(path), "--dry-run"])
    assert not post.called
    assert "classifier: 105 passed" in capsys.readouterr().out
    with patch.object(script, "newest", return_value=None):
        with pytest.raises(SystemExit, match="no run file"):
            script.main(["--dry-run"])


def test_a_run_is_partial_when_it_stopped_or_missed_a_suite():
    collector = eval_collector.Collector()
    for suite in {suite for _, _, suite in eval_collector.SUITES}:
        collector.cases[suite] = {"a": {"outcome": "passed", "tags": []}}
    assert not collector.partial(interrupted=False)
    assert collector.partial(interrupted=True)
    del collector.cases["turns"]
    assert collector.partial(interrupted=False)


def test_the_parent_is_posted_before_its_suites_and_a_refusal_keeps_both_files(
    tmp_path, capsys
):
    stamp = "20261110T123453Z"
    rows = [{**row, "experiment_id": stamp} for row in ROWS]
    path = eval_collector.write(rows, tmp_path, stamp=stamp)
    parent = eval_collector.write(
        {"id": stamp, "label": "smoke", "setup_hash": "f" * 64, "dirty": True},
        tmp_path,
        stamp=f"{stamp}.experiment",
    )
    assert parent.name == f"{stamp}.experiment.json"
    assert script.newest(tmp_path) == path, "the parent is never taken for a run file"

    with (
        patch.object(script, "stored", return_value=False),
        patch.object(script, "post") as post,
    ):
        script.main(["--file", str(path)])
    (first, second) = post.call_args_list
    assert first.args[0][0]["id"] == stamp
    assert first.kwargs == {"table": "experiment_runs", "on_conflict": "id"}
    assert second.args[0] == rows and not second.kwargs
    assert f"experiment {stamp} (smoke): setup ffffffffffff, dirty tree" in (
        capsys.readouterr().out
    )

    with (
        patch.object(script, "stored", return_value=False),
        patch.object(script, "post", side_effect=SystemExit("400")) as post,
    ):
        with pytest.raises(SystemExit):
            script.main(["--file", str(path)])
    assert post.call_count == 1, "the suites wait for their parent"
    assert path.exists() and parent.exists()


def test_a_run_already_stored_is_not_posted_again(tmp_path, capsys):
    """2026-12-22: pytest crashed on import, and `make evals` posted the newest
    file, a run from November, a second time."""
    stamp = "20261117T095859Z"
    path = eval_collector.write(ROWS, tmp_path, stamp=stamp)
    eval_collector.write(
        {"id": stamp, "setup_hash": "f" * 64}, tmp_path, stamp=f"{stamp}.experiment"
    )
    with (
        patch.object(settings, "supabase_url", "https://sb.test/"),
        patch.object(settings, "supabase_service_role_key", "sk"),
        patch.object(script, "_http") as http,
    ):
        http.get.return_value = MagicMock(status_code=200, json=lambda: [{"id": 1}])
        with pytest.raises(SystemExit, match="nothing posted"):
            script.main(["--file", str(path)])
        assert not http.post.called
        assert "classifier" not in capsys.readouterr().out, "no old summary shown"
        (url,), kwargs = http.get.call_args
        assert url == "https://sb.test/rest/v1/eval_runs"
        assert kwargs["params"]["experiment_id"] == f"eq.{stamp}"

        http.get.return_value = MagicMock(status_code=200, json=lambda: [])
        http.post.return_value = MagicMock(status_code=201)
        script.main(["--file", str(path)])
        assert http.post.call_count == 2, "the parent and its suites"

        http.get.return_value = MagicMock(status_code=500, text="down")
        with pytest.raises(SystemExit, match="read failed"):
            script.main(["--file", str(path)])
        assert http.post.call_count == 2


def test_an_eval_run_is_traced_only_into_a_phoenix_that_answers(capsys):
    """Down: no tracer, one line, so the run neither changes nor waits on the
    exporter. Up: the laiive-evals project, through the services' own setup,
    with the case stamper added."""
    collector = eval_collector.Collector()
    with (
        patch("laiive_shared.setup_tracing", return_value=True) as setup,
        patch("opentelemetry.trace.get_tracer_provider") as provider,
    ):
        assert eval_collector.trace(collector, "http://127.0.0.1:9") is False
        assert not setup.called
        assert "untraced" in capsys.readouterr().out
        with patch("httpx.get"):
            assert eval_collector.trace(
                collector, "http://localhost:6006/v1/traces", "k"
            )
    setup.assert_called_once_with(
        "evals", enabled=True, endpoint="http://localhost:6006/v1/traces", api_key="k"
    )
    (stamper,), kwargs = provider.return_value.add_span_processor.call_args
    assert isinstance(stamper, eval_collector.CaseSpans)
    # Phoenix drops its exporter for the new processor unless told not to.
    assert kwargs == {"replace_default_processor": False}
    assert collector.phoenix == "http://localhost:6006"


def _spans(collector):
    from opentelemetry.sdk.trace import TracerProvider

    provider = TracerProvider()
    provider.add_span_processor(eval_collector.CaseSpans(collector))
    return provider.get_tracer("eval-test")


def test_a_case_stamps_its_root_spans_and_keeps_their_trace_ids():
    """T2: a root span started inside a case carries suite, case and run; the
    turns of a multi-turn case share one session; the ids land on the row,
    the detector's included. Children, and spans outside any case (a
    fixture's), are left alone."""
    collector = eval_collector.Collector()
    tracer = _spans(collector)
    two_turns = _item(
        "tests/cases/test_turn_cases.py::test_turn_case[and-in-bergamo]",
        {"turns": ["rock in Torino", "and in Bergamo?"]},
    )
    one_ask = _item(
        "tests/cases/test_classifier_cases.py::test_classifier_case[jazz]", {}
    )

    with tracer.start_as_current_span("fixture") as outside:
        pass
    collector.start(two_turns)
    with tracer.start_as_current_span("turn") as first:
        with tracer.start_as_current_span("classify") as child:
            pass
    with tracer.start_as_current_span("turn") as second:
        pass
    with tracer.start_as_current_span("ChatCompletion") as detector:
        pass
    collector.start(one_ask)
    with tracer.start_as_current_span("classify") as alone:
        pass
    collector.current = None
    collector.record(two_turns, _report(passed=True))
    collector.record(one_ask, _report(failed=True))

    run = collector.run_id
    assert dict(first.attributes) == {
        "laiive.eval.suite": "turns",
        "laiive.eval.case_id": "and-in-bergamo",
        "laiive.eval.run_id": run,
        "session.id": f"eval-{run}-and-in-bergamo",
    }
    assert second.attributes["session.id"] == f"eval-{run}-and-in-bergamo"
    # The test's own detector call: the case's, but not a turn of its session.
    assert detector.attributes["laiive.eval.case_id"] == "and-in-bergamo"
    assert "session.id" not in detector.attributes
    assert "session.id" not in alone.attributes
    assert alone.attributes["laiive.eval.case_id"] == "jazz"
    assert not child.attributes and not outside.attributes

    rows = {row["suite"]: row for row in collector.rows()}
    [turn] = rows["turns"]["cases"]
    assert turn["trace_ids"] == [
        format(span.context.trace_id, "032x") for span in (first, second, detector)
    ]
    assert eval_collector.red_traces(list(rows.values()), "http://localhost:6006") == [
        "classifier jazz: http://localhost:6006/redirects/traces/"
        + format(alone.context.trace_id, "032x")
    ]


def test_an_untraced_case_row_has_no_trace_ids_and_prints_nothing():
    collector = eval_collector.Collector()
    item = _item("tests/cases/test_classifier_cases.py::test_classifier_case[jazz]", {})
    collector.record(item, _report(failed=True))
    rows = collector.rows()
    # Time is always there; calls, tokens and dollars only when spans were seen.
    assert rows[0]["cases"] == [
        {"id": "jazz", "outcome": "failed", "tags": [], "ms": 500}
    ]
    assert eval_collector.red_traces(rows, "") == []
    assert script.summary(rows).splitlines()[1] == (
        "run: no model calls counted (untraced: was Phoenix up?)"
    )


def _call(tracer, model, **tokens):
    """One model call's span, the way the OpenInference instrumentors leave it."""
    with tracer.start_as_current_span("llm") as span:
        span.set_attribute("llm.model_name", model)
        for name, count in tokens.items():
            span.set_attribute(eval_collector.TOKENS[name], count)


def test_a_case_adds_up_its_calls_tokens_and_dollars():
    """E4: every model call in a case's traces, child or root, at PRICES; the
    language detector apart as harness; a model with no price counts its
    tokens and not its dollars; a fixture's call and a span with no tokens
    count for nothing."""
    collector = eval_collector.Collector()
    tracer = _spans(collector)
    turn = _item("tests/cases/test_turn_cases.py::test_turn_case[jazz]", {})
    unknown = _item(
        "tests/cases/test_classifier_cases.py::test_classifier_case[odd]", {}
    )

    _call(tracer, "claude-haiku-5-5", prompt=999, completion=99)  # a fixture's
    collector.start(turn)
    with tracer.start_as_current_span("turn"):
        _call(tracer, "claude-haiku-5-5", prompt=3800, completion=100)
        with tracer.start_as_current_span("execute"):
            pass
        _call(
            tracer, "gpt-6.1-terra", prompt=700, completion=20, reasoning=5, cached=100
        )
        _call(tracer, "mystery-model", prompt=10, completion=2)
        # The composer on the detector's own model: still the case's call.
        _call(tracer, eval_collector.DETECTOR, prompt=1000, completion=40)

    class Detector:
        """An OpenAI client whose call leaves a span, as the traced one does."""

        def __init__(self):
            self.chat = self.completions = self

        def create(self, **_):
            _call(tracer, eval_collector.DETECTOR, prompt=280, completion=1)
            message = SimpleNamespace(content="en")
            return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    assert eval_collector.reply_language(Detector(), "Two jazz nights.") == "en"
    collector.start(unknown)
    _call(tracer, "mystery-model", prompt=50, completion=5)
    collector.current = None
    collector.record(turn, _report(passed=True))
    collector.record(unknown, _report(passed=True))

    rows = {row["suite"]: row for row in collector.rows()}
    [case] = rows["turns"]["cases"]
    assert case["calls"] == 4
    assert case["tokens"] == {
        "prompt": 5510,
        "completion": 162,
        "reasoning": 5,
        "cached": 100,
    }
    # Haiku 3800 x $0.10 + 100 x $0.50, Terra 700 x $1 + 20 x $5, Luna
    # 1000 x $0.10 + 40 x $0.50, per million.
    assert case["usd"] == 0.00135
    assert case["uncosted_calls"] == 1
    # The detector: 280 x $0.10 + 1 x $0.50 per million.
    assert case["harness"] == {"calls": 1, "usd": 0.000029}
    [odd] = rows["classifier"]["cases"]
    assert odd["calls"] == 1 and odd["usd"] is None and odd["uncosted_calls"] == 1
    assert "harness" not in odd

    lines = script.summary(list(rows.values())).splitlines()
    assert lines[1].startswith("turns: 1 passed") and lines[1].endswith(
        ") | 4 calls, 5,510 in / 162 out, $0.0014, uncosted calls: 1, "
        "+$0.0000 harness, 0.5 s"
    )
    assert lines[2] == (
        "run: 5 calls, 5,560 in / 167 out, $0.0014, uncosted calls: 2, "
        "+$0.0000 harness, 1.0 s"
    )


def test_a_run_file_from_before_e4_reads_as_it_did():
    old = [{**ROWS[0], "cases": [{"id": "a", "outcome": "passed", "tags": []}]}]
    assert script.summary(old) == (
        "classifier: 105 passed, 1 failed, 2 known gaps, 0 skipped (v14, mini)"
    )
