# laiive — UI update spec (list mode, map mode, acid genre palette)

Source: design mockups "Compact – phone, list mode", "Map mode – street zoom (labels)", "Map mode – city zoom" and "Acid genre palette", all in the **Refined current** style. Target: laiive.com mobile layout (390 px wide reference). Keep the existing stack, fonts (Bebas Neue + DM Sans) and CSS variables; extend them as below.

Reference images (in `docs/design/assets/`, rendered at 2×; the fourth is over the 500 KB limit and is kept out of the repository):
- `01-list-mode.png` — list mode (§4)
- `02-map-street-zoom.png` — map mode, street zoom, one card expanded (§5, §6)
- `03-map-city-zoom.png` — map mode, city zoom, cards collapsed (§5)
- `04-acid-genre-palette.png` — genre colours and neon points (§2)

The map in the mockups is a drawn placeholder; use the real OpenFreeMap / MapLibre map with the style values in §5.

---

## 1. Design tokens (Refined current)

Reuse the existing variables where they already exist (`--ground`, `--surface`, `--pink`, `--pink-hi`, `--text`, `--text-muted`, `--pill`, `--lime`, `--radius-pill`). Add the missing ones.

| Token | Hex | Use |
|---|---|---|
| `--ground` | `#0B0909` | page / chat background |
| `--chrome` (= `--surface`) | `#1A1414` | top header, bottom search bar |
| `--map-base` | `#141010` | map background under tiles |
| `--card` | `#211919` | event cards |
| `--pill` | `#2C2121` | chips, inputs, date rail, expanded-card header |
| `--rail-strong` | `#352828` | date column inside the expanded-card header |
| `--line` | `#3A2E2E` | 1 px borders and dividers |
| `--text` | `#F4EDE1` | primary text, selected ring, active segment |
| `--text-muted` | `#A69696` | meta lines, labels |
| `--pink` | `#FF24A4` | primary action (Directions, Send) |
| `--pink-hi` | `#FF4FB2` | pink text (day labels, DOW in date rail, the "L" of the wordmark) |
| `--lime` | `#C8F23A` | price chip background (dark text `#0B0909`) |

Rules
- Remove the 2 px pink outline that every card has today. Cards: `background: var(--card); border: 1px solid var(--line); border-radius: 16px`.
- Pink is for actions and day labels only. Lime is for price chips only (and the Electronic genre — see §2).
- Text contrast: all text pairs above are ≥ 4.5:1 on their backgrounds.

Type
- Bebas Neue: wordmark, times (26 px in cards, 34 px in expanded header), day numbers, expanded titles (26 px).
- DM Sans: chat text 17 px; card title 15–16 px / 700; meta 13 px; section labels 11 px / 700 / letter-spacing 1.4 px / uppercase / muted; day labels 12 px / 700 / letter-spacing 1.6 px / `--pink-hi`.

Touch targets ≥ 44 px. Radii: chips and buttons `999px`; cards 16 px; inner blocks 12–14 px.

---

## 2. Acid genre palette (map points, card dots, genre chips)

Replace today's 5-colour legend (electro, urban, latin, jazz, other) with 8 families. Every colour is ≥ 4.5:1 on the map base, so the coloured time in labels stays readable.

| Family | Hex | Maps these source genres |
|---|---|---|
| Electronic | `#C8F23A` | electronic, techno, house, drum and bass, electroacoustic |
| Hip-hop & R&B | `#FF24A4` | rap, hip-hop, r&b, urban |
| Rock & Punk | `#FF5A1F` | rock, punk, oi, post punk, metal |
| World & Latin | `#FFC21A` | world, latin, raï, trad |
| Jazz & Soul | `#1FE5FF` | jazz, blues, soul, funk |
| Folk & Pop | `#B266FF` | folk, pop, chanson, folk pop rock |
| Classical | `#5C8AFF` | classical, opera, baroque, choral |
| Other | `#F4EDE1` | experimental, mixed bills, untagged |

Implement as a lookup `genre string → family` (first match wins, default Other).

