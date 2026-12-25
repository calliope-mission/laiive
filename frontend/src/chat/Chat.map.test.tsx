import type { EventCard } from "@shared/protocol";
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeAll, describe, expect, it, vi } from "vitest";
import Chat from "./Chat";
import { translations } from "@/i18n/translations";
import { LanguageProvider } from "@/i18n/useTranslation";

const en = translations.en;

// The page's ways out to a network, stood in for, as Chat.shared.test does.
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
// MapLibre needs WebGL, which jsdom has not got: the map is a stub that reports
// how many points it was given and can "tap" the first one.
vi.mock("@/chat/MapView", () => ({
  MapView: ({
    events,
    onSelect,
  }: {
    events: EventCard[];
    onSelect: (picked: EventCard[]) => void;
  }) => (
    <div data-testid="map" data-points={events.length}>
      <button type="button" onClick={() => onSelect(events.slice(0, 1))}>
        tap
      </button>
      <button type="button" onClick={() => onSelect(events)}>
        tap all
      </button>
    </div>
  ),
}));

const GIG: EventCard = {
  uid: "e1",
  name: "BobSin",
  artists: [],
  source: "seed",
  lat: 45.7,
  lng: 9.67,
  genres: ["rock"],
};
const NOWHERE: EventCard = { uid: "e2", name: "Somewhere", artists: [], source: "seed" };

// A shared link is the shortest way to a chat with cards in it.
function open() {
  return render(
    <MemoryRouter initialEntries={["/?event=e1"]}>
      <LanguageProvider>
        <Chat />
      </LanguageProvider>
    </MemoryRouter>,
  );
}

// The chat scrolls its own box (scrollBox in Chat). jsdom has no scrollBy and
// no layout either: every box sits at 0, so a card is given a place, 120px
// under the top of the box.
const scrollBy = vi.fn();
beforeAll(() => {
  Element.prototype.scrollBy = scrollBy;
  const measure = Element.prototype.getBoundingClientRect;
  Element.prototype.getBoundingClientRect = function (this: Element) {
    return this.id.startsWith("event-")
      ? ({ top: 120, bottom: 182, left: 0, right: 300, width: 300, height: 62 } as DOMRect)
      : measure.call(this);
  };
});

