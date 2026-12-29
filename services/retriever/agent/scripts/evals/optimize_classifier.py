"""Tune the classifier's system prompt with GEPA, against the classifier cases
(docs/plans/self-improvement-loop.md, part 1: the DSPy proof of concept, with
DSPy's optimizer alone and our own call layer).

Run from services/retriever:

    uv run --no-sync python -m agent.scripts.evals.optimize_classifier [--max-metric-calls 400]
        [--max-usd 2.50] [--workers 4] [--repeats 3] [--reflection-model gpt-6.1-terra]
        [--seed-only] [--dry-run]

The seed is the live prompt (CLASSIFIER_SYSTEM_PROMPT). A candidate is a whole
system prompt. A case is scored by the suite's own rules (evals/checks.py)
through the real `Classifier` path, so the code steps and `enforce()` run as in
production and only what the model names can change. GEPA reads the failed
cases' feedback, proposes a new prompt, keeps what scores better on the `val`
split (evals/datasets/classifier/split.json) and learns from `train`. At the
end the seed and the best candidate are both read on `val` and on the held-out
split, `--repeats` times each: one run is noise. Nothing here changes
production; everything lands under evals/optimizer/<stamp>/ (gitignored), and
a candidate ships only as a reviewed prompt bump that passes `make evals`.
"""

from __future__ import annotations

import argparse
import difflib
import json
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol
from zoneinfo import ZoneInfo

from laiive_shared.llm import sampling

from agent.stages.classifier import (
    CLASSIFIER_PROMPT_VERSION,
    CLASSIFIER_SYSTEM_PROMPT,
    Classifier,
    previous_searches,
    profile_from,
)
from agent.utils.llm_utils import OFFLINE_TIMEOUT_S, get_openai_client
from config import settings
from evals.checks import TIMEZONE, classifier_checks, classifier_problems

RETRIEVER = Path(__file__).resolve().parents[3]
CASES = RETRIEVER / "evals" / "datasets" / "classifier" / "test_cases.json"
SPLIT = RETRIEVER / "evals" / "datasets" / "classifier" / "split.json"
OUT = RETRIEVER / "evals" / "optimizer"
COMPONENT = "system_prompt"
# What the template must keep: classify() formats it with exactly these.
PLACEHOLDERS = {
    "today": "2026-11-17",
    "weekday": "Monday",
    "time": "18:00",
    "location_note": "NOT available",
    "previous": "none",
    "language_rule": "rule",
}
# Dollars, for the budget stop. A classification is E4's measured cost on Haiku
# 5.5 ($0.00045 on prompt v15) plus the JSON tool's 500 tokens; the reflection
# model is priced per million tokens at Terra's list price, tokens estimated
# as characters over four.
CLASSIFICATION_USD = 0.0005
REFLECTION_USD_PER_M = {"in": 1.0, "out": 5.0}

REFLECTION_TEMPLATE = """I use the instruction below as the system prompt of a query classifier for a live music chat. The classifier answers one JSON object per user message; code then turns the names it gives into dates, radii and database filters.
```
<curr_param>
```

Here are cases the classifier was run on with this instruction: the input, what it answered, and feedback that says which expected fields matched and which did not.
```
<side_info>
```

Write an improved instruction. Rules you must keep:
- It is a Python str.format template: keep the six placeholders {today}, {weekday}, {time}, {location_note}, {previous} and {language_rule} exactly once each, and keep every other curly brace doubled ({{ and }}) exactly as written. A single stray brace breaks every call.
- Keep the JSON shape, the field names and the vocabularies (query types, moments, the `when` names) unchanged: code reads them by name.
- Change as little as possible. The instruction already passes most cases: sharpen or add a rule where the feedback shows a wrong reading, with one short example, and do not drop rules the feedback did not touch.
- Do not paste the test asks themselves as examples; state the rule they illustrate.

Provide the new instruction within ``` blocks."""


def load_cases() -> tuple[dict[str, list[dict]], dict]:
    data = json.loads(CASES.read_text(encoding="utf-8"))
    split = json.loads(SPLIT.read_text(encoding="utf-8"))
    by_id = {case["id"]: case for case in data["test_cases"]}
    listed = {cid for key in ("train", "val", "holdout") for cid in split[key]}
    buckets = {
        key: [by_id[cid] for cid in split[key] if cid in by_id]
        for key in ("train", "val", "holdout")
    }
    # A case nobody filed is training data, so a new case never silently
    # leaks into the held-out read.
    buckets["train"] += [case for cid, case in by_id.items() if cid not in listed]
    return buckets, data


