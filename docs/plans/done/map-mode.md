---
status: done
step: launch
next: none
---
# Map mode

Owner, 2026-10-14: a map button next to the saved icon switches the chat from cards to a
map with the reader's position and the answer's events as points, coloured by genre. The
composer stays under the map; the answer text is read there too. Each new search zooms
the map to its events; tapping a point opens the event's card. Tapping the button again
goes back to the cards. Nothing changes in what is asked or retrieved: same stream, same
`events.result` frame, only the output changes. Reference style: a black map with neon
roads and dots, adapted to the brand's warm black. First drawn flat (2026-10-14); the
owner's first look (2026-10-15) wants the neon on the points: a glow under each, colour
and size for a venue's several nights, and no grey anywhere.

## Today
- `EventCard` already carries `lat`, `lng`, `geocode_precision` and `genres`, so the
  frontend has everything; no retriever or protocol change.
- The card has a one-event map (`EventMap.tsx`, an OpenStreetMap iframe). Leaflet was
  dropped in cbf73b2 because the card only needed a still picture. A map to drive needs a
  library again.
- The reader's position already lives in `Chat.tsx` (`location`, remembered in
  localStorage, with the `ShareLocation` chip).
- Genres are slugs on the card (64 in the graph, `agent/scripts/genre_tree.json`). There
  is no family grouping anywhere: `genre_family` in `normalize.py` is only spellings.

## Design

### Library and tiles (owner decision 1)
| option | key | terms | can it wear the brand? | cost |
|---|---|---|---|---|
| **MapLibre GL JS + OpenFreeMap** (recommended) | none | free, commercial OK, no limits, no SLA, donation-run | yes: vector tiles, every colour is ours | ~230 KB gz, loaded only when the map opens; needs WebGL |
| Leaflet + CARTO dark raster | yes, in the bundle | commercial free to 1M tiles/month, then $500/month | no: raster, grey roads, a CSS tint at best | ~55 KB gz |
| Leaflet + Stadia dark raster | yes | free tier is non-commercial; $20/month | no | ~55 KB gz |

One dependency, `maplibre-gl`, no React wrapper (a `useEffect` with a ref is 60 lines).
Style: OpenFreeMap's `dark` style, repainted on load with the brand tokens: ground
`#0C0A0A`, roads in the muted warm greys (`--muted`, `--field-border`), water a step
darker, labels `#A79797` (the floor), land uses off. The neon in the reference goes to the
points, not the roads: fuchsia roads would fight the fuchsia points, and the map's points
are the one glow the brand allows. Attribution stays (OSM licence): "OpenFreeMap ©
OpenMapTiles, data from OpenStreetMap", compact control.

### Points
- One point per event with coordinates, coloured by its first genre's family (table
  below). `city_centroid` precision draws a hollow ring in the family colour: it says
  "in this city", like the card does. No dark stroke on a dot (owner, 2026-10-15; there
  was one at first): the glow parts touching dots.