Neon point (street zoom, 14 px):
```css
background: <hex>;
box-shadow:
  inset 0 0 3px 1px rgba(255,255,255,.75),
  0 0 5px 2px <hex>,
  0 0 16px 5px <hex>B3,
  0 0 34px 10px <hex>4D;
```
Neon point (city zoom, 9 px):
```css
box-shadow:
  inset 0 0 2px 1px rgba(255,255,255,.7),
  0 0 4px 1px <hex>,
  0 0 12px 4px <hex>99,
  0 0 24px 7px <hex>40;
```
Selected point: prepend `0 0 0 2px #F4EDE1` (cream ring). Small dots in cards/chips: 8–9 px, `box-shadow: 0 0 6px 1px <hex>`.

---

## 3. Shared phone chrome

- **Header** 60 px, `--chrome`: wordmark "LAIIVE" (Bebas 30 px, first "L" in `--pink-hi`) left; icon buttons Saved (bookmark) and Account right, 44×44.
- **Search bar** bottom, `--chrome`, top border `--line`, padding `12px 16px 24px`: pill input (`--pill`, 48 px tall, placeholder "search your event here…") + round Send button 48×48 `--pink` with dark icon.
- No visible scrollbars anywhere (`scrollbar-width: none` + `::-webkit-scrollbar { display: none }`); content still scrolls by swipe.

---

## 4. List mode (mockup: "Compact – phone, list mode")

Layout top → bottom: header · scrolling chat area · search bar.

Chat area (padding 16 px, gap 14 px)
1. User query bubble, right-aligned, `--pill`, radius 22 px, 15 px text.
2. Assistant reply, 17 px, line-height 1.45.
3. Row: result count (13 px muted) left · **List/Map segmented switch** right.
4. Results: day-grouped compact cards.

Compact card C1 (one row per event)
- Day label above the group: e.g. `FRI 23 OCT` (12 px, 700, tracked, `--pink-hi`).
- Row (min-height 60 px, padding `6px 10px 12px 14px`, gap 12 px):
  - Time — Bebas 26 px, fixed width 48 px.
  - Title (16 px / 700) over venue (13 px muted, ellipsis).
  - Price chip right: `--lime` bg + dark text (`€3 – €9`), or plain muted text `n/a` when no price.
- Tap → expands the card in place (same expanded layout as §6, with the time in the left header column instead of the date).

List/Map switch: container `--pill`, padding 4 px, radius 999; segments 36 px tall, padding `0 14px`, 14 px text; active segment `--text` bg + `--ground` text / 700.

---

## 5. Map mode (mockups: "street zoom" and "city zoom")

Layout top → bottom: header (60) · **map** (384 px tall where there is room, never more than 45% of the space between header and search bar, owner 2026-12-25; runs straight down to the cards) · event cards (scroll) · search bar.

The map has **no zoom buttons and no bars**; only these overlays:
- **Genre chips** across the top (absolute, `top: 0`, padding `10px 12px 14px`, horizontal scroll, no scrollbar, background `linear-gradient(#141010, transparent)`).
  - Chip: 36 px tall, radius 999, 13 px / 500, dot 9 px with the family colour + glow.
  - On: bg `rgba(33,25,25,.92)`, border `--line`, text `--text`, filled dot.
  - Off: bg `rgba(11,9,9,.7)`, border `--pill`, text muted, hollow dot (2 px ring in the family colour, no glow).
  - Tapping toggles the family; hidden families disappear from the map **and** the card list.
- **List/Map switch** floating bottom-right of the map (`right: 16px; bottom: 8px`), same component as §4 plus `box-shadow: 0 6px 18px rgba(0,0,0,.5)`.

Map style: dark base `#141010`, roads/streets in `#261D1D`/`#221A1A`, water `#0B0909` (tune the OpenFreeMap / MapLibre style to these).

### Points and labels
- One neon point per event (§2). Several events at the same venue are offset vertically by 20 px at street zoom (spiderfied) so each keeps its own label; at city zoom they collapse onto the venue.
- **Street zoom** (close; pick a threshold, e.g. MapLibre zoom ≥ 15): every point shows an **external plain-text label** next to it — no box:
  - `<time>` in the family colour, 13 px / 700, tabular numbers, then a space and the artist name in `--text`, 13 px / 500.
  - `text-shadow: 0 0 3px #0B0909, 0 1px 2px #0B0909, 0 0 10px #0B0909` for legibility; max width ~168 px with ellipsis.
  - Labels flip to the left of the point when the point is in the right half of the viewport.
