import type { FastifyInstance } from "fastify";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { CHAT_MAX_BYTES } from "../src/proxy.js";
import { buildServer } from "../src/server.js";
import { TRACES_PATH } from "../src/routes/traces.js";
import { startSupabaseStub, testConfig } from "./helpers.js";

let supabase: Awaited<ReturnType<typeof startSupabaseStub>>;
let app: FastifyInstance;
const batch = Buffer.from([0x0a, 0x02, 0x08, 0x01, 0xff]);

beforeAll(async () => {
  supabase = await startSupabaseStub();
  app = await buildServer(
    testConfig({ supabaseUrl: supabase.url, internalApiKey: "ik" }), // pragma: allowlist secret
  );
  await app.ready();
});

afterAll(async () => {
  await app.close();
  await supabase.close();
});

const post = (authorization: string | undefined, target: FastifyInstance = app) =>
  target.inject({
    method: "POST",
    url: TRACES_PATH,
    headers: {
      "content-type": "application/x-protobuf",
      ...(authorization ? { authorization } : {}),
    },
    payload: batch,
  });

describe("trace inbox", () => {
  it("stores the batch untouched under the internal key", async () => {
    const res = await post("Bearer ik");
    expect(res.statusCode).toBe(200);
    expect(supabase.traceInserts).toContainEqual({
      content_type: "application/x-protobuf",
      content_encoding: null,
      body: batch.toString("base64"),
    });
  });

  it("takes a batch far over the chat's body limit", async () => {
    const res = await app.inject({
      method: "POST",
      url: TRACES_PATH,
      headers: { "content-type": "application/x-protobuf", authorization: "Bearer ik" },
      payload: Buffer.alloc(3 * CHAT_MAX_BYTES, 1),
    });
    expect(res.statusCode).toBe(200);
  });

  it("refuses a missing or wrong key, and a user's token", async () => {
    const before = supabase.traceInserts.length;
    const user = await supabase.signToken({ sub: "admin-1", role: "admin" });
    for (const authorization of [undefined, "Bearer nope", `Bearer ${user}`]) {
      expect((await post(authorization)).statusCode).toBe(401);
    }
    expect(supabase.traceInserts).toHaveLength(before);
  });

  it("is closed when no internal key is configured", async () => {
    const open = await buildServer(testConfig({ supabaseUrl: supabase.url, internalApiKey: "" }));
    await open.ready();
    const res = await post("Bearer ", open);
    await open.close();
    expect(res.statusCode).toBe(401);
  });
});