- Neon (owner, 2026-10-15): under every dot and ring a soft disc of its own colour, 2.6
  times its size, fading from the centre (MapLibre's `circle-blur`, no shader). Where
  dots crowd the glows add up, as the reference's hubs do.
- Clustering on (MapLibre's own `cluster: true`): a venue with five nights this week is
  five events at one point. A cluster is a disc in the colour of its biggest family
  (ties go to the legend's order), sized by its count (two nights a dot and a half,
  fifty a hub), the count in dark ink on it, with the same glow. Tap: three zoom levels
  closer, on the ring (owner, 2026-10-15; at first a jump to where it split); at the
  maximum zoom (same venue) the sheet lists that venue's cards.
- Tap target: the tap queries a 44px box around the finger, not the 8px dot.
- The reader's position: a cream dot with three thin rings launching out of it and
  fading slowly, a radar (owner, 2026-10-15; a dot in a still ring at first). Shape, not
  colour, says "you".
- Only the latest answer's events are on the map, all of them (the list pages at ten; a
  map takes fifty). A follow-up replaces them. Events without coordinates are counted in
  one line in the sheet ("3 without a place on the map"); they are still in the list.
- Every new `events.result` fits the map to its points (`fitBounds`, padding; a single
  point caps the zoom at 15). No events with coordinates: the map stays. Empty chat: the
  reader's position at zoom 12, else a fixed view of western Europe. Reduced motion:
  `jumpTo`, no ease.

### Genre colours (owner decision 2)
Six families and "other". Slugs not in the table fall to "other" (grey at first; lime
since 2026-10-15, because grey does not glow). New colours are marked; the brand table
gives every existing colour a meaning, so this is the brand owner's call.

| family | slugs | colour |
|---|---|---|
| rock | rock, alternative-rock, hard-rock, indie, indie-rock, pop-rock, post-rock, progressive-rock, punk-rock, pop-punk, folk-punk, garage-blues-surf-rock-n-roll | fuchsia `#FF2AA0` (brand) |
| electronic | electronic, electronica, techno, house-progressive-electro, dj, dance, electro-percusion | violet `#A24DFF` (new; the live world's violet lifted to 4.7:1) |
| urban | rap, trap, rnb, r-b-pop-new-wave, funk, retro-soul, gospel | amber `#FFB100` |
| latin & world | latin, latin-reggaeton, reggaeton, rumba, flamenco, tango, brazilian, reggae, world, punjabi, ukrainian | green `#2FBF71` (the verified green) |
| jazz & blues | jazz, jazz-blues, blues | blue `#4C8DFF` (new) |
| pop & songwriter | pop, indie-pop, italian-pop, pop-psicodelico, singer-songwriter, acoustic, folk, italian-folk, country, traditional, musical | cream `#F4EDE2` |
| other | classical, baroque, choral, opera, orchestral, comedy, comedy-music, experimental, various, no genre | lime `#C6F23A` (new, map only; was grey) |

All carry dark ink at 4.5:1 or better, since a ring's count sits on its colour. Legend:
a row of dots with the family names, only the families present in the answer, over
the map. Tune on the phone, not the monitor.

### Layout and the toggle
- Header: the `map` icon (already in the sprite) left of saved, `aria-pressed` in map
  mode, fuchsia when pressed, `#A79797` when not. The mode is remembered in localStorage
  like the location. This adds one control to the chrome inventory in
  `assets/brand/brand-rules.md` (owner decision 4).
- Map mode, one column: header, map (the rest of the height), a sheet of at most 40% of
  the screen that scrolls, the composer. The sheet shows either the latest answer (the
  text, the status line, the "without a place" line, and the same chips as the list:
  share location, look further, thumbs) or, after a tap, the chosen event's card(s) with
  a close. `EventCardView` is reused whole: save, share and tickets work on the map.
- The map is full width; the sheet keeps the chat's `max-w-3xl`.
- List mode is untouched and is the keyboard and screen-reader path: points are not
  focusable, and the toggle is one tap away.
- `MapView` is `React.lazy`: the chat bundle does not grow; MapLibre and its CSS load on
  the first tap. No zoom buttons (pinch and wheel do it; nothing square on screen).

### Not in this plan
- Saved events on the map, a second panel on desktop, a radius drawn on the map, the
  points as a live accent, moving the camera to ask ("search this area"). Say so if
  wanted.
- A `genre_family` field in the protocol. The table lives in the frontend only; a new
  slug falls to grey until it is added.

## Steps
- [x] 0. Owner approved all four as proposed (2026-10-14).
- [x] 1. PR #177 `feat/map-view` (2026-10-14): `maplibre-gl` 6.14; `components/MapView.tsx`
      (style repaint, points, clusters, position, fit, the padded tap), `MapLegend.tsx`,
      `lib/genreFamily.ts` (the table) and `lib/mapFeatures.ts` (features, bounds,
      families present). Tests on the pure parts; the map itself is not rendered in
      jsdom (no WebGL). Notices for MapLibre and the tiles. Strings under `map` in five
      languages.
- [x] 2. PR #178 `feat/map-mode` (2026-10-14, on top of #177): the header toggle, the map
      layout and the sheet in `Chat.tsx`, the view remembered beside the location in
      `api/chat.ts`, the strings in five languages (`mapView`, `close`, `withoutPlace`),
      the brand-rules chrome and colour lines. Tests: the toggle swaps cards for the
      (mocked) map and back and remembers itself; a tap opens the card in the sheet and
      the close takes it away; the unplaced count and the legend.
- [x] 3. PR #179 `feat/map-neon` (2026-10-15, the owner's first look; #177 and #178 were
      merged meanwhile): neon points (a blurred disc of the
      colour under each dot), a venue's nights as one disc in the colour of their biggest
      family, sized by count with the count in dark ink, and lime for "other" instead
      of grey (mint for a day; the owner chose lime). Tests: the biggest family and the
      tie, evaluated through MapLibre's own expression parser; every colour at 4.5:1 for
      the count.
- [x] 4. Same PR (2026-10-15): the card's map is the same map. `EventMap.tsx` draws the
      card's one night with `MapView`, still (no pan, zoom or tap), named after the
      place in five languages; the OpenStreetMap iframe goes. Test: the wiring (one
      night, still, the name), the map itself mocked. Undone the same day by the
      third look: the cards have no map (see Decisions).
- [x] 5. (owner, 2026-11-11: checked on the phone, finished) Owner on real phones: colours apart on a 5.5" screen, the glow's size and
      strength, the streets' weight, the reader's pulse, tap targets, the sheet height,
      tile load on mobile data, WhatsApp and Instagram in-app browsers (WebGL).
- [x] 6. (none were reported) Follow-ups found in 5, then `status: done` and move to `done/`.

## Decisions
- Tiles: keyless and commercial-safe wins over lighter. CARTO now wants a key in the
  bundle and bills past 1M tiles; Stadia's free tier is non-commercial. OpenFreeMap has no
  SLA: if it is down the points still draw on a bare dark ground.
- Clustering is v1, not a follow-up: stacked same-venue dots would hide every event but
  the top one.
- The retriever does not change. Fifty events are a map's normal load; the list keeps its
  page of ten.
- Step 1: water is the chrome grey (`#1A1414`), not a step darker: darker than the ground
  is invisible. The licence line is drawn in the DOM (mono, ink-dim, in the corner), not
  MapLibre's white attribution box, which would have needed CSS fights to restyle. The
  colour comes with each point (`color` property) rather than a match expression in the
  layer, so the table lives in one place. No highlight on the tapped dot: the card opening
  is the feedback; add if the phone test asks for it.
- MapLibre 6 looks for its worker file next to its own module URL, which a bundle breaks
  (no tiles, "Worker failed to load" in dev and in the build). Vite bundles the worker on
  its own (`?worker&url`, a 509 KB asset, map mode only) and `setWorkerUrl` points at it.
- Step 2: one header label, "map view", and `aria-pressed` says which; the card's own
  "map" label stays separate. The sheet is at most 40dvh and scrolls past that. The map
  draws the latest search (a turn with a context, or a shared card); a thank-you leaves
  the points where they are. The tapped night(s) replace the answer in the sheet behind
  a close. Checked in a real browser, dev and production build, against a fake gateway
  with made-up Bergamo nights: style, tiles and fonts load, the legend and the unplaced
  line read right, and a tap on a one-venue cluster lists its three nights. The look
  itself is the owner's phone test: image reads are blocked for the agent on this box.
- Step 3: the glow is a second circle layer under each shape with `circle-blur: 1`
  (MapLibre's own fade, no shader or sprite), 2.6 times the shape at 65%; two knobs in
  `MapView.tsx`, for the phone test. A ring wears its biggest family: the source counts
  nights per family (`clusterProperties`) and the paint picks the largest, ties to the
  legend's order; a ring of one night of each would be fuchsia. The count went from cream
  to dark ink on the colour, so every family colour now has to carry text (4.5:1), which
  the test enforces. "Other" is lime `#C6F23A` (owner, 2026-10-15): the three hues left
  between the six (red, lime, cyan) each hit a brand rule; the agent proposed mint as the
  one a red-green colour-blind reader tells apart, the owner chose lime. The roads stay
  the chat's greys, with no glow for now (owner, 2026-10-15). The reader's dot stays
  flat: the one shape on the map that does not glow is "you".
- Step 4: the card's map is `MapView` with the card as its one event, `still` (MapLibre's
  `interactive: false`, no tap or hover handlers): a picture in a scrolling list, not a
  map to drive; the card's maps link covers directions. No reader dot: the card does not
  know the reader. A city-centre point fits at zoom 12, in the card and in map mode (a
  centroid at 15 pretends a corner), in place of the iframe's wider box. The OSM embed
  (D9) goes with it: it could not wear the brand. One WebGL context per open card map,
  freed on hide; browsers allow about sixteen, so a reader would have to open sixteen
  card maps at once to lose one. MapLibre loads on the first map opened, card or chat.
- Second look (owner, 2026-10-15, PR #180 `feat/ui-second-look`; #179 was merged
  meanwhile): the streets go two warm greys lighter
  (`#4A3C3C`, `#5E4C4C`, about 1.9:1 and 2.5:1 on the ground; at the chat's greys they
  vanished on a phone), still no glow. The header toggle gets its word, "map mode", in
  five languages (`mapView`), the one header control with a label. On the cards, asked
  in the same breath: a light fuchsia edge (`--primary` at 50%, the white hairline
  before) and the tickets pill in lime (`--lime`, the map's colour made a token; dark
  ink on it, 4.5:1 by the family test). The brand rules and tokens carry all four.
- Third look (owner, 2026-10-15, PR #181 `feat/ui-third-look`; #180 was merged
  meanwhile), eight asks. In the chat: the answers at
  the reader's own size (`text-lg`, 20px; they were 22), no amber rail beside the cards,
  the cards' edge at 1.5px, and the same edge on every suggestion chip (look further,
  share the location, show more, the empty chat's examples; `lib/edge.ts` holds it so
  the two cannot drift). On the cards: the price in lime like the tickets; no map and
  no map button, and the way there is a fuchsia "directions on Google Maps" link in the
  read-more text, which now also opens on a card with coordinates and no description
  (otherwise the link had nowhere to live). Step 4 is undone: `EventMap.tsx` and its
  test are unused and stay until the owner says delete (CLAUDE.md: ask first); with
  them go `MapView`'s `still` and the `map.of` strings. On the map: the streets are thin
  light lines, our own widths by zoom in place of the style's and the casings hidden
  (a casing is what made them bands), minor `#8E8282` and major `#B5A6A6`; the reader is
  a DOM marker, a cream dot with a CSS radar ring pulsing out of it (`.radar` in
  `index.css`, 2 s, held as a halo under reduced motion), no pointer events so a tap
  under it still reaches the points. A marker rather than animated layer paint: the
  compositor runs it and the map does not repaint sixty times a second.
