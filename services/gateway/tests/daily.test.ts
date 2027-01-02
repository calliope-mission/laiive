import type { FastifyInstance } from "fastify";
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import type { GatewayConfig } from "../src/config.js";
import { network } from "../src/address.js";
import { PUSH_MAX_BYTES } from "../src/proxy.js";
import { buildServer } from "../src/server.js";
import { startSupabaseStub, startUpstreamStub, testConfig } from "./helpers.js";

let supabase: Awaited<ReturnType<typeof startSupabaseStub>>;
let retriever: Awaited<ReturnType<typeof startUpstreamStub>>;
let pusher: Awaited<ReturnType<typeof startUpstreamStub>>;
let app: FastifyInstance;

beforeAll(async () => {
  supabase = await startSupabaseStub();
  retriever = await startUpstreamStub();
  pusher = await startUpstreamStub();
});
afterEach(async () => {
  vi.useRealTimers();
  await app.close();
});
afterAll(async () => {
  await supabase.close();
  await retriever.close();
  await pusher.close();
});

const start = async (overrides: Partial<GatewayConfig>) => {
  app = await buildServer(
    testConfig({ supabaseUrl: supabase.url, retrieverUrl: retriever.url, pusherUrl: pusher.url, ...overrides }),
  );
  await app.ready();
};
const bearer = async (sub: string, role = "user") => ({
  authorization: `Bearer ${await supabase.signToken({ sub, role })}`,
});
const turn = (headers: Record<string, string> = {}, ip = "10.0.0.1") =>
  app.inject({ method: "POST", url: "/api/chat/stream", headers, remoteAddress: ip, payload: { messages: [] } });
const recording = (headers: Record<string, string> = {}) =>
  app.inject({
    method: "POST",
    url: "/api/transcribe",
    headers: { "content-type": "audio/webm", ...headers },
    payload: Buffer.from("fake-audio"),
  });

const submission = (headers: Record<string, string>, payload: object = { messages: [] }) =>
  app.inject({ method: "POST", url: "/api/push/chat/stream", headers, payload });
const flyer = (headers: Record<string, string>) =>
  app.inject({
    method: "POST",
    url: "/api/push/ingest",
    headers: { "content-type": "image/png", ...headers },
    payload: Buffer.from("fake-image"),
  });

describe("the promoter's ceilings", () => {
  it("gives each promoter their own turns, and their own files", async () => {
    await start({ dailyPushAccountMax: 1, dailyFilesAccountMax: 1 });
    const [one, two] = [await bearer("p1", "pro"), await bearer("p2", "pro")];
    for (const send of [submission, flyer]) {
      expect((await send(one)).statusCode).toBe(200);
      const before = pusher.seen.length;
      const refused = await send(one);
      expect(refused.statusCode).toBe(429);
      expect(refused.json()).toMatchObject({ code: "daily_limit" });
      expect(pusher.seen).toHaveLength(before);
      expect((await send(two)).statusCode).toBe(200);
    }
    // The public chat and the recordings have their own count.
    expect((await turn(one)).statusCode).toBe(200);
    expect((await recording(one)).statusCode).toBe(200);
  });

  it("logs a refused turn without its text", async () => {
    await start({ dailyPushAccountMax: 1, conversationLogging: true });
    const promoter = await bearer("pro-log", "pro");
    const body = { messages: [{ role: "user", content: "Ana Beck at the Apolo" }] };
    supabase.logInserts.length = 0;
    await submission(promoter, body);
    await submission(promoter, body);
    await vi.waitFor(() => expect(supabase.logInserts).toHaveLength(2));
    expect(supabase.logInserts).toEqual(
      expect.arrayContaining([
        expect.objectContaining({ status: 200, payload: body }),
        expect.objectContaining({ status: 429, payload: null, user_id: "pro-log" }),
      ]),
    );
  });

  it("stops all promoters at the total, and one account's refusals take nothing from it", async () => {
    await start({ dailyPushAccountMax: 1, dailyPushTotalMax: 2 });
    const [one, two, three] = [await bearer("p1", "pro"), await bearer("p2", "pro"), await bearer("p3", "pro")];
    expect((await submission(one)).statusCode).toBe(200);
    for (let i = 0; i < 3; i++) expect((await submission(one)).statusCode).toBe(429);
    expect((await submission(two)).statusCode).toBe(200);
    expect((await submission(three)).json()).toMatchObject({ code: "daily_limit" });
    // Files have no total, and the public chat does not feel it.
    expect((await flyer(three)).statusCode).toBe(200);
    expect((await turn(three)).statusCode).toBe(200);
  });

  it("does not count who may not enter, nor a turn that is too large", async () => {
    await start({ dailyPushTotalMax: 1 });
    expect((await submission(await bearer("u1"))).statusCode).toBe(403);
    expect((await submission({})).statusCode).toBe(401);
    const pro = await bearer("p1", "pro");
    const sized = (bytes: number) => ({ messages: [{ role: "user", content: "a".repeat(bytes - 43) }] });
    expect(JSON.stringify(sized(PUSH_MAX_BYTES))).toHaveLength(PUSH_MAX_BYTES);
    expect((await submission(pro, sized(PUSH_MAX_BYTES + 1))).statusCode).toBe(413);
    expect((await submission(pro, sized(PUSH_MAX_BYTES))).statusCode).toBe(200);
  });
});