def template_problem(prompt: str) -> str | None:
    try:
        prompt.format(**PLACEHOLDERS)
    except (KeyError, IndexError, ValueError) as e:
        return (
            f"The instruction is not a valid template ({type(e).__name__}: {e}). Keep "
            "exactly the placeholders {today} {weekday} {time} {location_note} "
            "{previous} {language_rule}, and double every other brace."
        )
    for name in PLACEHOLDERS:
        if prompt.count("{" + name + "}") != 1:
            return f"The placeholder {{{name}}} must appear exactly once."
    return None


def compact(result) -> dict:
    return result.model_dump(exclude_none=True, exclude_defaults=True)


class ClassifierAdapter:
    """GEPA's view of the classifier: evaluate a prompt on cases, and turn the
    misses into feedback for the reflection model."""

    # GEPA's default proposer writes the new text; the protocol wants the slot.
    propose_new_texts = None
    call_usd = CLASSIFICATION_USD

    def __init__(self, workers: int):
        self.workers = workers
        self.calls = 0

    def _one(self, classifier: Classifier, case: dict) -> tuple:
        self.calls += 1
        try:
            result = classifier.classify(
                case["message"],
                case.get("history"),
                has_location=case.get("has_location", False),
                timezone=TIMEZONE,
                previous=previous_searches(case.get("previous")),
                now=datetime.fromisoformat(case["now"]).replace(
                    tzinfo=ZoneInfo(TIMEZONE)
                )
                if "now" in case
                else None,
                profile=profile_from(case.get("profile")),
                ui_language=case.get("ui_language"),
            )
        except Exception as e:  # a provider error is a miss, not a crash
            return None, [f"call failed: {type(e).__name__}: {str(e)[:200]}"]
        return result, classifier_problems(result, case["expect"])

    def evaluate(self, batch, candidate, capture_traces=False):
        from gepa.core.adapter import EvaluationBatch

        prompt = candidate[COMPONENT]
        bad = template_problem(prompt)
        if bad:
            traces = [self._trace(case, None, [bad]) for case in batch]
            return EvaluationBatch(
                outputs=[None] * len(batch),
                scores=[0.0] * len(batch),
                trajectories=traces if capture_traces else None,
            )
        classifier = Classifier(system_prompt=prompt)
        with ThreadPoolExecutor(self.workers) as pool:
            runs = list(pool.map(lambda case: self._one(classifier, case), batch))
        outputs, scores, traces = [], [], []
        for case, (result, problems) in zip(batch, runs, strict=True):
            total = max(1, classifier_checks(case["expect"]))
            scores.append(
                0.0 if result is None else max(0.0, 1 - len(problems) / total)
            )
            outputs.append(
                {"id": case["id"], "passed": not problems, "problems": problems}
            )
            traces.append(self._trace(case, result, problems))
        return EvaluationBatch(
            outputs=outputs,
            scores=scores,
            trajectories=traces if capture_traces else None,
        )

    @staticmethod
    def _trace(case: dict, result, problems: list[str]) -> dict:
        return {
            "id": case["id"],
            "message": case["message"],
            "history": case.get("history"),
            "previous": case.get("previous"),
            "has_location": case.get("has_location", False),
            "profile": case.get("profile"),
            "now": case.get("now"),
            "expected": case["expect"],
            "got": compact(result) if result is not None else None,
            "problems": problems,
        }

    def make_reflective_dataset(self, candidate, eval_batch, components_to_update):
        records = []
        for t in eval_batch.trajectories or []:
            inputs = {
                "message": t["message"],
                "location shared": "yes" if t["has_location"] else "no",
            }
            if t["history"]:
                inputs["conversation before it"] = t["history"]
            if t["previous"]:
                inputs["previous search (carried by the chat)"] = t["previous"]
            if t["profile"]:
                inputs["profile"] = t["profile"]
            if t["now"]:
                inputs["clock"] = t["now"]
            if t["problems"]:
                feedback = (
                    "Wrong: "
                    + "; ".join(t["problems"])
                    + ". Expected: "
                    + json.dumps(t["expected"], ensure_ascii=False)
                    + ". Code fills date_from/date_to from `when`, drops a radius or an hour the"
                    " user did not type, carries the previous search on a refinement and applies"
                    " fixed rules after the model answers: only what the model names can change."
                )
            else:
                feedback = "Correct: every expected field matched."
            records.append(
                {
                    "Inputs": inputs,
                    "Generated Outputs": json.dumps(t["got"], ensure_ascii=False)
                    if t["got"]
                    else "no answer",
                    "Feedback": feedback,
                }
            )
        return {components_to_update[0]: records}


