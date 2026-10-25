import type { EventCard } from "@shared/protocol";
import { describe, expect, it } from "vitest";
import { boundsOf, familiesOf, nightsAt, placeable, stackIndex } from "./mapFeatures";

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
  it("places only events with both coordinates", () => {
    expect(placeable([bergamo, noLat, noLng])).toEqual([bergamo]);
  });

  it("keeps a city-centre night off the map", () => {
    // Twenty nights on the centroid read as a venue (owner, 2026-10-15).
    expect(placeable([card("d", 45.7, 9.67, { geocode_precision: "city_centroid" })])).toEqual([]);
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

  it("stacks a venue's nights in the answer's order, and a neighbour on its own", () => {
    const same = card("g", 45.700001, 9.670002); // the same door, a metre off
    const near = card("h", 45.7004, 9.67); // forty metres down the street
    expect([...stackIndex([bergamo, near, same, noLat])]).toEqual([
      ["a", 0],
      ["h", 0],
      ["g", 1],
    ]);
    // A tap on the stack is every night at that door, first night first.
    expect(nightsAt([same, near, bergamo, noLat], same).map((e) => e.uid)).toEqual(["g", "a"]);
  });
});
