"""Tune the classifier's system prompt with GEPA against the end-to-end turns
suite (docs/plans/self-improvement-loop.md, P8-P10): the owner's next target
once the classifier set proved to be at its ceiling.

Run from services/retriever, with the frozen graph up (`make test-graph-up`):

    uv run --no-sync python -m agent.scripts.evals.optimize_turns [--max-metric-calls 400]
        [--max-usd 2.00] [--workers 4] [--repeats 3] [--reflection-model gpt-6.1-terra]
        [--seed-only] [--dry-run]

Same shape as optimize_classifier.py, and most of its parts. What differs is the
score: a case is a real ask played through the whole Pipeline over the frozen
graph (the turns suite's own `play`) and judged by the suite's rules in
evals/checks.py, which events came back and whether the reply keeps the
composer's rules. The query builder, the composer, the resolver and the graph are
held still, so only what the classifier names (city, genre, venue, artist, group,
time, radius) can move the outcome. The split is evals/datasets/turns/split.json;
at the end the seed and the best candidate are read on val and holdout
`--repeats` times. Nothing here changes production; everything lands under
evals/optimizer/turns-<stamp>/ (gitignored).
"""

from __future__ import annotations

import argparse
import difflib
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from agent.stages.classifier import (
    CLASSIFIER_PROMPT_VERSION,
    CLASSIFIER_SYSTEM_PROMPT,
    Classifier,
)
from agent.pipeline import Pipeline, TurnResult
from agent.scripts.evals.optimize_classifier import (
    COMPONENT,
    OUT,
    BudgetStop,
    Reflection,
    compact,
    git_sha,
    read,
    template_problem,
)
from config import settings
from evals.checks import NIGHT_END, turn_checks
from tests.support.graph_fixture import EVENTS, GRAPH
from tests.cases.test_turn_cases import build_pipeline, judge, play

RETRIEVER = Path(__file__).resolve().parents[3]
CASES = RETRIEVER / "evals" / "datasets" / "turns" / "test_cases.json"
SPLIT = RETRIEVER / "evals" / "datasets" / "turns" / "split.json"
# Dollars per case for the budget stop: the baseline run's turns suite
# (2026-11-17, $0.0252 over 32 cases, the language detector included).
TURN_USD = 0.0008

REFLECTION_TEMPLATE = """I use the instruction below as the system prompt of a query classifier for a live music chat. The classifier answers one JSON object per user message; code then matches the names it gives (city, venue, artist, festival) against a graph of events, turns `when` into dates and a distance into a radius, runs the search and writes a short reply from the events found.
```
<curr_param>
```

Here are conversations the whole system was run on with this instruction, over a fixed test graph: the user's turns, what the classifier answered on the last one, the events that came back (each described) and the reply, with feedback that says which expected events were shown or missed and which rules the reply broke.
```
<side_info>
```

Write an improved instruction. Rules you must keep:
- It is a Python str.format template: keep the six placeholders {today}, {weekday}, {time}, {location_note}, {previous} and {language_rule} exactly once each, and keep every other curly brace doubled ({{ and }}) exactly as written. A single stray brace breaks every call.
- Keep the JSON shape, the field names and the vocabularies (query types, moments, the `when` names) unchanged: code reads them by name.
- Only the classifier's fields decide which events come back: a missed or extra event means the classifier named the wrong thing or left a field empty. The reply's wording is another prompt's job, so add no rule about it.
- Change as little as possible. The instruction already passes most cases: sharpen or add a rule where the feedback shows a wrong reading, with one short example, and do not drop rules the feedback did not touch.
- Do not paste the test asks themselves as examples; state the rule they illustrate.

Provide the new instruction within ``` blocks."""


def load_cases() -> dict[str, list[dict]]:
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
    return buckets


def describe(hint: str) -> str:
    """A fixture event in the words the reflection model can reason with."""
    event = EVENTS.get(hint)
    if event is None:
        return hint
    venue = GRAPH["venues"].get(event["venue"], {})
    parts = [event["name"], f"at {event['venue']} in {venue.get('city', '?')}"]
    for key in ("genre", "format", "group"):
        if event.get(key):
            parts.append(f"{key} {event[key]}")
    parts.append(f"in {event['in_days']} days at {event['at']}")
    return f"{hint}: " + ", ".join(parts)


