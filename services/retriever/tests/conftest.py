"""Test environment setup.

The root .env carries a real INTERNAL_API_KEY, and the internal-auth middleware
installs at import time of agent.api — so it must be blanked *before* any test
module imports the app, or every request 403s. Process env beats env_file in
pydantic-settings. Enforcement itself is covered in shared's
test_internal_auth.py.
"""

import os

os.environ["INTERNAL_API_KEY"] = ""
# Same trap: a real SUPABASE_URL in the root .env would make every endpoint
# test fire a live eval_records insert. Empty URL no-ops the write.
os.environ["SUPABASE_URL"] = ""
os.environ["SUPABASE_SERVICE_ROLE_KEY"] = ""
# Same trap once more: a dev box with PHOENIX_ENABLED=true in the root .env
# would instrument the openai module for the whole suite and ship test spans to
# whatever collector is configured, mixed in with real turns.
os.environ["PHOENIX_ENABLED"] = "false"


# ── the frozen graph (evals: retrieval + cypher) ─────────────────────────────
#
# Session-scoped: seeding writes eighteen events through the real writer, which
# is a second or two, and every case reads the same graph without changing it.
# Skipped rather than failed when the container is not running — `make
# test-graph-up` starts it, and CI runs it as a service container.
import pytest  # noqa: E402

from tests.support import graph_fixture  # noqa: E402


@pytest.fixture(scope="session")
def frozen_graph():
    if not graph_fixture.reachable():
        pytest.skip(f"no test graph at {graph_fixture.TEST_URI} — `make test-graph-up`")

    # The read client asks for `settings.neo4j_database`, which is the Aura
    # database's name ("2099d44c") — the container serves plain "neo4j", so
    # every read here would be a DatabaseNotFound without this.
    from config import settings

    real_database = settings.neo4j_database
    settings.neo4j_database = graph_fixture.TEST_DATABASE

    driver = graph_fixture.driver()
    try:
        with driver.session() as session:
            graph_fixture.apply_schema(session)
            uids = graph_fixture.seed(session)
        yield graph_fixture.read_client(driver), uids
    finally:
        driver.close()
        settings.neo4j_database = real_database


# ── eval runs (make evals) ───────────────────────────────────────────────────
#
# `--eval-runs` records every eval case's outcome and writes one row per suite
# to evals/runs/<stamp>.json at the end; agent.scripts.evals.eval_runs posts that to
# Supabase for the admin console's AI tab (docs/plans/done/admin-metrics.md). Off by
# default, so `make check` writes nothing.
from tests.support import eval_collector as _eval_runs  # noqa: E402

_RUNS = pytest.StashKey[_eval_runs.Collector]()


def pytest_addoption(parser):
    parser.addoption(
        "--eval-runs",
        action="store_true",
        help="write evals/runs/<stamp>.json, one row per eval suite (make evals)",
    )
    parser.addoption(
        "--eval-label",
        default="",
        help="what the run is for, on its experiment row (make evals LABEL=...)",
    )
    # The model bench (docs/plans/done/model-bench.md): agent.scripts.evals.model_bench
    # starts each run with this flag and a job file in BENCH_JOB.
    parser.addoption(
        "--bench",
        action="store_true",
        help="model bench run: route the model under test to OpenRouter (BENCH_JOB)",
    )


def pytest_configure(config):
    if config.getoption("--eval-runs", default=False):
        config.stash[_RUNS] = _eval_runs.Collector()
        # The setup, before any test can touch settings (X2).
        from tests.support import manifest

        config.stash[_RUNS].manifest = manifest.current()
        config.stash[_RUNS].label = config.getoption("--eval-label") or None
        # Traced into the laptop's Phoenix (T1). Only `make evals` passes
        # --eval-runs, so `make check` and the bench stay untraced.
        from config import settings

        _eval_runs.trace(
            config.stash[_RUNS],
            settings.phoenix_collector_endpoint,
            settings.phoenix_api_key,
        )
    if config.getoption("--bench", default=False):
        from tests.support import bench_plugin

        config.pluginmanager.register(bench_plugin.from_env(), "bench")


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item):
    # The test body only: spans a fixture starts (the frozen graph's embeddings)
    # belong to no case.
    collector = item.config.stash.get(_RUNS, None)
    if collector is not None:
        collector.start(item)
    try:
        return (yield)
    finally:
        if collector is not None:
            collector.current = None


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    collector = item.config.stash.get(_RUNS, None)
    if collector is not None:
        collector.record(item, report)
    return report


def pytest_sessionfinish(session, exitstatus):
    collector = session.config.stash.get(_RUNS, None)
    if collector is not None and collector.cases:
        from tests.support import manifest

        rows = collector.rows()
        path = _eval_runs.write(rows, stamp=collector.run_id)
        partial = collector.partial(exitstatus == pytest.ExitCode.INTERRUPTED)
        experiment = manifest.experiment(
            collector.run_id, collector.manifest, collector.label, partial
        )
        _eval_runs.write(experiment, stamp=f"{collector.run_id}.experiment")
        print(f"\neval runs written to {path}")
        for line in _eval_runs.red_traces(rows, collector.phoenix):
            print(f"  red {line}")
