/**
 * The model bench section's arithmetic, in the Experiments tab
 * (docs/plans/done/model-bench.md): the bench's runs,
 * one per role, model and repeat, folded into one line per model. Nothing is
 * estimated: a number no run measured is null, and the tab shows "—".
 *
 * A known gap counts as a miss, as on the AI tab (decision 2026-10-29): the
 * dataset's label is the truth.
 */
import type { BenchRun } from "@/admin/api/console";
import { ratio } from "@/admin/tabs/metrics";

/** The roles with a tab. Runs of the query builder (retired 2026-12-28) stay in the
 * database and match none. */
export const ROLES = ["classifier", "composer"] as const;
export type Role = (typeof ROLES)[number];

/** Cases judged in a run: passes plus misses, skips left out. */
export const scored = (run: BenchRun) => run.passed + run.failed + run.xfailed;
export const runRate = (run: BenchRun) => ratio(run.passed, scored(run));

const mean = (values: (number | null)[]): number | null => {
  const known = values.filter((v): v is number => v !== null && v !== undefined);
  return known.length ? known.reduce((a, b) => a + Number(b), 0) / known.length : null;
};
const sum = (runs: BenchRun[], pick: (run: BenchRun) => number) =>
  runs.reduce((n, run) => n + Number(pick(run)), 0);

/** pass / miss per case, a skip says nothing. */
const verdict = (outcome: string): "pass" | "miss" | null =>
  outcome === "passed" || outcome === "xpassed"
    ? "pass"
    : outcome === "failed" || outcome === "xfailed"
      ? "miss"
      : null;

const caseKey = (c: { suite: string; id: string }) => `${c.suite}/${c.id}`;

export interface Filters {
  sha: string;
  version: string;
}

/** The role's runs under the filters; partial runs (a budget stop, a crash)
 * are left out of every number and only counted. */
export function select(runs: BenchRun[], role: Role, filters: Filters) {
  const mine = runs.filter(
    (r) =>
      r.role === role &&
      (!filters.sha || r.git_sha === filters.sha) &&
      (!filters.version || r.prompt_version === filters.version),
  );
  const whole = mine.filter((r) => !r.partial);
  return {
    runs: whole,
    partial: mine.length - whole.length,
    versions: new Set(whole.map((r) => r.prompt_version ?? "")).size,
    suites: new Set(whole.map((r) => r.suites ?? "")).size,
  };
}

/** The values a filter can take for a role, newest first. */
export function options(runs: BenchRun[], role: Role, field: "git_sha" | "prompt_version") {
  const seen = new Map<string, string>();
  for (const run of runs) {
    const value = run[field];
    if (run.role === role && value && (seen.get(value) ?? "") < run.ran_at) {
      seen.set(value, run.ran_at);
    }
  }
  return [...seen.entries()].sort((a, b) => b[1].localeCompare(a[1])).map(([value]) => value);
}

export interface ModelStat {
  model: string;
  label: string;
  baseline: boolean;
  reasoning: string | null;
  runs: BenchRun[];
  priceIn: number | null;
  priceOut: number | null;
  cases: number;
  rate: number | null;
  rateMin: number | null;
  rateMax: number | null;
  flaky: number;
  latencyP50: number | null;
  latencyP95: number | null;
  ttftP50: number | null;
  ttftP95: number | null;
  tokensIn: number | null;
  tokensOut: number | null;
  tokensReasoning: number | null;
  costPerRun: number | null;
  costPer100: number | null;
  costPerPass: number | null;
  errorRate: number | null;
  uncosted: number;
}

/** Cases whose verdict changed between this model's repeats. */
export function flaky(runs: BenchRun[]): string[] {
  const seen = new Map<string, Set<string>>();
  for (const run of runs) {
    for (const c of run.cases) {
      const v = verdict(c.outcome);
      if (v) seen.set(caseKey(c), (seen.get(caseKey(c)) ?? new Set()).add(v));
    }
  }
  return [...seen.entries()].filter(([, verdicts]) => verdicts.size > 1).map(([key]) => key);
}

/** One line per model, cheapest first. Latency columns are the mean over the
 * runs of each run's own percentile. */
