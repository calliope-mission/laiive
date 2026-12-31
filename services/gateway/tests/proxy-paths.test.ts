import net, { type AddressInfo } from "node:net";
import type { FastifyInstance } from "fastify";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import type { GatewayConfig } from "../src/config.js";
import { buildServer } from "../src/server.js";
import type { UserRole } from "../src/types.js";
import { startSupabaseStub, startUpstreamStub, testConfig } from "./helpers.js";

// The gateway's main rule: a request reaches only the routes its prefix allows.
// proxy.ts names each prefix, and the proxy library is what keeps a path under
// it: up to @fastify/http-proxy 11.6.1 a path written with backslashes climbed
// out and reached any route of the service, with the internal key on it.

/** Ways to write "two levels up" after a prefix. */
const CLIMBS = [
  "x\\..\\..\\",
  "\\..\\..\\",
  "a\\b\\..\\..\\..\\",
  "x/..\\..\\",
  "x%5C..%5C..%5C",
  "..\\",
];

interface Case {
  who: string;
  role?: UserRole;
  config?: Partial<GatewayConfig>;
  method: string;
  prefix: string;
  target: string;
}

const CASES: Case[] = [
  { who: "a visitor", method: "GET", prefix: "/api/events/", target: "venues?q=x" },
  { who: "a visitor", method: "GET", prefix: "/api/events/", target: "admin\\graph-stats" },
  {
    who: "a visitor with no chat turns left",
    config: { dailyChatAnonMax: 0 },
    method: "POST",
    prefix: "/api/transcribe/",
    target: "chat\\stream",
  },
  {
    who: "a plain account",
    role: "user",
    method: "POST",
    prefix: "/api/push/chat/",
    target: "validate-event",
  },
  {
    who: "a promoter",
    role: "pro",
    method: "POST",
    prefix: "/api/push/chat/",
    target: "validate-event",
  },
  {
    who: "a promoter",
    role: "pro",
    method: "PATCH",
    prefix: "/api/push/chat/",
    target: "events\\some-uid",
  },
  {
    who: "a promoter while writes are off",
    role: "pro",
    config: { writesDisabled: true },
    method: "POST",
    prefix: "/api/push/chat/",
    target: "validate-event",
  },
];

let supabase: Awaited<ReturnType<typeof startSupabaseStub>>;
let service: Awaited<ReturnType<typeof startUpstreamStub>>;

beforeAll(async () => {
  supabase = await startSupabaseStub();
  service = await startUpstreamStub();
});

afterAll(async () => {
  await Promise.all([supabase.close(), service.close()]);
});

/** A gateway with one stub behind every prefix, so `service.seen` is all that got out. */
async function gateway(config: Partial<GatewayConfig> = {}): Promise<FastifyInstance> {
  const app = await buildServer(
    testConfig({
      supabaseUrl: supabase.url,
      retrieverUrl: service.url,
      pusherUrl: service.url,
      searchUrl: service.url,
      ...config,
    }),
  );
  await app.listen({ port: 0, host: "127.0.0.1" });
  service.seen.length = 0;
  return app;
}

/** The status of one request sent byte for byte: fetch and inject both tidy a path first. */
function send(app: FastifyInstance, method: string, path: string, token?: string): Promise<number> {
  const { port } = app.server.address() as AddressInfo;
  return new Promise((resolve, reject) => {
    const socket = net.connect(port, "127.0.0.1", () => {
      socket.write(
        `${method} ${path} HTTP/1.1\r\nHost: x\r\nConnection: close\r\n` +
          (token ? `Authorization: Bearer ${token}\r\n` : "") +
          (method === "GET" ? "\r\n" : "Content-Type: application/json\r\nContent-Length: 2\r\n\r\n{}"),
      );
    });
    socket.on("data", (chunk) => {
      resolve(Number(/^HTTP\/1\.1 (\d{3})/.exec(chunk.toString("latin1"))?.[1]));
      socket.destroy();
    });
    socket.on("error", reject);
    socket.on("close", () => reject(new Error("closed without an answer")));
  });
}

describe("a path cannot climb out of its prefix", () => {
  it.each(CASES)("$who: $method $prefix to $target", async (c) => {
    const app = await gateway(c.config);
    try {
      const token = c.role && (await supabase.signToken({ sub: "someone", role: c.role }));
      const answers = await Promise.all(
        CLIMBS.map((climb) => send(app, c.method, c.prefix + climb + c.target, token)),
      );
      expect(service.seen.map((r) => `${r.method} ${r.url}`)).toEqual([]);
      for (const status of answers) expect(status).toBeGreaterThanOrEqual(400);
    } finally {
      await app.close();
    }
  });

  // Without this, a sender that reaches nothing would pass every case above.
  it("the same sender does reach a route its prefix allows", async () => {
    const app = await gateway();
    try {
      expect(await send(app, "GET", "/api/events?uids=a")).toBe(200);
      expect(service.seen.map((r) => r.url)).toEqual(["/events?uids=a"]);
    } finally {
      await app.close();
    }
  });
});
