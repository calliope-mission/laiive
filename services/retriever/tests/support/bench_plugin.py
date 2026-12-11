"""The model bench's pytest side (docs/plans/done/model-bench.md), on with `--bench`.

`agent.scripts.evals.model_bench` starts one pytest per (role, model, repeat), with
the role's *_MODEL set to an OpenRouter slug, BENCH_JOB naming the job file
and BENCH_CALLS_FILE the call log. This plugin:

- swaps `agent.utils.llm_utils.OpenAI` for `BenchOpenAI`, so every
  get_openai_client() caller gets it, test modules that imported the factory
  by name included;
- sends a chat call whose model is a slug ("vendor/model": the model under
  test) to OpenRouter, and everything else (embeddings, moderation, the roles
  not under test at their plain OpenAI names) to the real OpenAI client, as
  production runs them;
- times each call (and the first content token of a stream, passing every
  chunk on as it arrives), reads the tokens and OpenRouter's cost, and appends
  one JSON line per call to the call log;
- stops the session once the run's cost passes the job's budget;
- writes the run's result file at the end, which the runner reads and
  `model_bench post` sends to Supabase `model_bench_runs`.
"""

from __future__ import annotations

import contextvars
import functools
import json
import math
import os
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from tests.support import eval_collector

OPENROUTER_URL = "https://openrouter.ai/api/v1"
ROUTER_TIMEOUT_S = 120.0

# The test a call belongs to. Set around the whole protocol, so a fixture's
# calls count too: the query-generation fixture generates every case's Cypher
# during the first case's setup, so that case carries all five calls.
# ponytail: per-case cost is lumpy there; split it if the fixture ever goes per case.
CURRENT_TEST: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "bench_test", default=None
)


def dig(obj, *keys):
    """obj.a.b or obj["a"]["b"], None as soon as a step is missing: the SDK's
    objects and the tests' dicts read the same way."""
    for key in keys:
        if obj is None:
            return None
        obj = obj.get(key) if isinstance(obj, dict) else getattr(obj, key, None)
    return obj


def percentile(values: list[float], q: float) -> int | None:
    """Nearest rank: a value that was measured, never an interpolated one."""
    if not values:
        return None
    ordered = sorted(values)
    return int(ordered[max(math.ceil(q * len(ordered)) - 1, 0)])


def extra_body(job: dict) -> dict:
    """What OpenRouter is asked on top of the call. Usage and cost need no
    flag: OpenRouter sends them on every reply (the old `usage.include` is a
    no-op). "default" reasoning sends nothing, so the model does what it does."""
    body = {"provider": {"data_collection": job["data_collection"]}}
    if job["reasoning"] != "default":
        body["reasoning"] = {"effort": job["reasoning"]}
    return body


def _is_json(text: str) -> bool:
    try:
        json.loads(text)
        return True
    except ValueError:
        return False


def _ms(started: float) -> int:
    return int((time.perf_counter() - started) * 1000)


class CallLog:
    """Every call of the run, kept in memory for the result and on disk as it
    happens, so a run killed half-way still shows what it spent."""

    def __init__(self, path: Path | None) -> None:
        self.path = path
        self.records: list[dict] = []

    def add(self, record: dict) -> None:
        self.records.append(record)
        if self.path is not None:
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(record) + "\n")

    @property
    def cost(self) -> float:
        return sum(r.get("usd") or 0.0 for r in self.records)


