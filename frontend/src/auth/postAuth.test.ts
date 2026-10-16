import { afterEach, describe, expect, it, vi } from "vitest";
import {
  clearPostAuth,
  rememberDestination,
  rememberPendingPromoter,
  takeDestination,
  takePendingPromoter,
} from "./postAuth";

afterEach(() => {
  vi.useRealTimers();
});

describe("the round-trip stash", () => {
  it("remembers '/' too, because the callback is never a destination", () => {
    rememberDestination("/");
    expect(takeDestination()).toBe("/");
  });

  it("spends a destination exactly once", () => {
    rememberDestination("/pro");
    expect(takeDestination()).toBe("/pro");
    expect(takeDestination()).toBeNull();
  });
});

describe("the pending promoter", () => {
  it("waits for the address it was typed for", () => {
    rememberPendingPromoter("Promoter@Example.com");
    expect(takePendingPromoter("someone.else@example.com")).toBe(false);
    // Left in place for its owner, not spent by the mismatch above.
    expect(takePendingPromoter("promoter@example.com")).toBe(true);
    expect(takePendingPromoter("promoter@example.com")).toBe(false);
  });

  it("is not cleared by an abandoned round trip", () => {
    // /auth clears the OAuth stash on mount, and waiting for a confirmation
    // mail means sitting on /auth — the intent has to survive that.
    rememberDestination("/pro");
    rememberPendingPromoter("promoter@example.com");

    clearPostAuth();

    expect(takeDestination()).toBeNull();
    expect(takePendingPromoter("promoter@example.com")).toBe(true);
  });

  it("expires rather than ambushing a much later sign-in", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-08-21T10:00:00Z"));
    rememberPendingPromoter("promoter@example.com");

    vi.setSystemTime(new Date("2026-08-22T10:00:01Z"));
    expect(takePendingPromoter("promoter@example.com")).toBe(false);
  });

  it("survives its own TTL until it runs out", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-08-21T10:00:00Z"));
    rememberPendingPromoter("promoter@example.com");

    vi.setSystemTime(new Date("2026-08-21T22:00:00Z"));
    expect(takePendingPromoter("promoter@example.com")).toBe(true);
  });

  it("drops an unreadable stash instead of throwing on every sign-in", () => {
    localStorage.setItem("laiive-pending-promoter", "{not json");
    expect(takePendingPromoter("promoter@example.com")).toBe(false);
    expect(localStorage.getItem("laiive-pending-promoter")).toBeNull();
  });

  it("stashes nothing without an address", () => {
    rememberPendingPromoter("   ");
    expect(localStorage.getItem("laiive-pending-promoter")).toBeNull();
  });
});
