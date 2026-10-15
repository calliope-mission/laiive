import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { MapLegend } from "./MapLegend";
import { translations } from "@/i18n/translations";
import { renderWith } from "@/test/renderWith";

const en = translations.en;

describe("MapLegend", () => {
  it("names the families present, in legend order whatever the input order", () => {
    renderWith(<MapLegend families={["pop", "rock"]} />);
    expect(screen.getAllByRole("listitem").map((li) => li.textContent)).toEqual([
      en.map.families.rock,
      en.map.families.pop,
    ]);
  });

  it("renders nothing for an answer with no points", () => {
    const { container } = renderWith(<MapLegend families={[]} />);
    expect(container).toBeEmptyDOMElement();
  });
});
