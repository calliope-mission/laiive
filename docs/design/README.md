# Design

The design sources of laiive: the rules of the brand and the interface, the tokens, and the media. They change with the product's direction, not with each piece of work.

| File | What it is |
|---|---|
| `brand.md` | The brand rules: what is locked, what each colour means, type, voice, the promoter side |
| `ux.md` | The interface: list mode, map mode and the genre palette. User flows are added here when they are written |
| `brand-tokens.css` | The brand palette as CSS variables (HSL), under the names `frontend/src/index.css` uses |
| `laiive-theme-tokens.css` | The dark and light themes: the same token names, two sets of values |
| `assets/` | Media: the marks, the app icons, the social card ground, mockups and palette sheets. File names are the contract |

## What is not here

- The icon sprite is `frontend/src/components/icons.svg`, beside `IconSprite.tsx`, which inlines it. It is the one copy, because the build reads nothing from `docs/`.
- Three reference files in `assets/` are over the 500 KB limit and stay on the owner's disk, git-ignored: `laiive_UI_light_theme.html`, `laiive-color-palette.png` and `04-acid-genre-palette.png`. So do the source videos.

## Tokens

The target is one `tokens.json` in the DTCG format (the Design Tokens Community Group's JSON format), read by the app. It is not written yet. Today the two CSS files are the reference, and the app does not read them: `frontend/src/index.css` and `frontend/tailwind.config.ts` carry their own copy of the values. Of the 103 token names in the two files, 65 carry the same value in the app; the others differ or are not there. A change here does not change the app until the same value is changed there. Writing `tokens.json` from the values the app really uses, and wiring the app to it, is a plan of its own.

## Provenance

The mark is the original `laiive1.png` outline, recoloured pixel for pixel, never redrawn. The palette derives from the previous system (`#FF2AA0` unchanged); `#FFD500` and `#FF8C00` were retired, and `#00CFEA` moved to the promoter side. Type moved from Montserrat 700 + IBM Plex Sans to Bebas Neue + DM Sans, both SIL OFL, with IBM Plex Mono for labels.