class Reflection:
    """The reflection model as GEPA calls it: a prompt in, text out. Through
    our own client, so the call is traced and priced like every other."""

    def __init__(self, model: str, effort: str):
        self.model, self.effort = model, effort
        self.client = get_openai_client(model, OFFLINE_TIMEOUT_S)
        self.calls = self.chars_in = self.chars_out = 0

    def __call__(self, prompt) -> str:
        messages = (
            prompt
            if isinstance(prompt, list)
            else [{"role": "user", "content": prompt}]
        )
        self.calls += 1
        self.chars_in += sum(len(str(m.get("content", ""))) for m in messages)
        reply = self.client.chat.completions.create(
            model=self.model, messages=messages, **sampling(self.effort, 0.7)
        )
        text = reply.choices[0].message.content or ""
        self.chars_out += len(text)
        return text

    @property
    def usd(self) -> float:
        return (
            self.chars_in / 4 * REFLECTION_USD_PER_M["in"]
            + self.chars_out / 4 * REFLECTION_USD_PER_M["out"]
        ) / 1_000_000


class Adapter(Protocol):
    """What the budget stop and the final reads need of an adapter: this one's
    or the turns suite's (optimize_turns.py)."""

    calls: int
    call_usd: float

    def evaluate(self, batch, candidate, capture_traces=False): ...


class BudgetStop:
    def __init__(self, adapter: Adapter, reflection: Reflection, max_usd: float):
        self.adapter, self.reflection, self.max_usd = adapter, reflection, max_usd
        self.hit = False

    def usd(self) -> float:
        return self.adapter.calls * self.adapter.call_usd + self.reflection.usd

    def __call__(self, _state) -> bool:
        self.hit = self.usd() >= self.max_usd
        if self.hit:
            print(f"budget stop: ${self.usd():.2f} of ${self.max_usd:.2f}")
        return self.hit


def read(adapter: Adapter, cases: list[dict], prompt: str, repeats: int) -> dict:
    """A prompt on some cases, `repeats` times: passes per run and the ids that
    ever failed, with how often."""
    runs: list[int] = []
    failures: dict[str, int] = {}
    for _ in range(repeats):
        batch = adapter.evaluate(cases, {COMPONENT: prompt})
        passed = sum(1 for out in batch.outputs if out["passed"])
        runs.append(passed)
        for out in batch.outputs:
            if not out["passed"]:
                failures[out["id"]] = failures.get(out["id"], 0) + 1
    return {
        "total": len(cases),
        "passed_per_run": runs,
        "mean_passed": sum(runs) / len(runs),
        "failed": dict(sorted(failures.items())),
    }


