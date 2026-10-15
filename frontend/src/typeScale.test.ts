import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import config from "../tailwind.config";
import { cssToken } from "./lib/contrast";

/**
 * The scale is data, not logic, so this guards the one value in it that has a
 * behaviour attached: an input below 16px makes iOS zoom the page on focus and
 * never zoom back, which reads as the app breaking rather than as a font size.
 * `base` is what every input uses (brand-rules.md, Type).
 *
 * Three steps read the size tokens in index.css (owner, 2026-10-15), so a
 * `var(--size-body)` is looked up there, in px; the rest of the ladder is rem.
 */
describe("the type scale", () => {
  const sizes = config.theme?.fontSize as Record<string, string>;
  const tokens = readFileSync(resolve("src/index.css"), "utf8");
  const px = (token: string) => {
    const raw = sizes[token] ?? "";
    const named = raw.match(/^var\((--[\w-]+)\)$/)?.[1];
    const value = named ? (cssToken(tokens, named) ?? "") : raw;
    return value.endsWith("px") ? parseFloat(value) : parseFloat(value) * 16;
  };

  it("keeps inputs at or above the 16px iOS zoom floor", () => {
    expect(px("base")).toBeGreaterThanOrEqual(16);
  });

  it("rises monotonically, so a bigger token is never smaller type", () => {
    const order = ["2xs", "xs", "sm", "md", "base", "lg", "xl", "2xl", "3xl", "4xl"];
    const values = order.map(px);
    expect(values).toEqual([...values].sort((a, b) => a - b));
  });
});
