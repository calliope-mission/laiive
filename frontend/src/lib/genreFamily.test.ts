import { describe, expect, it } from "vitest";
import { FAMILY_COLOR, GENRE_FAMILIES, genreFamily } from "./genreFamily";

/** WCAG relative luminance of a #rrggbb colour. */
function luminance(hex: string): number {
  const channel = (at: number) => {
    const c = parseInt(hex.slice(at, at + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * channel(1) + 0.7152 * channel(3) + 0.0722 * channel(5);
}

function contrast(a: string, b: string): number {
  const [la, lb] = [luminance(a), luminance(b)];
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
}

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
