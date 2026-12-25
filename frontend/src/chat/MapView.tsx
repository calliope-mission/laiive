import type { EventCard } from "@shared/protocol";
import { Map as MapLibre, Marker, setWorkerUrl, type ExpressionSpecification } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import { useEffect, useRef, useState, type MutableRefObject } from "react";
import type { UserLocation } from "@/chat/api/chat";
import { useTranslation } from "@/i18n/useTranslation";
import { cn } from "@/lib/cn";
import { formatDayMonth, formatTime } from "@/lib/eventText";
import { familyColor, genreFamily } from "@/lib/genreFamily";
import { boundsOf, nightsAt, placeable, stackIndex } from "@/chat/mapFeatures";
import { useTheme } from "@/lib/theme";

/** OpenFreeMap's dark style: no key, free for commercial use, no SLA (docs/plans/done/map-mode.md). */
const STYLE = "https://tiles.openfreemap.org/styles/dark";
// The basemap's colours are the --map-* tokens in index.css, read at repaint:
// a canvas cannot use a CSS variable itself. Dark is the spec's warm black
// with light thin streets (the spec's dark greys were invisible on a phone,
// owner 2026-10-25); light (owner, 2026-10-29) is the "acid wash": land and
// ground see-through onto the wash behind the map, pale blue water, white
// streets, muted labels on white. Thin lines (the widths below); casings
// hidden, since a casing is what made them bands. Nothing here touches the
// markers. ponytail: white streets on the wash may be faint on a phone; tune
// --map-road there.
/** Street widths by zoom, in place of the style's: a hair in a town, a line in a street. */
const THIN: ExpressionSpecification = [
  "interpolate",
  ["exponential", 1.4],
  ["zoom"],
  12,
  0.4,
  15,
  0.9,
  18,
  2.5,
];
const THIN_MAJOR: ExpressionSpecification = [
  "interpolate",
  ["exponential", 1.4],
  ["zoom"],
  10,
  0.6,
  15,
  1.6,
  18,
  4,
];
/** Western Europe, for an empty chat with no position to centre on. */
const FALLBACK = { center: [5, 45] as [number, number], zoom: 4 };
const MAX_ZOOM = 18;
/** From here in it is a street (spec §5): 14px points, every point labelled, a venue's nights fanned out. */
const STREET_ZOOM = 15;
/** How far down each further night at the same venue sits at street zoom. */
const STACK_PX = 20;

// MapLibre looks for its worker file next to its own module URL. Bundled into
// this chunk, that is nowhere ("Worker failed to load" in dev and in the build),
// so Vite bundles the worker on its own and hands over where it put it.
setWorkerUrl(workerUrl);

const reducedMotion = () =>
  window.matchMedia?.("(prefers-reduced-motion: reduce)").matches === true;

/**
 * The reader: a cream dot and three thin rings launching out of it a second
 * apart, fading slowly (owner, 2026-10-15: a radar). A DOM marker rather than a
 * layer: CSS runs the rings on the compositor, so the map does not repaint
 * sixty times a second for them. No pointer events, so a tap on a point under
 * it still lands on the map.
 */
function youMarker(): Marker {
  const el = document.createElement("div");
  el.className = "pointer-events-none h-3.5 w-3.5";
  const ring = (delay: string) =>
    `<span class="radar absolute inset-0 rounded-full border border-foreground" style="animation-delay:${delay}"></span>`;
  el.innerHTML =
    ring("0s") +
    ring("1s") +
    ring("2s") +
    '<span class="absolute inset-0 rounded-full border-[1.5px] border-background bg-foreground"></span>';
  return new Marker({ element: el });
}

/** The reader's marker: made on first sight, moved after, gone when the position goes. */
function placeYou(
  map: MapLibre,
  slot: MutableRefObject<Marker | null>,
  position: UserLocation | null,
) {
  if (!position) {
    slot.current?.remove();
    slot.current = null;
    return;
  }
  const at: [number, number] = [position.longitude, position.latitude];
  // The place before addTo: a marker added with no place throws on its first draw.
  if (slot.current) slot.current.setLngLat(at);
  else slot.current = youMarker().setLngLat(at).addTo(map);
}

/**
 * OpenFreeMap's dark style in the brand's warm black: the ground is the map
 * base, the streets thin dark lines on it, labels sit at the ink floor, and land
 * uses, relief shading and points of interest go. The neon is for the events,
 * not the streets. It reads the OpenMapTiles layer names; a layer renamed
 * upstream keeps the style's own dark grey, which is still a dark map.
 */
