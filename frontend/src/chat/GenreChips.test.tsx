import { screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import userEvent from "@testing-library/user-event";
import { GenreChips } from "./GenreChips";
import { translations } from "@/i18n/translations";
import { renderWith } from "@/test/renderWith";

const en = translations.en;

describe("GenreChips", () => {
  it("names the families present, in spec order whatever the input order", () => {
    renderWith(<GenreChips families={["folk", "rock"]} hidden={new Set()} onToggle={() => undefined} />);
    expect(screen.getAllByRole("button").map((b) => b.textContent)).toEqual([
      en.map.families.rock,
      en.map.families.folk,
    ]);
  });

  it("renders nothing for an answer with no families", () => {
    const { container } = renderWith(
      <GenreChips families={[]} hidden={new Set()} onToggle={() => undefined} />,
    );
    expect(container).toBeEmptyDOMElement();
  });

  it("a hidden family reads off, dim with a hollow dot, and a tap asks to toggle it", async () => {
    const onToggle = vi.fn();
    renderWith(
      <GenreChips families={["jazz", "rock"]} hidden={new Set(["rock"])} onToggle={onToggle} />,
    );
    const rock = screen.getByRole("button", { name: en.map.families.rock });
    expect(rock).toHaveAttribute("aria-pressed", "false");
    expect(rock.className).toContain("text-text-muted");
    expect((rock.firstElementChild as HTMLElement).className).toContain("border-2");
    const jazz = screen.getByRole("button", { name: en.map.families.jazz });
    expect(jazz).toHaveAttribute("aria-pressed", "true");
    const dot = jazz.firstElementChild as HTMLElement;
    expect(dot.className).toContain("genre-dot");
    expect(dot.style.getPropertyValue("--g")).toBe("var(--g-jazz)");
    await userEvent.click(rock);
    expect(onToggle).toHaveBeenCalledWith("rock");
  });
});
