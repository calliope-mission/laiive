import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { GENRE_FAMILIES, familyColor, genreFamily } from "./genreFamily";
import { contrast, cssToken } from "@/test/contrast";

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

  // The colours live in index.css; read off the disk as Mark.test.tsx does.
  const [dark = "", light = ""] = readFileSync(resolve("src/index.css"), "utf8").split(':root[data-theme="light"] {');
  const hex = (block: string, family: string) => cssToken(block, `--g-${family}`) ?? "";

  it("dark: every family colour reads as text on the map base, 4.5:1, for the time in a label", () => {
    expect(GENRE_FAMILIES).toHaveLength(8);
    for (const family of GENRE_FAMILIES) {
      expect(contrast(hex(dark, family), "#141010"), family).toBeGreaterThanOrEqual(4.5);
    }
  });

  it("light: a label's date and time are the dot's colour, darkened to 4.5:1 on every stop of the wash", () => {
    const ground = (cssToken(light, "--map-wash") ?? "").match(/#[0-9A-F]{6}/gi) ?? [];
    expect(ground).toHaveLength(4);
    for (const family of GENRE_FAMILIES) {
      const ink = cssToken(light, `--g-${family}-ink`) ?? "";
      for (const stop of ground) {
        expect(contrast(ink, stop), `${family} on ${stop}`).toBeGreaterThanOrEqual(4.5);
      }
    }
    for (const family of GENRE_FAMILIES.filter((f) => f !== "other")) {
      expect(hex(light, family), `${family} is the same neon in light`).toBe("");
    }
  });

  it("a family is its CSS variable", () => {
    expect(familyColor("jazz")).toBe("var(--g-jazz)");
  });
});
