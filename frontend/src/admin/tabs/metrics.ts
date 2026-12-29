import type { Ai, EvalRun, Pair, Percentiles, Product } from "@/admin/api/console";

/**
 * The arithmetic the AI and Product tabs share, and their "what to improve"
 * rules (docs/plans/done/admin-metrics.md). Fixed rules in code, the triage.ts
 * way: every line names the number, the window and where the fix belongs, so
 * the owner can check it rather than trust it. No model call.
 */

/** part / whole, or null when there is nothing to divide: never a made-up 0%. */
export const ratio = (part: number, whole: number): number | null =>
  whole > 0 ? part / whole : null;

export const pct = (r: number | null): string => (r === null ? "—" : `${Math.round(r * 100)}%`);

export function ms(n: number | null | undefined): string {
  if (n === null || n === undefined) return "—";
  if (n >= 10_000) return `${Math.round(n / 1000)} s`;
  if (n >= 1000) return `${(n / 1000).toFixed(1)} s`;
  return `${Math.round(n)} ms`;
}

export const usd = (n: number) => `$${n.toFixed(n < 1 ? 3 : 2)}`;

/** "▲ 12% vs previous 30 days" for a count. */
export function change(pair: Pair, days: number): string {
  const { now, prev } = pair;
  if (prev === 0) return now === 0 ? `none in the previous ${days} days either` : `none in the previous ${days} days`;
  const r = (now - prev) / prev;
  if (Math.abs(r) < 0.005) return `same as the previous ${days} days`;
  return `${r > 0 ? "▲" : "▼"} ${Math.abs(Math.round(r * 100))}% vs previous ${days} days`;
}

/** "▲ 4 pts vs previous 30 days" for a rate; nothing to compare reads as such. */
export function pointsChange(now: number | null, prev: number | null, days: number): string {
  if (now === null || prev === null) return `nothing to compare in the previous ${days} days`;
  const points = Math.round((now - prev) * 100);
  if (points === 0) return `same as the previous ${days} days`;
  return `${points > 0 ? "▲" : "▼"} ${Math.abs(points)} pts vs previous ${days} days`;
}

/** A rate per window: part.now / whole.now and part.prev / whole.prev. */
export const rates = (part: Pair, whole: Pair) => ({
  now: ratio(part.now, whole.now),
  prev: ratio(part.prev, whole.prev),
});

// ── eval runs ───────────────────────────────────────────────────────────────

type Counts = Pick<EvalRun, "passed" | "failed" | "xfailed">;

const good = (outcome: string) => outcome === "passed" || outcome === "xpassed";

/**
 * Share of judged cases that pass. A known gap (xfailed) is a case the model
 * gets wrong against its label, so it counts against: the accuracy is the
 * label's, not the test file's.
 */
export const passRate = (runs: Counts[]): number | null => {
  const passed = runs.reduce((n, r) => n + r.passed, 0);
  const judged = runs.reduce((n, r) => n + r.passed + r.failed + r.xfailed, 0);
  return ratio(passed, judged);
};

/** Pass rate over the cases carrying a tag (multi_turn, clarification, user, leg:*). */
export function tagRate(run: EvalRun | undefined, tag: string): { rate: number; n: number } | null {
  const cases = (run?.cases ?? []).filter((c) => c.tags.includes(tag) && c.outcome !== "skipped");
  if (cases.length === 0) return null;
  return { rate: cases.filter((c) => good(c.outcome)).length / cases.length, n: cases.length };
}

/**
 * Cases that passed in the run before and fail now, and the other way round.
 * `held` counts the cases that passed before and were judged again: the
 * regression rate's denominator.
 */
export function flips(
  latest?: EvalRun,
  previous?: EvalRun,
): { broke: string[]; fixed: string[]; held: number } {
  if (!latest || !previous) return { broke: [], fixed: [], held: 0 };
  const before = new Map(previous.cases.map((c) => [c.id, c.outcome]));
  const broke: string[] = [];
  const fixed: string[] = [];
  let held = 0;
  for (const c of latest.cases) {
    const was = before.get(c.id);
    if (!was || was === "skipped" || c.outcome === "skipped") continue;
    if (good(was)) held += 1;
    if (good(was) && !good(c.outcome)) broke.push(c.id);
    if (!good(was) && good(c.outcome)) fixed.push(c.id);
  }
  return { broke, fixed, held };
}

