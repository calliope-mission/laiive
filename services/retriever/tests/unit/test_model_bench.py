"""The model bench's runner (agent/scripts/evals/model_bench.py): the config, the
plan, the preflight, the budget, the resume and the post. No network, no
pytest subprocess: `run_one` and the catalog are faked."""

import json
from datetime import date
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from agent.scripts.evals import model_bench as mb
from config import settings

TOML = """
[defaults]
repeats = 2

[[model]]
id = "vendor/base"
label = "Base"
roles = ["classifier", "composer"]
baseline = true

[[model]]
id = "vendor/new"
roles = ["composer", "query_builder"]
reasoning = { query_builder = "low", composer = "none" }
"""


@pytest.fixture
def models_file(tmp_path):
    path = tmp_path / "models.toml"
    path.write_text(TOML, encoding="utf-8")
    return path


def test_the_shipped_file_plans_81_runs():
    defaults, models = mb.load_models()
    assert defaults == {"repeats": 3, "data_collection": "deny"}
    assert len(models) == 13
    assert len(mb.plan(models, repeats=defaults["repeats"])) == 81
    baselines = sorted(r for m in models for r in m["baseline"])
    assert baselines == ["classifier", "composer", "query_builder"]  # one each


def test_the_file_reads_one_word_or_a_table_of_reasoning(models_file):
    defaults, (base, new) = mb.load_models(models_file)
    assert defaults["repeats"] == 2 and defaults["data_collection"] == "deny"
    assert base["reasoning"] == {"classifier": "default", "composer": "default"}
    assert base["label"] == "Base" and base["baseline"] == ["classifier", "composer"]
    assert new["label"] == "vendor/new"
    assert new["reasoning"] == {"composer": "none", "query_builder": "low"}


@pytest.mark.parametrize(
    "entry, message",
    [
        ('id = "noslash"\nroles = ["composer"]', "not an OpenRouter slug"),
        ('id = "v/m"\nroles = ["judge"]', "unknown roles"),
    ],
)
def test_a_bad_entry_stops_before_any_call(tmp_path, entry, message):
    path = tmp_path / "models.toml"
    path.write_text(f"[[model]]\n{entry}\n", encoding="utf-8")
    with pytest.raises(SystemExit, match=message):
        mb.load_models(path)


def test_the_plan_runs_role_by_role_and_models_override_the_file(models_file):
    _, models = mb.load_models(models_file)
    planned = mb.plan(models, repeats=2)
    assert [(r, m["id"], n) for r, m, n in planned] == [
        ("classifier", "vendor/base", 1),
        ("classifier", "vendor/base", 2),
        ("query_builder", "vendor/new", 1),
        ("query_builder", "vendor/new", 2),
        ("composer", "vendor/base", 1),
        ("composer", "vendor/base", 2),
        ("composer", "vendor/new", 1),
        ("composer", "vendor/new", 2),
    ]
    only = mb.plan(
        models, roles=["composer"], slugs=["vendor/new", "other/x"], repeats=1
    )
    assert [(r, m["id"]) for r, m, _ in only] == [
        ("composer", "vendor/new"),
        ("composer", "other/x"),
    ]
    assert only[1][1]["reasoning"] == {"composer": "default"}


def entry(**extra):
    return {
        "id": "x",
        "pricing": {"prompt": "0.0000001", "completion": "0.0000005"},
        "supported_parameters": ["response_format", "reasoning", "temperature"],
        "reasoning": {"mandatory": False, "supported_efforts": ["low", "none"]},
        **extra,
    }


def model(slug, role, effort="default"):
    return {"id": slug, "reasoning": {role: effort}}


