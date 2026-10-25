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
vi.mock("@/auth/AuthProvider", () => ({
  useAuth: () => ({ user: null, role: null, signOut: vi.fn() }),
}));
vi.mock("@/api/profile", () => ({ useProfile: () => ({ data: undefined }) }));
// MapLibre needs WebGL, which jsdom has not got: the map is a stub that reports
// how many points it was given and can "tap" the first one.
vi.mock("@/components/MapView", () => ({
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

// The page scrolls to its last turn, and jsdom has no scrollIntoView.
const scrollIntoView = vi.fn();
beforeAll(() => {
  Element.prototype.scrollIntoView = scrollIntoView;
});

describe("map mode", () => {
  it("swaps the cards for the map and back, and remembers the choice", async () => {
    api.fetchEventsByUid.mockResolvedValue([GIG]);
    open();
    expect(await screen.findByRole("heading", { name: "BobSin" })).toBeInTheDocument();

    // The List/Map switch sits on the results row (spec §4), the list segment pressed.
    expect(screen.getByRole("button", { name: en.chat.viewList })).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(screen.getByRole("button", { name: en.chat.viewMap }));
    expect(await screen.findByTestId("map")).toHaveAttribute("data-points", "1");
    // Over the map the same switch floats, the map segment pressed now.
    expect(screen.getByRole("button", { name: en.chat.viewMap })).toHaveAttribute("aria-pressed", "true");
    // Under the map the night is a card, not the answer's text (spec §5).
    expect(screen.getByRole("button", { name: "BobSin" })).toBeInTheDocument();
    expect(localStorage.getItem("laiive-view")).toBe("map");

    fireEvent.click(screen.getByRole("button", { name: en.chat.viewList }));
    expect(screen.getByRole("heading", { name: "BobSin" })).toBeInTheDocument();
    expect(screen.queryByTestId("map")).not.toBeInTheDocument();
    expect(localStorage.getItem("laiive-view")).toBe("list");
  });

  it("lists the nights as cards under the map, and a tap on the map opens one", async () => {
    localStorage.setItem("laiive-view", "map");
    api.fetchEventsByUid.mockResolvedValue([GIG]);
    open();
    expect(await screen.findByTestId("map")).toHaveAttribute("data-points", "1");
    // The card is there, closed: the date rail, not the answer's text.
    const title = screen.getByRole("button", { name: "BobSin" });
    expect(title).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByText(en.chat.shared)).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "tap" }));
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
    scrollIntoView.mockClear();
    vi.spyOn(window, "requestAnimationFrame").mockImplementation((cb) => (cb(0), 0));

    fireEvent.click(screen.getByRole("button", { name: "tap" }));
    expect(scrollIntoView).toHaveBeenLastCalledWith({ block: "start", behavior: "smooth" });
    expect(scrollIntoView.mock.instances[scrollIntoView.mock.calls.length - 1]).toHaveAttribute(
      "id",
      "event-e1",
    );
    // Closed from the title, opened again from it: the same scroll.
    fireEvent.click(screen.getByRole("button", { name: "BobSin" }));
    scrollIntoView.mockClear();
    fireEvent.click(screen.getByRole("button", { name: "BobSin" }));
    expect(scrollIntoView).toHaveBeenCalledWith({ block: "start", behavior: "smooth" });
    vi.restoreAllMocks();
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
    expect(screen.queryByRole("button", { name: "BobSin" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Somewhere" })).toBeInTheDocument();
  });
});
