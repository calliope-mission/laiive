import { describe, expect, it } from "vitest";
import { ai, product, run } from "./metrics.fixtures";
import {
  aiOpportunities,
  change,
  flips,
  legs,
  passRate,
  pct,
  pointsChange,
  productOpportunities,
  ratio,
  regressionRate,
  retention,
  suites,
  tagRate,
} from "./metrics";

const TODAY = new Date("2026-10-29T12:00:00Z");

describe("the arithmetic", () => {
  it("never divides by nothing into a number", () => {
    expect(ratio(1, 0)).toBeNull();
    expect(pct(null)).toBe("—");
    expect(pct(ratio(1, 3))).toBe("33%");
  });

  it("reads a count's and a rate's change against the window before", () => {
    expect(change({ now: 12, prev: 10 }, 30)).toBe("▲ 20% vs previous 30 days");
    expect(change({ now: 5, prev: 10 }, 7)).toBe("▼ 50% vs previous 7 days");
    expect(change({ now: 3, prev: 0 }, 30)).toBe("none in the previous 30 days");
    expect(pointsChange(0.5, 0.46, 30)).toBe("▲ 4 pts vs previous 30 days");
    expect(pointsChange(0.5, null, 30)).toBe("nothing to compare in the previous 30 days");
  });
});

describe("the eval runs", () => {
  it("counts a known gap against the pass rate: the label is the truth", () => {
    expect(passRate([run({ passed: 3, failed: 0, xfailed: 1 })])).toBe(0.75);
    expect(passRate([])).toBeNull();
  });

  it("finds the cases that broke and the ones fixed since the run before", () => {
    const before = run({ cases: [
      { id: "a", outcome: "passed", tags: [] },
      { id: "b", outcome: "failed", tags: [] },
      { id: "c", outcome: "passed", tags: [] },
      { id: "gone", outcome: "passed", tags: [] },
    ] });
    const now = run({ cases: [
      { id: "a", outcome: "failed", tags: [] },
      { id: "b", outcome: "passed", tags: [] },
      { id: "c", outcome: "passed", tags: [] },
      { id: "new", outcome: "failed", tags: [] },
    ] });
    expect(flips(now, before)).toEqual({ broke: ["a"], fixed: ["b"], held: 2 });
    expect(flips(now, undefined)).toEqual({ broke: [], fixed: [], held: 0 });
  });

  it("reads a regression rate over every suite", () => {
    const data = ai();
    data.evals.previous = [run()];
    data.evals.latest = [run({ cases: [
      { id: "a", outcome: "failed", tags: [] },
      { id: "b", outcome: "passed", tags: ["multi_turn"] },
      { id: "c", outcome: "passed", tags: ["clarification"] },
      { id: "gap", outcome: "xfailed", tags: [] },
    ] })];
    expect(regressionRate(suites(data))).toEqual({ rate: 1 / 3, broke: 1, held: 3 });
  });

  it("reads a rate per tag and the retrieval legs the cases cover", () => {
    expect(tagRate(run(), "multi_turn")).toEqual({ rate: 1, n: 1 });
    expect(tagRate(run(), "user")).toBeNull();
    expect(legs(ai())).toEqual([
      { leg: "nearby", n: 1, rate: 1 },
      { leg: "template", n: 1, rate: 1 },
    ]);
  });
});

