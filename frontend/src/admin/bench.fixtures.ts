import type { BenchRun } from "@/admin/api/console";

/** A bench run with three composer cases; override what a test is about. */
export function benchRun(over: Partial<BenchRun> = {}): BenchRun {
  return {
    ran_at: "2026-11-07T12:00:00Z",
    bench: "20261107T120000Z",
    role: "composer",
    model: "openai/gpt-4o-2024-08-06",
    label: "GPT-4o",
    reasoning: "default",
    repeat: 1,
    baseline: true,
    git_sha: "abc1234",
    prompt_version: "answer_quality v3",
    suites: "answer_quality",
    passed: 3,
    failed: 0,
    xfailed: 0,
    skipped: 0,
    calls: 3,
    errors: 0,
    timeouts: 0,
    empty: 0,
    invalid_json: 0,
    uncosted_calls: 0,
    prompt_tokens: 3000,
    completion_tokens: 300,
    reasoning_tokens: 0,
    cached_tokens: 0,
    cost_usd: 0.03,
    price_in: 2.5,
    price_out: 10,
    latency_p50_ms: 1200,
    latency_p95_ms: 2000,
    ttft_p50_ms: 400,
    ttft_p95_ms: 700,
    providers: { OpenAI: 3 },
    harness_calls: 3,
    duration_ms: 9000,
    partial: false,
    cases: ["a", "b", "c"].map((id) => ({
      suite: "answer_quality",
      id,
      outcome: "passed",
      ms: 1000,
      usd: 0.01,
    })),
    ...over,
  };
}

const outcomes = (...o: string[]) =>
  o.map((outcome, i) => ({ suite: "answer_quality", id: "abc".charAt(i), outcome, ms: 900, usd: 0.0001 }));

/** Baseline GPT-4o 3/3 twice; a cheap model at 3/3 then 2/3 (case c is flaky);
 * a dearer one at 2/3 twice; one partial run that must not count. */
export function bench(): { window_days: number; runs: BenchRun[] } {
  const cheap = { model: "vendor/cheap", label: "Cheap", baseline: false, reasoning: "none" };
  const dear = { model: "vendor/dear", label: "Dear", baseline: false, reasoning: "low" };
  return {
    window_days: 30,
    runs: [
      benchRun({ repeat: 1 }),
      benchRun({ repeat: 2, latency_p50_ms: 1000 }),
      benchRun({ ...cheap, repeat: 1, cost_usd: 0.001, latency_p50_ms: 500, ttft_p50_ms: 200 }),
      benchRun({
        ...cheap,
        repeat: 2,
        passed: 2,
        failed: 1,
        cost_usd: 0.003,
        latency_p50_ms: 700,
        ttft_p50_ms: 300,
        errors: 1,
        cases: outcomes("passed", "passed", "failed"),
      }),
      benchRun({ ...dear, repeat: 1, passed: 2, xfailed: 1, cost_usd: 0.09, cases: outcomes("passed", "xfailed", "passed") }),
      benchRun({ ...dear, repeat: 2, passed: 2, xfailed: 1, cost_usd: 0.09, cases: outcomes("passed", "xfailed", "passed") }),
      benchRun({ ...dear, repeat: 3, passed: 0, failed: 3, partial: true, cost_usd: 0.5 }),
      benchRun({
        role: "classifier",
        model: "vendor/cls",
        label: "Cls",
        baseline: false,
        git_sha: "def5678",
      }),
    ],
  };
}
