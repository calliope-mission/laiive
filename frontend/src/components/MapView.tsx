import type { EventCard } from "@shared/protocol";
import type { FeatureCollection, Point } from "geojson";
import {
  Map as MapLibre,
  setWorkerUrl,
  type ExpressionSpecification,
  type GeoJSONSource,
} from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import { useEffect, useRef, useState } from "react";
import type { UserLocation } from "@/api/chat";
import { useTranslation } from "@/i18n/useTranslation";
import { cn } from "@/lib/cn";
import {
  boundsOf,
  DOMINANT_COLOR,
  FAMILY_COUNTS,
  placeable,
  toFeatures,
  type PointProps,
} from "@/lib/mapFeatures";

/** OpenFreeMap's dark style: no key, free for commercial use, no SLA (docs/plans/map-mode.md). */
const STYLE = "https://tiles.openfreemap.org/styles/dark";
// The brand tokens as hex: a canvas cannot read CSS variables.
const GROUND = "#0C0A0A"; // --background
const WATER = "#1A1414"; // --chrome, one step up: a quiet shape, not a hole
// The streets, two warm greys above the chat's: at --field-border and --muted
// they vanished into the ground on a phone (owner, 2026-10-15). About 1.9:1 and
// 2.5:1 on the ground, under the labels' 6:1.
const ROAD = "#4A3C3C";
const ROAD_MAJOR = "#5E4C4C";
const LABEL = "#A79797"; // --ink-dim, the floor
const CREAM = "#F4EDE2"; // --foreground: the reader's own dot
/** Western Europe, for an empty chat with no position to centre on. */
const FALLBACK = { center: [5, 45] as [number, number], zoom: 4 };
/** The map's top zoom. Clusters hold up to it, so a venue's nights stay one ring (see the tap). */
const MAX_ZOOM = 17;
/** Half of a 44px touch target: a tap looks this far around the finger. */
const TAP = 22;
/** One night's dot. */
const DOT = 7;
/** A ring grows with its nights: two are a dot and a half, fifty a hub. */
const RING: ExpressionSpecification = [
  "interpolate",
  ["linear"],
  ["get", "point_count"],
  2,
  10,
  10,
  15,
  50,
  22,
];
/** The neon: a soft disc this many times the shape, in its colour, under it. */
const GLOW = 2.6;
const GLOW_OPACITY = 0.65;

// MapLibre looks for its worker file next to its own module URL. Bundled into
// this chunk, that is nowhere ("Worker failed to load" in dev and in the build),
// so Vite bundles the worker on its own and hands over where it put it.
setWorkerUrl(workerUrl);

const reducedMotion = () =>
  window.matchMedia?.("(prefers-reduced-motion: reduce)").matches === true;

function youFeature(position: UserLocation | null): FeatureCollection<Point> {
  return {
    type: "FeatureCollection",
    features: position
      ? [
          {
            type: "Feature",
            geometry: { type: "Point", coordinates: [position.longitude, position.latitude] },
            properties: {},
          },
        ]
      : [],
  };
}

/** The style's own label font, so the cluster counts use glyphs the tile server has. */
function labelFont(map: MapLibre): string[] {
  for (const layer of map.getStyle().layers) {
    if (layer.type !== "symbol") continue;
    const font = map.getLayoutProperty(layer.id, "text-font") as unknown;
    if (Array.isArray(font) && font.length > 0) return font as string[];
  }
  return ["Noto Sans Regular"];
}

/**
 * OpenFreeMap's dark style in the brand's warm black: the ground is the chat's own
 * black, the roads two warm greys a reader can see on it, labels sit at the ink
 * floor, and land uses, relief shading and points of interest go. The neon of the
 * reference is for the events, not the streets. It reads the OpenMapTiles layer
 * names; a layer renamed upstream keeps the style's own dark grey, which is still
 * a dark map.
 */
function repaint(map: MapLibre) {
  for (const { id, type } of map.getStyle().layers) {
    if (type === "background") map.setPaintProperty(id, "background-color", GROUND);
    else if (type === "raster") map.setLayoutProperty(id, "visibility", "none");
    else if (type === "fill") {
      map.setPaintProperty(id, "fill-color", id.includes("water") ? WATER : GROUND);
    } else if (type === "line") {
      const color = id.includes("water")
        ? WATER
        : /motorway|trunk|major|primary/.test(id)
          ? ROAD_MAJOR
          : ROAD;
      map.setPaintProperty(id, "line-color", color);
    } else if (type === "symbol") {
      if (id.startsWith("poi")) map.setLayoutProperty(id, "visibility", "none");
      else {
        map.setPaintProperty(id, "text-color", LABEL);
        map.setPaintProperty(id, "text-halo-color", GROUND);
      }
    }
  }
}

