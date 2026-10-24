import type { EventCard } from "@shared/protocol";
import type { FeatureCollection, Point } from "geojson";
import type { ExpressionSpecification } from "maplibre-gl";
import { FAMILY_COLOR, GENRE_FAMILIES, genreFamily, type GenreFamily } from "./genreFamily";

/** What a point on the map carries, enough to draw it and to find its card again. */
export interface PointProps {
  uid: string;
  family: GenreFamily;
  /** The colour, on the feature so the layer reads it with ["get", "color"]. */
  color: string;
}

/**
 * The events a map can place: both coordinates present and finite, and not a
 * city centre. The retriever already drops a centroid's coordinates; this
 * keeps a card from any other path off the middle of town too (owner,
 * 2026-10-15: twenty nights on one spot read as a venue, not as "somewhere
 * in Bergamo"). Such nights are counted in the sheet instead.
 */
export function placeable(events: EventCard[]): EventCard[] {
  return events.filter(
    (e) =>
      Number.isFinite(e.lat) && Number.isFinite(e.lng) && e.geocode_precision !== "city_centroid",
  );
}

/** One point per placeable event, longitude first as GeoJSON wants it. */
export function toFeatures(events: EventCard[]): FeatureCollection<Point, PointProps> {
  return {
    type: "FeatureCollection",
    features: placeable(events).map((e, id) => {
      const family = genreFamily(e.genres);
      return {
        type: "Feature",
        id,
        geometry: { type: "Point", coordinates: [e.lng as number, e.lat as number] },
        properties: { uid: e.uid, family, color: FAMILY_COLOR[family] },
      };
    }),
  };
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
 * A ring counts its nights per family (MapLibre's clusterProperties) so it can
 * wear the colour of the biggest one.
 */
export const FAMILY_COUNTS = Object.fromEntries(
  GENRE_FAMILIES.map((family) => [
    family,
    ["+", ["case", ["==", ["get", "family"], family], 1, 0]],
  ]),
);

const MOST = ["max", ...GENRE_FAMILIES.map((family) => ["get", family])];

/** The colour of a ring's biggest family; a tie goes to the one first in the legend. */
export const DOMINANT_COLOR = [
  "case",
  ...GENRE_FAMILIES.flatMap((family) => [["==", ["get", family], MOST], FAMILY_COLOR[family]]),
  FAMILY_COLOR.other,
] as unknown as ExpressionSpecification;

/** The families in the answer, in spec order, each once: the chips filter the cards too, placed or not. */
export function familiesOf(events: EventCard[]): GenreFamily[] {
  const present = new Set(events.map((e) => genreFamily(e.genres)));
  return GENRE_FAMILIES.filter((family) => present.has(family));
}
