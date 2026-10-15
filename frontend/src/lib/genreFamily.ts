/**
 * The map's colour families (docs/plans/map-mode.md): six, and lime for the rest.
 * Presentation only, so it lives here and not in the protocol: a slug outside
 * the table draws lime until it is added, and nothing else is wrong.
 */
export type GenreFamily = "rock" | "electronic" | "urban" | "latin" | "jazz" | "pop" | "other";

// The graph's 64 slugs (agent/scripts/genre_tree.json, 2026-10-13), sorted into
// six families by hand. Formats ("tribute", "party") are not genres any more and
// are not here; "comedy", "experimental" and "various" fall to other on purpose.
const SLUGS: Record<Exclude<GenreFamily, "other">, string[]> = {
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
  electronic: [
    "electronic",
    "electronica",
    "techno",
    "house-progressive-electro",
    "dj",
    "dance",
    "electro-percusion",
  ],
  urban: ["rap", "trap", "rnb", "r-b-pop-new-wave", "funk", "retro-soul", "gospel"],
  latin: [
    "latin",
    "latin-reggaeton",
    "reggaeton",
    "rumba",
    "flamenco",
    "tango",
    "brazilian",
    "reggae",
    "world",
    "punjabi",
    "ukrainian",
  ],
  jazz: ["jazz", "jazz-blues", "blues"],
  pop: [
    "pop",
    "indie-pop",
    "italian-pop",
    "pop-psicodelico",
    "singer-songwriter",
    "acoustic",
    "folk",
    "italian-folk",
    "country",
    "traditional",
    "musical",
  ],
};

const FAMILY_OF = new Map<string, GenreFamily>(
  (Object.keys(SLUGS) as (keyof typeof SLUGS)[]).flatMap((family) =>
    SLUGS[family].map((slug) => [slug, family] as const),
  ),
);

/** The first genre the table knows decides: "various" ahead of "rock" is still rock. */
export function genreFamily(genres: string[] | null | undefined): GenreFamily {
  for (const slug of genres ?? []) {
    const family = FAMILY_OF.get(slug);
    if (family) return family;
  }
  return "other";
}

/** Legend order: the big families first, other last. */
export const GENRE_FAMILIES: GenreFamily[] = [
  "rock",
  "electronic",
  "urban",
  "latin",
  "jazz",
  "pop",
  "other",
];

/**
 * Every colour carries dark ink at 4.5:1, the text floor, because a ring's
 * count sits on it (genreFamily.test.ts checks it). Hex rather than tokens
 * because MapLibre paints a canvas and cannot read CSS variables. No grey: the
 * points glow, and grey does not (owner, 2026-10-15). Tune on the phone, not
 * the monitor.
 */
export const FAMILY_COLOR: Record<GenreFamily, string> = {
  rock: "#FF2AA0", // the brand fuchsia
  electronic: "#A24DFF", // the live world's violet, lifted to read on the ground
  urban: "#FFB100", // amber
  latin: "#2FBF71", // the verified green
  jazz: "#4C8DFF",
  pop: "#F4EDE2", // cream
  other: "#C6F23A", // lime, map only (owner, 2026-10-15): apart from the amber and the green
};
