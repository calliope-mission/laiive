import { useEffect } from "react";

/**
 * Keeps `--vv-top` and `--vv-h` on <html> equal to the part of the page the
 * reader can see, for a shell that is `fixed` to it (owner, 2026-12-25: the
 * map view lost its header). A phone's keyboard does not shrink the page: it
 * covers the bottom of it and pans the rest up, header first. The visual
 * viewport says what is left, so the shell takes that height and follows the
 * pan. Without the API, and while the reader has pinched in, the variables are
 * unset and the shell falls back to 100dvh.
 */
export function useVisibleViewport(): void {
  useEffect(() => {
    const viewport = window.visualViewport;
    if (!viewport) return;
    const root = document.documentElement;
    const clear = () => {
      root.style.removeProperty("--vv-top");
      root.style.removeProperty("--vv-h");
    };
    const apply = () => {
      // Pinched in, the visible part is a fraction of the page on purpose.
      if (viewport.scale > 1.01) return clear();
      root.style.setProperty("--vv-top", `${viewport.offsetTop}px`);
      root.style.setProperty("--vv-h", `${viewport.height}px`);
    };
    apply();
    viewport.addEventListener("resize", apply);
    viewport.addEventListener("scroll", apply);
    return () => {
      viewport.removeEventListener("resize", apply);
      viewport.removeEventListener("scroll", apply);
      clear();
    };
  }, []);
}
