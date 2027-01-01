import { screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import Privacy from "./Privacy";
import { privacy } from "@/i18n/privacy";
import { LANGUAGES } from "@/i18n/useTranslation";
import { renderWith } from "@/test/renderWith";

vi.mock("@/api/savedEvents", () => ({ useSavedUids: () => ({ data: [] }) }));
vi.mock("@/components/AuthProvider", () => ({
  useAuth: () => ({ user: null, role: null, signOut: vi.fn() }),
}));
vi.mock("@/api/profile", () => ({ useProfile: () => ({ data: undefined }) }));

beforeEach(() => {
  vi.spyOn(window, "scrollTo").mockImplementation(() => undefined);
});

/** What must be equal in every language: the blocks, the points and the figures in each. */
const figures = (words: string) => words.match(/\d+/g) ?? [];
const names = (words: string) =>
  words.match(
    /hola@laiive\.com|garanteprivacy\.it|Supabase|Neo4j|Fly\.io|Cloudflare|OpenAI|Anthropic|OpenStreetMap|OpenFreeMap|Google|Piensa Solutions/g,
  ) ?? [];
const facts = (words: string) => [...figures(words), ...names(words)].sort();
const shape = (language: (typeof LANGUAGES)[number]) =>
  privacy[language].sections.map(({ body }) =>
    body.map((block) => (typeof block === "string" ? facts(block) : block.map(facts))),
  );

describe("the privacy page", () => {
  it.each(LANGUAGES)("makes the same promises in %s as in English", (language) => {
    expect(shape(language)).toEqual(shape("en"));
  });

  it.each(LANGUAGES)("opens in %s for a reader of that language", (language) => {
    localStorage.setItem("laiive-language", language);
    renderWith(<Privacy />);
    const text = privacy[language];
    expect(screen.getByRole("heading", { level: 1, name: text.title })).toBeInTheDocument();
    expect(screen.getAllByRole("heading", { level: 2 })).toHaveLength(text.sections.length);
    expect(screen.getByText(/2027/)).toBeInTheDocument();
  });

  it("links the mailbox and the authority", () => {
    renderWith(<Privacy />);
    const mail = screen.getAllByRole("link", { name: "hola@laiive.com" });
    for (const link of mail) expect(link).toHaveAttribute("href", "mailto:hola@laiive.com");
    expect(screen.getByRole("link", { name: "garanteprivacy.it" })).toHaveAttribute(
      "href",
      "https://www.garanteprivacy.it",
    );
  });
});
