import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeAll, describe, expect, it, vi } from "vitest";
import Chat from "./Chat";
import { translations } from "@/i18n/translations";
import { LanguageProvider } from "@/i18n/useTranslation";

const en = translations.en;

// What the reader has saved, settable per test.
const saved = vi.hoisted(() => ({ uids: [] as string[] }));
vi.mock("@/api/savedEvents", () => ({
  fetchEventsByUid: vi.fn(),
  useSavedUids: () => ({ data: saved.uids }),
  useToggleSaved: () => ({ mutate: vi.fn() }),
}));
vi.mock("@/auth/AuthProvider", () => ({
  useAuth: () => ({ user: null, role: null, signOut: vi.fn() }),
}));
vi.mock("@/api/profile", () => ({ useProfile: () => ({ data: undefined }) }));
vi.mock("@/components/MapView", () => ({ MapView: () => <div data-testid="map" /> }));

function open() {
  return render(
    <MemoryRouter>
      <LanguageProvider>
        <Chat />
      </LanguageProvider>
    </MemoryRouter>,
  );
}

beforeAll(() => {
  Element.prototype.scrollIntoView = () => undefined;
});

/**
 * Pink means "on" in the header (owner, 2026-10-15): the bookmark is pink
 * only once something is saved, map mode only while the map is up, and the
 * account only when signed in. At rest every item is the muted grey.
 */
describe("the header icons", () => {
  it("are grey at rest, the bookmark included", () => {
    saved.uids = [];
    open();
    expect(screen.getByRole("link", { name: en.menu.saved }).className).toContain("text-text-muted");
    expect(screen.getByRole("link", { name: en.menu.saved }).className).not.toContain("text-pink");
    expect(screen.getByRole("button", { name: /map mode/ }).className).toContain("text-text-muted");
    expect(screen.getByRole("link", { name: en.menu.signIn }).className).toContain("text-text-muted");
  });

  it("the bookmark turns pink once something is saved", () => {
    saved.uids = ["e1"];
    open();
    expect(screen.getByRole("link", { name: en.menu.saved }).className).toContain("text-pink");
  });

  it("map mode turns pink while the map is up", async () => {
    saved.uids = [];
    localStorage.removeItem("laiive-view");
    open();
    const toggle = screen.getByRole("button", { name: /map mode/ });
    await userEvent.click(toggle);
    expect(toggle.className).toContain("text-pink");
    await userEvent.click(toggle);
    expect(toggle.className).not.toContain("text-pink");
  });
});
