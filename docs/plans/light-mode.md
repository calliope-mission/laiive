---
status: active
step: launch
next: owner checks the derived promoter palette and the light map on the phone (live in v0.18.0)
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

## Decisions
- 2026-10-28: step `launch`; everything goes light; dark by default (owner).
- 2026-10-28: pink text in dark is now the mockup's `#FF4FB2` (was `#FF24A4` for links and
  the menu's crossing; day labels already were). The lime price chip and the pink
  Directions button carry the fixed dark ink (`primary-foreground`), not the ground's, so
  they keep dark text in light. Checked on the dev server: light ground, text, header and
  its line, and the promoter cyan fill compute as intended.
- 2026-10-29: merged (#241) and released in v0.18.0.
