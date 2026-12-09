# Design

The design system as text: the rules of the brand and the interface, and the tokens.

| File | What it is |
|---|---|
| `brand-rules.md` | The rules: what is locked, what each colour means, type, voice, the promoter side |
| `brand-tokens.css` | The brand palette as CSS variables (HSL), under the names `frontend/src/index.css` uses |
| `laiive-theme-tokens.css` | The dark and light themes: the same token names, two sets of values |
| `laiive-ui-spec.md` | The UI refresh: list mode, map mode and the genre palette |

## Where the rest is

- Media (the marks, app icons, the social card ground, mockups, palette sheets): `assets/brand/`. File names there are the contract.
- The icon sprite: `frontend/src/components/icons.svg`, beside `IconSprite.tsx`, which inlines it. It is the one copy.
- Three reference files are over the 500 KB limit and stay on the owner's disk, git-ignored: `laiive_UI_light_theme.html`, `laiive-color-palette.png` and `04-acid-genre-palette.png`. So do the source videos.

## How the app uses the tokens

It does not read these files yet. `frontend/src/index.css` and `frontend/tailwind.config.ts` carry their own copy of the values and name these files in comments. A change here does not change the app until the same value is changed there. Wiring the app to read the token files is a plan of its own.

## Provenance

The mark is the original `laiive1.png` outline, recoloured pixel for pixel, never redrawn. The palette derives from the previous system (`#FF2AA0` unchanged); `#FFD500` and `#FF8C00` were retired, and `#00CFEA` moved to the promoter side. Type moved from Montserrat 700 + IBM Plex Sans to Bebas Neue + DM Sans, both SIL OFL, with IBM Plex Mono for labels.

## To revisit

This folder and `assets/brand/` are a first sort (owner, 2026-12-09). Both are to be gone over again for consistency and simplicity in a later phase. The layout spec still names a top-level `design/` and an `assets/ui/`; `docs/plans/repo-structure.md` records why they do not exist yet.
