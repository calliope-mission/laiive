import { useSyncExternalStore } from "react";

/**
 * The reader's appearance: light, dark, or whatever the phone is set to
 * (owner, 2026-10-28; docs/plans/light-mode.md). Kept in this browser only, so
 * it works signed out and needs no schema. Dark until they choose: the brand
 * stays dark-first.
 *
 * index.css carries both palettes under the same names; this sets
 * `data-theme` on <html>, and the phone's browser bar to the ground. The map's
 * canvas re-reads its tokens on `useTheme`.
 */
export type Appearance = "light" | "dark" | "system";
export type Theme = "light" | "dark";

// index.html reads the same key before the first paint; change both together.
const KEY = "laiive.appearance";
const DARK_QUERY = "(prefers-color-scheme: dark)";

function stored(): Appearance {
  try {
    const value = localStorage.getItem(KEY);
    return value === "light" || value === "system" ? value : "dark";
  } catch {
    return "dark";
  }
}

export function phoneIsDark(): boolean {
  return Boolean(window.matchMedia?.(DARK_QUERY).matches);
}

export function resolve(appearance: Appearance): Theme {
  return appearance === "system" ? (phoneIsDark() ? "dark" : "light") : appearance;
}

let appearance: Appearance = stored();
const listeners = new Set<() => void>();

function apply() {
  const root = document.documentElement;
  root.dataset.theme = resolve(appearance);
  // The browser bar takes the header's colour, black in both themes since K3.
  const bar = getComputedStyle(root).getPropertyValue("--bar").trim();
  if (bar) document.querySelector('meta[name="theme-color"]')?.setAttribute("content", bar);
  listeners.forEach((listener) => listener());
}

/** Once, before the first render: the stored choice, then the phone when it flips. */
export function startTheme() {
  apply();
  window.matchMedia?.(DARK_QUERY).addEventListener?.("change", () => {
    if (appearance === "system") apply();
  });
}

export function setAppearance(next: Appearance) {
  appearance = next;
  try {
    localStorage.setItem(KEY, next);
  } catch {
    // Storage refused (a private window): the choice holds for this visit.
  }
  apply();
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

export function useAppearance(): Appearance {
  return useSyncExternalStore(subscribe, () => appearance);
}

export function useTheme(): Theme {
  return useSyncExternalStore(subscribe, () => resolve(appearance));
}
