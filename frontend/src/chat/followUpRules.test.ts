import type { EventCard } from "@shared/protocol";
import { describe, expect, it } from "vitest";
import type { ChatMessage } from "@/chat/api/chat";
import { followUps } from "./followUpRules";

// A Friday afternoon and the Monday before it, on the reader's clock.
const FRIDAY = new Date(2026, 11, 25, 15);
const MONDAY = new Date(2026, 11, 21, 15);

const night = (uid: string, day: string, genres: string[], price_min: number | null = 15): EventCard => ({
  uid,
  name: uid,
  artists: [],
  source: "seed",
  start_at: `${day}T20:00:00Z`,
  timezone: "Europe/Madrid",
  genres,
  price_min,
});

/** Nights spread over the days given, in turn, with the genres given, in turn. */
const nights = (count: number, days: string[], genres: string[][], free = 3): EventCard[] =>
  Array.from({ length: count }, (_, i) =>
    night(`e${i}`, days[i % days.length] as string, genres[i % genres.length] as string[], i % free === 0 ? 0 : 15),
  );

const answer = (
  events: EventCard[],
  search: Record<string, unknown> = { city: "Madrid" },
  capped = false,
): ChatMessage => ({ role: "assistant", content: "…", events, capped, context: [search], requestId: "r1" });

const kinds = (turn: ChatMessage | undefined, now = FRIDAY) =>
  followUps(turn, now).map((f) => (f.kind === "genre" ? `genre:${f.genre}` : f.kind));

const MIXED = [["jazz"], ["indie-rock"], ["jazz"], ["techno"]];

describe("followUps", () => {
  it("offers nothing under a turn that searched nothing", () => {
    expect(kinds(undefined)).toEqual([]);
    expect(kinds({ role: "user", content: "hi" })).toEqual([]);
    expect(kinds({ role: "assistant", content: "you're welcome", requestId: "r1" })).toEqual([]);
    // A shared card arrives with no search behind it.
    expect(kinds({ role: "assistant", content: "shared", events: nights(8, ["2026-12-25"], MIXED) })).toEqual([]);
  });

  it("narrows a capped city search by day, genre and price, and offers other ones", () => {
    const turn = answer(nights(50, ["2026-12-25"], MIXED), { city: "San Francisco" }, true);
    // On a Friday tomorrow is the Saturday. Jazz has the most nights, then rock.
    expect(kinds(turn)).toEqual(["tonight", "tomorrow", "genre:jazz", "genre:indie rock", "free", "others"]);
  });

  it("offers the coming Saturday before tomorrow earlier in the week", () => {
    const turn = answer(nights(50, ["2026-12-21"], MIXED), { city: "Madrid" }, true);
    expect(kinds(turn, MONDAY).slice(0, 2)).toEqual(["tonight", "saturday"]);
  });

  it("offers only the days inside the searched range", () => {
    // "this weekend" asked on the Monday: Friday to the small hours of Monday.
    const weekend = { city: "Madrid", date_from: "2026-12-25T00:00:00", date_to: "2026-12-28T06:00:00" };
    const turn = answer(nights(50, ["2026-12-25"], MIXED), weekend, true);
    expect(kinds(turn, MONDAY).filter((k) => !k.startsWith("genre"))).toEqual(["saturday", "free", "others"]);
  });

  it("offers no day under a search that was one day already", () => {
    // One night runs to 06:00 of the next day.
    const tonight = { city: "Madrid", date_from: "2026-12-25T00:00:00", date_to: "2026-12-26T06:00:00" };
    expect(kinds(answer(nights(50, ["2026-12-25"], MIXED), tonight, true))).not.toContain("tonight");
    expect(kinds(answer(nights(50, ["2026-12-25"], MIXED), tonight, true))).not.toContain("tomorrow");
  });

  it("reads the days off the cards when the answer is whole", () => {
    // Eight nights: tonight and Sunday, none tomorrow.
    const turn = answer(nights(8, ["2026-12-25", "2026-12-27"], MIXED));
    expect(kinds(turn).filter((k) => !k.startsWith("genre"))).toEqual(["tonight", "free"]);
    // Every night is tonight: nothing to narrow.
    expect(kinds(answer(nights(8, ["2026-12-25"], MIXED)))).not.toContain("tonight");
  });

  it("does not offer what the search already asked for", () => {
    const turn = answer(nights(50, ["2026-12-25"], [["jazz"]]), { city: "Madrid", genre: "jazz", price_max: 0 }, true);
    expect(kinds(turn)).toEqual(["tonight", "tomorrow", "others"]);
  });

  it("offers a genre only when the cards carry it, as a word or two", () => {
    const odd = [["garage-blues-surf-rock-n-roll"], ["comedy"], ["jazz"]];
    // The long slug is no chip, comedy is no family, and one family of the whole list is no narrowing.
    expect(kinds(answer(nights(9, ["2026-12-25"], odd, 99))).filter((k) => k.startsWith("genre"))).toEqual(["genre:jazz"]);
    expect(kinds(answer(nights(9, ["2026-12-25"], [["jazz"]], 99))).filter((k) => k.startsWith("genre"))).toEqual([]);
  });

  it("leaves a short answer alone", () => {
    expect(kinds(answer(nights(5, ["2026-12-25", "2026-12-26"], MIXED)))).toEqual([]);
  });

  it("opens up a search that found nothing", () => {
    const search = { city: "Madrid", genre: "jazz", date_from: "2026-12-25T00:00:00", date_to: "2026-12-26T06:00:00" };
    expect(kinds(answer([], search))).toEqual(["anyGenre", "nextDays"]);
    expect(kinds(answer([], { city: "Madrid" }))).toEqual([]);
  });
});