- Placeless nights (owner, 2026-10-15, `docs/plans/placeless-events.md`): a city-centre
  point is no longer drawn at all, hollow or not. Twenty of them on one spot read as a
  venue with twenty gigs. The retriever sends no coordinates for a centroid pin or for a
  venue named after its town; `placeable` filters `city_centroid` too; such nights are
  counted in the sheet's "without a place" line. The `approximate` feature property and
  its paint are gone.
- Fifth look (owner, 2026-10-15, on `fix/placeless-events`): no tickets pill in the
  action row. The night's page on the web is a "source" link (share icon, then the
  word) under the directions in the read-more, the ticket link when there is one, since
  a listing's ticket link is very often the page it was read off, else the listing
  itself. The map icon sits before "directions on Google Maps" (the brand sprite has no
  directions glyph; the map icon is the one that says it, swap when the brand ships
  one). Both links in the brand fuchsia; the brand rules and token comments carry it.
  The lime now exists only on the map. The `cards.tickets` string stays, unused.
- Fourth look (owner, 2026-10-15, same day), five asks: the edge at 80% (50% read too
  faint); a tap on a ring closes in three zoom levels (`ZOOM_STEP`) instead of jumping
  to where it splits, so the city closes in rather than teleports, and a ring may take
  two taps; the price is plain `#B5A6A6` text at 15px, no badge (amber, then lime, for
  a day each), the FREE chip untouched since it is the brand's word and not a price;
  no dark stroke on dots or rings; the radar is three thin cream rings on staggered
  delays, scale 1 to 6 over 3 s, fading from 90% to nothing (a scaled border thickens
  as it goes, hidden under the fade; sizing the ring instead would cost a layout a
  frame).
