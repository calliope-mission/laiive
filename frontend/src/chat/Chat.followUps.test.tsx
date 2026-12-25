import type { EventCard } from "@shared/protocol";
import { act, fireEvent, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import Chat from "./Chat";
import type { ChatMessage } from "@/chat/api/chat";
import { translations } from "@/i18n/translations";
import { renderWith } from "@/test/renderWith";

const en = translations.en;

const mocks = vi.hoisted(() => ({ streamChat: vi.fn() }));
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

// A capped answer: fifty nights of maybe thousands, half of them jazz.
const NIGHTS: EventCard[] = Array.from({ length: 50 }, (_, i) => ({
  uid: `e${i}`,
  name: `Gig ${i}`,
  artists: [],
  source: "seed",
  genres: [i % 2 ? "jazz" : "techno"],
}));
const QUESTION: ChatMessage = { role: "user", content: "concerts in San Francisco" };
const ANSWER: ChatMessage = {
  role: "assistant",
  content: "Fifty nights and more.",
  events: NIGHTS,
  capped: true,
  context: [{ city: "San Francisco" }],
  requestId: "r1",
};

const open = (messages: ChatMessage[]) => {
  sessionStorage.setItem("laiive-chat", JSON.stringify(messages));
  renderWith(<Chat />);
};
const row = () => screen.queryByRole("group", { name: en.chat.followUps.label });

beforeEach(() => {
  sessionStorage.clear();
  localStorage.clear();
  mocks.streamChat.mockReset();
});

describe("follow-up chips", () => {
  it("offers what to ask next above the message box, and a tap asks it", async () => {
    // A stream that never ends, so the question stays the last turn.
    mocks.streamChat.mockReturnValue(new Promise(() => undefined));
    open([QUESTION, ANSWER]);
    const chips = within(row() as HTMLElement);
    expect(chips.getByRole("button", { name: en.chat.followUps.tonight })).toBeInTheDocument();
    expect(chips.getByRole("button", { name: en.chat.followUps.free })).toBeInTheDocument();
    expect(chips.getByRole("button", { name: en.chat.followUps.others })).toBeInTheDocument();

    const jazz = en.chat.followUps.genre("jazz");
    await act(async () => void fireEvent.click(chips.getByRole("button", { name: jazz })));
    // The chip's own words are the next question, after the conversation so far.
    const sent = mocks.streamChat.mock.calls[0]?.[0] as ChatMessage[];
    expect(sent.map((m) => m.content)).toEqual([QUESTION.content, ANSWER.content, jazz]);
    // While the answer comes there is nothing to follow up on.
    expect(row()).not.toBeInTheDocument();
  });

  it("offers nothing in an empty chat, nor under an answer that is still coming", () => {
    open([]);
    expect(row()).not.toBeInTheDocument();
  });

  it("offers nothing under a turn that searched nothing", () => {
    open([QUESTION, { role: "assistant", content: "you're welcome", requestId: "r2" }]);
    expect(row()).not.toBeInTheDocument();
  });

  it("is in the map view too", () => {
    localStorage.setItem("laiive-view", "map");
    open([QUESTION, ANSWER]);
    expect(row()).toBeInTheDocument();
  });
});