describe("the daily ceilings", () => {
  it("counts anonymous turns together, whatever their address, and lets an account through", async () => {
    await start({ dailyChatAnonMax: 2 });
    expect((await turn({}, "10.0.0.1")).statusCode).toBe(200);
    expect((await turn({}, "10.0.0.2")).statusCode).toBe(200);

    const before = retriever.seen.length;
    const refused = await turn({}, "10.0.0.3");
    expect(refused.statusCode).toBe(429);
    expect(refused.json()).toMatchObject({ code: "daily_limit" });
    expect(retriever.seen).toHaveLength(before);

    expect((await turn(await bearer("u1"))).statusCode).toBe(200);
    // Recordings and the free routes have their own count, or none.
    expect((await recording()).statusCode).toBe(200);
    expect((await app.inject({ method: "GET", url: "/api/events?uids=e1" })).statusCode).toBe(200);
  });

  it("stops one address at its share, and leaves the total to the others", async () => {
    await start({ dailyChatAddressMax: 1, dailyChatAnonMax: 2 });
    expect((await turn({}, "10.0.0.1")).statusCode).toBe(200);
    for (let i = 0; i < 3; i++) {
      expect((await turn({}, "10.0.0.1")).json()).toMatchObject({ code: "daily_limit" });
    }
    // The three refusals took nothing from the total of 2.
    expect((await turn({}, "10.0.0.2")).statusCode).toBe(200);
    expect((await turn({}, "10.0.0.3")).statusCode).toBe(429);
    expect((await turn(await bearer("u1"), "10.0.0.1")).statusCode).toBe(200);
  });

  it("stops one address at its share of recordings", async () => {
    await start({ dailyVoiceAddressMax: 1 });
    expect((await recording()).statusCode).toBe(200);
    expect((await recording()).statusCode).toBe(429);
  });

  it("tells visitors apart behind Fly, for the day and for the minute", async () => {
    // What Fly sends: its own address last, the same one for everybody.
    const fly = (ip: string) => ({ "fly-client-ip": ip, "x-forwarded-for": `${ip}, 198.51.100.1` });
    for (const limit of [{ dailyChatAddressMax: 1 }, { rateLimitAnonMax: 1 }]) {
      await start({ onFly: true, ...limit });
      expect((await turn(fly("203.0.113.7"))).statusCode).toBe(200);
      expect((await turn(fly("203.0.113.7"))).statusCode).toBe(429);
      expect((await turn(fly("203.0.113.8"))).statusCode).toBe(200);
      await app.close();
    }
  });

  it("does not believe Fly's header anywhere else", async () => {
    await start({ dailyChatAddressMax: 1 });
    expect((await turn({ "fly-client-ip": "203.0.113.7" })).statusCode).toBe(200);
    expect((await turn({ "fly-client-ip": "203.0.113.8" })).statusCode).toBe(429);
  });

  it("counts an IPv6 connection as one address", () => {
    expect(network("2001:db8:1:2:3:4:5:6")).toBe("2001:db8:1:2::/64");
    expect(network("2001:0db8:1:2::9")).toBe("2001:db8:1:2::/64");
    expect(network("2001:db8::9")).toBe("2001:db8:0:0::/64");
    expect(network("::1")).toBe("0:0:0:0::/64");
    expect(network("203.0.113.7")).toBe("203.0.113.7");
    expect(network("::ffff:203.0.113.7")).toBe("::ffff:203.0.113.7");
  });

  it("gives each account its own", async () => {
    await start({ dailyChatAccountMax: 1 });
    const [one, two] = [await bearer("u1"), await bearer("u2")];
    expect((await turn(one)).statusCode).toBe(200);
    expect((await turn(one)).statusCode).toBe(429);
    expect((await turn(two)).statusCode).toBe(200);
  });

  it("counts recordings, for visitors and for accounts", async () => {
    await start({ dailyVoiceAnonMax: 1, dailyVoiceAccountMax: 1 });
    const user = await bearer("u1");
    for (const headers of [{}, user]) {
      expect((await recording(headers)).statusCode).toBe(200);
      expect((await recording(headers)).json()).toMatchObject({ code: "daily_limit" });
    }
    expect((await turn()).statusCode).toBe(200);
  });

  it("does not count a request that was refused before", async () => {
    await start({ dailyChatAnonMax: 1, rateLimitAnonMax: 2 });
    const huge = await app.inject({
      method: "POST",
      url: "/api/chat/stream",
      payload: { messages: [{ role: "user", content: "a".repeat(200_000) }] },
    });
    expect(huge.statusCode).toBe(413);
    expect((await turn({}, "10.0.0.9")).statusCode).toBe(200);
  });

  it.each([
    ["winter", "2026-12-22T22:59:00Z", "2026-12-22T23:01:00Z"],
    ["summer", "2026-07-22T21:59:00Z", "2026-07-22T22:01:00Z"],
  ])("starts a new day at midnight in Madrid, in %s", async (_season, before, after) => {
    vi.useFakeTimers({ toFake: ["Date"], now: new Date(before) });
    await start({ dailyChatAnonMax: 1 });
    expect((await turn()).statusCode).toBe(200);
    expect((await turn()).statusCode).toBe(429);
    vi.setSystemTime(new Date(after));
    expect((await turn()).statusCode).toBe(200);
  });

  it("lets everything through while Redis is down", async () => {
    await start({ dailyChatAnonMax: 0, redisUrl: "redis://127.0.0.1:1/0" });
    expect((await turn()).statusCode).toBe(200);
  });

  // The real store: REDIS_TEST_URL=redis://127.0.0.1:6399/0 npx vitest run tests/daily.test.ts
  it.skipIf(!process.env.REDIS_TEST_URL)("shares the count between two gateways through Redis", async () => {
    const overrides = { dailyChatAccountMax: 2, redisUrl: process.env.REDIS_TEST_URL! };
    const user = await bearer(`u-${Date.now()}`);
    // A gateway that has just started is not connected yet, and a turn in that
    // moment goes uncounted, as with the per-minute quota.
    const connected = () => new Promise((resolve) => setTimeout(resolve, 500));
    await start(overrides);
    await connected();
    expect((await turn(user)).statusCode).toBe(200);
    await app.close();
    await start(overrides);
    await connected();
    expect((await turn(user)).statusCode).toBe(200);
    expect((await turn(user)).statusCode).toBe(429);
  });
});
