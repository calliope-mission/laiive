import { describe, expect, it } from "vitest";
import { FAMILY_COLOR, GENRE_FAMILIES, genreFamily, neon } from "./genreFamily";
import { contrast } from "./contrast";

describe("genreFamily", () => {
  it("the first genre the table knows decides", () => {
    expect(genreFamily(["various", "indie-rock"])).toBe("rock");
    expect(genreFamily(["techno", "rock"])).toBe("electronic");
    expect(genreFamily(["pop-punk"])).toBe("rock");
    expect(genreFamily(["funk"])).toBe("jazz");
    expect(genreFamily(["opera"])).toBe("classical");
  });

  it("a genre the table has not seen is placed by its words", () => {
    expect(genreFamily(["drum and bass"])).toBe("electronic");
    expect(genreFamily(["Hip-Hop"])).toBe("hiphop");
    expect(genreFamily(["raï"])).toBe("world");
    expect(genreFamily(["post punk"])).toBe("rock");
    expect(genreFamily(["folk pop rock"])).toBe("folk");
    expect(genreFamily(["Chanson française"])).toBe("folk");
  });

  it("unknown and missing genres are other", () => {
    expect(genreFamily(["comedy"])).toBe("other");
    expect(genreFamily(["experimental"])).toBe("other");
    expect(genreFamily([])).toBe("other");
    expect(genreFamily(undefined)).toBe("other");
  });

  it("every family colour reads on its map base: 4.5:1, the text floor, for the time in a label", () => {
    expect(GENRE_FAMILIES).toHaveLength(8);
    const base = { dark: "#141010", light: "#F1EADF" } as const;
    for (const theme of ["dark", "light"] as const) {
      for (const family of GENRE_FAMILIES) {
        expect(contrast(FAMILY_COLOR[theme][family], base[theme]), `${theme} ${family}`).toBeGreaterThanOrEqual(4.5);
      }
    }
  });

  it("the selected point wears the ring first: cream on dark, near-black on light", () => {
    expect(neon("#FF24A4", "city", true).startsWith("0 0 0 2px #F4EDE1, inset")).toBe(true);
    expect(neon("#FF24A4", "dot")).toBe("0 0 6px 1px #FF24A4");
    expect(neon("#C2006F", "street", true, "light").startsWith("0 0 0 2px #1A1414, inset")).toBe(true);
    expect(neon("#C2006F", "dot", false, "light")).toBe("0 0 0 2px #C2006F26");
  });
});