def frozen_pipeline() -> tuple[Pipeline, dict[str, str]]:
    """The test graph wiped and seeded as the suite does it, and the real
    Pipeline over it: uid -> fixture hint comes back with it."""
    from tests.support import graph_fixture

    if not graph_fixture.reachable():
        raise SystemExit(
            f"no test graph at {graph_fixture.TEST_URI}: run `make test-graph-up` first"
        )
    settings.neo4j_database = graph_fixture.TEST_DATABASE
    driver = graph_fixture.driver()
    with driver.session() as session:
        graph_fixture.apply_schema(session)
        uids = graph_fixture.seed(session)
    pipeline = build_pipeline(graph_fixture.read_client(driver))
    return pipeline, {uid: hint for hint, uid in uids.items()}


class TurnsAdapter:
    """GEPA's view of the turns suite: play the cases with a candidate prompt
    in the classifier's seat, score them by the suite's rules, and turn the
    misses into feedback for the reflection model."""

    propose_new_texts = None
    call_usd = TURN_USD

    def __init__(self, workers: int, pipeline: Pipeline, hint_of: dict[str, str]):
        self.workers, self.pipeline, self.hint_of = workers, pipeline, hint_of
        self.calls = 0
        # The client the classifier's model answers through (Claude or OpenAI).
        self.chat = pipeline.classifier.client

    def _one(self, case: dict) -> tuple[TurnResult | None, list[str], set[str]]:
        self.calls += 1
        now = datetime.now()
        if case["expect"].get("when") == "tonight" and now.hour < NIGHT_END:
            # The suite skips these before 06:00 (the fixture lacks the night
            # before); here the case is left out of the batch's score.
            return TurnResult(text="skipped"), [], set()
        try:
            result = play(self.pipeline, case)
        except Exception as e:  # a provider error is a miss, not a crash
            return None, [f"call failed: {type(e).__name__}: {str(e)[:200]}"], set()
        got = {self.hint_of.get(card.uid, card.uid) for card in result.cards}
        return result, judge(case, result, self.hint_of, self.pipeline.client, now), got

    def evaluate(self, batch, candidate, capture_traces=False):
        from gepa.core.adapter import EvaluationBatch

        prompt = candidate[COMPONENT]
        bad = template_problem(prompt)
        if bad:
            traces = [self._trace(case, None, [bad], set()) for case in batch]
            return EvaluationBatch(
                outputs=[None] * len(batch),
                scores=[0.0] * len(batch),
                trajectories=traces if capture_traces else None,
            )
        # The candidate takes production's seat; nothing else in the pipeline moves.
        self.pipeline.classifier = Classifier(self.chat, system_prompt=prompt)
        with ThreadPoolExecutor(self.workers) as pool:
            runs = list(pool.map(self._one, batch))
        outputs, scores, traces = [], [], []
        for case, (result, problems, got) in zip(batch, runs, strict=True):
            scores.append(
                0.0
                if result is None
                else max(0.0, 1 - len(problems) / max(1, turn_checks(case)))
            )
            outputs.append(
                {"id": case["id"], "passed": not problems, "problems": problems}
            )
            traces.append(self._trace(case, result, problems, got))
        return EvaluationBatch(
            outputs=outputs,
            scores=scores,
            trajectories=traces if capture_traces else None,
        )

    @staticmethod
    def _trace(
        case: dict, result: TurnResult | None, problems: list[str], got: set[str]
    ) -> dict:
        return {
            "id": case["id"],
            "turns": case["turns"],
            "language": case["language"],
            "location": bool(case.get("location")),
            "expected": case["expect"],
            "classification": compact(result.classification)
            if result is not None and result.classification is not None
            else None,
            "shown": sorted(got),
            "reply": result.text if result is not None else None,
            "problems": problems,
        }

    def make_reflective_dataset(self, candidate, eval_batch, components_to_update):
        records = []
        for t in eval_batch.trajectories or []:
            expect = t["expected"]
            wanted = {
                key: [describe(h) for h in expect[key]]
                for key in ("shows", "hides")
                if expect.get(key)
            }
            for key in ("only", "no_cards", "asks_back", "when"):
                if expect.get(key):
                    wanted[key] = expect[key]
            if t["problems"]:
                feedback = (
                    "Wrong: "
                    + "; ".join(t["problems"])
                    + ". Expected: "
                    + json.dumps(wanted, ensure_ascii=False)
                    + ". Code matches the names the classifier gives against the graph,"
                    " fills the dates from `when`, carries the previous search on a"
                    " refinement and writes the reply from the events found: only the"
                    " fields the classifier names decide which events come back."
                )
            else:
                feedback = "Correct: the expected events came back and the reply kept its rules."
            records.append(
                {
                    "Inputs": {
                        "turns": t["turns"],
                        "language": t["language"],
                        "location shared": "yes" if t["location"] else "no",
                    },
                    "Generated Outputs": json.dumps(
                        {
                            "classification of the last turn": t["classification"],
                            "events shown": [describe(h) for h in t["shown"]],
                            "reply": t["reply"],
                        },
                        ensure_ascii=False,
                    ),
                    "Feedback": feedback,
                }
            )
        return {components_to_update[0]: records}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--max-metric-calls",
        type=int,
        default=400,
        help="cases GEPA may play",
    )
    parser.add_argument(
        "--max-usd", type=float, default=2.00, help="hard stop, estimated dollars"
    )
    parser.add_argument("--workers", type=int, default=4, help="parallel cases")
    parser.add_argument(
        "--repeats",
        type=int,
        default=3,
        help="reads of seed and best on val and holdout",
    )
    parser.add_argument("--reflection-model", default="gpt-6.1-terra")
    parser.add_argument("--reflection-effort", default="low")
    parser.add_argument(
        # Six, as for the classifier: a batch with no miss is skipped, and the
        # suite passes about four cases in five.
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

    buckets = load_cases()
    sizes = {key: len(cases) for key, cases in buckets.items()}
    estimate = (
        args.max_metric_calls * TURN_USD
        + 2 * args.repeats * (sizes["val"] + sizes["holdout"]) * TURN_USD
        + 25 * 0.03
    )
    print(
        f"classifier prompt {CLASSIFIER_PROMPT_VERSION} on {settings.classifier_model}, "
        f"query builder {settings.query_builder_model}, composer {settings.composer_model}; "
        f"turns cases train {sizes['train']} / val {sizes['val']} / holdout {sizes['holdout']}; "
        f"reflection {args.reflection_model} {args.reflection_effort}; "
        f"budget {args.max_metric_calls} cases, ${args.max_usd:.2f} stop, "
        f"about ${estimate:.2f} if the budget is spent"
    )
    if args.dry_run:
        return

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = OUT / f"turns-{stamp}"
    out.mkdir(parents=True, exist_ok=True)
    pipeline, hint_of = frozen_pipeline()
    adapter = TurnsAdapter(args.workers, pipeline, hint_of)
    seed = CLASSIFIER_SYSTEM_PROMPT
    (out / "seed_prompt.txt").write_text(seed, encoding="utf-8")
    result: dict = {
        "stamp": stamp,
        "suite": "turns",
        "git_sha": git_sha(),
        "prompt_version": CLASSIFIER_PROMPT_VERSION,
        "models": {
            "classifier": settings.classifier_model,
            "query_builder": settings.query_builder_model,
            "composer": settings.composer_model,
        },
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
            logger=StdOutLogger(),  # not the file logger: see optimize_classifier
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
            f"cases played, {reflection.calls} reflections"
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

    result["cases_played"] = adapter.calls
    result["estimated_usd"] = round(
        adapter.calls * TURN_USD + (result.get("gepa", {}).get("reflection_usd") or 0),
        4,
    )
    result["seconds"] = round(time.time() - started)
    (out / "result.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(
        f"{adapter.calls} cases played, about ${result['estimated_usd']:.2f}, {result['seconds']} s -> {out}"
    )


if __name__ == "__main__":
    main()
