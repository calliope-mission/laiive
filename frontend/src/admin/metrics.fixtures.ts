/**
 * Test data for the AI and Product tabs: a quiet window where nothing trips a
 * rule. Tests copy it and change the one thing they are about.
 */
import type { Ai, EvalRun, Product } from "@/admin/api/console";

const pair = (now: number, prev: number) => ({ now, prev });
const flat = { p50: 1200, p95: 3000, p99: 4000 };

export function run(over: Partial<EvalRun> = {}): EvalRun {
  return {
    ran_at: "2026-10-28T09:00:00Z",
    suite: "classifier",
    prompt_version: "v14",
    model: "gpt-4o-mini",
    git_sha: "bbb1111",
    // The counts are a real suite's size; the case list is the few a test reads.
    passed: 30,
    failed: 0,
    xfailed: 1,
    skipped: 0,
    cases: [
      { id: "a", outcome: "passed", tags: [] },
      { id: "b", outcome: "passed", tags: ["multi_turn"] },
      { id: "c", outcome: "passed", tags: ["clarification"] },
      { id: "gap", outcome: "xfailed", tags: [] },
    ],
    duration_ms: 1000,
    ...over,
  };
}

export function ai(): Ai {
  return {
    window_days: 30,
    retriever: {
      turns: pair(40, 40),
      success: pair(30, 30),
      empty: pair(9, 9),
      errored: pair(1, 1),
      all_turns: pair(50, 50),
      clarified: pair(4, 3),
      timeouts: pair(0, 0),
      by_day: [{ day: "2026-10-27", turns: 4, success: 3, empty: 1, errored: 0 }],
      error_kinds: [],
      latency: flat,
      latency_prev: flat,
      gateway_latency: { p50: 2000, p95: 5000, p99: 7000 },
      http: { requests: pair(60, 60), failed: pair(1, 1), server_errors: pair(0, 0) },
      labels: { right: 4, wrong: 1, by_mode: [{ mode: "location-and-distance", n: 1 }] },
    },
    publisher: {
      creates: pair(10, 8),
      published: pair(10, 8),
      edits: pair(2, 1),
      edits_ok: pair(2, 1),
      by_verdict: [{ kind: "create", verdict: "created", n: 10 }],
      by_day: [{ day: "2026-10-27", published: 2, refused: 0 }],
      latency: { p50: 300, p95: 600, p99: 700 },
    },
    costs: {
      total: 1.2,
      tokens: 90_000,
      by_project: [
        { project: "prod-laiive-retriever", cost: 0.8, tokens: 60_000 },
        { project: "laiive-retriever", cost: 0.4, tokens: 30_000 },
      ],
      days: 20,
      updated_at: "2026-10-28T08:00:00Z",
    },
    evals: {
      latest: [run(), run({ suite: "retrieval", prompt_version: null, model: null, passed: 2, xfailed: 0, cases: [
        { id: "r1", outcome: "passed", tags: ["leg:template"] },
        { id: "r2", outcome: "passed", tags: ["leg:nearby"] },
      ] })],
      previous: [run({ ran_at: "2026-10-21T09:00:00Z", prompt_version: "v13", git_sha: "aaa0000" })],
      runs: [
        { ...run(), cases: undefined } as unknown as Omit<EvalRun, "cases">,
      ],
    },
  };
}

export function product(): Product {
  return {
    window_days: 30,
    users: {
      new: pair(10, 8),
      wau: pair(6, 5),
      mau: pair(12, 10),
      dau_avg: pair(1.5, 1.2),
      by_day: [{ day: "2026-10-27", users: 3, anon_turns: 12 }],
      activation: { signups: pair(10, 8), activated: pair(6, 4) },
      cohorts: [
        { week: "2026-10-12", size: 5, size_d1: 5, size_d7: 5, size_d30: 0, d1: 3, d7: 2, d30: 0 },
        { week: "2026-10-26", size: 4, size_d1: 2, size_d7: 0, size_d30: 0, d1: 1, d7: 0, d30: 0 },
      ],
    },
    sessions: {
      sessions: pair(20, 18),
      with_success: pair(16, 14),
      abandoned: pair(3, 3),
      reformulated: pair(2, 2),
      turns_to_success_median: 1,
      turns_per_session_median: 2,
      clarifications_per_session: 0.2,
    },
    discovery: {
      searches: pair(40, 40),
      with_results: pair(30, 30),
      empty: pair(9, 9),
      saved: pair(3, 2),
      thumbs: pair(5, 4),
      by_day: [{ day: "2026-10-27", searches: 4, empty: 1 }],
      by_kind: [
        { kind: "city", searches: 25, empty: 4 },
        { kind: "near me", searches: 15, empty: 5 },
      ],
    },
    latency: { p50: 2000, p95: 5000, p99: 7000 },
    latency_prev: { p50: 2100, p95: 5200, p99: 7100 },
    errors: { requests: pair(100, 90), failed: pair(1, 1), by_route: [{ route: "/api/chat/stream", status: 503, n: 1 }] },
    publishers: {
      pros: 3,
      new_pros: pair(1, 0),
      active: pair(2, 2),
      returning: 1,
      submissions: pair(4, 4),
      publishes: pair(4, 3),
      published: pair(3, 3),
    },
    graph: {
      events: 1056,
      upcoming: 484,
      venues: 331,
      artists: 904,
      start_time_known_pct: 73,
      price_known_pct: 26,
      by_source: [],
      added_by_week: [],
      upcoming_by_city: [{ city: "Marseille", n: 288 }],
      upcoming_by_genre: [
        { genre: "techno", n: 40 },
        { genre: "jazz", n: 20 },
        { genre: "", n: 5 },
      ],
    },
  };
}
