"""What `make evals` leaves behind: one row per suite.

`pytest --eval-runs` (the hooks in conftest.py) feeds a `Collector` with every
case's outcome and writes `evals/runs/<stamp>.json` at the end;
`agent.scripts.eval_runs` posts that file into Supabase `eval_runs`, which the
admin console's AI tab reads (docs/plans/admin-metrics.md). The accuracy
numbers on that tab come from here and only from here: labeled cases, never
live traffic.

This module holds the parts a test can call; the hooks stay in conftest.py.
"""

from __future__ import annotations

import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

from opentelemetry.sdk.trace import SpanProcessor

RUNS_DIR = Path(__file__).resolve().parents[1] / "evals" / "runs"

# (test file, function prefix) -> suite. The corpus-shape tests in the same
# files (counts, prompt versions, the known-gap lists) are not cases and stay
# out. Two tests over one case (query generation) land on one case row.
SUITES = (
    ("test_classifier_cases.py", "test_classifier_case", "classifier"),
    ("test_composer_cases.py", "test_composed_reply_case", "answer_quality"),
    ("test_clarifier_cases.py", "test_clarifier_case", "clarifier"),
    ("test_eval_cases.py", "test_generated_cypher_", "query_generation"),
    ("test_eval_cases.py", "test_cypher_guard_case", "safety"),
    ("test_eval_cases.py", "test_injection_case", "safety"),
    ("test_eval_cases.py", "test_moderation_case", "safety"),
    ("test_retrieval_cases.py", "test_recall_case", "retrieval"),
    ("test_retrieval_vector_cases.py", "test_vector_recall_case", "retrieval_vector"),
    ("test_resolver_cases.py", "test_", "resolver"),
    ("test_turn_cases.py", "test_turn_case", "turns"),
)

# Worst first: when two tests judge one case, the worse outcome stands.
OUTCOMES = ("failed", "xfailed", "xpassed", "passed", "skipped")


def suite_of(nodeid: str) -> str | None:
    path, _, func = nodeid.partition("::")
    name = Path(path).name
    for file, prefix, suite in SUITES:
        if name == file and func.startswith(prefix):
            return suite
    return None


def case_id(nodeid: str) -> str:
    """The parametrize id ("tests/x.py::test_case[jazz-near-me]" -> "jazz-near-me"),
    or the function name for a plain test (the resolver cases)."""
    func = nodeid.partition("::")[2]
    if "[" in func and func.endswith("]"):
        return func[func.index("[") + 1 : -1]
    return func


def outcome_of(report) -> str | None:
    """passed / failed / xfailed / xpassed / skipped, or None when this phase of
    the test says nothing (a setup that went fine, a teardown)."""
    if report.when == "setup":
        if report.failed:
            return "failed"
        return "skipped" if report.skipped else None
    if report.when != "call":
        return None
    if hasattr(report, "wasxfail"):
        return "xpassed" if report.passed else "xfailed"
    if report.passed:
        return "passed"
    if report.failed:
        return "failed"
    return "skipped" if report.skipped else None


def tags_of(item) -> list[str]:
    """What the case is about, read off its dataset row: a history makes it a
    multi-turn case, an expected clarification a clarification case, a
    request_id one taken from a real user."""
    params = getattr(getattr(item, "callspec", None), "params", {})
    case = params.get("case") if isinstance(params, dict) else None
    if not isinstance(case, dict):
        return []
    tags = []
    if case.get("history") or len(case.get("turns", [])) > 1:
        tags.append("multi_turn")
    expect = case.get("expect")
    if isinstance(expect, dict) and expect.get("clarification"):
        tags.append("clarification")
    if case.get("request_id"):
        tags.append("user")
    # The retrieval leg a recall case exercises (template, nearby): the AI
    # tab's template coverage counts these.
    if case.get("leg"):
        tags.append(f"leg:{case['leg']}")
    return tags


class Collector:
    def __init__(self) -> None:
        self.cases: dict[str, dict[str, dict]] = {}
        self.seconds: dict[str, float] = {}
        # The run file's stamp, known from the start so every span can carry it.
        self.run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        # Suite, case id, multi-turn: the case whose test is running (T2).
        self.current: tuple[str, str, bool] | None = None
        self.trace_ids: dict[tuple[str, str], list[str]] = {}
        self.phoenix = ""  # Phoenix's base URL, once the run is traced

    def start(self, item) -> None:
        """The case whose test body starts now; `None` for a test that is not one."""
        suite = suite_of(item.nodeid)
        self.current = None
        if suite is not None:
            multi = "multi_turn" in tags_of(item)
            self.current = (suite, case_id(item.nodeid), multi)

    def record(self, item, report) -> None:
        outcome = outcome_of(report)
        suite = suite_of(item.nodeid)
        if outcome is None or suite is None:
            return
        cases = self.cases.setdefault(suite, {})
        case = cases.setdefault(
            case_id(item.nodeid), {"outcome": outcome, "tags": tags_of(item)}
        )
        if OUTCOMES.index(outcome) < OUTCOMES.index(case["outcome"]):
            case["outcome"] = outcome
        self.seconds[suite] = self.seconds.get(suite, 0.0) + float(
            getattr(report, "duration", 0.0)
        )

    def rows(self) -> list[dict]:
        ran_at = datetime.now(timezone.utc).isoformat()
        sha = git_sha()
        versions = suite_versions()
        rows = []
        for suite, cases in sorted(self.cases.items()):
            outcomes = [case["outcome"] for case in cases.values()]
            version = versions.get(suite, {})
            rows.append(
                {
                    "ran_at": ran_at,
                    "suite": suite,
                    "prompt_version": version.get("prompt_version"),
                    "model": version.get("model"),
                    "git_sha": sha,
                    # A known gap that turned green is a pass; the dataset
                    # keeps its mark until somebody drops it.
                    "passed": outcomes.count("passed") + outcomes.count("xpassed"),
                    "failed": outcomes.count("failed"),
                    "xfailed": outcomes.count("xfailed"),
                    "skipped": outcomes.count("skipped"),
                    "cases": [
                        {"id": cid, **case, **self._traces(suite, cid)}
                        for cid, case in sorted(cases.items())
                    ],
                    "duration_ms": int(self.seconds.get(suite, 0.0) * 1000),
                }
            )
        return rows

    def _traces(self, suite: str, cid: str) -> dict:
        ids = self.trace_ids.get((suite, cid))
        return {"trace_ids": ids} if ids else {}


