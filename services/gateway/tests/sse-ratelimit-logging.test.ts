import type { FastifyInstance } from "fastify";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { buildServer } from "../src/server.js";
import { startSupabaseStub, startUpstreamStub, testConfig } from "./helpers.js";

let supabase: Awaited<ReturnType<typeof startSupabaseStub>>;
let retriever: Awaited<ReturnType<typeof startUpstreamStub>>;
let app: FastifyInstance | null = null;

beforeEach(async () => {
  supabase = await startSupabaseStub();
  retriever = await startUpstreamStub();
});

afterEach(async () => {
  if (app) await app.close();
  app = null;
  await Promise.all([supabase.close(), retriever.close()]);
});

describe("sse pass-through", () => {
  it("streams chunks as they are produced, unbuffered", async () => {
    app = await buildServer(
      testConfig({ supabaseUrl: supabase.url, retrieverUrl: retriever.url }),
    );
    await app.listen({ host: "127.0.0.1", port: 0 });
    const port = (app.server.address() as { port: number }).port;

    const res = await fetch(`http://127.0.0.1:${port}/api/chat/stream`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ message: "hi" }),
    });
    expect(res.status).toBe(200);
    expect(res.headers.get("content-type")).toContain("text/event-stream");

    const chunks: string[] = [];
    const reader = res.body!.getReader();
    const decoder = new TextDecoder();
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      chunks.push(decoder.decode(value, { stream: true }));
    }
    // upstream writes 3 frames 40ms apart — a buffering proxy would deliver 1 chunk
    expect(chunks.length).toBeGreaterThanOrEqual(2);
    expect(chunks.join("")).toBe(
      'data: {"delta": "hello"}\n\ndata: {"delta": " world"}\n\ndata: [DONE]\n\n',
    );
  });
});

describe("the chat body limit", () => {
  const listen = async () => {
    app = await buildServer(
      testConfig({ supabaseUrl: supabase.url, retrieverUrl: retriever.url }),
    );
    await app.listen({ host: "127.0.0.1", port: 0 });
    return `http://127.0.0.1:${(app.server.address() as { port: number }).port}/api/chat/stream`;
  };
  const turn = (content: string, count = 20) =>
    JSON.stringify({ messages: Array.from({ length: count }, () => ({ role: "user", content })) });
  const headers = { "content-type": "application/json" };

  it("lets twenty full messages through", async () => {
    const res = await fetch(await listen(), { method: "POST", headers, body: turn("è".repeat(2000)) });
    expect(res.status).toBe(200);
    await res.text();
  });

  it("refuses a bigger one, also when its length is not declared", async () => {
    const url = await listen();
    const body = turn("a".repeat(2000), 60);
    expect((await fetch(url, { method: "POST", headers, body })).status).toBe(413);

    const chunked = await fetch(url, {
      method: "POST",
      headers,
      body: new Blob([body]).stream(),
      duplex: "half",
    } as RequestInit);
    expect(chunked.status).toBe(413);
  });
});

