import type { EventCard } from "@shared/protocol";

/** "20261023T210000Z": the instant, in UTC, as Google's template reads it. */
const stamp = (date: Date) => date.toISOString().replace(/[-:]/g, "").replace(/\.\d{3}/, "");

/**
 * The night as a Google Calendar "add event" page (spec §6, the Calendar
 * action): a link, never a file (owner, 2026-10-27: the .ics download was
 * replaced; Apple's calendar has no such link, so it is not offered). Two
 * hours long, since a listing never says when it ends; a night whose time
 * was not stated is an all-day entry on its date rather than a claim of
 * midnight. Null without a date that parses.
 */
export function calendarLink(card: EventCard, place: string, url: string): string | null {
  if (!card.start_at) return null;
  const start = new Date(card.start_at);
  if (Number.isNaN(start.getTime())) return null;
  // An all-day entry ends on the next date, exclusive; counted from the date
  // as written, not from the instant, which may fall on the day before in UTC.
  const date = card.start_at.slice(0, 10);
  const next = stamp(new Date(Date.parse(`${date}T00:00:00Z`) + 24 * 3_600_000)).slice(0, 8);
  const dates =
    card.start_time_known === false
      ? `${date.replace(/-/g, "")}/${next}`
      : `${stamp(start)}/${stamp(new Date(start.getTime() + 2 * 3_600_000))}`;
  const params = new URLSearchParams({ action: "TEMPLATE", text: card.name, dates, details: url });
  if (place) params.set("location", place);
  if (card.timezone) params.set("ctz", card.timezone);
  return `https://calendar.google.com/calendar/render?${params}`;
}