/** The camera on the answer's points; nothing to place leaves the map where it is. */
function fit(map: MapLibre, events: EventCard[], animate: boolean) {
  const bounds = boundsOf(events);
  if (!bounds) return;
  map.fitBounds(bounds, {
    // Room for the legend over the top edge and for a dot right at the edge.
    padding: { top: 64, bottom: 40, left: 40, right: 40 },
    // One point is a venue, not a street corner; a city centre is not even that.
    maxZoom: placeable(events).every((e) => e.geocode_precision === "city_centroid") ? 12 : 15,
    duration: animate && !reducedMotion() ? 600 : 0,
  });
}

/**
 * The answer as a map: one point per event that has coordinates, coloured by
 * genre family (lib/genreFamily.ts), a venue's several nights as one ring with
 * a count, and the reader as a cream dot. MapLibre draws it; this component
 * owns the one map instance and pushes each new answer into it.
 */
export function MapView({
  events,
  position,
  onSelect,
  still = false,
  label,
  className,
}: {
  /** The latest answer's events; the map fits to the ones it can place. */
  events: EventCard[];
  /** The reader, as a dot in a ring; null draws none. */
  position: UserLocation | null;
  /** A tap: one event, or every night of a venue when its ring cannot split further. */
  onSelect?: (events: EventCard[]) => void;
  /** A picture, not a map to drive: no pan, zoom or tap (the card's map). */
  still?: boolean;
  /** What the map shows, for a screen reader; the events, by default. */
  label?: string;
  className?: string;
}) {
  const { t } = useTranslation();
  const ref = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibre | null>(null);
  const readyRef = useRef(false);
  const [failed, setFailed] = useState(false);
  // The latest props, for the handlers bound once at mount.
  const eventsRef = useRef(events);
  const positionRef = useRef(position);
  const onSelectRef = useRef(onSelect);
  useEffect(() => {
    eventsRef.current = events;
    positionRef.current = position;
    onSelectRef.current = onSelect;
  });

  useEffect(() => {
    const container = ref.current;
    if (!container) return;
    let map: MapLibre;
    try {
      const here = positionRef.current;
      map = new MapLibre({
        container,
        style: STYLE,
        ...(here ? { center: [here.longitude, here.latitude], zoom: 12 } : FALLBACK),
        maxZoom: MAX_ZOOM,
        // The licence line is drawn below, in the DOM, in the brand's chrome.
        attributionControl: false,
        // A still map is a picture: no pan, zoom or tap.
        interactive: !still,
      });
    } catch {
      // No WebGL: an old in-app browser. The list is one tap away.
      setFailed(true);
      return;
    }
    mapRef.current = map;

    map.on("load", () => {
      repaint(map);
      map.addSource("events", {
        type: "geojson",
        data: toFeatures(eventsRef.current),
        cluster: true,
        clusterRadius: 28,
        clusterMaxZoom: MAX_ZOOM,
        clusterProperties: FAMILY_COUNTS,
      });
      map.addSource("you", { type: "geojson", data: youFeature(positionRef.current) });
      // The glow first, so every shape sits on its own light. Blur 1 fades the
      // disc from its centre to nothing at its edge.
      map.addLayer({
        id: "points-glow",
        type: "circle",
        source: "events",
        filter: ["!", ["has", "point_count"]],
        paint: {
          "circle-color": ["get", "color"],
          "circle-radius": DOT * GLOW,
          "circle-blur": 1,
          "circle-opacity": GLOW_OPACITY,
        },
      });
      map.addLayer({
        id: "clusters-glow",
        type: "circle",
        source: "events",
        filter: ["has", "point_count"],
        paint: {
          "circle-color": DOMINANT_COLOR,
          "circle-radius": ["*", RING, GLOW],
          "circle-blur": 1,
          "circle-opacity": GLOW_OPACITY,
        },
      });
      map.addLayer({
        id: "points",
        type: "circle",
        source: "events",
        filter: ["!", ["has", "point_count"]],
        paint: {
          "circle-radius": DOT,
          "circle-color": ["get", "color"],
          // A city-centre point is a hollow ring: "in this city", as the card says.
          "circle-opacity": ["case", ["get", "approximate"], 0, 1],
          "circle-stroke-width": ["case", ["get", "approximate"], 2, 1.5],
          "circle-stroke-color": ["case", ["get", "approximate"], ["get", "color"], GROUND],
        },
      });
      // A ring is a venue's nights: the colour of its biggest family, sized by
      // how many, the count in dark ink on it.
      map.addLayer({
        id: "clusters",
        type: "circle",
        source: "events",
        filter: ["has", "point_count"],
        paint: {
          "circle-color": DOMINANT_COLOR,
          "circle-radius": RING,
          "circle-stroke-color": GROUND,
          "circle-stroke-width": 1.5,
        },
      });
      map.addLayer({
        id: "cluster-count",
        type: "symbol",
        source: "events",
        filter: ["has", "point_count"],
        layout: {
          "text-field": ["get", "point_count_abbreviated"],
          "text-font": labelFont(map),
          "text-size": 13,
          "text-allow-overlap": true,
        },
        paint: { "text-color": GROUND },
      });
      // The reader: a dot in a ring. The shape says "you", so no colour has to.
      map.addLayer({
        id: "you-ring",
        type: "circle",
        source: "you",
        paint: {
          "circle-radius": 11,
          "circle-opacity": 0,
          "circle-stroke-color": CREAM,
          "circle-stroke-width": 2,
        },
      });
      map.addLayer({
        id: "you",
        type: "circle",
        source: "you",
        paint: {
          "circle-radius": 5,
          "circle-color": CREAM,
          "circle-stroke-color": GROUND,
          "circle-stroke-width": 1.5,
        },
      });

      readyRef.current = true;
      fit(map, eventsRef.current, false);
      if (still) return;

      const select = (uids: string[]) => {
        const byUid = new Map(eventsRef.current.map((e) => [e.uid, e]));
        const picked = uids.flatMap((uid) => byUid.get(uid) ?? []);
        if (picked.length > 0) onSelectRef.current?.(picked);
      };
      // Layer-scoped listeners only once the layers exist: before that MapLibre
      // throws on the first move over the map.
      map.on("click", (e) => {
        const { x, y } = e.point;
        const hit = map.queryRenderedFeatures(
          [
            [x - TAP, y - TAP],
            [x + TAP, y + TAP],
          ],
          { layers: ["points", "clusters"] },
        )[0];
        if (!hit) return;
        const props = hit.properties as Partial<PointProps> & { cluster_id?: number };
        if (props.cluster_id === undefined) {
          if (props.uid) select([props.uid]);
          return;
        }
        const clusterId = props.cluster_id;
        const source = map.getSource("events") as GeoJSONSource;
        void source.getClusterExpansionZoom(clusterId).then((zoom) => {
          if (zoom <= MAX_ZOOM) {
            map.easeTo({
              center: (hit.geometry as Point).coordinates as [number, number],
              zoom,
              duration: reducedMotion() ? 0 : 400,
            });
            return;
          }
          // Past the top zoom the ring is one venue: its nights, as a list.
          return source
            .getClusterLeaves(clusterId, 100, 0)
            .then((leaves) => select(leaves.map((leaf) => (leaf.properties as PointProps).uid)));
        });
      });
      for (const layer of ["points", "clusters"]) {
        map.on("mouseenter", layer, () => {
          map.getCanvas().style.cursor = "pointer";
        });
        map.on("mouseleave", layer, () => {
          map.getCanvas().style.cursor = "";
        });
      }
    });

    return () => {
      readyRef.current = false;
      mapRef.current = null;
      map.remove();
    };
  }, [still]);

  useEffect(() => {
    const map = mapRef.current;
    // Before the style has loaded the load handler reads eventsRef instead.
    if (!map || !readyRef.current) return;
    (map.getSource("events") as GeoJSONSource).setData(toFeatures(events));
    fit(map, events, true);
  }, [events]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !readyRef.current) return;
    (map.getSource("you") as GeoJSONSource).setData(youFeature(position));
    // Nothing to look at yet: go to the reader.
    if (position && !boundsOf(eventsRef.current)) {
      map.easeTo({
        center: [position.longitude, position.latitude],
        zoom: 12,
        duration: reducedMotion() ? 0 : 600,
      });
    }
  }, [position]);

  useEffect(() => {
    mapRef.current?.getCanvas().setAttribute("aria-label", label ?? t.map.region);
  }, [label, t.map.region]);

  if (failed) {
    return (
      <p
        className={cn(
          "flex items-center justify-center px-6 text-center text-md leading-[1.45] text-muted-foreground",
          className,
        )}
      >
        {t.map.unsupported}
      </p>
    );
  }

  return (
    <div className={cn("relative", className)}>
      <div ref={ref} className="h-full w-full" />
      {/* The licence line (ODbL), visible and in the chrome, in place of
          MapLibre's white attribution box. */}
      <p className="absolute bottom-1.5 right-2 rounded-full bg-background/70 px-2 py-0.5 font-mono text-2xs text-ink-dim">
        <a href="https://openfreemap.org" target="_blank" rel="noreferrer noopener">
          OpenFreeMap
        </a>
        {" © "}
        <a href="https://openmaptiles.org" target="_blank" rel="noreferrer noopener">
          OpenMapTiles
        </a>
        {" · © "}
        <a
          href="https://www.openstreetmap.org/copyright"
          target="_blank"
          rel="noreferrer noopener"
        >
          OpenStreetMap
        </a>
      </p>
    </div>
  );
}
