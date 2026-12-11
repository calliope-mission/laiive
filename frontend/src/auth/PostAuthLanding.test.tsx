import { act, screen } from "@testing-library/react";
import { Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { PostAuthLanding } from "./PostAuthLanding";
import { CALLBACK_PATH, rememberDestination, rememberPendingPromoter } from "./postAuth";
import { renderWith } from "@/test/renderWith";

const mocks = vi.hoisted(() => ({
  auth: {
    user: { id: "user-1", email: "promoter@example.com" } as { id: string; email?: string } | null,
    isLoading: false,
  },
}));

vi.mock("@/components/AuthProvider", () => ({ useAuth: () => mocks.auth }));

beforeEach(() => {
  mocks.auth = { user: { id: "user-1", email: "promoter@example.com" }, isLoading: false };
});

function renderLandingAt(path: string) {
  return renderWith(
    <>
      <PostAuthLanding />
      <Routes>
        <Route path={CALLBACK_PATH} element={<p>waiting room</p>} />
        <Route path="/" element={<p>chat</p>} />
        <Route path="/pro" element={<p>pro area</p>} />
      </Routes>
    </>,
    { route: path },
  );
}

describe("coming back from OAuth", () => {
  it("forwards a promoter sign-up to /pro, where the questions make them one", async () => {
    rememberDestination("/pro");
    renderLandingAt(CALLBACK_PATH);
    expect(await screen.findByText("pro area")).toBeInTheDocument();
  });

  it("forwards an ordinary sign-in to where it was going", async () => {
    rememberDestination("/");
    renderLandingAt(CALLBACK_PATH);
    expect(await screen.findByText("chat")).toBeInTheDocument();
  });

  it("never leaves anyone in the waiting room when the stash was lost", async () => {
    renderLandingAt(CALLBACK_PATH);
    expect(await screen.findByText("chat")).toBeInTheDocument();
  });
});

describe("coming back from a confirmation mail", () => {
  it("spends the intent left for that address and opens /pro", async () => {
    // No round-trip stash at all: the mail was opened in another tab.
    rememberPendingPromoter("promoter@example.com");
    renderLandingAt("/");
    expect(await screen.findByText("pro area")).toBeInTheDocument();
  });

  it("leaves someone else's intent alone", async () => {
    rememberPendingPromoter("other@example.com");
    renderLandingAt("/");
    expect(await screen.findByText("chat")).toBeInTheDocument();
  });
});

describe("before there is a session", () => {
  it("does nothing at all", async () => {
    mocks.auth = { user: null, isLoading: true };
    rememberDestination("/pro");

    renderLandingAt(CALLBACK_PATH);
    await act(async () => {
      await Promise.resolve();
    });

    expect(screen.getByText("waiting room")).toBeInTheDocument();
  });
});
