import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Button } from "@/components/ui/Button";
import { contrast, cssToken } from "@/lib/contrast";
import { LiveAccent } from "./LiveAccent";

// Read off the disk, not imported: vitest hands a .css import back empty,
// `?raw` or not, and the point is to pin the values the app ships. Relative
// to the package, where vitest runs; under jsdom import.meta.url is not a file.
const tokens = readFileSync(resolve("src/index.css"), "utf8");
const world = readFileSync(resolve("src/styles/live-accents.css"), "utf8");

/**
 * The world is two pinks (owner, 2026-10-15), so every frame of a filled
 * button is a mix of them, and the dark ink on it has to clear 4.5:1 at both
 * ends: a mix of two colours that each pass cannot fail between them.
 */
describe("the live world", () => {
  const pink = cssToken(tokens, "--pink") as string;
  const pinkHi = cssToken(tokens, "--pink-hi") as string;
  const ink = cssToken(tokens, "--ground") as string;

  it("holds dark ink above 4.5:1 at both ends of the gradient", () => {
    expect(contrast(pink, ink)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(pinkHi, ink)).toBeGreaterThanOrEqual(4.5);
  });

  it("paints nothing but the two pinks", () => {
    const [, gradient] = world.split("--live-world:");
    const stops = gradient?.split("animation:")[0] ?? "";
    expect(stops).toContain("--pink-hi");
    expect(stops).not.toMatch(/--live-(base|1|2|core|flat)/);
    expect(stops).not.toMatch(/#[0-9a-f]{6}/i);
  });
});

/**
 * The world only lines up if every hole carries `.live-accent` (the hook finds
 * them by it) and a mask names its stencil. Pinned because a missing class
 * fails silently: the accent just goes flat.
 */
describe("live accents", () => {
  it("cuts a mask from the named stencil", () => {
    const { container } = render(<LiveAccent variant="mask" mask="saved" />);
    expect(container.firstElementChild?.className).toMatch(
      /live-accent .*live-accent--mask.*live-saved/,
    );
  });

  it("is live on the primary button only", () => {
    const { getAllByRole } = render(
      <>
        <Button>go</Button>
        <Button variant="cyan">pro</Button>
      </>,
    );
    const [primary, cyan] = getAllByRole("button");
    expect(primary?.className).toContain("live-accent");
    expect(cyan?.className).not.toContain("live-accent");
  });
});
