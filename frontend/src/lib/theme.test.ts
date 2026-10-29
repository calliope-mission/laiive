import { afterEach, describe, expect, it, vi } from "vitest";
import { resolve, setAppearance } from "./theme";

function phone(dark: boolean) {
  vi.stubGlobal("matchMedia", (query: string) => ({
    matches: dark && query.includes("dark"),
    addEventListener: () => {},
  }));
}

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe("appearance", () => {
  it("puts the chosen theme on the page and keeps it", () => {
    setAppearance("light");
    expect(document.documentElement.dataset.theme).toBe("light");
    expect(localStorage.getItem("laiive.appearance")).toBe("light");
    setAppearance("dark");
    expect(document.documentElement.dataset.theme).toBe("dark");
  });

  it("follows the phone on system", () => {
    phone(true);
    expect(resolve("system")).toBe("dark");
    phone(false);
    expect(resolve("system")).toBe("light");
    setAppearance("system");
    expect(document.documentElement.dataset.theme).toBe("light");
  });

  it("reads a browser with no matchMedia as light on system, never throws", () => {
    vi.stubGlobal("matchMedia", undefined);
    expect(resolve("system")).toBe("light");
  });
});
