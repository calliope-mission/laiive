---
status: active
step: launch
next: owner checks step 1, then step 2 (list mode)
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
- [ ] 2. List mode: pill bubble, 17 px answer, count + List/Map switch row, day-grouped C1 rows,
      one card open at a time (§4).
- [ ] 3. Map mode layout: map 384 px down to the cards, genre chips that filter map and list,
      floating switch, C2 date-rail cards in place of the sheet (§5).
- [ ] 4. Neon DOM markers, 14 px at zoom ≥ 15 and 9 px below, "time artist" labels at street
      zoom, selected label only at city zoom, same-venue offsets, cream ring on the selected (§5).
- [ ] 5. Expanded card: Header / Details / Actions / Also-nearby (§6).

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
- Map mode: map, chips and cards, with the thumbs, look-further and share-location pills
  under the cards (owner); the answer text and the "without a place" line stay in list mode.
- §7 fields missing from `EventCard`: `artist` = first of `artists[]` else the title;
  `descriptionLang` dropped, no `lang` attribute. No protocol change.
- Provenance stays: the web/verified mark beside the expanded title, the claim link under Details.
- Calendar is an `.ics` data link, no dependency.
- Clustering goes: one DOM marker per event replaces the circle layers, rings and counts.
- The ODbL licence corner label stays despite "no bars": the tile licence requires it.
