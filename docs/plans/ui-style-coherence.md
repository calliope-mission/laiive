---
status: active
step: foundation
next: items 0-12 of the owner's style-coherence list, one commit each, on feat/ui-style-coherence
---
# Style coherence (owner's list, 2026-10-15)

The owner pasted a twelve-item list of style-coherence changes for the web app: tokens, a
pink-only button gradient, one text white, header icons that are pink only when "on", Plex
Mono for system text only, sign-in inside the app shell, a neutral card border, the map
legend and attribution, question chips against action chips, a warm basemap tint, event
data normalisation, and small fixes. One branch, one commit per numbered item, build and
lint before each commit, no redesign beyond the list, map genre colours untouched.

## What was found before editing
- Tokens: `frontend/src/index.css` `:root` in HSL triplets consumed by Tailwind;
  `src/styles/live-accents.css` carries the hex gradient tokens (`--live-base`, `--live-1`,
  `--live-2`, `--live-flat`). The existing HSL values already resolve to the spec's hex
  (`--primary` #FF24A4, `--foreground` #F4EDE1, `--background` #0B0909, `--chrome` #1A1414,
  `--card` #231A1A, `--ink-dim` #A69696); `--card-foreground` is pure white; `--field`
  equals `--card`. No radius or size tokens: the type scale is a rem ladder in
  `tailwind.config.ts` (xs 15, md 18, lg 20, 2xl 26, 3xl 29), no 28.
- Header: inline in `src/pages/Chat.tsx` (live mark, map toggle, the saved link as an
  always-pink live mask, `UserMenu`). `/auth` has no app header.
- Chips, composer, bubbles, status line, "show more", "share location": `Chat.tsx`,
  `components/Composer.tsx`, `components/ui/Button.tsx`, `lib/edge.ts` (one 1.5px pink edge
  shared by cards and chips).
- Auth: `src/pages/Auth.tsx`. `/auth?kind=pro` is meant to open sign-up, but the route does
  not remount when only the query changes, so the mode state stays "signin": the bug behind
  item 5's "sign up as a pro" link.
- Card: `components/EventCardView.tsx` (pink edge always, 26px title, red provenance icon,
  tickets last in lime, white pill text, meta built from `formatWhen`, a locale format).
- Map: `components/MapView.tsx` repaints OpenFreeMap's dark style in code (ground, water,
  roads, labels) and draws its own attribution pill; `components/MapLegend.tsx` is an
  inline mono list over the map; colours in `lib/genreFamily.ts`, untouched.
- Copy: `src/i18n/translations.ts`, five languages.

## Steps
- [ ] 0. Tokens.
- [ ] 1. Pink-only button gradient.
- [ ] 2. One text white.
- [ ] 3. Header icons pink when on.
- [ ] 4. Plex Mono for system text only.
- [ ] 5. Sign-in in the app shell.
- [ ] 6. Event card: neutral border, pink when selected.
- [ ] 8. Map legend and attribution.
- [ ] 9. Question chips against action chips.
- [ ] 10. Basemap tint.
- [ ] 11. Event data normalisation.
- [ ] 12. Small fixes, folded into the items above.
- [ ] Screenshots at 1440 and 390: home, results, map, auth.

## Decisions
- Step: `foundation` (assumed, like frontend-tweaks.md).
