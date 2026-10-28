import type { FastifyInstance } from "fastify";
import { afterAll, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { buildServer } from "../src/server.js";
import { startSupabaseStub, startUpstreamStub, testConfig } from "./helpers.js";

let supabase: Awaited<ReturnType<typeof startSupabaseStub>>;
// The echo stub stands in for Resend: it records the POST /emails it gets.
let resend: Awaited<ReturnType<typeof startUpstreamStub>>;
let app: FastifyInstance;

beforeAll(async () => {
  supabase = await startSupabaseStub();
  resend = await startUpstreamStub();
  app = await buildServer(
    testConfig({
      supabaseUrl: supabase.url,
      resendUrl: resend.url,
      resendApiKey: "re_test", // pragma: allowlist secret
      welcomeHookSecret: "hook-secret", // pragma: allowlist secret
    }),
  );
  await app.ready();
});

afterAll(async () => {
  await app.close();
  await Promise.all([supabase.close(), resend.close()]);
});

beforeEach(() => {
  resend.seen.length = 0;
  supabase.users.length = 0;
  supabase.profiles.length = 0;
});

/** What the Database Webhook posts when user_roles flips to pro. */
const became = (userId: string, from = "user") => ({
  type: "UPDATE",
  table: "user_roles",
  record: { user_id: userId, role: "pro" },
  old_record: { user_id: userId, role: from },
});

const hook = (payload: unknown, secret = "hook-secret") => // pragma: allowlist secret
  app.inject({
    method: "POST",
    url: "/api/hooks/pro-welcome",
    headers: { "x-hook-secret": secret },
    payload,
  });

describe("POST /api/hooks/pro-welcome", () => {
  it("refuses without the hook secret, and sends nothing", async () => {
    supabase.users.push({ id: "u1", email: "sala@example.com" });
    expect((await hook(became("u1"), "wrong")).statusCode).toBe(401);
    expect(resend.seen).toHaveLength(0);
  });

  it("mails the welcome in the profile's language, with that language's kit, when the role becomes pro", async () => {
    supabase.users.push({ id: "u1", email: "sala@example.com" });
    supabase.profiles.push({ id: "u1", display_name: "Sala Apolo", ui_language: "es" });

    expect((await hook(became("u1"))).statusCode).toBe(204);

    expect(resend.seen).toHaveLength(1);
    const sent = resend.seen[0]!;
    expect(sent.method).toBe("POST");
    expect(sent.url).toBe("/emails");
    expect(sent.headers.authorization).toBe("Bearer re_test");
    const mail = JSON.parse(sent.body) as Record<string, unknown>;
    expect(mail.from).toBe("laiive <hola@laiive.com>");
    expect(mail.to).toEqual(["sala@example.com"]);
    expect(mail.subject).toBe("te damos la bienvenida a laiive pro");
    expect(mail.text).toContain("hola Sala Apolo,");
    expect(mail.text).toContain("https://laiive.com/print/laiive-print-es.zip");
    expect(mail.text).toContain("https://laiive.com/pro\n");
  });

  it("sends nothing for any other change of the row", async () => {
    supabase.users.push({ id: "u1", email: "sala@example.com" });
    const changes = [
      became("u1", "pro"),
      { type: "UPDATE", table: "user_roles", record: { user_id: "u1", role: "user" }, old_record: { user_id: "u1", role: "pro" } },
      { type: "DELETE", table: "user_roles", record: null, old_record: { user_id: "u1", role: "pro" } },
      { type: "INSERT", table: "user_roles", record: { user_id: "u1", role: "user" }, old_record: null },
    ];
    for (const payload of changes) expect((await hook(payload)).statusCode).toBe(204);
    expect(resend.seen).toHaveLength(0);
  });

  it("writes English without a profile, and still answers 204 when the mail cannot go", async () => {
    supabase.users.push({ id: "u2", email: "x@example.com" });
    expect((await hook(became("u2"))).statusCode).toBe(204);
    const mail = JSON.parse(resend.seen[0]!.body) as Record<string, unknown>;
    expect(mail.subject).toBe("welcome to laiive pro");
    expect(mail.text).toContain("hi,\n");
    expect(mail.text).toContain("laiive-print-en.zip");

    // Nobody by that id: the auth lookup fails, the webhook is answered anyway.
    expect((await hook(became("ghost"))).statusCode).toBe(204);
    expect(resend.seen).toHaveLength(1);
  });
});
