import { act, fireEvent, screen } from "@testing-library/react";
import { toast } from "sonner";
import { beforeEach, describe, expect, it, vi } from "vitest";
import Chat from "./Chat";
import { translations } from "@/i18n/translations";
import { renderWith } from "@/test/renderWith";
import type { StreamHandlers } from "@/chat/api/chat";

const en = translations.en;
const mocks = vi.hoisted(() => ({ streamChat: vi.fn() }));
vi.mock("sonner", () => ({ toast: { error: vi.fn(), success: vi.fn() } }));
vi.mock("@/chat/api/chat", async (original) => ({
  ...(await original<typeof import("@/chat/api/chat")>()),
  streamChat: mocks.streamChat,
}));
vi.mock("@/api/savedEvents", () => ({
  fetchEventsByUid: vi.fn(),
  useSavedUids: () => ({ data: [] }),
  useToggleSaved: () => ({ mutate: vi.fn() }),
}));
vi.mock("@/components/AuthProvider", () => ({
  useAuth: () => ({ user: null, role: null, signOut: vi.fn() }),
}));
vi.mock("@/api/profile", () => ({ useProfile: () => ({ data: undefined }) }));

beforeEach(() => {
  sessionStorage.clear();
  vi.mocked(toast.error).mockClear();
});

const ask = async (stream: (handlers: StreamHandlers) => void) => {
  mocks.streamChat.mockImplementation(async (_history, { handlers }) => {
    stream(handlers);
    return "r1";
  });
  renderWith(<Chat />);
  const field = screen.getByPlaceholderText(en.chat.placeholder);
  fireEvent.change(field, { target: { value: "jazz tonight?" } });
  await act(async () => void fireEvent.keyDown(field, { key: "Enter" }));
};

describe("a failure the server sends as a code", () => {
  it.each([
    ["graph_unavailable", en.chat.graphUnavailable],
    ["question_unread", en.chat.questionUnread],
    ["reply_failed", en.chat.replyFailed],
    ["internal_error", en.chat.genericError],
  ])("says %s in the chat, in the reader's language", async (code, words) => {
    await ask((handlers) => handlers.onError?.(code));
    expect(await screen.findByText(words)).toBeInTheDocument();
    expect(toast.error).not.toHaveBeenCalled();
  });

  it("keeps the words already written above it", async () => {
    await ask((handlers) => {
      handlers.onDelta?.("Three jazz nights");
      handlers.onError?.("reply_failed");
    });
    const reply = await screen.findByText(/Three jazz nights/);
    expect(reply).toHaveTextContent(en.chat.replyFailed);
  });
});
