import { act, fireEvent, screen, waitFor } from "@testing-library/react";
import { beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import Chat from "./Chat";
import { translations } from "@/i18n/translations";
import { renderWith } from "@/test/renderWith";

const en = translations.en;

const mocks = vi.hoisted(() => ({
  streamChat: vi.fn(),
  transcribe: vi.fn(),
  recorder: { isRecording: false, start: vi.fn(), stop: vi.fn() },
}));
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
  useAuth: () => ({ user: null, role: null, signOut: vi.fn() }),
}));
vi.mock("@/api/profile", () => ({ useProfile: () => ({ data: undefined }) }));

beforeAll(() => {
  Element.prototype.scrollIntoView = () => undefined;
});
beforeEach(() => {
  sessionStorage.clear();
  vi.clearAllMocks();
  mocks.recorder.isRecording = false;
  mocks.recorder.stop.mockResolvedValue(new Blob(["x"]));
  mocks.streamChat.mockResolvedValue(undefined);
  mocks.transcribe.mockResolvedValue("jazz in Bergamo");
});

const field = () => screen.getByPlaceholderText<HTMLTextAreaElement>(en.chat.placeholder);

describe("a spoken question", () => {
  it("is sent after a second of quiet, with no tap on send", async () => {
    renderWith(<Chat />);
    await act(async () => void fireEvent.click(screen.getByRole("button", { name: en.voice.speak })));
    const silence = mocks.recorder.start.mock.calls[0]![0];
    expect(silence.seconds).toBe(1);

    await act(async () => silence.then());
    expect(await screen.findByText("jazz in Bergamo")).toBeInTheDocument();
    expect(mocks.streamChat).toHaveBeenCalledTimes(1);
    expect(field().value).toBe("");
  });

  it("follows what was typed, also while it was being transcribed", async () => {
    let answer: (text: string) => void = () => undefined;
    mocks.transcribe.mockReturnValue(new Promise<string>((resolve) => (answer = resolve)));
    mocks.recorder.isRecording = true;
    renderWith(<Chat />);
    await act(async () => void fireEvent.click(screen.getByRole("button", { name: en.voice.stop })));
    fireEvent.change(field(), { target: { value: "this weekend," } });
    await act(async () => answer("jazz in Bergamo"));
    expect(await screen.findByText("this weekend, jazz in Bergamo")).toBeInTheDocument();
  });

  it("waits in the field while a reply streams", async () => {
    mocks.streamChat.mockReturnValue(new Promise(() => undefined));
    mocks.recorder.isRecording = true;
    renderWith(<Chat />);
    fireEvent.change(field(), { target: { value: "rock tonight" } });
    await act(async () => void fireEvent.keyDown(field(), { key: "Enter" }));
    await act(async () => void fireEvent.click(screen.getByRole("button", { name: en.voice.stop })));
    await waitFor(() => expect(field().value).toBe("jazz in Bergamo"));
    expect(mocks.streamChat).toHaveBeenCalledTimes(1);
  });
});