describe("map mode", () => {
  it("swaps the cards for the map and back, and remembers the choice", async () => {
    api.fetchEventsByUid.mockResolvedValue([GIG]);
    open();
    expect(await screen.findByRole("heading", { name: "BobSin" })).toBeInTheDocument();

    // The List/Map switch sits in the header (owner, 2026-10-26), the list segment pressed.
    expect(screen.getByRole("button", { name: en.chat.viewList })).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(screen.getByRole("button", { name: en.chat.viewMap }));
    expect(await screen.findByTestId("map")).toHaveAttribute("data-points", "1");
    // The same switch, the map segment pressed now.
    expect(screen.getByRole("button", { name: en.chat.viewMap })).toHaveAttribute("aria-pressed", "true");
    // Under the map the chat, then the ask for a tap, and no card before one
    // (owner, 2026-11-06; only the ask was there from 2026-10-25).
    expect(screen.getByText(en.chat.shared)).toBeInTheDocument();
    expect(screen.getByText(en.map.tapPoint)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "BobSin" })).not.toBeInTheDocument();
    expect(localStorage.getItem("laiive-view")).toBe("map");
    // And nothing after the chat: half a screen of padding sat at its end, and
    // the box under the map could be scrolled empty (owner, 2026-12-25).
    expect(document.querySelector('[class*="50vh"]')).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: en.chat.viewList }));
    expect(screen.getByRole("heading", { name: "BobSin" })).toBeInTheDocument();
    expect(screen.queryByTestId("map")).not.toBeInTheDocument();
    expect(localStorage.getItem("laiive-view")).toBe("list");
  });

  it("a tap on one night lists it under the map and opens it", async () => {
    localStorage.setItem("laiive-view", "map");
    api.fetchEventsByUid.mockResolvedValue([GIG]);
    open();
    expect(await screen.findByTestId("map")).toHaveAttribute("data-points", "1");
    expect(screen.queryByRole("button", { name: "BobSin" })).not.toBeInTheDocument();
    expect(screen.getByText(en.chat.shared)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "tap" }));
    expect(screen.queryByText(en.map.tapPoint)).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "BobSin" })).toHaveAttribute("aria-expanded", "true");
    // The title closes it again.
    fireEvent.click(screen.getByRole("button", { name: "BobSin" }));
    expect(screen.getByRole("button", { name: "BobSin" })).toHaveAttribute("aria-expanded", "false");
  });

  it("an open card goes to the top of the list, under the map, from a point and from its title", async () => {
    localStorage.setItem("laiive-view", "map");
    api.fetchEventsByUid.mockResolvedValue([GIG]);
    open();
    await screen.findByTestId("map");
    scrollBy.mockClear();

    fireEvent.click(screen.getByRole("button", { name: "tap" }));
    // The whole 120px: the card's top to the top of the box.
    expect(scrollBy).toHaveBeenLastCalledWith({ top: 120, behavior: "smooth" });
    // The box that moves is the list under the map, which holds the card, and
    // never the page: that is what took the header away (owner, 2026-12-25).
    const box = scrollBy.mock.instances[scrollBy.mock.calls.length - 1] as HTMLElement;
    expect(box).toContainElement(document.getElementById("event-e1"));
    expect(box).not.toContainElement(screen.getByTestId("map"));
    // Closed from the title, opened again from it: the same scroll.
    fireEvent.click(screen.getByRole("button", { name: "BobSin" }));
    scrollBy.mockClear();
    fireEvent.click(screen.getByRole("button", { name: "BobSin" }));
    expect(scrollBy).toHaveBeenCalledWith({ top: 120, behavior: "smooth" });
  });

  it("a tap on a stacked point lists every night there, closed, and only those", async () => {
    localStorage.setItem("laiive-view", "map");
    const twin: EventCard = { ...GIG, uid: "e3", name: "Twin Night" };
    const elsewhere: EventCard = { ...GIG, uid: "e4", name: "Across Town", lat: 45.71 };
    api.fetchEventsByUid.mockResolvedValue([GIG, twin, elsewhere]);
    open();
    expect(await screen.findByTestId("map")).toHaveAttribute("data-points", "3");

    // The stub hands over what the map would: the nights at the tapped spot.
    scrollBy.mockClear();
    fireEvent.click(screen.getByRole("button", { name: "tap all" }));
    // The list comes up under the map, with no card open.
    expect(scrollBy).toHaveBeenLastCalledWith({ top: 120, behavior: "smooth" });
    expect(screen.getByRole("button", { name: "BobSin" })).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByRole("button", { name: "Twin Night" })).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByRole("button", { name: "Across Town" })).toBeInTheDocument();
    // One tap on one night: only it, open.
    fireEvent.click(screen.getByRole("button", { name: "tap" }));
    expect(screen.getByRole("button", { name: "BobSin" })).toHaveAttribute("aria-expanded", "true");
    expect(screen.queryByRole("button", { name: "Twin Night" })).not.toBeInTheDocument();
  });

  it("counts the nights it cannot place, and a chip hides its family from map and cards", async () => {
    localStorage.setItem("laiive-view", "map");
    api.fetchEventsByUid.mockResolvedValue([GIG, NOWHERE]);
    open();
    expect(await screen.findByTestId("map")).toHaveAttribute("data-points", "2");
    expect(screen.getByText(en.chat.withoutPlace(1))).toBeInTheDocument();
    const rock = screen.getByRole("button", { name: en.map.families.rock });
    expect(rock).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(rock);
    expect(rock).toHaveAttribute("aria-pressed", "false");
    expect(screen.getByTestId("map")).toHaveAttribute("data-points", "1");
    // The tapped nights are filtered by the chips too.
    fireEvent.click(screen.getByRole("button", { name: "tap all" }));
    expect(screen.queryByRole("button", { name: "BobSin" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Somewhere" })).toBeInTheDocument();
  });
});
