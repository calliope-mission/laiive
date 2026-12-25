import type { EventCard } from "@shared/protocol";
import type { ChatMessage } from "@/chat/api/chat";
import { GENRE_FAMILIES, genreFamily, type GenreFamily } from "@/lib/genreFamily";

/**
 * One follow-up the chat offers under an answer (owner, 2026-12-25): a way to
 * narrow a long answer or to open up an empty one. What it asks for, not its
 * words: Chat says it in the reader's language and sends that sentence.
 */
export type FollowUp =
  | { kind: "tonight" | "tomorrow" | "saturday" | "free" | "others" | "anyGenre" | "nextDays" }
  | { kind: "genre"; genre: string };

/** Under this many cards an answer is read at a glance and needs no narrowing. */
const MIN_CARDS = 6;
/** The retriever's night runs to 06:00 of the next day (classifier.NIGHT_END). */
const NIGHT_END = "06:00";

const ymd = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

const plusDays = (d: Date, days: number) => {
  const next = new Date(d);
  next.setDate(next.getDate() + days);
  return next;
};

const text = (value: unknown): string | null =>
  typeof value === "string" && value ? value : null;

/** The last day a search covers: an end at or before 06:00 is the tail of the night before. */
function lastDay(dateTo: string): string {
  const day = new Date(`${dateTo.slice(0, 10)}T12:00:00`);
  if (Number.isNaN(day.getTime())) return dateTo.slice(0, 10);
  const clock = dateTo.slice(11, 16);
  return ymd(clock && clock > NIGHT_END ? day : plusDays(day, -1));
}

/** The night's day at the venue's clock, as YYYY-MM-DD; null without a date that parses. */
function dayOf(event: EventCard): string | null {
  if (!event.start_at) return null;
  const date = new Date(event.start_at);
  if (Number.isNaN(date.getTime())) return null;
  try {
    // en-CA writes a date as YYYY-MM-DD.
    return new Intl.DateTimeFormat("en-CA", {
      timeZone: event.timezone || "UTC",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    }).format(date);
  } catch {
    // A zone the browser does not know.
    return event.start_at.slice(0, 10);
  }
}

/**
 * Up to two days to narrow to: tonight first, then the coming Saturday, then
 * tomorrow, which is the Saturday on a Friday. Only days inside what was
 * searched, and none when the search was one day already.
 * A capped answer holds the first 50 nights of many, so its cards say nothing
 * about a later day and the calendar decides; a whole answer offers a day only
 * when some of its nights, and not all, fall on it.
 */
function days(
  search: Record<string, unknown>,
  cards: EventCard[],
  capped: boolean,
  now: Date,
): FollowUp[] {
  const from = text(search.date_from)?.slice(0, 10) ?? null;
  const dateTo = text(search.date_to);
  const to = dateTo ? lastDay(dateTo) : null;
  if (from && to && from === to) return [];

  const today = ymd(now);
  const tomorrow = ymd(plusDays(now, 1));
  // Saturday is day 6; today or tomorrow being Saturday is already a chip.
  const untilSaturday = (6 - now.getDay() + 7) % 7;
  const candidates: ["tonight" | "tomorrow" | "saturday", string][] = [["tonight", today]];
  if (untilSaturday > 1) candidates.push(["saturday", ymd(plusDays(now, untilSaturday))]);
  candidates.push(["tomorrow", tomorrow]);

  const cardDays = cards.map(dayOf);
  return candidates
    .filter(([, day]) => (!from || day >= from) && (!to || day <= to))
    .filter(([, day]) => {
      if (capped) return true;
      const on = cardDays.filter((d) => d === day).length;
      return on > 0 && on < cards.length;
    })
    .slice(0, 2)
    .map(([kind]) => ({ kind }));
}

/**
 * Up to two genres to narrow to, read off the cards: the two families with the
 * most nights, each as its commonest genre. A genre the cards carry, so the
 * chip finds something, and one of two words at most, so it reads as a word.
 */
function genres(cards: EventCard[], capped: boolean): FollowUp[] {
  const byFamily = new Map<GenreFamily, { nights: number; slugs: Map<string, number> }>();
  for (const card of cards) {
    const family = genreFamily(card.genres);
    if (family === "other") continue;
    const entry = byFamily.get(family) ?? { nights: 0, slugs: new Map<string, number>() };
    entry.nights += 1;
    for (const slug of card.genres ?? []) {
      if (slug.split("-").length > 2 || genreFamily([slug]) !== family) continue;
      entry.slugs.set(slug, (entry.slugs.get(slug) ?? 0) + 1);
    }
    byFamily.set(family, entry);
  }
  return GENRE_FAMILIES.flatMap((family) => {
    const entry = byFamily.get(family);
    // One night is not a genre to narrow to; every night is no narrowing.
    if (!entry || entry.nights < 2 || (!capped && entry.nights === cards.length)) return [];
    const top = [...entry.slugs].sort((a, b) => b[1] - a[1])[0];
    return top ? [{ family, nights: entry.nights, genre: top[0] }] : [];
  })
    .sort((a, b) => b.nights - a.nights)
    .slice(0, 2)
    .map(({ genre }) => ({ kind: "genre" as const, genre: genre.replace(/-/g, " ") }));
}

/**
 * The follow-ups for an answer, in the order the row shows them: days, genres,
 * free, other ones. Rules only, read off what the answer searched (`context`)
 * and the cards it got: no model, no call (docs/plans/chat-follow-ups-and-map-layout.md).
 * Nothing for a turn that searched nothing (a thank-you, a shared card).
 */
export function followUps(turn: ChatMessage | undefined, now: Date): FollowUp[] {
  const search = turn?.context?.[0];
  if (!turn || turn.role !== "assistant" || !search) return [];
  const cards = turn.events ?? [];
  const capped = Boolean(turn.capped);

  // Nothing found: what could be dropped to find something.
  if (cards.length === 0) {
    const wider: FollowUp[] = [];
    if (text(search.genre)) wider.push({ kind: "anyGenre" });
    if (text(search.date_from) || text(search.date_to)) wider.push({ kind: "nextDays" });
    return wider;
  }
  if (cards.length < MIN_CARDS && !capped) return [];

  const narrower: FollowUp[] = [...days(search, cards, capped, now)];
  if (!text(search.genre)) narrower.push(...genres(cards, capped));
  const free = cards.filter((card) => card.price_min === 0).length;
  if (typeof search.price_max !== "number" && (capped ? true : free > 0 && free < cards.length)) {
    narrower.push({ kind: "free" });
  }
  if (capped) narrower.push({ kind: "others" });
  return narrower;
}
