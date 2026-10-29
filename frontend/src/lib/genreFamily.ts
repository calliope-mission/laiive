import type { Theme } from "@/lib/theme";
/**
 * The acid genre palette (design/laiive-ui/laiive-ui-spec.md §2): eight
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
 * Hex rather than tokens because MapLibre paints a canvas and cannot read CSS
 * variables. Neon on dark, inked on light (assets/brand/laiive_UI_light_theme.html):
 * every colour is >= 4.5:1 on its own map base, so the coloured time in a
 * label stays readable (genreFamily.test.ts checks both).
 */
export const FAMILY_COLOR: Record<Theme, Record<GenreFamily, string>> = {
  dark: {
    electronic: "#C8F23A", // lime
    hiphop: "#FF24A4", // the brand pink
    rock: "#FF5A1F",
    world: "#FFC21A",
    jazz: "#1FE5FF",
    folk: "#B266FF",
    classical: "#5C8AFF",
    other: "#F4EDE1", // cream
  },
  light: {
    electronic: "#4C7300",
    hiphop: "#C2006F",
    rock: "#C13300",
    world: "#8F5E00",
    jazz: "#00708A",
    folk: "#8A3FE0",
    classical: "#2F5FE0",
    other: "#4A3F3F",
  },
};

/**
 * The neon around a point (§2) as a box-shadow: `street` is the 14px point,
 * `city` the 9px one, `dot` the 8px dot in a card or chip. `selected` prepends
 * the ring, cream on dark and near-black on light. On light the neon becomes a
 * soft tinted halo.
 */
export function neon(
  hex: string,
  size: "street" | "city" | "dot",
  selected = false,
  theme: Theme = "dark",
): string {
  const glow =
    theme === "light"
      ? size === "dot"
        ? `0 0 0 2px ${hex}26`
        : `inset 0 0 0 1.5px rgba(255,255,255,.85), 0 0 0 3px ${hex}2E, 0 0 10px 3px ${hex}59`
      : size === "street"
        ? `inset 0 0 3px 1px rgba(255,255,255,.75), 0 0 5px 2px ${hex}, 0 0 16px 5px ${hex}B3, 0 0 34px 10px ${hex}4D`
        : size === "city"
          ? `inset 0 0 2px 1px rgba(255,255,255,.7), 0 0 4px 1px ${hex}, 0 0 12px 4px ${hex}99, 0 0 24px 7px ${hex}40`
          : `0 0 6px 1px ${hex}`;
  return selected ? `0 0 0 2px ${theme === "light" ? "#1A1414" : "#F4EDE1"}, ${glow}` : glow;
}
