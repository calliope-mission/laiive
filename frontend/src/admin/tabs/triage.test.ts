import { describe, expect, it } from "vitest";
import type { Problems } from "@/admin/api/console";
import { triage } from "./triage";

const ok = { status: 200, body: { status: "ok", checks: { neo4j: "ok" } } };

function problems(over: Partial<Problems> = {}): Problems {
  return {
    window_days: 7,
    turns: 0,
    http: [],
    http_5xx_24h: 0,
    errors: [],
    downs: [],
    downs_7d: 0,
    empty: { searches: 0, empty: 0, by_city: [], recent: [] },
    latency: { p50: null, p95: null, max: null },
    slow: [],
    publishes_failed: [],
    publishes_failed_24h: 0,
    sweeps_failed: [],
    telemetry: { last_log: null, last_eval_record: null },
    health: { retriever: ok, pusher: ok },
    ...over,
  };
}

describe("triage", () => {
  it("is all clear when nothing is wrong", () => {
    expect(triage(problems())).toEqual({ urgent: [], important: [] });
  });

  it("puts a paused graph and server errors on top", () => {
    const t = triage(
      problems({
        http_5xx_24h: 3,
        health: {
          retriever: { status: 503, body: { checks: { api: "ok", neo4j: "error" } } },
          pusher: { status: null, body: { error: "refused" } },
        },
      }),
    );
    expect(t.urgent).toEqual([
      "Retriever is degraded: neo4j failing.",
      "Pusher does not answer.",
      "3 server errors (5xx) in the last 24 hours.",
    ]);
  });

  it("flags a high empty rate only with enough searches", () => {
    const few = problems({ empty: { searches: 4, empty: 4, by_city: [], recent: [] } });
    expect(triage(few).important).toEqual([]);
    const many = problems({ empty: { searches: 10, empty: 5, by_city: [], recent: [] } });
    expect(triage(many).important).toEqual(["50% of searches found nothing (5 of 10)."]);
  });

  it("counts the thumbs-down still waiting for a label", () => {
    const downs = [
      { request_id: "a", created_at: "", reason: null, question: null, answer: null, row_count: 0, role: "anon", labeled: true },
      { request_id: "b", created_at: "", reason: null, question: null, answer: null, row_count: 0, role: "anon", labeled: false },
    ];
    expect(triage(problems({ downs, downs_7d: 2 })).important).toEqual([
      "2 thumbs-down in the last 7 days, 1 not labeled.",
    ]);
  });
});
