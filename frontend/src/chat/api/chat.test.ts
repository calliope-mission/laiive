import { beforeEach, describe, expect, it, vi } from "vitest";
import { apiFetch } from "@/api/client";
import { streamChat, type ChatMessage } from "./chat";

vi.mock("@/api/client", () => ({ apiFetch: vi.fn() }));

const frame = (event: string, data: unknown) => `event: ${event}\ndata: ${JSON.stringify(data)}\n\n`;

describe("streamChat and the search context", () => {
  it("sends the latest search back and hands the new one over", async () => {
    vi.mocked(apiFetch).mockResolvedValue(
      new Response(frame("search.context", { searches: [{ city: "Torino" }], shown: ["e9"] })),
    );
    const messages: ChatMessage[] = [
      { role: "user", content: "jazz in Bergamo" },
      {
        role: "assistant",
        content: "Two gigs.",
        context: [{ city: "Bergamo", genre: "jazz" }],
        shown: ["e1", "e2"],
      },
      { role: "user", content: "thanks!" },
      { role: "assistant", content: "You're welcome." },
      { role: "user", content: "and next month?" },
    ];
    const onContext = vi.fn();

    await streamChat(messages, { handlers: { onContext } });

    const body = JSON.parse(vi.mocked(apiFetch).mock.calls[0]?.[1]?.body as string);
    expect(body.previous).toEqual([{ city: "Bergamo", genre: "jazz" }]);
    expect(body.shown).toEqual(["e1", "e2"]);
    expect(body.messages[1]).toEqual({ role: "assistant", content: "Two gigs." });
    expect(body.profile).toBeNull(); // signed out: nothing to keep in mind
    expect(onContext).toHaveBeenCalledWith([{ city: "Torino" }], ["e9"]);
  });

  it("sends the last twenty messages, and the search from before them", async () => {
    vi.mocked(apiFetch).mockResolvedValue(new Response(""));
    const talk = (count: number): ChatMessage[] =>
      Array.from({ length: count }, (_, i) => ({
        role: i % 2 ? "assistant" : "user",
        content: `m${i}`,
        ...(i === 1 ? { context: [{ city: "Bergamo" }], shown: ["e1"] } : {}),
      }));
    const sent = async (messages: ChatMessage[]) => {
      await streamChat(messages);
      return JSON.parse(vi.mocked(apiFetch).mock.calls.at(-1)?.[1]?.body as string);
    };

    // 25 messages: the last 20 open with an answer, which is left out.
    const long = await sent(talk(25));
    expect(long.messages).toHaveLength(19);
    expect(long.messages[0]).toEqual({ role: "user", content: "m6" });
    expect(long.messages.at(-1)).toEqual({ role: "user", content: "m24" });
    expect(long.previous).toEqual([{ city: "Bergamo" }]);
    expect(long.shown).toEqual(["e1"]);

    // Two questions in a row (a failed answer): all twenty go.
    const even = await sent([...talk(24), { role: "user", content: "again?" }, { role: "user", content: "hello?" }]);
    expect(even.messages).toHaveLength(20);

    expect((await sent(talk(5))).messages).toHaveLength(5);
  });

  it("sends the user's places with the message", async () => {
    vi.mocked(apiFetch).mockResolvedValue(new Response(""));
    const profile = { home_place: "Bergamo", usual_places: ["Torino", "Girona"], interests: ["techno"] };

    await streamChat([{ role: "user", content: "what's on tonight?" }], { profile });

    const body = JSON.parse(vi.mocked(apiFetch).mock.calls.at(-1)?.[1]?.body as string);
    expect(body.profile).toEqual(profile);
    expect(body.language).toBeNull();
  });

  it("sends the page's language, for a message that has none", async () => {
    vi.mocked(apiFetch).mockResolvedValue(new Response(""));

    await streamChat([{ role: "user", content: "Coldplay" }], { language: "it" });

    const body = JSON.parse(vi.mocked(apiFetch).mock.calls.at(-1)?.[1]?.body as string);
    expect(body.language).toBe("it");
  });
});

describe("the session id", () => {
  beforeEach(() => sessionStorage.clear());

  const sentSession = async () => {
    vi.mocked(apiFetch).mockResolvedValue(new Response(""));
    await streamChat([{ role: "user", content: "jazz tonight?" }]);
    const [path, init] = vi.mocked(apiFetch).mock.calls.at(-1) ?? [];
    const id = new Headers(init?.headers).get("x-session-id");
    if (id) expect(path).not.toContain(id); // never in a URL
    return id;
  };

  it("is one uuid v4 for the whole conversation, kept beside the messages", async () => {
    const first = await sentSession();
    expect(first).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
    expect(await sentSession()).toBe(first);
    expect(sessionStorage.getItem("laiive-chat-session")).toBe(first);
  });

  it("starts again with a new conversation", async () => {
    const first = await sentSession();
    sessionStorage.clear(); // what closing the tab does
    expect(await sentSession()).not.toBe(first);
  });

  it("holds for the page when storage is blocked", async () => {
    const blocked = vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    try {
      const first = await sentSession();
      expect(first).toBeTruthy();
      expect(await sentSession()).toBe(first);
    } finally {
      blocked.mockRestore();
    }
  });

  it("goes without one where the browser cannot mint it", async () => {
    vi.stubGlobal("crypto", {});
    try {
      expect(await sentSession()).toBeNull();
    } finally {
      vi.unstubAllGlobals();
    }
  });
});
