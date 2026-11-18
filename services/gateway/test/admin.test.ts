import type { FastifyInstance } from "fastify";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { buildServer } from "../src/server.js";
import {
  MISSING_EXPERIMENT,
  startSupabaseStub,
  startUpstreamStub,
  testConfig,
} from "./helpers.js";

let supabase: Awaited<ReturnType<typeof startSupabaseStub>>;
let retriever: Awaited<ReturnType<typeof startUpstreamStub>>;
let pusher: Awaited<ReturnType<typeof startUpstreamStub>>;
let app: FastifyInstance;
let adminToken: string;

beforeAll(async () => {
  supabase = await startSupabaseStub();
  retriever = await startUpstreamStub();
  pusher = await startUpstreamStub();
  app = await buildServer(
    testConfig({
      supabaseUrl: supabase.url,
      retrieverUrl: retriever.url,
      pusherUrl: pusher.url,
      internalApiKey: "ik", // pragma: allowlist secret
    }),
  );
  await app.ready();
  adminToken = await supabase.signToken({ sub: "admin-1", role: "admin" });
});

afterAll(async () => {
  await app.close();
  await Promise.all([supabase.close(), retriever.close(), pusher.close()]);
});

const asAdmin = () => ({ authorization: `Bearer ${adminToken}` });

describe("admin console", () => {
  it("is closed to anonymous and to a plain user", async () => {
    expect((await app.inject({ url: "/api/admin/console/usage" })).statusCode).toBe(401);
    const user = await supabase.signToken({ sub: "user-1", role: "pro" });
    const res = await app.inject({
      url: "/api/admin/console/usage",
      headers: { authorization: `Bearer ${user}` },
    });
    expect(res.statusCode).toBe(403);
  });

  it("usage folds the graph into the counts and passes the window", async () => {
    const res = await app.inject({ url: "/api/admin/console/usage?days=7", headers: asAdmin() });
    expect(res.statusCode).toBe(200);
    const body = res.json();
    expect(body.fn).toBe("admin_usage");
    expect(body.graph).toBeTruthy();
    expect(supabase.rpcCalls.at(-1)).toMatchObject({ fn: "admin_usage", args: { p_days: 7 } });
    const graphCall = retriever.seen.find((r) => r.url === "/admin/graph-stats");
    expect(graphCall?.headers["x-internal-key"]).toBe("ik");
  });

  it("the AI and Product tabs are closed below admin", async () => {
    const pro = await supabase.signToken({ sub: "pro-1", role: "pro" });
    for (const url of [
      "/api/admin/console/ai",
      "/api/admin/console/product",
      "/api/admin/console/experiments",
      "/api/admin/console/experiments/20261109T065908Z",
    ]) {
      expect((await app.inject({ url })).statusCode).toBe(401);
      const res = await app.inject({ url, headers: { authorization: `Bearer ${pro}` } });
      expect(res.statusCode).toBe(403);
    }
  });

  it("ai passes the window to admin_ai", async () => {
    const res = await app.inject({ url: "/api/admin/console/ai?days=90", headers: asAdmin() });
    expect(res.statusCode).toBe(200);
    expect(res.json().fn).toBe("admin_ai");
    expect(supabase.rpcCalls.at(-1)).toMatchObject({ fn: "admin_ai", args: { p_days: 90 } });
  });

  it("experiments passes the window to admin_experiments", async () => {
    const res = await app.inject({ url: "/api/admin/console/experiments?days=7", headers: asAdmin() });
    expect(res.statusCode).toBe(200);
    expect(res.json().fn).toBe("admin_experiments");
    expect(supabase.rpcCalls.at(-1)).toMatchObject({ fn: "admin_experiments", args: { p_days: 7 } });
  });

  it("one experiment is read by its stamp, and an unknown one is a 404", async () => {
    const one = await app.inject({
      url: "/api/admin/console/experiments/20261109T065908Z",
      headers: asAdmin(),
    });
    expect(one.statusCode).toBe(200);
    expect(supabase.rpcCalls.at(-1)).toMatchObject({
      fn: "admin_experiment",
      args: { p_id: "20261109T065908Z" },
    });
    const missing = await app.inject({
      url: `/api/admin/console/experiments/${MISSING_EXPERIMENT}`,
      headers: asAdmin(),
    });
    expect(missing.statusCode).toBe(404);
  });

  it("an experiment id that is not a stamp is refused before the database", async () => {
    const calls = supabase.rpcCalls.length;
    const res = await app.inject({
      url: "/api/admin/console/experiments/latest",
      headers: asAdmin(),
    });
    expect(res.statusCode).toBe(400);
    expect(supabase.rpcCalls.length).toBe(calls);
  });

  it("the models route is gone: the bench is inside experiments", async () => {
    const res = await app.inject({ url: "/api/admin/console/models", headers: asAdmin() });
    expect(res.statusCode).toBe(404);
  });

  it("product folds the graph into the counts", async () => {
    const res = await app.inject({ url: "/api/admin/console/product?days=7", headers: asAdmin() });
    expect(res.statusCode).toBe(200);
    const body = res.json();
    expect(body.fn).toBe("admin_product");
    expect(body.graph).toBeTruthy();
    expect(supabase.rpcCalls.at(-1)).toMatchObject({ fn: "admin_product", args: { p_days: 7 } });
  });

  it("a window out of range falls back to 30 days", async () => {
    await app.inject({ url: "/api/admin/console/problems?days=500", headers: asAdmin() });
    expect(supabase.rpcCalls.at(-1)).toMatchObject({ fn: "admin_problems", args: { p_days: 30 } });
  });

  it("problems carries both services' health", async () => {
    const res = await app.inject({ url: "/api/admin/console/problems", headers: asAdmin() });
    const body = res.json();
    expect(body.health.retriever.status).toBe(200);
    expect(body.health.pusher.status).toBe(200);
  });

  it("a label is stored with who gave it", async () => {
    const res = await app.inject({
      method: "POST",
      url: "/api/admin/console/labels",
      headers: asAdmin(),
      payload: { request_id: "r1", verdict: "wrong", failure_mode: "database-access", dataset: "retrieval" },
    });
    expect(res.statusCode).toBe(204);
    expect(supabase.labelInserts).toContainEqual({
      request_id: "r1",
      verdict: "wrong",
      failure_mode: "database-access",
      dataset: "retrieval",
      expected: null,
      note: null,
      labeled_by: "admin-1",
    });
  });

  it("a label with an unknown verdict or dataset is refused", async () => {
    const bad = [
      { request_id: "r1", verdict: "maybe" },
      { request_id: "r1", verdict: "wrong", dataset: "vibes" },
      { verdict: "wrong" },
    ];
    for (const payload of bad) {
      const res = await app.inject({
        method: "POST",
        url: "/api/admin/console/labels",
        headers: asAdmin(),
        payload,
      });
      expect(res.statusCode).toBe(400);
    }
  });
});

