import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import userEvent from "@testing-library/user-event";
import { MapLegend } from "./MapLegend";
import { translations } from "@/i18n/translations";
import { renderWith } from "@/test/renderWith";

const en = translations.en;

describe("MapLegend", () => {
  it("names the families present, in legend order whatever the input order", () => {
    renderWith(<MapLegend families={["folk", "rock"]} />);
    expect(screen.getAllByRole("listitem").map((li) => li.textContent)).toEqual([
      en.map.families.rock,
      en.map.families.folk,
    ]);
  });

  it("renders nothing for an answer with no points", () => {
    const { container } = renderWith(<MapLegend families={[]} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("on a phone is one chip that opens the key on tap", async () => {
    renderWith(<MapLegend families={["jazz", "rock", "folk"]} />);
    const chip = screen.getByRole("button", { name: `${en.map.legend.toLowerCase()} · 3` });
    expect(chip).toHaveAttribute("aria-expanded", "false");
    // jsdom knows no breakpoints: the desk's plate is in the DOM too, so the
    // tap is what adds a second list.
    expect(screen.getAllByRole("list")).toHaveLength(1);
    await userEvent.click(chip);
    expect(chip).toHaveAttribute("aria-expanded", "true");
    expect(screen.getAllByRole("list")).toHaveLength(2);
  });
});
