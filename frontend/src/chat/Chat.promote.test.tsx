import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import Chat from "./Chat";
import { translations } from "@/i18n/translations";
import { LanguageProvider } from "@/i18n/useTranslation";

const en = translations.en;

// Who is looking, settable per test: the line under the chips is for
// whoever is not a promoter.
const auth = vi.hoisted(() => ({ role: null as "pro" | "admin" | null }));
vi.mock("@/api/savedEvents", () => ({
  fetchEventsByUid: vi.fn(),
  useSavedUids: () => ({ data: [] }),
  useToggleSaved: () => ({ mutate: vi.fn() }),
}));
vi.mock("@/components/AuthProvider", () => ({
  useAuth: () => ({
    user: auth.role ? { id: "u1", email: "x@example.com" } : null,
    role: auth.role,
    signOut: vi.fn(),
  }),
}));
vi.mock("@/api/profile", () => ({ useProfile: () => ({ data: undefined }) }));

function open() {
  return render(
    <MemoryRouter>
      <LanguageProvider>
        <Chat />
      </LanguageProvider>
    </MemoryRouter>,
  );
}

// The page the link opens is covered in pro/Promote.test.tsx.
describe("the welcome's promoter line", () => {
  it("sends a visitor to the how-to page", () => {
    auth.role = null;
    open();
    expect(screen.getByText(en.chat.promoteAsk, { exact: false })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: en.chat.promoteCta })).toHaveAttribute(
      "href",
      "/promote",
    );
  });

  it.each([null, "pro"] as const)("has the privacy page under it, for a promoter too (%s)", (role) => {
    auth.role = role;
    open();
    expect(screen.getByRole("link", { name: en.menu.privacy })).toHaveAttribute("href", "/privacy");
  });

  it("is not shown to a promoter", () => {
    auth.role = "pro";
    open();
    expect(screen.queryByRole("link", { name: en.chat.promoteCta })).not.toBeInTheDocument();
  });
});
