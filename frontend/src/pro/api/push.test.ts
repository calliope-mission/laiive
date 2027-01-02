import { expect, it, vi } from "vitest";
import { streamSubmission } from "./push";

const api = vi.hoisted(() => ({ fetch: vi.fn() }));
vi.mock("@/api/client", () => ({ apiFetch: api.fetch }));

const frames = (body: string) => new Response(body, { headers: { "content-type": "text/event-stream" } });

it("leaves out the oldest lines of a conversation the service would refuse", async () => {
  api.fetch.mockResolvedValue(frames(""));
  const messages = Array.from({ length: 230 }, (_, i) => ({ role: "user" as const, content: `${i}` }));
  await streamSubmission(messages);
  const sent = JSON.parse(api.fetch.mock.calls[0]![1].body).messages;
  expect(sent).toHaveLength(200);
  expect([sent[0].content, sent.at(-1).content]).toEqual(["30", "229"]);
});

it("hands on the name of an error, for the page to word", async () => {
  const error = { code: "timeout", message: "That took too long." };
  api.fetch.mockResolvedValue(frames(`event: error\ndata: ${JSON.stringify(error)}\n\n`));
  const onError = vi.fn();
  await streamSubmission([{ role: "user", content: "x" }], { handlers: { onError } });
  expect(onError).toHaveBeenCalledWith(error);
});
