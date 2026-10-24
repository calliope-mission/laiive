import { createExpression } from "@maplibre/maplibre-gl-style-spec";
import type { EventCard } from "@shared/protocol";
import { describe, expect, it } from "vitest";
import { FAMILY_COLOR, GENRE_FAMILIES } from "./genreFamily";
import { boundsOf, DOMINANT_COLOR, familiesOf, placeable, toFeatures } from "./mapFeatures";

const card = (
  uid: string,
  lat: number | null | undefined,
  lng: number | null | undefined,
  extra: Partial<EventCard> = {},
): EventCard => ({ uid, name: uid, artists: [], source: "seed", lat, lng, ...extra });

const bergamo = card("a", 45.7, 9.67, { genres: ["indie-rock"] });
const noLat = card("b", null, 9.6);
const noLng = card("c", 45.6, undefined);

describe("mapFeatures", () => {
  it("places only events with both coordinates, longitude first", () => {
    expect(placeable([bergamo, noLat, noLng])).toEqual([bergamo]);
    expect(toFeatures([bergamo, noLat, noLng]).features).toEqual([
      {
        type: "Feature",
        id: 0,
        geometry: { type: "Point", coordinates: [9.67, 45.7] },
        properties: { uid: "a", family: "rock", color: FAMILY_COLOR.rock },
      },
    ]);
  });

  it("keeps a city-centre night off the map, and no genre is other", () => {
    // Twenty nights on the centroid read as a venue (owner, 2026-10-15).
    expect(placeable([card("d", 45.7, 9.67, { geocode_precision: "city_centroid" })])).toEqual([]);
    expect(toFeatures([card("f", 45.7, 9.67)]).features[0]?.properties).toMatchObject({
      family: "other",
    });
  });

  it("bounds enclose the placeable events, and are null without any", () => {
    expect(boundsOf([bergamo, card("e", 45.9, 9.1), noLat])).toEqual([
      [9.1, 45.7],
      [9.67, 45.9],
    ]);
    expect(boundsOf([noLat, noLng])).toBeNull();
  });

  it("lists the families present, placed or not, in spec order, once each", () => {
    const pop = card("f", 45.7, 9.67, { genres: ["pop"] });
    expect(familiesOf([pop, bergamo, pop, noLat])).toEqual(["rock", "folk", "other"]);
  });

  it("a ring wears its biggest family; a tie goes to the legend's order", () => {
    const parsed = createExpression(DOMINANT_COLOR, "layers[0].paint.circle-color");
    if (parsed.result === "error") throw new Error(JSON.stringify(parsed.value));
    const colorOf = (counts: Partial<Record<string, number>>) => {
      const properties = Object.fromEntries(GENRE_FAMILIES.map((f) => [f, counts[f] ?? 0]));
      return String(parsed.value.evaluate({ zoom: 12 }, { type: "Point", properties }));
    };
    expect(colorOf({ jazz: 3, rock: 1 })).toBe(FAMILY_COLOR.jazz);
    expect(colorOf({ folk: 2, electronic: 2 })).toBe(FAMILY_COLOR.electronic);
    expect(colorOf({ other: 1 })).toBe(FAMILY_COLOR.other);
  });
});