describe("CHAT_DISABLED", () => {
  it("answers chat with the maintenance note, never the retriever, and leaves reads alone", async () => {
    app = await buildServer(
      testConfig({ supabaseUrl: supabase.url, retrieverUrl: retriever.url, chatDisabled: true }),
    );
    await app.ready();

    const italian = await app.inject({
      method: "POST",
      url: "/api/chat/stream",
      headers: { "accept-language": "it-IT,it;q=0.9,en;q=0.8", origin: "http://localhost:8081" },
      payload: { messages: [{ role: "user", content: "concerti stasera?" }] },
    });
    expect(italian.statusCode).toBe(200);
    expect(italian.headers["content-type"]).toContain("text/event-stream");
    // Without it the browser drops the answer and the chat shows an error.
    expect(italian.headers["access-control-allow-origin"]).toBe("http://localhost:8081");
    expect(italian.body).toMatch(/^event: message\.delta\ndata: \{"text":"Stiamo facendo/);
    expect(italian.body).toContain(
      `event: done\ndata: {"request_id":"${String(italian.headers["x-request-id"])}"}\n\n`,
    );

    const german = await app.inject({
      method: "POST",
      url: "/api/chat/stream",
      headers: { "accept-language": "de-DE" },
      payload: {},
    });
    expect(german.body).toContain("We're doing some maintenance on laiive");

    expect(retriever.seen).toHaveLength(0);
    const read = await app.inject({ method: "GET", url: "/api/events?uids=e1" });
    expect(read.statusCode).toBe(200);
    expect(retriever.seen).toHaveLength(1);
  });
});

describe("rate limits", () => {
  it("caps anonymous users per IP with a login upsell, authed users by sub", async () => {
    app = await buildServer(
      testConfig({
        supabaseUrl: supabase.url,
        retrieverUrl: retriever.url,
        rateLimitAnonMax: 2,
        rateLimitUserMax: 4,
        rateLimitProMax: 8,
        rateLimitAdminMax: 16,
      }),
    );
    await app.ready();

    for (let i = 0; i < 2; i++) {
      const res = await app.inject({ method: "POST", url: "/api/chat", payload: {} });
      expect(res.statusCode).toBe(200);
      expect(String(res.headers["x-ratelimit-limit"])).toBe("2");
    }
    const blocked = await app.inject({ method: "POST", url: "/api/chat", payload: {} });
    expect(blocked.statusCode).toBe(429);
    expect(JSON.parse(blocked.body).message).toContain("sign in");

    // same IP, but authenticated: keyed by sub with the higher cap
    const token = await supabase.signToken({ sub: "user-limits" });
    // The cap climbs with the role: pro carries the walk plus the venue
    // combobox, admin carries the dashboard plus sweep polling.
    const pro = await supabase.signToken({ sub: "pro-limits", role: "pro" });
    const proRes = await app.inject({
      method: "POST",
      url: "/api/chat",
      headers: { authorization: `Bearer ${pro}` },
      payload: {},
    });
    expect(String(proRes.headers["x-ratelimit-limit"])).toBe("8");
    const admin = await supabase.signToken({ sub: "admin-limits", role: "admin" });
    const adminRes = await app.inject({
      method: "POST",
      url: "/api/chat",
      headers: { authorization: `Bearer ${admin}` },
      payload: {},
    });
    expect(String(adminRes.headers["x-ratelimit-limit"])).toBe("16");
    for (let i = 0; i < 4; i++) {
      const res = await app.inject({
        method: "POST",
        url: "/api/chat",
        headers: { authorization: `Bearer ${token}` },
        payload: {},
      });
      expect(res.statusCode).toBe(200);
    }
    const authedBlocked = await app.inject({
      method: "POST",
      url: "/api/chat",
      headers: { authorization: `Bearer ${token}` },
      payload: {},
    });
    expect(authedBlocked.statusCode).toBe(429);
    expect(JSON.parse(authedBlocked.body).message).not.toContain("sign in");

    // healthz is never rate limited
    const health = await app.inject({ method: "GET", url: "/healthz" });
    expect(health.statusCode).toBe(200);
  });

  it("buckets anonymous users by the forwarded client IP, not the proxy's", async () => {
    // Behind an ingress every request arrives from the same proxy address. Without
    // trustProxy the whole internet would share one anonymous bucket.
    app = await buildServer(
      testConfig({
        supabaseUrl: supabase.url,
        retrieverUrl: retriever.url,
        rateLimitAnonMax: 1,
      }),
    );
    await app.ready();

    const first = await app.inject({
      method: "POST",
      url: "/api/chat",
      headers: { "x-forwarded-for": "203.0.113.7" },
      payload: {},
    });
    expect(first.statusCode).toBe(200);

    const sameClient = await app.inject({
      method: "POST",
      url: "/api/chat",
      headers: { "x-forwarded-for": "203.0.113.7" },
      payload: {},
    });
    expect(sameClient.statusCode).toBe(429);

    const otherClient = await app.inject({
      method: "POST",
      url: "/api/chat",
      headers: { "x-forwarded-for": "203.0.113.8" },
      payload: {},
    });
    expect(otherClient.statusCode).toBe(200);
  });
});

describe("conversation logging", () => {
  it("fires an insert per chat request with payload, user and status", async () => {
    app = await buildServer(
      testConfig({
        supabaseUrl: supabase.url,
        retrieverUrl: retriever.url,
        conversationLogging: true,
      }),
    );
    await app.ready();

    const token = await supabase.signToken({ sub: "logged-user", role: "pro" });
    const res = await app.inject({
      method: "POST",
      url: "/api/chat",
      headers: { authorization: `Bearer ${token}` },
      payload: { message: "find jazz tonight" },
    });
    expect(res.statusCode).toBe(200);

    await expect
      .poll(() => supabase.logInserts.length, { timeout: 3000 })
      .toBeGreaterThanOrEqual(1);
    const record = supabase.logInserts[0] as Record<string, unknown>;
    expect(record.user_id).toBe("logged-user");
    expect(record.user_role).toBe("pro");
    expect(record.route).toBe("/api/chat");
    expect(record.status).toBe(200);
    expect(record.payload).toEqual({ message: "find jazz tonight" });
    expect(record.request_id).toBe(res.headers["x-request-id"]);
    expect(record.session_id).toBeNull();
  });

  it("logs the checked session id, and null for one that fails the check", async () => {
    app = await buildServer(
      testConfig({
        supabaseUrl: supabase.url,
        retrieverUrl: retriever.url,
        conversationLogging: true,
      }),
    );
    await app.ready();

    const id = "0b6f9a52-3c1e-4d7a-9b2f-5e8c1a4d7f30";
    for (const [message, value] of [["kept", id], ["dropped", "not-a-uuid"]]) {
      const res = await app.inject({
        method: "POST",
        url: "/api/chat",
        headers: { "x-session-id": value },
        payload: { message },
      });
      expect(res.statusCode).toBe(200);
    }

    await expect.poll(() => supabase.logInserts.length, { timeout: 3000 }).toBe(2);
    const rows = supabase.logInserts as { payload: { message: string }; session_id: unknown }[];
    const byMessage = Object.fromEntries(rows.map((r) => [r.payload.message, r.session_id]));
    expect(byMessage).toEqual({ kept: id, dropped: null });
  });

  it("does not log the feedback route — reasons already land in turn_feedback", async () => {
    app = await buildServer(
      testConfig({
        supabaseUrl: supabase.url,
        retrieverUrl: retriever.url,
        conversationLogging: true,
      }),
    );
    await app.ready();

    const res = await app.inject({
      method: "POST",
      url: "/api/chat/feedback",
      payload: { request_id: "req-under-test", reason: "wrong events" },
    });
    expect(res.statusCode).toBe(204);

    await expect.poll(() => supabase.feedbackInserts.length, { timeout: 3000 }).toBe(1);
    await new Promise((resolve) => setTimeout(resolve, 200));
    expect(supabase.logInserts).toHaveLength(0);
  });

  it("does not log GET or non-conversation routes", async () => {
    app = await buildServer(
      testConfig({
        supabaseUrl: supabase.url,
        retrieverUrl: retriever.url,
        conversationLogging: true,
      }),
    );
    await app.ready();

    await app.inject({ method: "GET", url: "/healthz" });
    await new Promise((resolve) => setTimeout(resolve, 200));
    expect(supabase.logInserts).toHaveLength(0);
  });
});
