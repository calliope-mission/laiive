import { existsSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const page = readFileSync(resolve("index.html"), "utf8");
const faces = readFileSync(resolve("src/styles/fonts.css"), "utf8");

// The privacy page says "no trackers". Until 2027-01-01 the page took its fonts
// from Google, which told Google the address of every visitor.
describe("the page's own files", () => {
  it("loads nothing from another site", () => {
    const loads = [...page.matchAll(/<(?:link|script|img|iframe)\b[^>]*?(?:href|src)="([^"]+)"/gs)];
    expect(loads.length).toBeGreaterThan(5);
    for (const [, address] of loads) expect(address).toMatch(/^\/(?!\/)/);
    expect(faces).not.toMatch(/url\("?(?:https?:)?\/\//);
  });

  it("has every font file it names", () => {
    const named = [page, faces].flatMap((text) => text.match(/\/fonts\/[\w-]+\.woff2/g) ?? []);
    expect(named.length).toBe(14);
    for (const file of named) expect(existsSync(resolve(`public${file}`)), file).toBe(true);
  });
});
