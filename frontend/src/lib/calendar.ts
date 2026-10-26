import type { EventCard } from "@shared/protocol";

/** Commas, semicolons and line breaks are structure in an .ics text value. */
const escape = (text: string) => text.replace(/[\\;,]/g, (c) => `\\${c}`).replace(/\r?\n/g, "\\n");

/** "20261023T210000Z": the instant, in UTC, as iCalendar writes it. */
const stamp = (date: Date) => date.toISOString().replace(/[-:]/g, "").replace(/\.\d{3}/, "");

/**
 * The night as a one-event calendar file (spec §6, the Calendar action):
 * a `data:` link the phone's calendar opens, no library. Two hours long,
 * since a listing never says when it ends; a night whose time was not stated
 * is an all-day entry on its date rather than a claim of midnight. Null
 * without a date that parses.
 */
export function calendarLink(card: EventCard, place: string, url: string): string | null {
  if (!card.start_at) return null;
  const start = new Date(card.start_at);
  if (Number.isNaN(start.getTime())) return null;
  const when =
    card.start_time_known === false
      ? `DTSTART;VALUE=DATE:${card.start_at.slice(0, 10).replace(/-/g, "")}`
      : `DTSTART:${stamp(start)}\r\nDTEND:${stamp(new Date(start.getTime() + 2 * 3_600_000))}`;
  const lines = [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//laiive//EN",
    "BEGIN:VEVENT",
    `UID:${card.uid}@laiive.com`,
    `DTSTAMP:${stamp(new Date())}`,
    when,
    `SUMMARY:${escape(card.name)}`,
    place && `LOCATION:${escape(place)}`,
    `URL:${url}`,
    "END:VEVENT",
    "END:VCALENDAR",
  ].filter(Boolean);
  return `data:text/calendar;charset=utf-8,${encodeURIComponent(lines.join("\r\n"))}`;
}
