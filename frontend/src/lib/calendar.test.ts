import type { EventCard } from "@shared/protocol";
import { describe, expect, it } from "vitest";
import { calendarLink } from "./calendar";

const night: EventCard = {
  uid: "e1",
  name: "BobSin; live, loud",
  artists: [],
  source: "seed",
  start_at: "2026-08-22T20:00:00Z",
  timezone: "Europe/Rome",
};

const paramsOf = (link: string | null) => new URL(link ?? "about:blank").searchParams;

describe("calendarLink", () => {
  it("opens Google Calendar on a two-hour event in UTC, the venue's zone named", () => {
    const link = calendarLink(night, "Ink Club, Bergamo", "https://laiive.com/?event=e1");
    expect(link?.startsWith("https://calendar.google.com/calendar/render?")).toBe(true);
    const params = paramsOf(link);
    expect(params.get("action")).toBe("TEMPLATE");
    expect(params.get("dates")).toBe("20260822T200000Z/20260822T220000Z");
    expect(params.get("text")).toBe("BobSin; live, loud");
    expect(params.get("location")).toBe("Ink Club, Bergamo");
    expect(params.get("details")).toBe("https://laiive.com/?event=e1");
    expect(params.get("ctz")).toBe("Europe/Rome");
  });

  it("makes a night with no stated time an all-day entry on its date, as written", () => {
    const params = paramsOf(
      calendarLink({ ...night, start_at: "2026-08-22T00:00:00+02:00", start_time_known: false }, "", ""),
    );
    expect(params.get("dates")).toBe("20260822/20260823");
    expect(params.has("location")).toBe(false);
  });

  it("is null without a date", () => {
    expect(calendarLink({ ...night, start_at: null }, "", "")).toBeNull();
    expect(calendarLink({ ...night, start_at: "soon" }, "", "")).toBeNull();
  });
});