describe("what to improve, AI", () => {
  it("says nothing about a quiet window", () => {
    expect(aiOpportunities(ai(), TODAY)).toEqual([]);
  });

  it("asks for an eval run when none is stored, or when the last is old", () => {
    const none = ai();
    none.evals.latest = [];
    none.evals.previous = [];
    expect(aiOpportunities(none, TODAY)[0]).toEqual({
      text: "No eval run is stored yet, so no accuracy number can be shown.",
      where: "run make evals",
    });
    expect(aiOpportunities(ai(), new Date("2026-11-20T12:00:00Z"))[0]?.text).toBe(
      "The last eval run is 23 days old.",
    );
  });

  it("names the cases that broke, with the versions on both sides", () => {
    const data = ai();
    data.evals.latest[0] = run({ cases: [
      { id: "a", outcome: "failed", tags: [] },
      { id: "b", outcome: "passed", tags: [] },
      { id: "c", outcome: "passed", tags: [] },
      { id: "gap", outcome: "xfailed", tags: [] },
    ] });
    expect(aiOpportunities(data, TODAY)).toEqual([
      {
        text: "classifier: 1 case passed in the run before and fails now (a); v13 · gpt-4o-mini · aaa0000 → v14 · gpt-4o-mini · bbb1111.",
        where: "docs/plans/done/retrieval-accuracy.md",
      },
    ]);
  });

  it("flags errors, timeouts, a rising empty rate, slower answers and refused publishes", () => {
    const data = ai();
    data.retriever.errored = { now: 5, prev: 1 };
    data.retriever.error_kinds = [{ kind: "executor", n: 4 }];
    data.retriever.timeouts = { now: 2, prev: 0 };
    data.retriever.empty = { now: 20, prev: 9 };
    data.retriever.latency = { p50: 2000, p95: 9000, p99: 12000 };
    data.publisher.creates = { now: 10, prev: 8 };
    data.publisher.published = { now: 7, prev: 8 };
    data.publisher.by_verdict = [
      { kind: "create", verdict: "created", n: 7 },
      { kind: "create", verdict: "duplicate", n: 3 },
    ];
    const lines = aiOpportunities(data, TODAY);
    expect(lines.map((l) => l.text)).toEqual([
      '10% of turns hit a pipeline error in 30 days; most are "executor" (4).',
      "2 turns timed out in 30 days.",
      "Searches finding nothing rose from 23% to 50%.",
      "Answers got slower: 1 in 20 takes 9.0 s, up from 3.0 s.",
      '30% of publishes were refused, most as "duplicate" (3).',
    ]);
    expect(lines.at(-1)?.where).toBe("docs/plans/dedup.md");
  });

  it("points at the tracing plan while no cost is recorded", () => {
    const data = ai();
    data.costs.updated_at = null;
    expect(aiOpportunities(data, TODAY).at(-1)?.where).toContain("production-tracing.md");
  });
});

describe("what to improve, product", () => {
  it("says nothing about a quiet window", () => {
    expect(productOpportunities(product())).toEqual([]);
  });

  it("counts retention only over users whose period is over", () => {
    // 5 users with a full week, 2 came back; the young cohort is not counted.
    expect(retention(product(), 7)).toEqual({ rate: 0.4, n: 5 });
    expect(retention(product(), 30)).toEqual({ rate: null, n: 0 });
  });

  it("flags low activation and retention, empty searches, abandonment and a silent supply", () => {
    const data = product();
    data.users.activation.activated = { now: 2, prev: 4 };
    data.users.cohorts[0]!.d7 = 0;
    data.discovery.empty = { now: 20, prev: 9 };
    data.discovery.by_kind = [
      { kind: "city", searches: 25, empty: 8 },
      { kind: "near me", searches: 15, empty: 12 },
    ];
    data.sessions.abandoned = { now: 8, prev: 3 };
    data.publishers.published = { now: 0, prev: 3 };
    const lines = productOpportunities(data);
    expect(lines.map((l) => l.text)).toEqual([
      "Only 20% of the 10 sign-ups found an event within a week.",
      "0% of signed-in users come back within 7 days (5 users with a full week).",
      '50% of searches found nothing; the most are "near me" asks (12 of 15).',
      "40% of signed-in conversations end on a search that found nothing or failed.",
      "No pro published an event in 30 days (3 pro accounts).",
      "Pro chats end in a publication 0% of the time (0 of 4).",
    ]);
    expect(lines[2]?.where).toBe("docs/plans/done/retrieval-accuracy.md");
  });

  it("says when the graph did not answer", () => {
    const data = product();
    data.graph = { error: "graph unreachable" };
    expect(productOpportunities(data)).toEqual([
      { text: "The graph did not answer, so supply is unknown.", where: "Problems tab, service health" },
    ]);
  });
});
