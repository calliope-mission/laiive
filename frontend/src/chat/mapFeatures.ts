import type { EventCard } from "@shared/protocol";
import { GENRE_FAMILIES, genreFamily, type GenreFamily } from "@/lib/genreFamily";

/**
 * The events a map can place: both coordinates present and finite, and not a
 * city centre. The retriever already drops a centroid's coordinates; this
 * keeps a card from any other path off the middle of town too (owner,
 * 2026-10-15: twenty nights on one spot read as a venue, not as "somewhere
 * in Bergamo"). Such nights are counted under the cards instead.
 */
export function placeable(events: EventCard[]): EventCard[] {
  return events.filter(
    (e) =>
      Number.isFinite(e.lat) && Number.isFinite(e.lng) && e.geocode_precision !== "city_centroid",
  );
}

/** [[west, south], [east, north]] around the placeable events, or null when there are none. */
export function boundsOf(events: EventCard[]): [[number, number], [number, number]] | null {
  const points = placeable(events);
  if (points.length === 0) return null;
  const lngs = points.map((e) => e.lng as number);
  const lats = points.map((e) => e.lat as number);
  return [
    [Math.min(...lngs), Math.min(...lats)],
    [Math.max(...lngs), Math.max(...lats)],
  ];
}

/**
 * Each placeable event's place in its venue's stack (spec §5): the first
 * night at a spot is 0, the next 1, and so on, in the answer's order. At
 * street zoom the map offsets a night 20px down per step so each keeps its
 * own label; at city zoom they sit on the venue. Keyed by uid.
 */
export function stackIndex(events: EventCard[]): Map<string, number> {
  const seen = new Map<string, number>();
  const index = new Map<string, number>();
  for (const e of placeable(events)) {
    const spot = spotOf(e);
    const n = seen.get(spot) ?? 0;
    index.set(e.uid, n);
    seen.set(spot, n + 1);
  }
  return index;
}

/** Five decimals is about a metre: two pins at one venue share a key, two venues on one street do not. */
const spotOf = (e: EventCard) => `${(e.lat as number).toFixed(5)},${(e.lng as number).toFixed(5)}`;

/** Every placeable night at the same spot as `night`, itself included, in the answer's order. */
export function nightsAt(events: EventCard[], night: EventCard): EventCard[] {
  const spot = spotOf(night);
  return placeable(events).filter((e) => spotOf(e) === spot);
}

/** The families in the answer, in spec order, each once: the chips filter the cards too, placed or not. */
export function familiesOf(events: EventCard[]): GenreFamily[] {
  const present = new Set(events.map((e) => genreFamily(e.genres)));
  return GENRE_FAMILIES.filter((family) => present.has(family));
}