export interface Suite {
  name: string;
  latest: EvalRun;
  previous?: EvalRun;
  rate: number | null;
  previousRate: number | null;
  broke: string[];
  fixed: string[];
  held: number;
}

/** Of the cases that passed in the run before, the share that fails now. */
export function regressionRate(all: Suite[]): { rate: number | null; broke: number; held: number } {
  const broke = all.reduce((n, s) => n + s.broke.length, 0);
  const held = all.reduce((n, s) => n + s.held, 0);
  return { rate: ratio(broke, held), broke, held };
}

export function suites(ai: Ai): Suite[] {
  const previous = new Map(ai.evals.previous.map((r) => [r.suite, r]));
  return ai.evals.latest.map((latest) => {
    const before = previous.get(latest.suite);
    return {
      name: latest.suite,
      latest,
      previous: before,
      rate: passRate([latest]),
      previousRate: before ? passRate([before]) : null,
      ...flips(latest, before),
    };
  });
}

/** The latest run's pass rate over several suites taken as one. */
export function suitesRate(ai: Ai, names: string[]): { rate: number | null; n: number } {
  const runs = ai.evals.latest.filter((r) => names.includes(r.suite));
  return {
    rate: passRate(runs),
    n: runs.reduce((n, r) => n + r.passed + r.failed + r.xfailed, 0),
  };
}

/** The retrieval legs (template, nearby, ...) the labeled cases exercise. */
export function legs(ai: Ai): { leg: string; n: number; rate: number }[] {
  const run = ai.evals.latest.find((r) => r.suite === "retrieval");
  const tags = new Set((run?.cases ?? []).flatMap((c) => c.tags.filter((t) => t.startsWith("leg:"))));
  return [...tags].sort().map((tag) => {
    const r = tagRate(run, tag)!;
    return { leg: tag.slice(4), n: r.n, rate: r.rate };
  });
}

// ── what to improve ─────────────────────────────────────────────────────────

export interface Opportunity {
  /** What is wrong, with the number in it. */
  text: string;
  /** Where the evidence or the fix lives: a plan file or a console tab. */
  where: string;
}

const STALE_EVAL_DAYS = 14;
const SUITE_FLOOR = 0.9;
const ERROR_RATE = 0.05;
const ERROR_MIN_TURNS = 20;
const EMPTY_RISE = 0.1;
const EMPTY_MIN_SEARCHES = 10;
const SLOWER = 4 / 3;
const REFUSED_RATE = 0.1;
const REFUSED_MIN = 5;
const MODE_MIN = 3;

/** Which plan owns a suite's fixes. */
const SUITE_PLAN: Record<string, string> = {
  classifier: "docs/plans/done/retrieval-accuracy.md",
  clarifier: "docs/plans/done/retrieval-accuracy.md",
  query_generation: "docs/plans/done/retrieval-accuracy.md",
  retrieval: "docs/plans/done/retrieval-accuracy.md",
  retrieval_vector: "docs/plans/done/retrieval-accuracy.md",
  resolver: "docs/plans/name-aliases.md",
  answer_quality: "docs/plans/guardrails.md",
  safety: "docs/plans/guardrails.md",
};

const version = (run?: EvalRun) =>
  run ? [run.prompt_version, run.model, run.git_sha].filter(Boolean).join(" · ") || "no version" : "";