function repaint(map: MapLibre) {
  const css = getComputedStyle(document.documentElement);
  const token = (name: string) => css.getPropertyValue(name).trim();
  const GROUND = token("--map-land");
  const WATER = token("--map-water");
  const ROAD = token("--map-road");
  const ROAD_MAJOR = token("--map-road-major");
  const LABEL = token("--map-label");
  const HALO = token("--map-label-halo");
  for (const { id, type } of map.getStyle().layers) {
    if (type === "background") map.setPaintProperty(id, "background-color", GROUND);
    else if (type === "raster") map.setLayoutProperty(id, "visibility", "none");
    else if (type === "fill") {
      map.setPaintProperty(id, "fill-color", id.includes("water") ? WATER : GROUND);
    } else if (type === "line") {
      if (id.includes("water")) map.setPaintProperty(id, "line-color", WATER);
      else if (/casing|dashline/.test(id)) map.setLayoutProperty(id, "visibility", "none");
      else {
        const major = /motorway|trunk|major|primary/.test(id);
        map.setPaintProperty(id, "line-color", major ? ROAD_MAJOR : ROAD);
        map.setPaintProperty(id, "line-width", major ? THIN_MAJOR : THIN);
      }
    } else if (type === "symbol") {
      if (id.startsWith("poi")) map.setLayoutProperty(id, "visibility", "none");
      else {
        map.setPaintProperty(id, "text-color", LABEL);
        map.setPaintProperty(id, "text-halo-color", HALO);
      }
    }
  }
}

/** The camera on the answer's points; nothing to place leaves the map where it is. */
function fit(map: MapLibre, events: EventCard[], animate: boolean) {
  const bounds = boundsOf(events);
  if (!bounds) return;
  // Room for the genre chips over the top edge, the licence line over the
  // bottom, and for a dot right at the edge. Less of it on a short map (45% of
  // a phone, less with the keyboard up): padding taller than the map leaves
  // nothing to fit into, and MapLibre then does not move at all.
  const height = map.getContainer().clientHeight;
  map.fitBounds(bounds, {
    padding: {
      top: Math.min(72, Math.round(height * 0.3)),
      bottom: Math.min(40, Math.round(height * 0.15)),
      left: 40,
      right: 40,
    },
    // One point is a venue: a street, with its label. A city centre is not even that.
    maxZoom: placeable(events).every((e) => e.geocode_precision === "city_centroid")
      ? 12
      : STREET_ZOOM,
    duration: animate && !reducedMotion() ? 600 : 0,
  });
}

/** One neon point with its label, as a DOM marker (spec §2, §5); index.css draws it. */
interface Point {
  marker: Marker;
  el: HTMLElement;
  /** This night's place in its venue's stack: 0 sits on the venue, 1 is 20px under it. */
  stack: number;
}

/**
 * The answer as a map: one neon point per event that has coordinates, coloured
 * by genre family (lib/genreFamily.ts), labelled "dd/mm time artist" at street zoom,
 * and the reader as a cream dot with a radar pulse. MapLibre draws the streets;
 * the points are DOM markers so CSS can draw the glow, the ring and the text.
 */
