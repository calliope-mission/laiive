---
status: active
step: launch
next: owner checks on a phone and merges PR #222, then status done and move to done/
---
# UI refresh: list mode, map mode, acid genre palette

Owner, 2026-10-24: implement `design/laiive-ui/laiive-ui-spec.md` (four reference PNGs beside
it) in the frontend, mobile first at 390 px, in five steps with a check after each. Reuse the
existing tokens and components; no backend or fetch change.

## Where it lands
- Tokens: `frontend/src/index.css`, names in `frontend/tailwind.config.ts`.
- Palette and lookup: `frontend/src/lib/genreFamily.ts`, `lib/mapFeatures.ts`, family names
  under `map.families` in `i18n/translations.ts`.
- Cards: `components/EventCardView.tsx` (list and map alike).
- Map: `components/MapView.tsx`. Modes and layout: `pages/Chat.tsx`.
- Header and composer stay as they are (spec §3 is not in the five steps), except the header
  map toggle, which the List/Map switch replaces.

## Steps
- [x] 1. Tokens (§1) and the 8-family acid palette + genre→family lookup (§2). Hide scrollbars
      (2026-10-24).
- [x] 2. List mode: pill bubble, 17 px answer, count + List/Map switch row, day-grouped C1 rows,
      one card open at a time (§4) (2026-10-24).
- [x] 3. Map mode layout: map 384 px down to the cards, genre chips that filter map and list,
      floating switch, C2 date-rail cards in place of the sheet (§5) (2026-10-24).
- [x] 4. Neon DOM markers, 14 px at zoom ≥ 15 and 9 px below, "time artist" labels at street
      zoom, selected label only at city zoom, same-venue offsets, cream ring on the selected (§5)
      (2026-10-24).
- [x] 5. Expanded card: Header / Details / Actions / Also-nearby (§6) (2026-10-24).
- [ ] 6. PR #222 to `develop` opened 2026-10-24 after a green `make check`. Owner on a real
      phone, merge, then `status: done` and move to `done/`.

## Acceptance (spec §8, checked 2026-10-24 at 390px against a stubbed stream)
- [x] No pink outlines on cards; cards use `--card` + `--line`.
- [x] List mode: day labels, compact C1 rows, lime price chips, List/Map switch.
- [x] Map mode: map fills the space down to the cards; only genre chips (top) and List/Map
      switch (bottom-right) overlay it, plus the 11px licence label the tile terms require.
- [x] 8 acid genre colours with neon glow; chips filter map + list.
- [x] Street zoom shows plain-text "time artist" labels; city zoom shows points only (plus
      the selected label).
- [x] C2 date-rail cards under the map; expanded card has Header / Details / Actions / Nearby
      in that order.
- [x] No visible scrollbars; all touch targets ≥ 44px (the 36px chips and switch segments sit
      in 44px+ rows, as the spec draws them); text contrast ≥ 4.5:1 (family colours on the map
      base and dark ink on the pink, lime and cream pills are pinned by tests).

## Decisions
- Owner, 2026-10-24: branch and step OK; map mode keeps the thumbs, share-location and
  look-further pills; provenance stays, in red when the listing came off the web, and the
  expanded card says the risk in red too; the rest as proposed below.
- Step 1: the slug table keeps the graph's 64 slugs sorted by hand; a genre the table has
  not seen is placed by a word match (punk and metal before pop, so "pop-punk" is rock),
  and "folk pop rock" is pinned to folk as the spec lists it. The colours are checked at
  4.5:1 on the map base, not on dark ink: the cluster count that needed the ink goes in
  step 4. `--lime` was already #C8F23A; only its comment said #C6F23A. The family names
  are capitalised in five languages, as the chips show them.
