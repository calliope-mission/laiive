import type { EventCard } from "@shared/protocol";
import { describe, expect, it } from "vitest";
import { dedupeEvents, excerpt, formatDay, formatDayMonth, formatTime, placeOf, titleCase } from "./eventText";

const night = (over: Partial<EventCard>): EventCard => ({
  uid: "e",
  name: "Night",
  artists: [],
  source: "admin_search",
  start_at: "2026-11-13T19:00:00Z",
  venue: "Teatro Donizetti",
  city: "Bergamo",
  ...over,
});

describe("titleCase", () => {
  it("fixes a shouted name and leaves a written one alone", () => {
    expect(titleCase("PAT TODD & THE RANKOUTSIDERS")).toBe("Pat Todd & The Rankoutsiders");
    expect(titleCase("DJ SCHNAKE")).toBe("Dj Schnake");
    expect(titleCase("Ana Beck Quartet")).toBe("Ana Beck Quartet");
    expect(titleCase("bobsin")).toBe("bobsin");
    expect(titleCase("L'ORCHESTRA")).toBe("L'orchestra");
  });
});

describe("excerpt", () => {
  const text =
    "Un tributo musicale dedicato ai Pink Floyd. La band ripercorre gli album storici con luci e video. " +
    "Apertura porte alle 21, inizio concerto alle 22, ingresso con prevendita o in cassa.";

  it("keeps a short description whole", () => {
    expect(excerpt("A night of jazz.")).toBe("A night of jazz.");
  });

  it("cuts at a sentence end when one falls in the first part", () => {
    expect(excerpt(text, 120)).toBe(
      "Un tributo musicale dedicato ai Pink Floyd. La band ripercorre gli album storici con luci e video.",
    );
  });

  it("cuts at a word, never inside one, when no sentence ends in time", () => {
    const cut = excerpt("Una serata di musica dal vivo con tre band e un dj set finale", 30);
    expect(cut).toBe("Una serata di musica dal vivo…");
    expect(cut.length).toBeLessThanOrEqual(31);
  });
});

describe("placeOf", () => {
  it("names the city once when the venue is only the city", () => {
    expect(placeOf("Bergamo", "Bergamo")).toBe("Bergamo");
    expect(placeOf("Druso", "Ranica")).toBe("Druso, Ranica");
    expect(placeOf(null, "Torino")).toBe("Torino");
  });
});

describe("dedupeEvents", () => {
  it("keeps one card per night: same minute and the same title or venue", () => {
    const first = night({ uid: "a" });
    const sameNight = night({ uid: "b", venue: "Bergamo" });
    const sameRoom = night({ uid: "c", name: "Another Name" });
    const laterShow = night({ uid: "d", start_at: "2026-11-13T21:00:00Z" });
    const otherTown = night({ uid: "e", name: "Other", venue: "Hiroshima Mon Amour", city: "Torino" });
    expect(dedupeEvents([first, sameNight, sameRoom, laterShow, otherTown]).map((e) => e.uid)).toEqual([
      "a",
      "d",
      "e",
    ]);
  });

  it("does not fold two dateless nights at one venue into one", () => {
    const a = night({ uid: "a", name: "One", start_at: null });
    const b = night({ uid: "b", name: "Two", start_at: null });
    expect(dedupeEvents([a, b])).toHaveLength(2);
  });
});

describe("the day and the time", () => {
  it("reads Day D Mon and a 24-hour clock at the venue's zone", () => {
    expect(formatDay("2026-08-22T20:00:00Z", "en", "Europe/Rome")).toBe("Sat 22 Aug");
    expect(formatTime("2026-08-22T20:00:00Z", "en", "Europe/Rome")).toBe("22:00");
    expect(formatDay("2026-11-13T19:00:00Z", "es", "Europe/Madrid")).toBe("vie 13 nov");
  });

  it("reads dd/mm for the map label, at the venue's clock and in any language", () => {
    expect(formatDayMonth("2026-08-22T20:00:00Z", "en", "Europe/Rome")).toBe("22/08");
    // 23:30 UTC on the 31st is already the 1st in Rome.
    expect(formatDayMonth("2026-10-31T23:30:00Z", "it", "Europe/Rome")).toBe("01/11");
    expect(formatDayMonth("next friday", "en", null)).toBeNull();
  });

  it("drops the abbreviation's dot and survives a zone it does not know", () => {
    expect(formatDay("2026-11-13T19:00:00Z", "fr", "Europe/Paris")).toBe("ven 13 nov");
    expect(formatTime("2026-11-13T19:00:00Z", "en", "Mars/Olympus")).toMatch(/^\d\d:\d\d$/);
  });

  it("hands back what it cannot parse, and nothing for nothing", () => {
    expect(formatDay("next friday", "en", null)).toBe("next friday");
    expect(formatTime("next friday", "en", null)).toBeNull();
    expect(formatDay(null, "en", null)).toBeNull();
  });
});
