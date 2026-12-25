import { renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { useVisibleViewport } from "./useVisibleViewport";

/** A stand-in for window.visualViewport, which jsdom has not got. */
class FakeViewport extends EventTarget {
  offsetTop = 0;
  height = 664;
  scale = 1;
}

const root = document.documentElement;
const set = (viewport: FakeViewport | undefined) =>
  Object.defineProperty(window, "visualViewport", { value: viewport, configurable: true });

afterEach(() => set(undefined));

describe("useVisibleViewport", () => {
  it("follows the keyboard: the height that is left, and how far the page was panned", () => {
    const viewport = new FakeViewport();
    set(viewport);
    const { unmount } = renderHook(() => useVisibleViewport());
    expect(root.style.getPropertyValue("--vv-h")).toBe("664px");
    expect(root.style.getPropertyValue("--vv-top")).toBe("0px");

    // The keyboard takes 300px and the browser pans the page up by 120.
    viewport.height = 364;
    viewport.offsetTop = 120;
    viewport.dispatchEvent(new Event("resize"));
    expect(root.style.getPropertyValue("--vv-h")).toBe("364px");
    expect(root.style.getPropertyValue("--vv-top")).toBe("120px");

    // Leaving the chat gives the page back to the other screens.
    unmount();
    expect(root.style.getPropertyValue("--vv-h")).toBe("");
    expect(root.style.getPropertyValue("--vv-top")).toBe("");
  });

  it("lets go while the reader has pinched in", () => {
    const viewport = new FakeViewport();
    set(viewport);
    renderHook(() => useVisibleViewport());
    viewport.scale = 2;
    viewport.height = 332;
    viewport.dispatchEvent(new Event("resize"));
    expect(root.style.getPropertyValue("--vv-h")).toBe("");
  });

  it("does nothing where the browser has no visual viewport", () => {
    renderHook(() => useVisibleViewport());
    expect(root.style.getPropertyValue("--vv-h")).toBe("");
  });
});
