import { fireEvent, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { EventCard } from "@shared/protocol";
import { DayGroups, ResultCards } from "./Chat";
import { translations } from "@/i18n/translations";
import { renderWith } from "@/test/renderWith";

const en = translations.en;

vi.mock("@/api/chat", () => ({ sendFeedback: vi.fn() }));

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
    // The day groups need the whole page at once, not one card at a time.
    const pages: number[] = [];
    const spy = (page: EventCard[]) => {
      pages.push(page.length);
      return render(page);
    };
    renderWith(<ResultCards events={cards(12)} capped={false} render={spy} />);
    expect(pages).toEqual([10]);
  });
});

describe("DayGroups", () => {
  const night = (uid: string, start_at: string | null): EventCard =>
    ({ uid, name: uid, artists: [], source: "seed", start_at, timezone: "Europe/Rome" }) as EventCard;

  it("labels each run of nights on the same day, upper-cased on the day tag", () => {
    renderWith(
      <DayGroups
        events={[
          night("a", "2026-10-23T20:00:00Z"),
          night("b", "2026-10-23T19:00:00Z"), // 21:00 in Rome, still the Friday
          night("c", "2026-10-24T20:00:00Z"),
        ]}
        language="en"
        render={(card) => <p key={card.uid}>{card.name}</p>}
      />,
    );
    const labels = screen.getAllByText(/^(FRI|SAT) 2[34] OCT$/);
    expect(labels.map((l) => l.textContent)).toEqual(["FRI 23 OCT", "SAT 24 OCT"]);
    // Pink text on dark, a pink tag on light: the tokens decide.
    expect(labels[0]?.className).toContain("text-day-tag-text");
    // Two nights under the first label, one under the second.
    expect(labels[0]?.closest("section")?.querySelectorAll("p")).toHaveLength(3);
  });

  it("puts a verified night first in its day, the rest in the order sent", () => {
    const pro = { ...night("pro", "2026-10-23T21:00:00Z"), source: "pro_submission" } as EventCard;
    renderWith(
      <DayGroups
        events={[night("a", "2026-10-23T19:00:00Z"), pro, night("b", "2026-10-23T20:00:00Z"), night("c", "2026-10-24T20:00:00Z")]}
        language="en"
        render={(card) => <p key={card.uid}>{card.name}</p>}
      />,
    );
    const names = screen.getAllByText(/^(a|b|c|pro)$/).map((p) => p.textContent);
    expect(names).toEqual(["pro", "a", "b", "c"]);
  });

  it("gives a night with no date no label", () => {
    renderWith(
      <DayGroups events={[night("a", null)]} language="en" render={(card) => <p key={card.uid}>{card.name}</p>} />,
    );
    expect(screen.getByText("a")).toBeInTheDocument();
    expect(screen.queryByText(/OCT/)).not.toBeInTheDocument();
  });
});