export function MapView({
  events,
  position,
  selectedUid = null,
  onSelect,
  className,
}: {
  /** The latest answer's events; the map fits to the ones it can place. */
  events: EventCard[];
  /** The reader, a cream dot with a radar pulse; null draws none. */
  position: UserLocation | null;
  /** The open card's night: a cream ring on its point, its label kept at every zoom. */
  selectedUid?: string | null;
  /** A tap on a point: that night, or at city zoom every night at that venue, first night first. */
  onSelect?: (events: EventCard[]) => void;
  className?: string;
}) {
  const { t, language } = useTranslation();
  const ref = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibre | null>(null);
  const youRef = useRef<Marker | null>(null);
  const pointsRef = useRef<Map<string, Point>>(new Map());
  const readyRef = useRef(false);
  const [failed, setFailed] = useState(false);
  // The latest props, for the handlers bound once at mount.
  const eventsRef = useRef(events);
  const positionRef = useRef(position);
  const selectedRef = useRef(selectedUid);
  const onSelectRef = useRef(onSelect);
  const theme = useTheme();
  useEffect(() => {
    eventsRef.current = events;
    positionRef.current = position;
    selectedRef.current = selectedUid;
    onSelectRef.current = onSelect;
  });

  /**
   * What zoom and position decide, for every point: street or city size,
   * the label shown or not, flipped left in the right half of the view, the
   * venue's stack fanned out or collapsed, the selected night's ring.
   */
  const refresh = (map: MapLibre) => {
    const street = map.getZoom() >= STREET_ZOOM;
    const half = map.getContainer().clientWidth / 2;
    for (const [uid, point] of pointsRef.current) {
      const selected = uid === selectedRef.current;
      point.marker.setOffset([0, street ? point.stack * STACK_PX : 0]);
      point.el.classList.toggle("is-street", street);
      point.el.classList.toggle("is-selected", selected);
      point.el.classList.toggle("is-left", map.project(point.marker.getLngLat()).x > half);
      point.el.style.zIndex = selected ? "2" : "";
    }
  };

  /** The points for an answer: every placeable night, in place of the last answer's. */
  const draw = (map: MapLibre, events: EventCard[]) => {
    for (const point of pointsRef.current.values()) point.marker.remove();
    pointsRef.current = new Map();
    const stacks = stackIndex(events);
    for (const e of placeable(events)) {
      const family = genreFamily(e.genres);
      const time =
        (e.start_time_known !== false && formatTime(e.start_at, language, e.timezone)) ||
        t.cards.tbc;
      const date = formatDayMonth(e.start_at, language, e.timezone);
      const el = document.createElement("div");
      // The family's colour as --g; index.css draws the dot, glow and date from
      // it. --g-ink is its darker twin, the light label's date and time.
      el.className = "map-point";
      el.style.setProperty("--g", familyColor(family));
      el.style.setProperty("--g-ink", `var(--g-${family}-ink)`);
      const dot = document.createElement("span");
      dot.className = "map-point__dot";
      const label = document.createElement("span");
      label.className = "map-point__label";
      const when = document.createElement("b");
      when.textContent = date ? `${date} ${time}` : time;
      label.append(when, ` ${e.artists[0] || e.name}`);
      el.append(dot, label);
      el.addEventListener("click", (ev) => {
        ev.stopPropagation();
        // At street zoom a venue's nights are fanned out, so a tap is one
        // night. At city zoom they sit on one point: a tap is all of them,
        // and the map goes down to the street so each shows with its label.
        const stack = map.getZoom() >= STREET_ZOOM ? [e] : nightsAt(eventsRef.current, e);
        if (stack.length > 1) {
          map.easeTo({
            center: [e.lng as number, e.lat as number],
            zoom: STREET_ZOOM,
            duration: reducedMotion() ? 0 : 600,
          });
        }
        onSelectRef.current?.(stack);
      });
      const marker = new Marker({ element: el })
        .setLngLat([e.lng as number, e.lat as number])
        .addTo(map);
      pointsRef.current.set(e.uid, { marker, el, stack: stacks.get(e.uid) ?? 0 });
    }
    refresh(map);
  };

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
      });
    } catch {
      // No WebGL: an old in-app browser. The list is one tap away.
      setFailed(true);
      return;
    }
    mapRef.current = map;

    map.on("load", () => {
      repaint(map);
      draw(map, eventsRef.current);
      // The reader, above the points: the shape says "you", so no colour has to.
      placeYou(map, youRef, positionRef.current);
      readyRef.current = true;
      fit(map, eventsRef.current, false);
    });
    // Every pan or zoom can change a label's side, the point size and the stacks.
    map.on("move", () => refresh(map));

    return () => {
      readyRef.current = false;
      mapRef.current = null;
      youRef.current = null;
      pointsRef.current = new Map();
      map.remove();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    // Before the style has loaded the load handler reads eventsRef instead.
    if (!map || !readyRef.current) return;
    draw(map, events);
    fit(map, events, true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [events, language]);

  useEffect(() => {
    const map = mapRef.current;
    if (map && readyRef.current) refresh(map);
  }, [selectedUid]);

  // The reader switched appearance, or the phone flipped under "system": the
  // tokens have already changed, the points follow by themselves (CSS).
  useEffect(() => {
    const map = mapRef.current;
    if (map && readyRef.current) repaint(map);
  }, [theme]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !readyRef.current) return;
    placeYou(map, youRef, position);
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
    mapRef.current?.getCanvas().setAttribute("aria-label", t.map.region);
  }, [t.map.region]);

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
          MapLibre's white attribution box: a corner label, 11px, that never
          spans the map over the markers (owner, 2026-10-15). The two links the
          licences ask for stay in the markup; the tile schema's credit sits in
          the tooltip. Bottom-left, since the List/Map switch has the right. */}
      <p
        title="© OpenFreeMap · © OpenMapTiles · © OpenStreetMap contributors"
        className="absolute bottom-1.5 left-2 rounded-full bg-background/70 px-2 py-0.5 text-[11px] leading-none text-text-muted"
      >
        {"© "}
        <a href="https://openfreemap.org" target="_blank" rel="noreferrer noopener">
          OpenFreeMap
        </a>
        {" · "}
        <a
          href="https://www.openstreetmap.org/copyright"
          target="_blank"
          rel="noreferrer noopener"
        >
          OSM
        </a>
      </p>
    </div>
  );
}