describe("the publisher's extraction set", () => {
  const seed = () => {
    supabase.extractionCases.length = 0;
    supabase.extractionCases.push(
      {
        id: "en-saturday-club-night",
        kind: "text",
        language: "en",
        source: "written for the set",
        today: "2026-11-17",
        text: "Saturday 28 November at Druso: THE SLOW DRIFT live.",
        media_path: null,
        media_type: null,
        drafts: [{ artists: ["The Slow Drift"], venue: "Druso" }],
        read_with: { model: "gpt-6-luna", prompt_version: "v1" },
        expect: null,
        note: null,
        labeled_by: null,
        labeled_at: null,
        created_at: "2026-11-18T09:00:00Z",
      },
      {
        id: "it-druso-flyer",
        kind: "image",
        language: "it",
        source: "a flyer the owner photographed",
        today: "2026-11-18",
        text: "Poster: Nuvola Nera al Bolgia",
        media_path: "it-druso-flyer/flyer.jpg",
        media_type: "image/jpeg",
        drafts: [],
        read_with: null,
        expect: null,
        note: null,
        labeled_by: null,
        labeled_at: null,
        created_at: "2026-11-18T09:05:00Z",
      },
    );
  };

  it("comes back with each file's public URL, and is closed below admin", async () => {
    seed();
    const pro = await supabase.signToken({ sub: "pro-1", role: "pro" });
    const shut = await app.inject({
      url: "/api/admin/console/extraction",
      headers: { authorization: `Bearer ${pro}` },
    });
    expect(shut.statusCode).toBe(403);
    const res = await app.inject({ url: "/api/admin/console/extraction", headers: asAdmin() });
    expect(res.statusCode).toBe(200);
    const { cases } = res.json();
    expect(cases).toHaveLength(2);
    expect(cases[0].media_url).toBeNull();
    expect(cases[1].media_url).toBe(
      `${supabase.url}/storage/v1/object/public/extraction/it-druso-flyer/flyer.jpg`,
    );
  });

  it("a label is written beside its case, with who gave it and when", async () => {
    seed();
    const res = await app.inject({
      method: "POST",
      url: "/api/admin/console/extraction/en-saturday-club-night",
      headers: asAdmin(),
      payload: {
        expect: { count: 1, events: [{ venue: "Druso", price_min: 12 }] },
        note: "  the price is at the door  ",
      },
    });
    expect(res.statusCode).toBe(204);
    const row = supabase.extractionCases[0]!;
    expect(row.expect).toEqual({ count: 1, events: [{ venue: "Druso", price_min: 12 }] });
    expect(row.note).toBe("the price is at the door");
    expect(row.labeled_by).toBe("admin-1");
    expect(typeof row.labeled_at).toBe("string");
    // The other case is untouched.
    expect(supabase.extractionCases[1]!.expect).toBeNull();
  });

  it("a label without an events list, or on an odd id, is refused", async () => {
    seed();
    const bad = [
      { url: "/api/admin/console/extraction/en-saturday-club-night", payload: { note: "x" } },
      { url: "/api/admin/console/extraction/en-saturday-club-night", payload: { expect: { count: 1 } } },
      { url: "/api/admin/console/extraction/Not%20An%20Id", payload: { expect: { events: [] } } },
    ];
    for (const { url, payload } of bad) {
      const res = await app.inject({ method: "POST", url, headers: asAdmin(), payload });
      expect(res.statusCode).toBe(400);
    }
    expect(supabase.extractionCases[0]!.expect).toBeNull();
  });
});

describe("admin console with the graph down", () => {
  it("still answers, with the graph slot marked", async () => {
    const down = await buildServer(
      testConfig({ supabaseUrl: supabase.url, retrieverUrl: "http://127.0.0.1:9" }),
    );
    await down.ready();
    const res = await down.inject({ url: "/api/admin/console/usage", headers: asAdmin() });
    const product = await down.inject({ url: "/api/admin/console/product", headers: asAdmin() });
    await down.close();
    expect(res.statusCode).toBe(200);
    expect(res.json().graph).toEqual({ error: "graph unreachable" });
    expect(product.statusCode).toBe(200);
    expect(product.json().graph).toEqual({ error: "graph unreachable" });
  });
});
