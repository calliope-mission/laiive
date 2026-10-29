import type { EventCard } from "@shared/protocol";

/**
 * What a card says about a night, normalised before it is drawn (owner,
 * 2026-10-15): the meta line's parts, title case for shouted names, a
 * description cut on a boundary, and one card per night.
 */

const norm = (text: string | null | undefined): string =>
  (text ?? "")
    .toLocaleLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu, " ")
    .trim();

/** "PAT TODD & THE RANKOUTSIDERS" reads "Pat Todd & The Rankoutsiders"; mixed case is left as written. */
export function titleCase(text: string): string {
  if (!/\p{L}/u.test(text) || text !== text.toLocaleUpperCase()) return text;
  return text
    .toLocaleLowerCase()
    .replace(/(^|[^\p{L}\p{N}'’])(\p{L})/gu, (_, before: string, letter: string) =>
      before + letter.toLocaleUpperCase(),
    );
}

/**
 * The start of a description: whole when it fits, else cut at the last
 * sentence end in the first `limit` characters, else at the last word, never
 * mid-word. The card's read-more shows the whole text.
 */
export function excerpt(text: string, limit = 180): string {
  const clean = text.trim();
  if (clean.length <= limit) return clean;
  const head = clean.slice(0, limit);
  const sentence = Math.max(
    head.lastIndexOf(". "),
    head.lastIndexOf("! "),
    head.lastIndexOf("? "),
    head.lastIndexOf(".\n"),
  );
  // A sentence end too early would leave a one-line teaser; a word cut is better.
  if (sentence >= limit / 3) return head.slice(0, sentence + 1);
  const word = head.lastIndexOf(" ");
  return `${head.slice(0, word > 0 ? word : limit).replace(/[,;:]$/, "")}…`;
}

/** "venue, city", or the city once when the venue is only the city. */
export function placeOf(
  venue: string | null | undefined,
  city: string | null | undefined,
): string {
  if (!hasPlace(venue, city)) return city ?? "";
  return [venue, city].filter(Boolean).join(", ");
}

/**
 * Whether the card names somewhere to go. A listing that gave no venue, or
 * only the town's own name, has no place (owner, 2026-10-15): no pin on the
 * map and no directions link, since both would point at the middle of town.
 */
export function hasPlace(
  venue: string | null | undefined,
  city: string | null | undefined,
): boolean {
  return !!venue && !(city && norm(venue) === norm(city));
}

/** The start, to the minute, as a key; the raw string when it will not parse. */
function minuteOf(startAt: string | null | undefined): string {
  if (!startAt) return "";
  const at = new Date(startAt).getTime();
  return Number.isNaN(at) ? startAt : String(Math.floor(at / 60_000));
}

/**
 * One card per night: two cards that start at the same minute and share a
 * title, or a venue, are the same night read off two pages. The first one
 * seen stays.
 */
export function dedupeEvents<T extends EventCard>(events: T[]): T[] {
  const kept: T[] = [];
  for (const event of events) {
    const at = minuteOf(event.start_at);
    const name = norm(event.name);
    const venue = norm(event.venue);
    const twin = kept.some(
      (other) =>
        minuteOf(other.start_at) === at &&
        ((name !== "" && norm(other.name) === name) ||
          (at !== "" && venue !== "" && norm(other.venue) === venue)),
    );
    if (!twin) kept.push(event);
  }
  return kept;
}

/**
 * Doors open at 21:00 where the venue is, not where the reader is: the zone
 * is the venue's. An unknown zone throws rather than degrading, and a card
 * with no date is worse than one on the reader's clock, so that falls back.
 */
function partsOf(
  date: Date,
  language: string,
  options: Intl.DateTimeFormatOptions,
  timeZone: string | null | undefined,
): Intl.DateTimeFormatPart[] {
  try {
    return new Intl.DateTimeFormat(language, {
      ...options,
      ...(timeZone ? { timeZone } : {}),
    }).formatToParts(date);
  } catch {
    return new Intl.DateTimeFormat(language, options).formatToParts(date);
  }
}

/** One part, with the abbreviation's dot dropped ("ven." in French). */
function part(parts: Intl.DateTimeFormatPart[], type: Intl.DateTimeFormatPartTypes): string {
  return parts.find((p) => p.type === type)?.value.replace(/\.$/, "") ?? "";
}

/** "Fri 13 Nov" in the reader's language; the raw string when it will not parse; null without a date. */
export function formatDay(
  startAt: string | null | undefined,
  language: string,
  timeZone?: string | null,
): string | null {
  if (!startAt) return null;
  const date = new Date(startAt);
  if (Number.isNaN(date.getTime())) return startAt;
  const parts = partsOf(date, language, { weekday: "short", day: "numeric", month: "short" }, timeZone);
  return `${part(parts, "weekday")} ${part(parts, "day")} ${part(parts, "month")}`;
}

/** "Friday" in the reader's language, at the venue's clock; null without a date that parses. */
export function weekdayOf(
  startAt: string | null | undefined,
  language: string,
  timeZone?: string | null,
): string | null {
  if (!startAt) return null;
  const date = new Date(startAt);
  if (Number.isNaN(date.getTime())) return null;
  return part(partsOf(date, language, { weekday: "long" }, timeZone), "weekday") || null;
}

/** The date rail's parts, upper-cased: "FRI", "23", "OCT"; null without a date that parses. */
export function dayParts(
  startAt: string | null | undefined,
  language: string,
  timeZone?: string | null,
): { dow: string; day: string; month: string } | null {
  if (!startAt) return null;
  const date = new Date(startAt);
  if (Number.isNaN(date.getTime())) return null;
  const parts = partsOf(date, language, { weekday: "short", day: "numeric", month: "short" }, timeZone);
  return {
    dow: part(parts, "weekday").toLocaleUpperCase(language),
    day: part(parts, "day"),
    month: part(parts, "month").toLocaleUpperCase(language),
  };
}

/** "29/10", day then month whatever the language, at the venue's clock; null without a date that parses. */
export function formatDayMonth(
  startAt: string | null | undefined,
  language: string,
  timeZone?: string | null,
): string | null {
  if (!startAt) return null;
  const date = new Date(startAt);
  if (Number.isNaN(date.getTime())) return null;
  const parts = partsOf(date, language, { day: "2-digit", month: "2-digit" }, timeZone);
  return `${part(parts, "day")}/${part(parts, "month")}`;
}

/** "20:00", the 24-hour clock whatever the language; null without a date. */
export function formatTime(
  startAt: string | null | undefined,
  language: string,
  timeZone?: string | null,
): string | null {
  if (!startAt) return null;
  const date = new Date(startAt);
  if (Number.isNaN(date.getTime())) return null;
  const parts = partsOf(
    date,
    language,
    { hour: "2-digit", minute: "2-digit", hourCycle: "h23" },
    timeZone,
  );
  return `${part(parts, "hour")}:${part(parts, "minute")}`;
}
