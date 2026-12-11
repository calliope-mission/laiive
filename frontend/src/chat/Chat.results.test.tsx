import { fireEvent, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { EventCard } from "@shared/protocol";
import { ResultCards, verifiedFirst } from "./Chat";
import { translations } from "@/i18n/translations";
import { renderWith } from "@/test/renderWith";

const en = translations.en;

vi.mock("@/chat/api/chat", () => ({ sendFeedback: vi.fn() }));

const cards = (n: number) =>
  Array.from({ length: n }, (_, i) => ({ uid: `e${i}`, name: `Gig ${i}` }) as EventCard);
const render = (page: EventCard[]) => page.map((card) => <p key={card.uid}>{card.name}</p>);

describe("ResultCards", () => {
  it("shows ten, then the next page on click", () => {
    renderWith(<ResultCards events={cards(14)} capped={false} render={render} />);
    expect(screen.queryByText("Gig 10")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: en.chat.showMore(4) }));
    expect(screen.getByText("Gig 13")).toBeInTheDocument();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
    expect(screen.queryByText(en.chat.manyResults("14"))).not.toBeInTheDocument();
  });

  it("counts a capped long list as 50+ and suggests narrowing it", () => {
    renderWith(<ResultCards events={cards(50)} capped render={render} />);
    expect(screen.getByText(en.chat.manyResults("50+"))).toBeInTheDocument();
    expect(screen.getByRole("button", { name: en.chat.showMore(10) })).toBeInTheDocument();
  });

  it("a short list has no button and no hint", () => {
    renderWith(<ResultCards events={cards(3)} capped={false} render={render} />);
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });

  it("hands the renderer the page shown so far, as one list", () => {
    const pages: number[] = [];
    const spy = (page: EventCard[]) => {
      pages.push(page.length);
      return render(page);
    };
    renderWith(<ResultCards events={cards(12)} capped={false} render={spy} />);
    expect(pages).toEqual([10]);
  });
});

describe("verifiedFirst", () => {
  const night = (uid: string, start_at: string | null, source = "seed"): EventCard =>
    ({ uid, name: uid, artists: [], source, start_at, timezone: "Europe/Rome" }) as EventCard;
  const order = (events: EventCard[]) => verifiedFirst(events, "en").map((e) => e.uid);

  it("puts a verified night first in its day, the rest in the order sent", () => {
    const pro = night("pro", "2026-10-23T21:00:00Z", "pro_submission");
    expect(
      order([night("a", "2026-10-23T19:00:00Z"), pro, night("b", "2026-10-23T20:00:00Z"), night("c", "2026-10-24T20:00:00Z")]),
    ).toEqual(["pro", "a", "b", "c"]);
  });

  it("never moves a night out of its day, and keeps undated nights where they were", () => {
    const pro = night("pro", "2026-10-24T20:00:00Z", "pro_submission");
    expect(order([night("a", "2026-10-23T19:00:00Z"), night("x", null), pro])).toEqual(["a", "x", "pro"]);
  });
});