def test_the_preflight_stops_what_would_fail_and_warns_on_what_is_ignored():
    planned = [
        ("classifier", model("v/gone", "classifier"), 1),
        ("classifier", model("v/old", "classifier"), 1),
        ("composer", model("v/must-think", "composer", "none"), 1),
        ("classifier", model("v/no-json", "classifier"), 1),
        ("composer", model("v/odd-effort", "composer", "medium"), 1),
        ("composer", model("v/cold", "composer"), 1),
        ("composer", model("v/fine", "composer", "low"), 1),
        ("composer", model("v/fine", "composer", "low"), 2),
    ]
    catalog = {
        "v/old": entry(expiration_date="2026-11-01"),
        "v/must-think": entry(
            reasoning={"mandatory": True, "supported_efforts": ["low"]}
        ),
        "v/no-json": entry(supported_parameters=["temperature"]),
        "v/odd-effort": entry(),
        "v/cold": entry(supported_parameters=["response_format"]),
        "v/fine": entry(expiration_date="2027-01-01"),
    }
    errors, warnings = mb.preflight(planned, catalog, today=date(2026, 11, 7))
    assert errors == [
        "v/gone: not on OpenRouter",
        "v/old: expired on 2026-11-01",
        "v/must-think (composer): reasoning is mandatory, it refuses 'none'",
    ]
    assert "v/no-json: no response_format, the classifier asks for JSON" in warnings
    assert any("v/odd-effort" in w and "'medium' is not among" in w for w in warnings)
    assert any("v/cold" in w and "temperature" in w for w in warnings)
    assert "v/fine: expires on 2027-01-01" in warnings
    assert sum("v/fine" in w for w in warnings) == 1  # one pair, two repeats


def test_prices_are_per_million():
    assert mb.price(entry()) == (0.1, 0.5)
    assert mb.price({}) == (None, None)


def test_the_run_sets_only_the_role_under_test(monkeypatch, tmp_path):
    monkeypatch.setenv("COMPOSER_MODEL", "left-over-export")
    monkeypatch.setenv("QUERY_BUILDER_MODEL", "another")
    env = mb.child_env("classifier", "v/m", tmp_path / "j", tmp_path / "c")
    assert env["CLASSIFIER_MODEL"] == "v/m"
    assert "COMPOSER_MODEL" not in env and "QUERY_BUILDER_MODEL" not in env
    assert env["BENCH_JOB"].endswith("j") and env["BENCH_CALLS_FILE"].endswith("c")


def test_the_role_under_test_drops_production_reasoning(tmp_path):
    env = mb.child_env("composer", "v/m", tmp_path / "j", tmp_path / "c")
    assert env["COMPOSER_REASONING"] == ""
    assert "QUERY_BUILDER_REASONING" not in env or env["QUERY_BUILDER_REASONING"]


def test_turns_join_the_composer_only_when_asked():
    assert mb.pytest_args("composer", False) == ["tests/cases/test_composer_cases.py"]
    assert mb.pytest_args("composer", True) == [
        "tests/cases/test_composer_cases.py",
        "tests/cases/test_turn_cases.py",
    ]
    assert mb.pytest_args("query_builder", True)[-2:] == ["-k", "generated_cypher"]


def args(models_file, **extra):
    base = dict(
        config=str(models_file),
        roles="composer",
        models=None,
        repeats=None,
        max_usd=2.0,
        with_turns=False,
        dry_run=False,
        list=False,
        resume=False,
    )
    return SimpleNamespace(**{**base, **extra})


def fake_result(job, cost, partial=False):
    return {
        "role": job["role"],
        "model": job["model"],
        "repeat": job["repeat"],
        "passed": 3,
        "failed": 0,
        "xfailed": 0,
        "calls": 3,
        "errors": 0,
        "latency_p50_ms": 500,
        "ttft_p50_ms": 200,
        "cost_usd": cost,
        "partial": partial,
        "stopped": None,
    }


@pytest.fixture
def offline(monkeypatch):
    catalog = {"vendor/base": entry(), "vendor/new": entry()}
    monkeypatch.setattr(mb, "fetch_catalog", lambda: catalog)
    monkeypatch.setattr(settings, "openrouter_api_key", "or-key")


