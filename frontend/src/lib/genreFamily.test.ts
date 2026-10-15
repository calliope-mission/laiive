import { describe, expect, it } from "vitest";
import { FAMILY_COLOR, GENRE_FAMILIES, genreFamily } from "./genreFamily";
import { contrast } from "./contrast";


describe("genreFamily", () => {
  it("the first genre the table knows decides", () => {
    expect(genreFamily(["various", "indie-rock"])).toBe("rock");
    expect(genreFamily(["techno", "rock"])).toBe("electronic");
  });

  it("unknown and missing genres are other", () => {
    expect(genreFamily(["comedy"])).toBe("other");
    expect(genreFamily([])).toBe("other");
    expect(genreFamily(undefined)).toBe("other");
  });

  it("every family colour carries dark ink: 4.5:1, the text floor, for a ring's count", () => {
    for (const family of GENRE_FAMILIES) {
      expect(contrast(FAMILY_COLOR[family], "#0C0A0A"), family).toBeGreaterThanOrEqual(4.5);
    }
  });
});
