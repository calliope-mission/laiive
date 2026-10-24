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

beforeAll(() => {
  // The page scrolls to its last turn, and jsdom has no scrollIntoView.
  Element.prototype.scrollIntoView = () => undefined;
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
    expect(screen.queryByRole("heading", { name: "BobSin" })).not.toBeInTheDocument();
    // The answer's text stays, under the map.
    expect(screen.getByText(en.chat.shared)).toBeInTheDocument();
    expect(localStorage.getItem("laiive-view")).toBe("map");

    fireEvent.click(screen.getByRole("button", { name: en.chat.viewList }));
    expect(screen.getByRole("heading", { name: "BobSin" })).toBeInTheDocument();
    expect(screen.queryByTestId("map")).not.toBeInTheDocument();
    expect(localStorage.getItem("laiive-view")).toBe("list");
  });

  it("opens the tapped night's card in the sheet, and closes it", async () => {
    localStorage.setItem("laiive-view", "map");
    api.fetchEventsByUid.mockResolvedValue([GIG]);
    open();
    expect(await screen.findByTestId("map")).toHaveAttribute("data-points", "1");
    expect(screen.queryByRole("heading", { name: "BobSin" })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "tap" }));
    expect(screen.getByRole("heading", { name: "BobSin" })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: en.chat.close }));
    expect(screen.queryByRole("heading", { name: "BobSin" })).not.toBeInTheDocument();
    expect(screen.getByText(en.chat.shared)).toBeInTheDocument();
  });

  it("counts the nights it cannot place, and keys the colours it can", async () => {
    localStorage.setItem("laiive-view", "map");
    api.fetchEventsByUid.mockResolvedValue([GIG, NOWHERE]);
    open();
    expect(await screen.findByTestId("map")).toHaveAttribute("data-points", "2");
    expect(screen.getByText(en.chat.withoutPlace(1))).toBeInTheDocument();
    expect(screen.getByRole("list", { name: en.map.legend })).toHaveTextContent(
      en.map.families.rock,
    );
  });
});
