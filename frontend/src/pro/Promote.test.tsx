import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import Promote from "./Promote";
import { translations } from "@/i18n/translations";
import { LanguageProvider } from "@/i18n/useTranslation";

const en = translations.en;

// A visitor: the page is open to everybody. The chat's line that leads here
// is covered in chat/Chat.promote.test.tsx.
vi.mock("@/api/savedEvents", () => ({
  fetchEventsByUid: vi.fn(),
  useSavedUids: () => ({ data: [] }),
  useToggleSaved: () => ({ mutate: vi.fn() }),
}));
vi.mock("@/components/AuthProvider", () => ({
  useAuth: () => ({ user: null, role: null, signOut: vi.fn() }),
}));
vi.mock("@/api/profile", () => ({ useProfile: () => ({ data: undefined }) }));

describe("the how-to page", () => {
  it("shows the three steps, the free pro door and the way back", () => {
    render(
      <MemoryRouter>
        <LanguageProvider>
          <Promote />
        </LanguageProvider>
      </MemoryRouter>,
    );
    for (const words of [
      en.promote.step1,
      en.promote.photo,
      en.promote.audio,
      en.promote.text,
      en.promote.step2,
      en.promote.step3,
    ]) {
      expect(screen.getByText(words)).toBeInTheDocument();
    }
    expect(screen.getByRole("link", { name: en.auth.proCta })).toHaveAttribute(
      "href",
      "/auth?kind=pro",
    );
    expect(screen.getByRole("link", { name: en.notFound.back })).toHaveAttribute("href", "/");
    expect(screen.getByRole("link", { name: en.menu.privacy })).toHaveAttribute("href", "/privacy");
  });
});