- Step 2: `EventCardView` is one component with two collapsed shapes (`time` for the list's
  day groups, `date` for a card on its own) and one open body, which already carries the §6
  header, details (genre, line-up, about, source) and the actions minus Calendar and
  "also nearby", so a tapped row shows something finished; step 5 adds the two. The title is
  the one tap, stretched over the row, so the heading keeps its name for screen readers. The
  page owns which card is open (`openUid`, cleared by the next question); the saved list lets
  each card open itself. The header's map toggle went: the switch sits on the results row of
  the turn the map draws and floats over the map, so map mode is never a dead end. "Read
  more" is gone: open shows the whole description. The provenance note sits in the details
  as a red "source" row for a web find, muted for a confirmed night; the mark beside the
  title is red or green. Prices drop their ".00". The format and festival tag ride on the
  genre line ("Club to Club · festival · electronic"). Short "tbc" strings per language
  (es/ca "p.c.", it "t.b.d.", fr "à conf.") are the agent's guess for the owner to correct.
  Checked at 390px with a stubbed stream: row 60px, time column 48px, lime chip, switch 36px,
  the group box `--card` with a `--line` hairline, radius 16.
- Step 3: `MapLegend` became `GenreChips` (a git rename): one chip per family in the answer,
  placed or not, since the chips filter the cards too; `familiesOf` reads all events now. The
  hidden set lives in Chat, filters the map's events and the cards, and the next question
  clears it. The sheet and `picked` are gone: a tap on the map opens that night's card under
  the map and scrolls it into view (the card list wraps each card in a div with its uid as
  id). The map is a fixed 384px; the cards take the rest and scroll. The map's own colours
  are now the spec's (base #141010, roads #261D1D/#221A1A, water #0B0909); the fit padding
  leaves 72px for the chips. Checked at 390px with a stubbed eight-night week: chips 36px at
  the top, switch 16px/8px from the corner, cards 62px with a 56px `--pill` rail, the unplaced
  line and the pills under the cards, a chip tap hiding its family from both.
- Step 4: the points are DOM markers (`MapView`'s `draw`/`refresh`, the look in `index.css`
  under `.map-point`): a 44px tap target around the dot, the glow and the cream ring as
  inline box-shadows from `neon()`, the label "time artist" (the first artist, else the
  title) beside it. Every pan or zoom runs `refresh`: street from zoom 15 (14px, every label,
  a venue's nights fanned 20px apart by `stackIndex`), city below it (9px, only the open
  card's label); a label flips left when its point is in the right half of the view. The
  circle layers, the clustering, the ring counts and the old padded tap are gone, and with
  them `toFeatures`, `FAMILY_COUNTS` and `DOMINANT_COLOR`; the map's top zoom is 18. The
  licence label moved bottom-left, since the switch has the right. Checked at 390px: seven
  points at 9px with labels hidden at city zoom; at street zoom 14px, labels on, the two
  Le Molotov nights 20px apart, "Baroque sans frontières" cut at 168px; a tap rings the
  point, bolds its label and opens its card under the map.
- Step 5: the Calendar action is an `.ics` `data:` link (`lib/calendar.ts`): two hours
  long since a listing never says when it ends, an all-day entry when the time was not
  stated, hidden without a date. "Also <weekday> nearby" takes the answer's other nights the
  same day at the venue's clock, the nearest first when both have a pin, two at most; a row
  opens that card and scrolls to it. Each card's article carries `id="event-<uid>"` for that
  scroll, in both modes. Checked at 390px: header rail 64px with Bebas 34, title Bebas 26,
  the red mark and red source row on a web find, Directions and Calendar at 48px, the three
  pills at 44px, two nearby rows, the open card's point ringed with its label kept.
- Map mode: map, chips and cards, with the thumbs, look-further and share-location pills
  under the cards (owner); the answer text and the "without a place" line stay in list mode.
- §7 fields missing from `EventCard`: `artist` = first of `artists[]` else the title;
  `descriptionLang` dropped, no `lang` attribute. No protocol change.
- Provenance stays: the web/verified mark beside the expanded title, the claim link under Details.
- Calendar is an `.ics` data link, no dependency.
- Clustering goes: one DOM marker per event replaces the circle layers, rings and counts.
- The ODbL licence corner label stays despite "no bars": the tile licence requires it.
