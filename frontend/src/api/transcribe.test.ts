import { expect, it, vi } from "vitest";
import { transcribe } from "./transcribe";

const api = vi.hoisted(() => ({ fetch: vi.fn() }));
vi.mock("@/api/client", () => ({ apiFetch: api.fetch }));

it("names the file, which is how the service tells its format", async () => {
  api.fetch.mockImplementation(async () => ({ json: async () => ({ text: "hello" }) }));
  const sent = (call: number) => (api.fetch.mock.calls[call]![1].body as FormData).get("file") as File;

  expect(await transcribe(new Blob(["x"]))).toBe("hello");
  expect(sent(0).name).toBe("recording.webm");
  await transcribe(new File(["x"], "note.mp3"), "note.mp3");
  expect(sent(1).name).toBe("note.mp3");
  expect(api.fetch.mock.calls[0]![0]).toBe("/api/transcribe");
});