class CaseSpans(SpanProcessor):
    """T2: every root span a case starts carries its suite, case and run, and
    its trace id lands on the case row; the test's own calls (the language
    detector) count, so a red check opens too. The turns of a multi-turn case
    are one Phoenix session. Children are left alone: Phoenix groups by trace."""

    def __init__(self, collector: Collector) -> None:
        self.collector = collector

    def on_start(self, span, parent_context=None) -> None:
        current = self.collector.current
        if current is None or span.parent is not None:
            return
        suite, cid, multi = current
        run = self.collector.run_id
        span.set_attributes(
            {
                "laiive.eval.suite": suite,
                "laiive.eval.case_id": cid,
                "laiive.eval.run_id": run,
                **(
                    {"session.id": f"eval-{run}-{cid}"}
                    if multi and span.name == "turn"
                    else {}
                ),
            }
        )
        ids = self.collector.trace_ids.setdefault((suite, cid), [])
        ids.append(format(span.context.trace_id, "032x"))


def red_traces(rows: list[dict], phoenix: str) -> list[str]:
    """One line per red case that sent spans, with a Phoenix link per trace."""
    return [
        f"{row['suite']} {case['id']}: "
        + " ".join(f"{phoenix}/redirects/traces/{t}" for t in case["trace_ids"])
        for row in rows
        for case in row["cases"]
        if case["outcome"] == "failed" and case.get("trace_ids")
    ]


def suite_versions() -> dict[str, dict]:
    """The prompt and model each suite exercised, so two runs can be compared
    by version and not just by date. The code suites (retrieval, resolver)
    carry none."""
    from agent.clarifier import CLARIFIER_PROMPT_VERSION
    from agent.classifier import CLASSIFIER_PROMPT_VERSION
    from agent.composer import COMPOSER_PROMPT_VERSION
    from agent.tools.query_builder import QUERY_BUILDER_PROMPT_VERSION
    from config import settings

    return {
        "classifier": {
            "prompt_version": CLASSIFIER_PROMPT_VERSION,
            "model": settings.classifier_model,
        },
        "clarifier": {
            "prompt_version": CLARIFIER_PROMPT_VERSION,
            "model": settings.classifier_model,
        },
        "answer_quality": {
            "prompt_version": COMPOSER_PROMPT_VERSION,
            "model": settings.composer_model,
        },
        "query_generation": {
            "prompt_version": QUERY_BUILDER_PROMPT_VERSION,
            "model": settings.query_builder_model,
        },
        "retrieval_vector": {
            "prompt_version": None,
            "model": settings.embeddings_model,
        },
        # The whole turn: every prompt and model it ran, in one string, so two
        # setups differ in the console by exactly what was changed.
        "turns": {
            "prompt_version": f"classifier {CLASSIFIER_PROMPT_VERSION}, "
            f"query_builder {QUERY_BUILDER_PROMPT_VERSION}, "
            f"composer {COMPOSER_PROMPT_VERSION}",
            "model": f"classifier {settings.classifier_model}, "
            f"query_builder {settings.query_builder_model}, "
            f"composer {settings.composer_model}",
        },
    }


def git_sha() -> str | None:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        ).stdout.strip()
        return out or None
    except Exception:
        return None


def write(rows: list[dict], directory: Path = RUNS_DIR, stamp: str = "") -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    stamp = stamp or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = directory / f"{stamp}.json"
    path.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    return path


def elapsed(started: float) -> int:
    return int((time.monotonic() - started) * 1000)


def trace(collector: Collector, endpoint: str, api_key: str = "") -> bool:
    """`make evals` into the laptop's Phoenix as project laiive-evals (T1 of
    docs/plans/evals-and-monitoring.md), each case's spans stamped (T2). Probed
    first: a Phoenix that is down leaves the run untraced, so the exporter never
    retries into its end."""
    import httpx
    from laiive_shared import setup_tracing
    from opentelemetry import trace as otel

    try:
        httpx.get(endpoint, timeout=1)
    except httpx.HTTPError:
        print(f"\nPhoenix not answering at {endpoint}: this eval run is untraced")
        return False
    if not setup_tracing("evals", enabled=True, endpoint=endpoint, api_key=api_key):
        return False
    # Phoenix's provider shuts its own exporter down when a processor is added,
    # unless told not to: without the flag the run exports nothing.
    otel.get_tracer_provider().add_span_processor(  # type: ignore[attr-defined]
        CaseSpans(collector), replace_default_processor=False
    )
    collector.phoenix = endpoint.split("/v1/")[0].rstrip("/")
    return True
