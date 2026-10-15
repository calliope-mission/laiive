---
status: done
step: foundation
next: none; PR feat/ui-style-coherence to develop, the owner reads the screenshots and the deviations below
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

## Steps, one commit each (files under frontend/src unless said)
- [x] 0. Tokens (3f86c28): `index.css`, `styles/live-accents.css`, `../tailwind.config.ts`.
      Also `color-scheme: dark` (item 12).
- [x] 1. Pink-only gradient (9454da9): `styles/live-accents.css`,
      `components/LiveAccent.test.tsx`, `lib/contrast.ts` (new), `lib/genreFamily.test.ts`.
- [x] 2. One text white (a6b685c): `index.css`, `components/Mark.tsx`, `pages/Chat.tsx`,
      `components/EventCardView.tsx`, `pages/Saved.tsx`, `pages/ProSubmit.tsx`. The wordmark
      takes the 28px display size (item 12).
- [x] 3. Header icons pink when on (2cf50ba): `pages/Chat.tsx`, `components/UserMenu.tsx`,
      `components/LiveAccent.tsx`, `styles/live-accents.css`, `components/LiveAccent.test.tsx`,
      `pages/Chat.header.test.tsx` (new).
- [x] 4. Plex Mono for system text (62a2d3a): `pages/Chat.tsx`, `pages/Saved.tsx`,
      `pages/AuthCallback.tsx`, `components/MapLegend.tsx`, `pages/Auth.tsx`,
      `components/MapView.tsx`. The status line shows the instant a question is posted (item 12).
- [x] 5. Sign-in in the app shell (e57d7bd): `components/AppHeader.tsx` (new), `pages/Chat.tsx`,
      `components/UserMenu.tsx`, `pages/Auth.tsx`, `i18n/translations.ts`, `pages/Auth.test.tsx`.
- [x] 6. Card edge, radius, title, action row, meta grey (2a93976): `index.css`,
      `../tailwind.config.ts`, `components/EventCardView.tsx`,
      `components/EventCardView.test.tsx`, `pages/Chat.tsx`. The map's sheet reserves its
      scrollbar gutter (item 12).
- [x] 8. Legend and attribution (1a182fd): `components/MapLegend.tsx`,
      `components/MapLegend.test.tsx`, `components/MapView.tsx`, `pages/Chat.tsx`,
      `i18n/translations.ts`.
- [x] 9. Question chips against action chips (29a6cd4): `lib/edge.ts`, `pages/Chat.tsx`,
      `i18n/translations.ts`, `pages/Chat.results.test.tsx`, `pages/Chat.location.test.tsx`.
- [x] 10. Basemap tint (6beaa92): `components/MapView.tsx`.
- [x] 11. Event data normalisation (52ea17c): `lib/eventText.ts` (new), `lib/eventText.test.ts`
      (new), `components/EventCardView.tsx`, `components/EventCardView.test.tsx`,
      `pages/Chat.tsx`, `pages/Saved.tsx`, `i18n/translations.ts`.
- [x] 12. The answer at 22px, the reader's bubbles at 18 (67676b1): `pages/Chat.tsx`. Its other
      parts rode with items 0, 2, 4 and 6.
- [x] A test fix after the full run (845b508): `typeScale.test.ts` reads the size tokens.
- [x] Screenshots at 1440 and 390, home / results / map / auth / pro auth:
      `.playwright-mcp/screens/*.png`, sent to the owner. Taken on a dev server at
      http://localhost:8082 that proxies /api to the local compose gateway, with the compose
      retriever started for the answer (`frontend/vite.screens.config.ts`, untracked).

## Where the list could not be done as written
- `--card` and `--field` stay HSL triplets: Tailwind reads them through `hsl(var(--x))`, so a
  hex value would break every `bg-card`. They carry the list's colours (#231A1A; the field
  lifted to #2F2523, the list's "about #2E2623"). The other hex tokens sit beside their HSL
  twins, same colours by name.
- The sizes are px tokens read by three steps of the ladder (xs, md/base, 2xl); the rest stays
  rem, which the config keeps so the phone's text-size setting still scales it. `3xl` (29px)
  remains for pro and admin page titles, which the list did not name.
- "Retire #B5A6A6": `--muted-foreground` collapsed onto the muted grey app-wide, so secondary
  copy on the pro side dims by a step too.
- Timestamps: the consumer UI prints none, so no mono timestamp exists to style. Mono on the
  pro and admin screens (form labels, badges, the role line) was left alone: not on the list.
- The map toggle is chat state, so the header on /auth is mark, bookmark and account.
- The pro door's fields take `--field` as the list says (they were the pro control grey);
  the pro page ground and the PRO badge stay.
- "sign up as a pro": pointed at the pro sign-up form (the mode now follows `?kind=`); the copy
  stays.
- The card's save bookmark, not on the list, joined the action row at 44px in the secondary
  style. The claim link under the web provenance keeps its red: the one deliberate exception
  recorded in index.css; only the mark turned grey.
- The phone legend chip is 44px tall (the repo's tap floor) with the plate's padding inside.
- Basemap water is not on the list; it sits one step above the new ground (#211A1A), the
  relation it had before.
- Dedup: two cards are one night when they start at the same minute and share a normalised
  title or venue; dateless cards fold only on the title.
- "time tbc" prints when the row says its time is unknown (`start_time_known` false); rows
  written before that flag existed print their stored time, as before.
- `ProOrg` (pro) still formats dates with the old locale helper; the consumer card uses the new
  one. Not on the list.

## Decisions
- Step: `foundation` (assumed, like frontend-tweaks.md).
- Build and lint ran before every commit; the full suite (275 tests) at the end.
