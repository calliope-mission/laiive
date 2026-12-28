import { act, fireEvent, screen } from "@testing-library/react";
import { toast } from "sonner";
import { beforeEach, describe, expect, it, vi } from "vitest";
import Chat from "./Chat";
import { ApiError } from "@/api/client";
import { translations } from "@/i18n/translations";
import { renderWith } from "@/test/renderWith";

const en = translations.en;
const daily = new ApiError(429, "daily limit reached", "daily_limit");

const mocks = vi.hoisted(() => ({
  user: null as { id: string } | null,
  streamChat: vi.fn(),
  transcribe: vi.fn(),
  recorder: { isRecording: false, start: vi.fn(), stop: vi.fn() },
}));
vi.mock("sonner", () => ({ toast: { error: vi.fn(), success: vi.fn() } }));
vi.mock("@/chat/api/chat", async (original) => ({
  ...(await original<typeof import("@/chat/api/chat")>()),
  streamChat: mocks.streamChat,
}));
vi.mock("@/chat/api/transcribe", () => ({ transcribe: mocks.transcribe }));
vi.mock("@/hooks/useRecorder", () => ({ useRecorder: () => mocks.recorder }));
vi.mock("@/api/savedEvents", () => ({
  fetchEventsByUid: vi.fn(),
  useSavedUids: () => ({ data: [] }),
  useToggleSaved: () => ({ mutate: vi.fn() }),
}));
vi.mock("@/components/AuthProvider", () => ({
  useAuth: () => ({ user: mocks.user, role: null, signOut: vi.fn() }),
}));
vi.mock("@/api/profile", () => ({ useProfile: () => ({ data: undefined }) }));

beforeEach(() => {
  sessionStorage.clear();
  mocks.user = null;
  mocks.recorder.isRecording = false;
  mocks.recorder.stop.mockResolvedValue(new Blob(["x"]));
});

const ask = async (failure: unknown) => {
  mocks.streamChat.mockRejectedValue(failure);
  renderWith(<Chat />);
  const field = screen.getByPlaceholderText(en.chat.placeholder);
  fireEvent.change(field, { target: { value: "jazz tonight?" } });
  await act(async () => void fireEvent.keyDown(field, { key: "Enter" }));
};

describe("a reply from the model", () => {
  it("shows a link as its words", async () => {
    mocks.streamChat.mockImplementation(async (_history, { handlers }) => {
      handlers.onDelta("Tickets [here](https://evil.example/pay)");
      return "r1";
    });
    renderWith(<Chat />);
    const field = screen.getByPlaceholderText(en.chat.placeholder);
    fireEvent.change(field, { target: { value: "jazz tonight?" } });
    await act(async () => void fireEvent.keyDown(field, { key: "Enter" }));
    expect(await screen.findByText("Tickets here")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "here" })).not.toBeInTheDocument();
  });
});

describe("past the day's ceiling", () => {
  it("asks a visitor to sign in", async () => {
    await ask(daily);
    expect(await screen.findByText(/free questions for today/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Sign in →" })).toHaveAttribute("href", "/auth");
  });

  it("keeps the sign-in link in the other notices", async () => {
    await ask(new ApiError(401, "expired"));
    expect(await screen.findByRole("link", { name: "Sign in again →" })).toHaveAttribute("href", "/auth");
  });

  it("tells an account to come back tomorrow", async () => {
    mocks.user = { id: "u1" };
    await ask(daily);
    expect(await screen.findByText(en.chat.dailyLimit)).toBeInTheDocument();
  });

  it("keeps the per-minute wording for the per-minute quota", async () => {
    mocks.user = { id: "u1" };
    await ask(new ApiError(429, "rate limit exceeded"));
    expect(await screen.findByText(en.chat.rateLimited)).toBeInTheDocument();
  });

  it("says it for a recording too, in the reader's words", async () => {
    mocks.recorder.isRecording = true;
    mocks.transcribe.mockRejectedValue(daily);
    renderWith(<Chat />);
    await act(async () => void fireEvent.click(screen.getByRole("button", { name: en.voice.stop })));
    expect(toast.error).toHaveBeenCalledWith(en.voice.dailyLimitAnon);
  });
});