- 2026-10-25 (owner): a tap on a stacked point at city zoom is every night at that venue,
  not the top one. The map goes down to street zoom so the nights fan out with their
  labels, the first night's card opens; at street zoom a tap is one night. In map mode an
  opened card, from a point or from its title, scrolls to the top of the list so its
  header sits right under the map (`block: "start"`); the list keeps half a screen of room
  under the last card so the last ones can get there too. List mode scrolls only as needed.
- 2026-10-25 (owner, second ask of the day), three: the list under the map is empty until
  a point is tapped, with one line asking for the tap (`map.tapPoint`, five languages);
  a tap lists that point's nights and only those (one night opens, several stay closed,
  a list to pick from; the genre chips filter them too; a new answer clears the list);
  the streets go back to the third look's light thin lines (`#8E8282`, `#B5A6A6`) and
  the labels to the ink floor, because the spec's dark greys (2026-10-24) were not
  visible on the phone. Branch `fix/map-point-list`.
- 2026-10-26 (owner, sixth look, `docs/plans/frontend-tweaks.md` step 3): a tap on a point's
  label opens the night like a tap on its dot (the label no longer swallows pointer events);
  the List/Map switch leaves the map for the header; the label text is 14px.
- 2026-11-06 (owner): the chat shows under the map too: the reader's questions and the
  answers, without their cards (the points are the cards), then the tapped point's nights.
  Replaces 2026-10-25's "nothing before a tap but the ask". Branch
  `feat/welcome-chips-map-chat`.
