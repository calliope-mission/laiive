---
status: done
step: foundation
next: none
---
# Frontend tweaks before continuing the roadmap

A batch of small frontend changes the owner asked for on 2026-10-07, ahead of step 2.

## Steps
- [x] 1. Delete the opening film on the chat (`laiive-intro.mp4`, `introAt`, its test).
- [x] 2. Live accents from `assets/brand/live-accents/PROMPT.md`: CSS, hook, `LiveAccent` wrapper,
  live mark / saved icon / primary fill / FREE chip / account chip, brand docs.
- [x] 3. Sixth look (owner, 2026-10-26), five asks plus "order by source": the List/Map switch moves into the header,
  left of the saved icon (off the results row and off the map); every small text one step
  bigger, in the chat and on the cards (11→12, 13→14, 14→15, 15→16, 16→17 px; the answer
  and the chips from 17 to 18); the web-found card's notice is two short lines, red
  "Attention: this event is not verified." and lime "Events published from a pro account
  are shown first and as verified." (and they are, inside each day); a tap on a map point's label opens it like the dot; the composer
  answers in one sentence, two at most, with no scene-setting (prompt v6, golden set at
  two sentences).
- [x] 4. Attention notice (owner, 2026-10-26, after v0.15.0): on a web-found card the notice is
  the first thing in the open body, above the details, not a "source" row: the red line
  (with what the page did not state), then in white "Events published from a LAIIVE PRO
  account are shown first and as verified.", LAIIVE PRO in cyan as the link to a pro
  account (`claimTarget`: the pro sign-in when signed out). No source link in it, and the
  red claim invitation goes: the cyan link is that door now. Five languages.
- [x] 5. Source marks (owner, 2026-10-27): the red line is "ATTENTION: this event is not
  verified, it comes from an internet search. Date and time can be wrong." and nothing
  more; the "Not stated on the page: start time, price…" list goes, and the time and price
  show wherever the graph has them, as they already did. The mark sits right of the name
  on every card, closed (list rows and the date-rail cards under the map) and open: a bare
  red "!" for a web find (the circled error icon before), the brand's plain green tick for
  a pro account's night. The LAIIVE PRO line under the red one stays.
- [x] 6. Before v0.19.0 (owner, 2026-10-29): a map label reads "dd/mm time artist", not
  "time artist"; the admin console's tab bar moves from the bottom to the top, pinned
  under the header; the card's Calendar button becomes Tickets, the night's `ticket_url`,
  or a grey "link not available" pill without one; the calendar code goes
  (`lib/calendar.ts`, its test, `cards.calendar`). The event form already had its
  ticket link field, so it stays as it is (owner).

- [x] 7. Three asks (owner, 2026-10-31). (a) The chat survives a trip to the menu: the
  conversation is kept in `sessionStorage`, so the menu and a reload keep it and closing
  the tab ends it (owner chose this over memory only and `localStorage`, where a
  "tonight" answer would come back days later). (b) Every card is the map's card: the
  date rail on the left, the time under the name, in list mode too. The list's day
  headers go (owner: the rail already says the day); verified nights still come first
  inside a day. (c) Light map labels: the date and time in the dot's colour, no
  highlighter tag; each family darkened until it reads 4.5:1 on the wash's darkest stop.

- [x] 8. Three asks (owner, 2026-11-06). (a) A welcome chip for London, "concerts in London
      this week". (b) Marseille's chip asks "concerts this weekend", not electronic music: it
      found too little. (c) Dark by default: already so for a new visitor (`lib/theme.ts`,
      the boot script in `index.html`); nothing changed. The map's chat is in `map-mode.md`.

- [x] 9. Steps 7 and 8 on the phone (owner, 2026-11-11: checked on the phone, finished; #263 merged 2026-11-06).

## Decisions
- Live accents: the mark stencil is the supplied `mask-mark.png` (owner's call, 2026-10-07), copied
  to `frontend/public/brand/`. An earlier commit used the knockout favicon because a PNG-blind
  file search hid `mask-mark.png`.
- `*.tsbuildinfo` is ignored in `frontend/.gitignore`; typecheck runs write them.
- Committed as 89b1eb8 on `feat/remove-intro-video` (branched from `cleanup`). Merged in
  PR #129 and released in v0.7.0 (2026-10-08); laiive.com serves the new bundle.
- No empty-state lips and no live headline text: neither exists in the app yet (owner: keep the
  grey LAIIVE). The `text` variant is ready for when one does.
- The header saved icon goes live (owner's call), so it is fuchsia now, not grey.
- Step 6: "the organization menu tabs" meant the admin console (owner, 2026-10-29); /pro/org
  already had its tabs on top. The map label grew from 168 to 208px so the date does not
  eat the artist. The date and time share the family-coloured `<b>`, so in light they sit
  on one highlighter tag. The "source" action still prefers the ticket link, so a night with
  only a ticket link shows it twice; left as it is.
- `<LiveAccent>` wrapper built (owner's call); `liveAccent()` gives the class string for Button.
- 2026-10-21: the wrapper, its `as` prop and its `text` variant went in `repo-cleanup.md` phase 6
  (one caller, no live text yet). `liveAccent()` lives in `Mark.tsx`; the rendered class is unchanged.
- The waiting send stays flat fuchsia at 45%; disabled buttons drop the world (`disabled:bg-none`).
- The hook reads all positions before writing any, and skips unchanged ones.
- Risk to watch: the locked CSS animates two inherited properties on `:root`, which restyles the
  whole page every frame. Fine on a short chat; check on a slow phone with a long thread.
- The chat's grey LAIIVE wordmark stays: it is the empty-chat backdrop, not part of the film.
- `UserMenu` keeps passing `state={{ from }}`: the Account page's back link reads it.
- The promoter walkthrough video on /pro is a different video and stays.
- Branched from `cleanup`, not `develop`: `develop` has no `docs/plans/` yet.
- Sixth look: the sizes are bumped as literals, not through the scale tokens, because the
  cards were drawn in px off the spec (ui-refresh.md); the Bebas display sizes stay. The
  owner's lime line says "shown first and as verified", and it is true per day (owner,
  2026-10-26, "order by source"): `DayGroups` puts the verified nights (`isVerified`, a pro
  submission or a verified claim) at the top of their day, the rest in the retriever's time
  order. Per day in the frontend, not in the retriever's ORDER BY: a list-wide "verified
  first" would split the day groups and let the cap keep a verified night next month over an
  unverified one tonight. The map label lost its `pointer-events: none` (it was there so a
  tap under a label reached the point behind it); the label is part of the point now.
- Attention notice: cyan on the consumer side is a brand-rules exception, taken on the
  owner's word; `brand-rules.md` names it as the one cyan door. The listing's page stays
  reachable as the "source" action under the card. `cards.webClaim` and
  `cards.webSourceFallback` had no reader left and went from the five languages.
- Step 7 (2026-10-31): the chat is the whole conversation under `laiive-chat` in
  `sessionStorage`, written on every change, so a question left mid-answer comes back
  with the part that had arrived and no thumbs. The card's `time` variant, `DayGroups`
  and the `--day-tag-*` tokens are gone; `verifiedFirst` keeps the per-day order and
  now runs over the whole answer, not one page. The light inks are fixed hex
  (`--g-*-ink`), each the neon scaled toward black until 4.5:1 on `#FFCDEA`; the dark
  labels keep the neon. Checked on a dev build at 390 x 844 with a seeded conversation:
  the list's cards have the rail, the light labels compute to the inks with no
  background, dark is unchanged, and a trip to /auth and back keeps the four points.
