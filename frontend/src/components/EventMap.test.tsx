import type { EventCard } from "@shared/protocol";
import { screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { EventMap } from "./EventMap";
import { renderWith } from "@/test/renderWith";

// The map itself needs WebGL, which jsdom has not; the wiring is what is tested.
vi.mock("./MapView", () => ({
  MapView: ({ events, still, label }: { events: EventCard[]; still?: boolean; label?: string }) => (
    <div role="img" aria-label={label} data-points={events.length} data-still={String(still)} />
  ),
}));

describe("EventMap", () => {
  it("draws the card's one night as a still map named after the place", async () => {
    const card: EventCard = {
      uid: "a",
      name: "Verdena",
      artists: [],
      source: "seed",
      lat: 45.7,
      lng: 9.67,
    };
    renderWith(<EventMap card={card} label="Druso, Ranica" />);
    const map = await screen.findByRole("img", { name: "Map showing Druso, Ranica" });
    expect(map).toHaveAttribute("data-points", "1");
    expect(map).toHaveAttribute("data-still", "true");
  });
});
