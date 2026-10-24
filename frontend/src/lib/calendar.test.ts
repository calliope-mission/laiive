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

const decoded = (link: string | null) => decodeURIComponent((link ?? "").split(",").slice(1).join(","));

describe("calendarLink", () => {
  it("writes a two-hour event in UTC with the text escaped", () => {
    const ics = decoded(calendarLink(night, "Ink Club, Bergamo", "https://laiive.com/?event=e1"));
    expect(ics).toContain("DTSTART:20260822T200000Z\r\nDTEND:20260822T220000Z");
    expect(ics).toContain("SUMMARY:BobSin\\; live\\, loud");
    expect(ics).toContain("LOCATION:Ink Club\\, Bergamo");
    expect(ics).toContain("UID:e1@laiive.com");
  });

  it("makes a night with no stated time an all-day entry on its date", () => {
    const ics = decoded(
      calendarLink({ ...night, start_at: "2026-08-22T00:00:00+02:00", start_time_known: false }, "", ""),
    );
    expect(ics).toContain("DTSTART;VALUE=DATE:20260822");
    expect(ics).not.toContain("DTEND");
  });

  it("is null without a date", () => {
    expect(calendarLink({ ...night, start_at: null }, "", "")).toBeNull();
    expect(calendarLink({ ...night, start_at: "soon" }, "", "")).toBeNull();
  });
});