def test_the_budget_stops_the_bench_and_passes_what_is_left(
    models_file, tmp_path, offline
):
    jobs = []

    def run_one(job, out, with_turns):
        jobs.append(job)
        return fake_result(job, 0.1), 0.1

    with patch.object(mb, "run_one", side_effect=run_one):
        assert mb.run(args(models_file, max_usd=0.25), out_dir=tmp_path) == 0
    # 4 composer runs planned; the third starts with $0.05 left, the fourth never.
    assert [j["budget_usd"] for j in jobs] == pytest.approx([0.25, 0.15, 0.05])
    assert jobs[0]["data_collection"] == "deny"
    assert jobs[0]["price_in"] == 0.1


def test_a_partial_run_stops_the_bench(models_file, tmp_path, offline):
    calls = []

    def run_one(job, out, with_turns):
        calls.append(job)
        return fake_result(job, 0.3, partial=True), 0.3

    with patch.object(mb, "run_one", side_effect=run_one):
        mb.run(args(models_file), out_dir=tmp_path)
    assert len(calls) == 1


def test_resume_skips_the_runs_already_done(models_file, tmp_path, offline):
    old = tmp_path / "20261107T100000Z"
    old.mkdir()
    for repeat, partial in [(1, False), (2, True)]:
        name = mb.base_name("composer", "vendor/base", repeat)
        (old / f"{name}.json").write_text(json.dumps({"partial": partial}))
    ran = []

    def run_one(job, out, with_turns):
        ran.append((job["model"], job["repeat"], out.name))
        return fake_result(job, 0.01), 0.01

    with patch.object(mb, "run_one", side_effect=run_one):
        mb.run(args(models_file, resume=True), out_dir=tmp_path)
    assert ran == [
        ("vendor/base", 2, "20261107T100000Z"),
        ("vendor/new", 1, "20261107T100000Z"),
        ("vendor/new", 2, "20261107T100000Z"),
    ]


def test_the_preflight_blocks_a_run_without_the_key(
    models_file, tmp_path, offline, capsys
):
    with (
        patch.object(settings, "openrouter_api_key", ""),
        patch.object(mb, "run_one") as run_one,
    ):
        assert mb.run(args(models_file), out_dir=tmp_path) == 1
        assert mb.run(args(models_file, dry_run=True), out_dir=tmp_path) == 0
    assert not run_one.called
    out = capsys.readouterr().out
    assert "plan: 4 pytest runs" in out
    assert "OPENROUTER_API_KEY" in out
    assert "or-key" not in out


def test_a_run_that_left_no_result_is_costed_from_its_call_log(tmp_path):
    log = tmp_path / "x.calls.jsonl"
    log.write_text('{"usd": 0.002}\n{"usd": null}\n{"usd": 0.001}\n', encoding="utf-8")
    assert mb.logged_cost(log) == pytest.approx(0.003)
    assert mb.logged_cost(tmp_path / "missing") == 0.0


def test_the_post_sends_the_columns_and_skips_duplicates(tmp_path, capsys):
    bench = tmp_path / "20261107T100000Z"
    bench.mkdir()
    result = {column: None for column in mb.COLUMNS}
    result.update(
        role="composer",
        model="v/m",
        repeat=1,
        cost_usd=0.01,
        partial=False,
        call_log=[{"raw": "call"}],
        stopped=None,
    )
    (bench / "composer__v_m__r1.json").write_text(json.dumps(result))
    (bench / "composer__v_m__r1.job").write_text("{}")

    with patch.object(mb.eval_runs, "post") as post:
        mb.post(SimpleNamespace(dir=None, dry_run=True), out_dir=tmp_path)
        assert not post.called
        mb.post(SimpleNamespace(dir=None, dry_run=False), out_dir=tmp_path)
    (rows,), kwargs = post.call_args
    assert list(rows[0]) == mb.COLUMNS
    assert kwargs == {
        "table": "model_bench_runs",
        "on_conflict": "bench,role,model,repeat",
    }
    assert "composer v/m r1: $0.0100" in capsys.readouterr().out