export function aiOpportunities(ai: Ai, today = new Date()): Opportunity[] {
  const out: Opportunity[] = [];
  const days = ai.window_days;
  const r = ai.retriever;

  const newest = ai.evals.latest.map((run) => Date.parse(run.ran_at)).sort((a, b) => b - a)[0];
  if (newest === undefined) {
    out.push({
      text: "No eval run is stored yet, so no accuracy number can be shown.",
      where: "run make evals",
    });
  } else {
    const age = Math.floor((today.getTime() - newest) / 86_400_000);
    if (age > STALE_EVAL_DAYS) {
      out.push({ text: `The last eval run is ${age} days old.`, where: "run make evals" });
    }
  }

  for (const s of suites(ai)) {
    if (s.broke.length > 0) {
      out.push({
        text:
          `${s.name}: ${s.broke.length > 1 ? `${s.broke.length} cases` : "1 case"} passed in the run before and ` +
          `${s.broke.length > 1 ? "fail" : "fails"} now ` +
          `(${s.broke.slice(0, 3).join(", ")}${s.broke.length > 3 ? ", …" : ""}); ${version(s.previous)} → ${version(s.latest)}.`,
        where: SUITE_PLAN[s.name] ?? "docs/plans/done/evals-and-monitoring.md",
      });
    } else if (s.rate !== null && s.rate < SUITE_FLOOR) {
      out.push({
        text: `${s.name} passes ${pct(s.rate)} of its labeled cases.`,
        where: SUITE_PLAN[s.name] ?? "docs/plans/done/evals-and-monitoring.md",
      });
    }
  }

  const errorRate = ratio(r.errored.now, r.all_turns.now);
  if (r.all_turns.now >= ERROR_MIN_TURNS && errorRate !== null && errorRate > ERROR_RATE) {
    const top = r.error_kinds[0];
    out.push({
      text: `${pct(errorRate)} of turns hit a pipeline error in ${days} days${top ? `; most are "${top.kind}" (${top.n})` : ""}.`,
      where: "Problems tab",
    });
  }
  if (r.timeouts.now > 0) {
    out.push({
      text: `${r.timeouts.now} turn${r.timeouts.now > 1 ? "s" : ""} timed out in ${days} days.`,
      where: "docs/plans/done/retrieval-accuracy.md",
    });
  }

  const empty = rates(r.empty, r.turns);
  if (
    r.turns.now >= EMPTY_MIN_SEARCHES &&
    r.turns.prev >= EMPTY_MIN_SEARCHES &&
    empty.now !== null &&
    empty.prev !== null &&
    empty.now - empty.prev >= EMPTY_RISE
  ) {
    out.push({
      text: `Searches finding nothing rose from ${pct(empty.prev)} to ${pct(empty.now)}.`,
      where: "Usage tab, missed asks",
    });
  }

  if (r.latency.p95 !== null && r.latency_prev.p95 && r.latency.p95 > r.latency_prev.p95 * SLOWER) {
    out.push({
      text: `Answers got slower: 1 in 20 takes ${ms(r.latency.p95)}, up from ${ms(r.latency_prev.p95)}.`,
      where: "docs/plans/done/retrieval-accuracy.md",
    });
  }

  const p = ai.publisher;
  const refused = p.creates.now - p.published.now;
  const refusedRate = ratio(refused, p.creates.now);
  if (p.creates.now >= REFUSED_MIN && refusedRate !== null && refusedRate > REFUSED_RATE) {
    const top = p.by_verdict
      .filter((v) => v.kind === "create" && !["created", "adopted"].includes(v.verdict))
      .sort((a, b) => b.n - a.n)[0];
    out.push({
      text: `${pct(refusedRate)} of publishes were refused${top ? `, most as "${top.verdict}" (${top.n})` : ""}.`,
      where: top?.verdict === "duplicate" ? "docs/plans/dedup.md" : "Problems tab, failed publishes",
    });
  }

  const mode = r.labels.by_mode[0];
  if (mode && mode.n >= MODE_MIN) {
    out.push({
      text: `Your labels put most wrong answers under "${mode.mode}" (${mode.n} of ${r.labels.wrong}).`,
      where: "docs/plans/done/real-user-feedback.md",
    });
  }

  if (!ai.costs.updated_at) {
    out.push({
      text: "No model cost is recorded, so cost per successful task is unknown.",
      where: "docs/plans/done/production-tracing.md (make traces, Phoenix up)",
    });
  }
  return out;
}

const ACTIVATION_FLOOR = 0.4;
const ACTIVATION_MIN = 5;
const D7_FLOOR = 0.2;
const D7_MIN = 5;
const ZERO_RATE = 0.3;
const ABANDON_RATE = 0.3;
const REFORMULATE_RATE = 0.25;
const SESSIONS_MIN = 5;
const SLOW_P95_MS = 10_000;
const API_FAIL_RATE = 0.02;
const API_MIN = 50;
const COMPLETION_FLOOR = 0.5;
const SUBMISSIONS_MIN = 4;

