import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeAll, describe, expect, it, vi } from "vitest";
import type { ReactNode } from "react";
import Chat from "./Chat";
import Publish from "./Publish";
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
vi.mock("@/auth/AuthProvider", () => ({
  useAuth: () => ({
    user: auth.role ? { id: "u1", email: "x@example.com" } : null,
    role: auth.role,
    signOut: vi.fn(),
  }),
}));
vi.mock("@/api/profile", () => ({ useProfile: () => ({ data: undefined }) }));

function open(page: ReactNode) {
  return render(
    <MemoryRouter>
      <LanguageProvider>{page}</LanguageProvider>
    </MemoryRouter>,
  );
}

beforeAll(() => {
  // The chat scrolls to its last turn, and jsdom has no scrollIntoView.
  Element.prototype.scrollIntoView = () => undefined;
});

describe("the welcome's promoter line", () => {
  it("sends a visitor to the how-to page", () => {
    auth.role = null;
    open(<Chat />);
    expect(screen.getByText(en.chat.promoteAsk, { exact: false })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: en.chat.promoteCta })).toHaveAttribute(
      "href",
      "/publish",
    );
  });

  it("is not shown to a promoter", () => {
    auth.role = "pro";
    open(<Chat />);
    expect(screen.queryByRole("link", { name: en.chat.promoteCta })).not.toBeInTheDocument();
  });
});

describe("the how-to page", () => {
  it("shows the three steps, the free pro door and the way back", () => {
    auth.role = null;
    open(<Publish />);
    for (const words of [
      en.publish.step1,
      en.publish.photo,
      en.publish.audio,
      en.publish.text,
      en.publish.step2,
      en.publish.step3,
    ]) {
      expect(screen.getByText(words)).toBeInTheDocument();
    }
    expect(screen.getByRole("link", { name: en.auth.proCta })).toHaveAttribute(
      "href",
      "/auth?kind=pro",
    );
    expect(screen.getByRole("link", { name: en.notFound.back })).toHaveAttribute("href", "/");
  });
});