class BenchOpenAI:
    """Stands in for `openai.OpenAI` inside get_openai_client: same
    constructor, a measured `chat.completions.create`, the real client for the
    rest (embeddings, moderations, models, audio)."""

    def __init__(
        self, *, real_cls, log: CallLog, body: dict, router_key: str, **kwargs
    ):
        self._real = real_cls(**kwargs)
        self._router = None
        self._router_args = {
            "api_key": router_key,
            "base_url": OPENROUTER_URL,
            "max_retries": kwargs.get("max_retries", 2),
            # Under pytest's 180 s per test: a stalled stream becomes one
            # recorded error, not a killed run with no result file.
            "timeout": ROUTER_TIMEOUT_S,
        }
        self._cls = real_cls
        self._log = log
        self._body = body
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def __getattr__(self, name):
        return getattr(self._real, name)

    def _client_for(self, model: str):
        if "/" not in model:
            return self._real
        if self._router is None:
            self._router = self._cls(**self._router_args)
        return self._router

    def create(self, **kwargs):
        model = kwargs.get("model") or ""
        bench = "/" in model
        if bench:
            kwargs["extra_body"] = {**self._body, **(kwargs.get("extra_body") or {})}
        record = {
            "test": CURRENT_TEST.get(),
            "model": model,
            "bench": bench,
            "stream": bool(kwargs.get("stream")),
            "json": dig(kwargs.get("response_format"), "type") == "json_object",
        }
        started = time.perf_counter()
        try:
            response = self._client_for(model).chat.completions.create(**kwargs)
        except Exception as error:
            self._finish(record, started, None, None, error)
            raise
        if record["stream"]:
            return self._stream(response, record, started)
        choices = dig(response, "choices")
        content = dig(choices[0], "message", "content") if choices else None
        self._finish(record, started, response, content)
        return response

    def _stream(self, stream, record: dict, started: float):
        """Each chunk goes on the moment it arrives: nothing is buffered, so
        the composer's real streaming is what gets timed."""
        parts: list[str] = []
        usage_chunk = None
        provider = None
        error = None
        try:
            for chunk in stream:
                choices = dig(chunk, "choices")
                delta = dig(choices[0], "delta", "content") if choices else None
                if delta:
                    if "ttft_ms" not in record:
                        record["ttft_ms"] = _ms(started)
                    parts.append(delta)
                if dig(chunk, "usage") is not None:
                    usage_chunk = chunk
                provider = provider or dig(chunk, "provider")
                yield chunk
        except Exception as e:
            error = e
            raise
        finally:
            record["provider_seen"] = provider
            self._finish(record, started, usage_chunk, "".join(parts), error)

    def _finish(self, record, started, source, content, error=None) -> None:
        record["ms"] = _ms(started)
        if error is not None:
            record["error"] = f"{type(error).__name__}: {error}"[:300]
            record["timeout"] = "Timeout" in type(error).__name__
        else:
            usage = dig(source, "usage")
            text = (content or "").strip()
            record.update(
                prompt_tokens=dig(usage, "prompt_tokens") or 0,
                completion_tokens=dig(usage, "completion_tokens") or 0,
                reasoning_tokens=dig(
                    usage, "completion_tokens_details", "reasoning_tokens"
                )
                or 0,
                cached_tokens=dig(usage, "prompt_tokens_details", "cached_tokens") or 0,
                usd=dig(usage, "cost"),
                provider=dig(source, "provider") or record.get("provider_seen"),
                empty=not text,
                invalid_json=record["json"] and bool(text) and not _is_json(text),
            )
        record.pop("provider_seen", None)
        self._log.add(record)