- **City zoom** (zoomed out): 9 px points, no labels — except the selected event, which keeps its label (bold).
- Selected event (the expanded card): cream ring on its point, label in 700.
- In the mockup a tap on the map toggles the two zoom levels; in production this is pinch / double-tap.

### Event cards under the map — compact C2 "date rail"
List container: padding 12 px, gap 8 px, no scrollbar.

Collapsed C2 (min-height 62 px):
- Left rail 56 px wide, `--pill` bg: DOW (11 px / 700 / tracked / `--pink-hi`) over day number (Bebas 26 px).
- Middle (padding `8px 10px 8px 12px`): title 15 px / 700 ellipsis; meta row 13 px muted = genre dot (8 px + glow) · **time** (700, `--text`) · venue.
- Right: price chip (as §4).
- Tap → expand (§6). Only one card open at a time; tapping the header again closes it.

---

## 6. Expanded event card (map mode; list mode uses the same body)

Card stays `--card` with `--line` border; inner padding 10 px. Four clearly separated parts:

1. **Header (tap to close)** — block `--pill`, radius 14:
   - Left column 64 px, `--rail-strong`: DOW (11 px pink) over day number (Bebas 34 px). *(List mode: time instead of day number.)*
   - Middle: title Bebas 26 px; below, 13 px muted: **time** (700, `--text`) · venue.
   - Right: price chip on top, chevron-up icon (20 px, muted) at the bottom → signals "close".
2. **Details** — definition list, padding `16px 6px`, gap 12 px. Label column 64 px wide (11 px / 700 / tracked / muted), value to the right:
   - `GENRE` — family dot (glow) + family name (14 px / 700) + source genre (14 px muted), e.g. "World & Latin  world".
   - `LINE-UP` — only if present, 15 px / 500 (e.g. "Serr Sere · Cheba Lambada · Dj Shabba").
   - `ABOUT` — only if a description exists, 15 px / 1.5; set `lang` to the text language (many are French).
3. **Actions** — top border `--line`, padding-top 14 px:
   - Row of 2 (equal width, 48 px): **Directions** (`--pink`, dark text, navigation icon) · **Calendar** (`--text` bg, dark text, calendar icon).
   - Row of 3 (equal width, 44 px, transparent, 1 px `--line` border): **Save** · **Share** · **Source** (opens the source link).
4. **Also <weekday> nearby** — top border `--line`, margin-top 12 px: label (11 px muted, e.g. "ALSO FRIDAY NEARBY"), then up to 2 rows of other events the same day: time (Bebas 22) · genre dot · title (15 / 700, ellipsis) · venue (13 muted). Tapping a row opens that event instead.

---

## 7. Data the UI needs per event

```ts
type Event = {
  title: string;
  artist?: string;          // short name for map labels; fallback = title
  genre: string;            // source genre, e.g. "drum and bass"
  family: GenreFamily;      // derived via §2 lookup
  venue: { name: string; lat: number; lng: number };
  start: string;            // ISO; render "FRI" / "23" / "21:30"; "tbc" if unknown
  price?: string;           // "€8 – €12"; omit → show "n/a"
  lineup?: string[];
  description?: string;
  descriptionLang?: string; // "fr" | "en" …
  sourceUrl: string;
};
```

---

## 8. Acceptance checklist

- [ ] No pink outlines on cards; cards use `--card` + `--line`.
- [ ] List mode: day labels, compact C1 rows, lime price chips, List/Map switch.
- [ ] Map mode: map fills the space down to the cards; only genre chips (top) and List/Map switch (bottom-right) overlay it.
- [ ] 8 acid genre colours with neon glow; chips filter map + list.
- [ ] Street zoom shows plain-text "time artist" labels; city zoom shows points only (plus the selected label).
- [ ] C2 date-rail cards under the map; expanded card has Header / Details / Actions / Nearby in that order.
- [ ] No visible scrollbars; all touch targets ≥ 44 px; text contrast ≥ 4.5:1.
