import { render, screen } from "@testing-library/react";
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
vi.mock("@/components/AuthProvider", () => ({
  useAuth: () => ({ user: null, role: null, signOut: vi.fn() }),
}));
vi.mock("@/api/profile", () => ({ useProfile: () => ({ data: undefined }) }));
vi.mock("@/chat/MapView", () => ({ MapView: () => <div data-testid="map" /> }));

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
 * only once something is saved and the account only when signed in. At rest
 * every item is the muted grey. The map toggle left the header for the
 * List/Map switch (spec §4, 2026-10-24; Chat.map.test covers it).
 */
describe("the header icons", () => {
  it("are grey at rest, the bookmark included", () => {
    saved.uids = [];
    open();
    expect(screen.getByRole("link", { name: en.menu.saved }).className).toContain("text-text-muted");
    expect(screen.getByRole("link", { name: en.menu.saved }).className).not.toContain("text-pink");
    expect(screen.getByRole("link", { name: en.menu.signIn }).className).toContain("text-text-muted");
  });

  it("the bookmark turns pink once something is saved", () => {
    saved.uids = ["e1"];
    open();
    expect(screen.getByRole("link", { name: en.menu.saved }).className).toContain("text-pink");
  });
});
