/**
 * The acid genre palette (docs/specs/design/laiive-ui-spec.md §2): eight
 * families, each a neon colour for map points, card dots and genre chips.
 * Presentation only, so it lives here and not in the protocol: a genre the
 * table does not know falls to "other" until it is added, and nothing else is
 * wrong.
 */
export type GenreFamily =
  | "electronic"
  | "hiphop"
  | "rock"
  | "world"
  | "jazz"
  | "folk"
  | "classical"
  | "other";

/** Spec order: the chips and the legend read it. */
export const GENRE_FAMILIES: GenreFamily[] = [
  "electronic",
  "hiphop",
  "rock",
  "world",
  "jazz",
  "folk",
  "classical",
  "other",
];

// The graph's 64 slugs (agent/scripts/genre_tree.json, 2026-10-13) sorted by
// hand into the spec's families. Formats ("tribute", "party", "workshop") are
// not genres; "comedy", "experimental" and "various" fall to other on purpose.
const SLUGS: Record<Exclude<GenreFamily, "other">, string[]> = {
  electronic: [
    "electronic",
    "electronica",
    "techno",
    "house-progressive-electro",
    "dj",
    "dance",
    "electro-percusion",
  ],
  hiphop: ["rap", "trap", "rnb", "r-b-pop-new-wave"],
  rock: [
    "rock",
    "alternative-rock",
    "hard-rock",
    "indie",
    "indie-rock",
    "pop-rock",
    "post-rock",
    "progressive-rock",
    "punk-rock",
    "pop-punk",
    "folk-punk",
    "garage-blues-surf-rock-n-roll",
  ],
  world: [
    "world",
    "latin",
    "latin-reggaeton",
    "reggaeton",
    "rumba",
    "flamenco",
    "tango",
    "brazilian",
    "reggae",
    "punjabi",
    "ukrainian",
    "traditional",
    "rai",
    "raï",
  ],
  jazz: ["jazz", "jazz-blues", "blues", "funk", "retro-soul", "gospel"],
  folk: [
    "folk",
    "italian-folk",
    "folk-pop-rock", // the spec's own example: folk & pop, not rock
    "chanson",
    "pop",
    "indie-pop",
    "italian-pop",
    "pop-psicodelico",
    "singer-songwriter",
    "acoustic",
    "country",
    "musical",
  ],
  classical: ["classical", "opera", "baroque", "choral", "orchestral"],
};

const FAMILY_OF = new Map<string, GenreFamily>(
  (Object.keys(SLUGS) as (keyof typeof SLUGS)[]).flatMap((family) =>
    SLUGS[family].map((slug) => [slug, family] as const),
  ),
);

// A genre the table has never seen ("drum and bass", "raï"): the first word
// that places it. Punk and metal before pop, so "pop-punk" is rock; "oi" is
// whole-word, since it sits inside "choir" and "noise".
const WORDS: [RegExp, GenreFamily][] = [
  [/classic|opera|baroque|choral|orchestr|symphon|chamber/, "classical"],
  [/electro|techno|house|drum-and-bass|dnb|\bdj\b|dance|trance|ambient|synth/, "electronic"],
  [/rap\b|hip-?hop|r-?&?-?b\b|rnb|urban|trap/, "hiphop"],
  [/rock|punk|\boi\b|metal|garage|grunge|hardcore/, "rock"],
  [/world|latin|trad|reggae|cumbia|salsa|afro|balkan/, "world"],
  [/jazz|blues|soul|funk|gospel|swing/, "jazz"],
  [/folk|pop|chanson|songwriter|acoustic|country|indie/, "folk"],
];

/** "Drum and Bass" → "drum-and-bass": the shape the slug table and the words read. */
const slugOf = (genre: string) => genre.trim().toLowerCase().replace(/[\s_]+/g, "-");

/**
 * The first genre that places the event decides: "various" ahead of "rock" is
 * still rock. The table first, then a word match, then other.
 */
export function genreFamily(genres: string[] | null | undefined): GenreFamily {
  for (const genre of genres ?? []) {
    const slug = slugOf(genre);
    const known = FAMILY_OF.get(slug);
    if (known) return known;
    const word = WORDS.find(([re]) => re.test(slug));
    if (word) return word[1];
  }
  return "other";
}

/**
 * A family's colour as its CSS variable (`--g-*` in index.css, from
 * docs/specs/design/laiive-theme-tokens.css): the same neon in both themes, Other
 * cream on dark and black on light. Set as `--g` on a map point, a dot or a
 * chip; index.css draws the glow for the theme.
 */
export const familyColor = (family: GenreFamily) => `var(--g-${family})`;