export function stats(runs: BenchRun[]): ModelStat[] {
  const byModel = new Map<string, BenchRun[]>();
  for (const run of runs) byModel.set(run.model, [...(byModel.get(run.model) ?? []), run]);
  return [...byModel.entries()]
    .map(([model, mine]) => {
      const rates = mine.map(runRate).filter((r): r is number => r !== null);
      const latest = mine.reduce((a, b) => (a.ran_at > b.ran_at ? a : b));
      const judged = sum(mine, scored);
      const cost = sum(mine, (r) => r.cost_usd);
      return {
        model,
        label: latest.label ?? model,
        baseline: mine.some((r) => r.baseline),
        reasoning: latest.reasoning,
        runs: mine,
        priceIn: latest.price_in,
        priceOut: latest.price_out,
        cases: Math.max(...mine.map(scored)),
        rate: mean(rates),
        rateMin: rates.length ? Math.min(...rates) : null,
        rateMax: rates.length ? Math.max(...rates) : null,
        flaky: flaky(mine).length,
        latencyP50: mean(mine.map((r) => r.latency_p50_ms)),
        latencyP95: mean(mine.map((r) => r.latency_p95_ms)),
        ttftP50: mean(mine.map((r) => r.ttft_p50_ms)),
        ttftP95: mean(mine.map((r) => r.ttft_p95_ms)),
        tokensIn: mean(mine.map((r) => r.prompt_tokens)),
        tokensOut: mean(mine.map((r) => r.completion_tokens)),
        tokensReasoning: mean(mine.map((r) => r.reasoning_tokens)),
        costPerRun: mean(mine.map((r) => r.cost_usd)),
        costPer100: judged ? (cost / judged) * 100 : null,
        costPerPass: ratio(cost, sum(mine, (r) => r.passed)),
        errorRate: ratio(sum(mine, (r) => r.errors), sum(mine, (r) => r.calls)),
        uncosted: sum(mine, (r) => r.uncosted_calls),
      };
    })
    .sort((a, b) => (a.costPerRun ?? Infinity) - (b.costPerRun ?? Infinity));
}

export const baselineOf = (all: ModelStat[]) => all.find((s) => s.baseline) ?? null;

/** The models no other beats on both quality and cost: nothing at least as
 * good for at most the price, better on one of the two. */
export function pareto(all: ModelStat[]): Set<string> {
  const front = new Set<string>();
  const points = all.filter((s) => s.rate !== null && s.costPerRun !== null);
  for (const p of points) {
    const beaten = points.some(
      (q) =>
        q !== p &&
        q.costPerRun! <= p.costPerRun! &&
        q.rate! >= p.rate! &&
        (q.costPerRun! < p.costPerRun! || q.rate! > p.rate!),
    );
    if (!beaten) front.add(p.model);
  }
  return front;
}

/** The suggestion: the cheapest model whose pass rate is within `points` of
 * the baseline's. The baseline itself when nothing cheaper holds up. */
export function cheapestNearBaseline(all: ModelStat[], points = 2): ModelStat | null {
  const base = baselineOf(all);
  if (!base || base.rate === null) return null;
  return (
    all
      .filter((s) => s.rate !== null && s.costPerRun !== null)
      .filter((s) => s.rate! >= base.rate! - points / 100)
      .sort((a, b) => a.costPerRun! - b.costPerRun!)[0] ?? null
  );
}

/** Each repeat's verdict on a case, in repeat order: "pass", "miss" or null. */
const marks = (runs: BenchRun[], key: string) =>
  [...runs]
    .sort((a, b) => a.repeat - b.repeat || a.ran_at.localeCompare(b.ran_at))
    .map((run) => {
      const c = run.cases.find((x) => caseKey(x) === key);
      return c ? verdict(c.outcome) : null;
    });

const passShare = (verdicts: ("pass" | "miss" | null)[]) => {
  const judged = verdicts.filter((v) => v !== null);
  return judged.length ? judged.filter((v) => v === "pass").length / judged.length : null;
};

export interface CaseDiff {
  key: string;
  baseline: ("pass" | "miss" | null)[];
  model: ("pass" | "miss" | null)[];
}

/** The cases where a model's share of passes differs from the baseline's. */
export function differences(model: ModelStat, base: ModelStat): CaseDiff[] {
  const keys = new Set([...model.runs, ...base.runs].flatMap((r) => r.cases.map(caseKey)));
  const out: CaseDiff[] = [];
  for (const key of [...keys].sort()) {
    const theirs = marks(model.runs, key);
    const ours = marks(base.runs, key);
    const a = passShare(theirs);
    const b = passShare(ours);
    if (a !== null && b !== null && a !== b) out.push({ key, baseline: ours, model: theirs });
  }
  return out;
}

/** Small amounts keep two significant figures: $0.00042, not $0.000. */
export function dollars(n: number | null): string {
  if (n === null) return "—";
  if (n === 0) return "$0";
  return n >= 1 ? `$${n.toFixed(2)}` : `$${Number(n.toPrecision(2))}`;
}

/** "+3.2 pts" / "−1.0 pts" against the baseline, "" for the baseline itself. */
export function pointsVs(rate: number | null, base: number | null): string {
  if (rate === null || base === null) return "—";
  const d = (rate - base) * 100;
  return `${d >= 0 ? "+" : "−"}${Math.abs(d).toFixed(1)} pts`;
}

/** "×0.12" of the baseline's cost per run. */
export function timesVs(value: number | null, base: number | null): string {
  if (value === null || base === null || base === 0) return "—";
  return `×${Number((value / base).toPrecision(2))}`;
}