def summarise(job: dict, rows: list[dict], calls: list[dict], *, partial: bool) -> dict:
    """One run's result: the case outcomes (from eval_collector.Collector's rows)
    and the bench calls' totals. Keys up to `cases` are the columns of
    Supabase `model_bench_runs`."""
    bench = [c for c in calls if c["bench"]]
    answered = [c for c in bench if "error" not in c]
    per_case: dict[tuple, dict] = {}
    for c in bench:
        if not c["test"]:
            continue
        key = (eval_collector.suite_of(c["test"]), eval_collector.case_id(c["test"]))
        spent = per_case.setdefault(key, {"ms": 0, "usd": 0.0, "error": False})
        spent["ms"] += c["ms"]
        spent["usd"] += c.get("usd") or 0.0
        spent["error"] = spent["error"] or "error" in c
    cases = []
    for row in rows:
        for case in row["cases"]:
            spent = per_case.get((row["suite"], case["id"]), {})
            outcome = case["outcome"]
            # The callers swallow a failed call (the composer's "hit a snag"
            # reply, the classifier's fallback), and that fallback can pass a
            # rule check: a case whose model call failed is a miss, never a pass.
            if spent.get("error") and outcome in ("passed", "xpassed"):
                outcome = "failed"
            cases.append(
                {
                    "suite": row["suite"],
                    "id": case["id"],
                    "outcome": outcome,
                    "ms": spent.get("ms"),
                    "usd": round(spent.get("usd", 0.0), 6),
                    "error": bool(spent.get("error")),
                }
            )
    counted = Counter(c["outcome"] for c in cases)

    def total(field: str) -> int:
        return sum(c.get(field) or 0 for c in answered)

    return {
        "ran_at": datetime.now(timezone.utc).isoformat(),
        "bench": job["bench"],
        "role": job["role"],
        "model": job["model"],
        "label": job["label"],
        "reasoning": job["reasoning"],
        "repeat": job["repeat"],
        "baseline": job["baseline"],
        "git_sha": rows[0]["git_sha"] if rows else eval_collector.git_sha(),
        "prompt_version": "; ".join(
            f"{r['suite']} {r['prompt_version']}" for r in rows if r["prompt_version"]
        )
        or None,
        "suites": "+".join(r["suite"] for r in rows) or None,
        "passed": counted["passed"] + counted["xpassed"],
        "failed": counted["failed"],
        "xfailed": counted["xfailed"],
        "skipped": counted["skipped"],
        "calls": len(bench),
        "errors": len(bench) - len(answered),
        "timeouts": sum(1 for c in bench if c.get("timeout")),
        "empty": sum(1 for c in answered if c["empty"]),
        "invalid_json": sum(1 for c in answered if c["invalid_json"]),
        # A reply OpenRouter sent without a cost: the run's cost is short by it.
        "uncosted_calls": sum(1 for c in answered if c.get("usd") is None),
        "prompt_tokens": total("prompt_tokens"),
        "completion_tokens": total("completion_tokens"),
        "reasoning_tokens": total("reasoning_tokens"),
        "cached_tokens": total("cached_tokens"),
        "cost_usd": round(sum(c.get("usd") or 0.0 for c in bench), 6),
        "price_in": job.get("price_in"),
        "price_out": job.get("price_out"),
        "latency_p50_ms": percentile([c["ms"] for c in answered], 0.50),
        "latency_p95_ms": percentile([c["ms"] for c in answered], 0.95),
        "ttft_p50_ms": percentile(
            [c["ttft_ms"] for c in answered if "ttft_ms" in c], 0.50
        ),
        "ttft_p95_ms": percentile(
            [c["ttft_ms"] for c in answered if "ttft_ms" in c], 0.95
        ),
        "providers": dict(Counter(c["provider"] or "unknown" for c in answered)),
        "harness_calls": len(calls) - len(bench),
        "duration_ms": job.get("duration_ms"),
        "partial": partial,
        "cases": cases,
        # Not posted: the raw calls stay in the file.
        "call_log": calls,
    }


class BenchPlugin:
    def __init__(self, job: dict, calls_file: Path | None, router_key: str) -> None:
        import openai

        from agent.utils import llm_utils

        self.job = job
        self.log = CallLog(calls_file)
        self.collector = eval_collector.Collector()
        self.stopped: str | None = None
        self.started = time.monotonic()
        factory = functools.partial(
            BenchOpenAI,
            real_cls=openai.OpenAI,
            log=self.log,
            body=extra_body(job),
            router_key=router_key,
        )
        self._patch = patch.object(llm_utils, "OpenAI", factory)
        self._patch.start()

    @pytest.hookimpl(wrapper=True)
    def pytest_runtest_protocol(self, item, nextitem):
        token = CURRENT_TEST.set(item.nodeid)
        try:
            return (yield)
        finally:
            CURRENT_TEST.reset(token)

    @pytest.hookimpl(wrapper=True)
    def pytest_runtest_makereport(self, item, call):
        report = yield
        self.collector.record(item, report)
        # ponytail: checked between tests, so a run overshoots by at most one
        # test's calls (the query-generation fixture's five at once).
        if report.when == "teardown" and not self.stopped:
            if self.log.cost > self.job["budget_usd"]:
                self.stopped = f"budget: ${self.log.cost:.4f} spent, ${self.job['budget_usd']:.4f} left"
                item.session.shouldstop = self.stopped
        return report

    def pytest_sessionfinish(self, session, exitstatus):
        self._patch.stop()
        self.job["duration_ms"] = eval_collector.elapsed(self.started)
        result = summarise(
            self.job,
            self.collector.rows(),
            self.log.records,
            partial=bool(self.stopped) or int(exitstatus) not in (0, 1),
        )
        result["stopped"] = self.stopped
        path = Path(self.job["result_file"])
        path.write_text(json.dumps(result, indent=1), encoding="utf-8")
        print(f"\nbench result written to {path}")


def from_env() -> BenchPlugin:
    """The plugin for the job the runner left in BENCH_JOB."""
    from config import settings

    job = json.loads(Path(os.environ["BENCH_JOB"]).read_text(encoding="utf-8"))
    calls = os.environ.get("BENCH_CALLS_FILE")
    return BenchPlugin(job, Path(calls) if calls else None, settings.openrouter_api_key)
