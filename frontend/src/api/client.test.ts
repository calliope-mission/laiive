import { beforeEach, describe, expect, it, vi } from "vitest";
import { apiFetch } from "./client";

vi.mock("@/env", () => ({ env: { apiUrl: "http://gateway.test" } }));
vi.mock("@/lib/supabase", () => ({
  supabase: { auth: { getSession: () => Promise.resolve({ data: { session: null } }) } },
}));

const fetchMock = vi.fn();
vi.stubGlobal("fetch", fetchMock);

function sentHeaders(): Headers {
  const [, init] = fetchMock.mock.calls[0] as [string, RequestInit];
  return init.headers as Headers;
}

beforeEach(() => {
  fetchMock.mockReset().mockResolvedValue({ ok: true, status: 204, headers: new Headers() });
});

describe("apiFetch and the content-type header", () => {
  it("sends a bodiless DELETE without one", async () => {
    // Fastify answers 400 FST_ERR_CTP_EMPTY_JSON_BODY to a DELETE that
    // announces JSON and carries nothing, before any handler runs: the
    // production "stop managing" failure of 2026-10-16.
    await apiFetch("/api/claims/c1", { method: "DELETE" });

    expect(fetchMock).toHaveBeenCalledWith("http://gateway.test/api/claims/c1", expect.anything());
    expect(sentHeaders().has("content-type")).toBe(false);
  });

  it("announces JSON when there is a body", async () => {
    await apiFetch("/api/claims", { method: "POST", body: "{}" });

    expect(sentHeaders().get("content-type")).toBe("application/json");
  });

  it("leaves a multipart body to the browser", async () => {
    await apiFetch("/api/transcribe", { method: "POST", body: new FormData() });

    expect(sentHeaders().has("content-type")).toBe(false);
  });
});

describe("a refusal", () => {
  it("reads a service's message and its code out of `detail`", async () => {
    for (const [detail, code] of [
      ["already published", undefined],
      [{ message: "already published", code: "own_event" }, "own_event"],
    ]) {
      fetchMock.mockResolvedValue(new Response(JSON.stringify({ detail }), { status: 409 }));
      await expect(apiFetch("/api/publish", { method: "POST", body: "{}" })).rejects.toMatchObject({
        status: 409,
        code,
        message: "already published",
      });
    }
  });

  it("carries the gateway's message and its code", async () => {
    fetchMock.mockResolvedValue(
      new Response(JSON.stringify({ code: "daily_limit", message: "back tomorrow" }), { status: 429 }),
    );
    await expect(apiFetch("/api/chat/stream", { method: "POST", body: "{}" })).rejects.toMatchObject({
      status: 429,
      code: "daily_limit",
      message: "back tomorrow",
    });
  });
});