def git_sha() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
            cwd=RETRIEVER,
            timeout=10,
        ).stdout.strip()
    except Exception:
        return "unknown"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--max-metric-calls",
        type=int,
        default=400,
        help="classifications GEPA may spend",
    )
    parser.add_argument(
        "--max-usd", type=float, default=2.50, help="hard stop, estimated dollars"
    )
    parser.add_argument(
        "--workers", type=int, default=4, help="parallel classifications"
    )
    parser.add_argument(
        "--repeats",
        type=int,
        default=3,
        help="reads of seed and best on val and holdout",
    )
    parser.add_argument("--reflection-model", default="gpt-6.1-terra")
    parser.add_argument("--reflection-effort", default="low")
    parser.add_argument(
        # Six, not GEPA's three: the suite passes about 98% of its cases and a
        # batch with no miss is skipped, so a small batch mostly buys nothing.
        "--minibatch",
        type=int,
        default=6,
        help="cases per reflection step",
    )
    parser.add_argument(
        "--seed-only",
        action="store_true",
        help="read the seed on val and holdout, no GEPA",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="print the plan, call nothing"
    )
    args = parser.parse_args(argv)

    buckets, data = load_cases()
    sizes = {key: len(cases) for key, cases in buckets.items()}
    estimate = (
        args.max_metric_calls * CLASSIFICATION_USD
        + 2 * args.repeats * (sizes["val"] + sizes["holdout"]) * CLASSIFICATION_USD
        + 25 * 0.03
    )
    print(
        f"classifier prompt {CLASSIFIER_PROMPT_VERSION} on {settings.classifier_model}; "
        f"cases train {sizes['train']} / val {sizes['val']} / holdout {sizes['holdout']} "
        f"(dataset {data.get('prompt_version')}); reflection {args.reflection_model} {args.reflection_effort}; "
        f"budget {args.max_metric_calls} classifications, ${args.max_usd:.2f} stop, "
        f"about ${estimate:.2f} if the budget is spent"
    )
    if args.dry_run:
        return

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = OUT / stamp
    out.mkdir(parents=True, exist_ok=True)
    adapter = ClassifierAdapter(args.workers)
    seed = CLASSIFIER_SYSTEM_PROMPT
    (out / "seed_prompt.txt").write_text(seed, encoding="utf-8")
    result: dict = {
        "stamp": stamp,
        "git_sha": git_sha(),
        "prompt_version": CLASSIFIER_PROMPT_VERSION,
        "classifier_model": settings.classifier_model,
        "reflection_model": None
        if args.seed_only
        else f"{args.reflection_model} ({args.reflection_effort})",
        "split": sizes,
        "repeats": args.repeats,
    }
    started = time.time()

    best = None
    if not args.seed_only:
        import gepa
        from gepa.logging.logger import StdOutLogger

        reflection = Reflection(args.reflection_model, args.reflection_effort)
        stop = BudgetStop(adapter, reflection, args.max_usd)
        gepa_result = gepa.optimize(
            seed_candidate={COMPONENT: seed},
            trainset=buckets["train"],
            valset=buckets["val"],
            adapter=adapter,
            reflection_lm=reflection,
            reflection_prompt_template=REFLECTION_TEMPLATE,
            reflection_minibatch_size=args.minibatch,
            max_metric_calls=args.max_metric_calls,
            stop_callbacks=[stop],
            run_dir=str(out / "gepa"),
            # Not gepa's file logger: it opens run_log.* in the Windows code
            # page and a proposal with an arrow in it killed iteration 61 of
            # the first run. Stdout is utf-8 here (PYTHONIOENCODING).
            logger=StdOutLogger(),
            track_best_outputs=False,
            display_progress_bar=False,
            raise_on_exception=False,
            seed=0,
        )
        best = gepa_result.candidates[gepa_result.best_idx][COMPONENT]
        (out / "best_prompt.txt").write_text(best, encoding="utf-8")
        (out / "best_prompt.diff").write_text(
            "".join(
                difflib.unified_diff(
                    seed.splitlines(keepends=True),
                    best.splitlines(keepends=True),
                    "seed",
                    "best",
                    n=2,
                )
            ),
            encoding="utf-8",
        )
        result["gepa"] = {
            "candidates": len(gepa_result.candidates),
            "best_idx": gepa_result.best_idx,
            "val_scores": [round(s, 4) for s in gepa_result.val_aggregate_scores],
            "metric_calls": gepa_result.total_metric_calls,
            "reflection_calls": reflection.calls,
            "reflection_usd": round(reflection.usd, 4),
            "budget_stop": stop.hit,
            "best_is_seed": best == seed,
        }
        print(
            f"gepa: {len(gepa_result.candidates)} candidates, best #{gepa_result.best_idx} "
            f"val score {gepa_result.val_aggregate_scores[gepa_result.best_idx]:.4f} "
            f"(seed {gepa_result.val_aggregate_scores[0]:.4f}), {gepa_result.total_metric_calls} "
            f"classifications, {reflection.calls} reflections"
        )

    # The read that counts: seed and best, val and holdout, repeated.
    result["reads"] = {}
    for name, prompt in (("seed", seed), ("best", best)):
        if prompt is None or (name == "best" and best == seed):
            continue
        result["reads"][name] = {
            split: read(adapter, buckets[split], prompt, args.repeats)
            for split in ("val", "holdout")
        }
        for split, r in result["reads"][name].items():
            print(
                f"{name} on {split}: {r['passed_per_run']} of {r['total']} ({r['mean_passed']:.1f} mean)"
                + (f"; failed {r['failed']}" if r["failed"] else "")
            )

    result["classifications"] = adapter.calls
    result["estimated_usd"] = round(
        adapter.calls * CLASSIFICATION_USD
        + (result.get("gepa", {}).get("reflection_usd") or 0),
        4,
    )
    result["seconds"] = round(time.time() - started)
    (out / "result.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(
        f"{adapter.calls} classifications, about ${result['estimated_usd']:.2f}, {result['seconds']} s -> {out}"
    )


if __name__ == "__main__":
    main()
