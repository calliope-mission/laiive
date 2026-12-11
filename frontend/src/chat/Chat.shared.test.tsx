import type { EventCard } from "@shared/protocol";
import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeAll, describe, expect, it, vi } from "vitest";
import Chat from "./Chat";
import { translations } from "@/i18n/translations";
import { LanguageProvider } from "@/i18n/useTranslation";

const en = translations.en;

// The page's three ways out to a network, stood in for. A signed-out reader is
// the case that matters: whoever taps a shared link usually has no account.
const api = vi.hoisted(() => ({ fetchEventsByUid: vi.fn() }));
vi.mock("@/api/savedEvents", () => ({
  fetchEventsByUid: api.fetchEventsByUid,
  useSavedUids: () => ({ data: [] }),
  useToggleSaved: () => ({ mutate: vi.fn() }),
}));
vi.mock("@/components/AuthProvider", () => ({
  useAuth: () => ({ user: null, role: null, signOut: vi.fn() }),
}));
vi.mock("@/api/profile", () => ({ useProfile: () => ({ data: undefined }) }));

const BOBSIN: EventCard = {
  uid: "e1",
  name: "BobSin",
  artists: ["BobSin"],
  venue: "train station square",
  city: "Bergamo",
  start_at: "2026-08-22T20:00:00Z",
  timezone: "Europe/Rome",
  source: "pro_submission",
};

function openAt(url: string) {
  return render(
    <MemoryRouter initialEntries={[url]}>
      <LanguageProvider>
        <Chat />
      </LanguageProvider>
    </MemoryRouter>,
  );
}

beforeAll(() => {
  // The page scrolls to its last turn, and jsdom has no scrollIntoView.
  Element.prototype.scrollIntoView = () => undefined;
});

describe("a shared link", () => {
  it("opens the chat on the card it points at", async () => {
    api.fetchEventsByUid.mockResolvedValue([BOBSIN]);
    openAt("/?event=e1");
    // The card, under the one line that says why it is there.
    expect(await screen.findByRole("heading", { name: "BobSin" })).toBeInTheDocument();
    expect(screen.getByText(en.chat.shared)).toBeInTheDocument();
    expect(api.fetchEventsByUid).toHaveBeenCalledWith(["e1"]);
  });

  it("is still a chat when the card cannot be had", async () => {
    // An event that is gone, or a gateway older than the open lookup route.
    api.fetchEventsByUid.mockRejectedValue(new Error("401"));
    openAt("/?event=gone");
    await waitFor(() => expect(api.fetchEventsByUid).toHaveBeenCalled());
    expect(screen.queryByText(en.chat.shared)).not.toBeInTheDocument();
    expect(screen.getByRole("textbox")).toBeInTheDocument();
  });

  it("looks nothing up on a plain visit", () => {
    openAt("/");
    expect(api.fetchEventsByUid).not.toHaveBeenCalled();
  });
});

describe("coming back to the chat", () => {
  it("keeps the conversation when the chat is left for the menu and opened again", async () => {
    api.fetchEventsByUid.mockResolvedValue([BOBSIN]);
    const { unmount } = openAt("/?event=e1");
    expect(await screen.findByRole("heading", { name: "BobSin" })).toBeInTheDocument();
    unmount();
    api.fetchEventsByUid.mockClear();
    openAt("/");
    // Straight from the tab's storage, with no second lookup.
    expect(screen.getByRole("heading", { name: "BobSin" })).toBeInTheDocument();
    expect(screen.getByText(en.chat.shared)).toBeInTheDocument();
    expect(api.fetchEventsByUid).not.toHaveBeenCalled();
  });
});
