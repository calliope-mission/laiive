---
status: active
step: launch
next: K3 undone; owner checks the round 2 light on the phone (map roads, promoter palette)
---
# Light mode

Owner, 2026-10-28: settings (the user menu's "settings", `/account`) gets an Appearance
choice, light / system / dark. Spec: `assets/brand/laiive_UI_light_theme.html` (the
"Theme tokens" and "Appearance" boards; the light list and map boards). The picker lives
in settings, not in a sheet over the chat as the mockup draws it.

## Owner's answers (2026-10-28)
- Step `launch`.
- Every surface goes light, the promoter and admin screens too. Their light palette is
  not in the mockup, so I derive it in the same warm style (below); the owner reviews it.
- A new visitor sees dark until they choose (the brand stays dark-first).

## Design
- Same token names, other values: `:root[data-theme="light"]` in `index.css` overrides
  the colour variables. Nothing in the components changes for the surfaces.
- The choice is kept in the browser (`localStorage`), so it works signed out and needs
  no schema. `lib/theme.ts` reads it, resolves "system" through `prefers-color-scheme`,
  sets `data-theme` on `<html>` at boot, and follows the phone when it flips.
- Pink: fills stay `#FF24A4`; pink text (day labels, links, the menu's crossing) uses a
  new `--pink-text`, `#FF4FB2` dark (the mockup's value) and `#C8006E` light.
- Canvas colours (map, genre dots) are hex, so they come in two sets: the mockup's map
  (base `#F1EADF`, water `#D6E0E4`, roads white, labels `#6B5E5E` on a white halo) and its
  inked genre colours (each 4.5:1 on the light map base), with the soft light glow.
- Promoter and admin light (derived): ground `#F7F2EE`, cards and chrome white, elevated
  `#F2ECE7`, border `#E2D8D2`, control `#EEE6E0`, text `#1C1615`, muted `#6E605C`, dim
  `#857671`, cyan `#00788A` (text 4.5:1 on white; its fills carry light ink). Status
  colours darken the same way: review `#00788A`, published `#1E8F52`, attention
  `#9A6500`, rejected and errors `#C81E1E`.

## Steps
- [x] 1. Tokens: the light block, `--pink-text`, the label halo.
- [x] 2. `lib/theme.ts` and the boot call; a check.
- [x] 3. Appearance in `/account`: three cards (light, dark, half and half for system)
      as in the mockup, with its note; en/es/it/ca/fr.
- [x] 4. Map and genre colours by theme.
- [x] 5. Tests, `make check`, PR #241.
- [ ] Later: the owner checks the derived promoter palette and the light map's road
      contrast on the phone (white roads on cream may be as faint as the dark map's
      first greys were).

## Round 2: "A + acid map" (owner, 2026-10-29)
The owner replaced the light look with a new one: `assets/brand/laiive-theme-tokens.css`
(source of truth for values) and five PNG mockups next to it (the PNGs are blocked for
Claude here; the tokens file and the owner's written spec are what it follows).
- Only the colours change. No Appearance sheet: the picker stays in settings. Default stays
  dark. The choice stays in the browser (no profile column).
- Dark must look exactly as before. Where the tokens file's "dark" differs from today (its
  dark map roads `#261D1D`, which the owner had replaced on 2026-10-25 because they were
  invisible; header and search lines), today's values win.
- Light: white ground, chrome and cards; cards and ghost buttons on a 1.5px black edge
  (`--border-w`); a black date rail with a pink day and a white number; pink day tags in the
  list; a black bubble for your messages; the List/Map switch white on a black edge.
- Genre colours: the same neon in both themes, Other black in light. They move from hex in
  JS to CSS variables (`--g-*`, set as `--g` on the element), and the glow recipes move into
  `index.css`, so a theme switch needs no redraw and no hex is left in components.
- Map in light: the acid wash behind see-through land, water `#C6E0FF`, white roads, labels
  `#5E5656` on white; the time on a highlighter tag in the genre colour. MapLibre reads the
  map colours from the CSS variables at repaint.
- Settings order (owner): personal info, organisation and role, language, appearance, each
  without its explaining text.

## Steps, round 2
- [x] 6. Tokens: the light values in `index.css`, the new names with today's dark values.
- [x] 7. Components on the tokens: list and C2 cards, rail, day tags, bubble, switch, the
      expanded card's buttons, chips, picker previews; `theme-color` follows the theme.
- [x] 8. Genre colours and glows as CSS (`--g`), map repaint from CSS variables.
- [x] 9. Settings: the new order, the explaining texts gone.
- [x] 10. Checks at 390 x 844 (computed colours in both themes), tests, `make check`, PR.

## Round 3: K3 "Pink inside" (owner, 2026-11-06)
Colour only, light only; dark stays exactly as it is. The owner's brief holds the role
table (hex values). Its reference files (`assets/brand/laiive-k3-*.png`, `-colors.css`)
are not in the repo, so the wash, the fade under the chips and the point glows keep
today's light recipes with K3 colours.
- Pink page (`#FFF0F7`), white cards on the black edge, dividers `#EDE6EC`.
- Black header and composer bar with white text and icons; the field, the List/Map
  switch and the account menu inside them stay light. Done with two scoping classes
  (`on-dark` on the bars, `on-light` on what sits in them), no layout change.
- Date rail and the open card's date column pink with black text; the open card's
  header block `#FFEEF7`; the List/Map switch's on side pink.
- Example and action chips are black pills with white text (the "secondary button"
  role; the mockups do not draw them).
- Genre chips on `#FFE5F4`, off on a `#E9B8D3` edge; genre dots a black ring, no glow;
  Other `#9A8F9A`. Map wash pink to lavender, water `#D1E2FF`, the label's time black.
- The browser bar follows the black header in both themes.

## Steps, round 3
- [x] 11. Tokens and the two scoping classes in `index.css`; class names where a role
      had no token of its own: the switch's chosen side (`segment-on`), the black chips
      (`action`), the tickets pill's ink (`on-text`), the browser bar (`--bar`). The
      settings preview of light repainted in K3.
- [x] 12. Checked at 390 x 844 (a frame on the dev server, the canned London answer;
      the PNGs cannot be read here): every element's box in list, open card, map and
      street, light and dark, before and after: none moved (261, 306, 114, 174 boxes).
      Light computes the K3 role values; dark is identical value by value. 350 tests,
      typecheck, `make check`.
- [x] 13. Undone (owner, 2026-11-06: "undo last k3 ui changes, go back to previous ui
      version"). PR #272 reverted on develop before any release: the frontend is
      byte for byte the "A + acid map" round 2 again. Round 3 above stays as the record
      of what was tried.

## Decisions (round 3)
- 2026-11-06: the browser bar is `#0B0909` in both themes now: it takes the header's
  colour (light was white). The promoter screens keep their own light palette, so in
  light a promoter's white header sits under a black bar.
- The welcome's example questions and the action chips ("show more", "use my location")
  are drawn nowhere in K3; they take the secondary-button role, black with white text.
- The map label's time is black, so the `--g-*-ink` colours are no longer read by any
  rule (MapView still sets `--g-ink`); left in place, harmless.

## Decisions
- 2026-10-28: step `launch`; everything goes light; dark by default (owner).
- 2026-10-28: pink text in dark is now the mockup's `#FF4FB2` (was `#FF24A4` for links and
  the menu's crossing; day labels already were). The lime price chip and the pink
  Directions button carry the fixed dark ink (`primary-foreground`), not the ground's, so
  they keep dark text in light. Checked on the dev server: light ground, text, header and
  its line, and the promoter cyan fill compute as intended.
- 2026-10-29: merged (#241) and released in v0.18.0.
- 2026-10-29: round 2 checked on a fresh build at 390 x 844 with a canned answer (no live
  backend): dark compared value by value with the code before it, no visible change (the
  browser bar is #0B0909 instead of #0C0A0A; the glows print as color(srgb ...), same
  numbers). Light matches the tokens file on every surface measured, no button carries a
  shadow, the map canvas shows the wash through the land. The owner's dev server on 8081
  keeps an old Tailwind config in memory (it does not reload tailwind.config.ts): restart
  it to see the new classes. Not done (owner: "just change the colour palette"): the
  Appearance sheet, a head script against a flash of dark before light loads, the
  profile column, default "system".
- 2026-10-29: round 2 merged (#245). Owner: commit the tokens file, and set the theme
  before the first paint. `index.html` now carries a small head script that reads the same
  key as `lib/theme.ts` and sets `data-theme` and the browser bar; checked on a build with
  the app's own script blocked (light, dark, system either way, unset: all right).