/** D1, D7 or D30 over every cohort whose first 1, 7 or 30 days are over. */
export function retention(product: Product, days: 1 | 7 | 30): { rate: number | null; n: number } {
  const size = `size_d${days}` as const;
  const back = `d${days}` as const;
  const n = product.users.cohorts.reduce((sum, c) => sum + c[size], 0);
  return { rate: ratio(product.users.cohorts.reduce((sum, c) => sum + c[back], 0), n), n };
}

export function productOpportunities(product: Product): Opportunity[] {
  const out: Opportunity[] = [];
  const days = product.window_days;
  const { users, sessions, discovery } = product;

  const activation = ratio(users.activation.activated.now, users.activation.signups.now);
  if (users.activation.signups.now >= ACTIVATION_MIN && activation !== null && activation < ACTIVATION_FLOOR) {
    out.push({
      text: `Only ${pct(activation)} of the ${users.activation.signups.now} sign-ups found an event within a week.`,
      where: "Usage tab, demand vs supply",
    });
  }

  const week = retention(product, 7);
  if (week.n >= D7_MIN && week.rate !== null && week.rate < D7_FLOOR) {
    out.push({
      text: `${pct(week.rate)} of signed-in users come back within 7 days (${week.n} users with a full week).`,
      where: "docs/plans/launch-city.md",
    });
  }

  const zero = ratio(discovery.empty.now, discovery.searches.now);
  if (discovery.searches.now >= EMPTY_MIN_SEARCHES && zero !== null && zero > ZERO_RATE) {
    const worst = [...discovery.by_kind].sort((a, b) => b.empty - a.empty)[0];
    out.push({
      text:
        `${pct(zero)} of searches found nothing` +
        (worst && worst.empty > 0 ? `; the most are "${worst.kind}" asks (${worst.empty} of ${worst.searches}).` : "."),
      where: worst?.kind === "near me" ? "docs/plans/done/retrieval-accuracy.md" : "Usage tab, missed asks",
    });
  }

  if (sessions.sessions.now >= SESSIONS_MIN) {
    const abandoned = ratio(sessions.abandoned.now, sessions.sessions.now);
    if (abandoned !== null && abandoned > ABANDON_RATE) {
      out.push({
        text: `${pct(abandoned)} of signed-in conversations end on a search that found nothing or failed.`,
        where: "docs/plans/done/retrieval-accuracy.md",
      });
    }
    const reformulated = ratio(sessions.reformulated.now, sessions.sessions.now);
    if (reformulated !== null && reformulated > REFORMULATE_RATE) {
      out.push({
        text: `${pct(reformulated)} of signed-in conversations ask again after an empty answer.`,
        where: "docs/plans/done/retrieval-accuracy.md",
      });
    }
  }

  if ((product.latency.p95 ?? 0) > SLOW_P95_MS) {
    out.push({
      text: `1 in 20 answers takes over ${ms(product.latency.p95)} end to end.`,
      where: "docs/plans/done/retrieval-accuracy.md",
    });
  }

  const failed = ratio(product.errors.failed.now, product.errors.requests.now);
  if (product.errors.requests.now >= API_MIN && failed !== null && failed > API_FAIL_RATE) {
    out.push({
      text: `${pct(failed)} of API requests failed in ${days} days.`,
      where: "Problems tab, failed requests",
    });
  }

  const pub = product.publishers;
  if (pub.pros > 0 && pub.published.now === 0) {
    out.push({
      text: `No pro published an event in ${days} days (${pub.pros} pro account${pub.pros > 1 ? "s" : ""}).`,
      where: "docs/plans/promote.md",
    });
  }
  const completion = ratio(pub.published.now, pub.submissions.now);
  if (pub.submissions.now >= SUBMISSIONS_MIN && completion !== null && completion < COMPLETION_FLOOR) {
    out.push({
      text: `Pro chats end in a publication ${pct(completion)} of the time (${pub.published.now} of ${pub.submissions.now}).`,
      where: "docs/plans/promote.md",
    });
  }

  if ("error" in product.graph) {
    out.push({ text: "The graph did not answer, so supply is unknown.", where: "Problems tab, service health" });
  } else if (product.graph.upcoming === 0) {
    out.push({ text: "The graph holds no upcoming event.", where: "docs/plans/scheduler.md" });
  }
  return out;
}

/** Latency as three numbers on one line. */
export const percentiles = (p: Percentiles) => `${ms(p.p50)} · ${ms(p.p95)} · ${ms(p.p99)}`;
