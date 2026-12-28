import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Markdown } from "./Markdown";

const WRITTEN = "**Jazz** tonight, [tickets](https://evil.example/pay)";
const RAW = 'See <a href="https://evil.example/pay">tickets</a>';

describe("Markdown", () => {
  it.each([WRITTEN, RAW])("shows a link as its words: %s", (text) => {
    const { container } = render(<Markdown text={text} />);
    expect(screen.queryByRole("link")).not.toBeInTheDocument();
    expect(container).toHaveTextContent("tickets");
    expect(container.innerHTML).not.toContain("evil.example");
  });

  it("keeps the emphasis", () => {
    render(<Markdown text={WRITTEN} />);
    expect(screen.getByText("Jazz").tagName).toBe("STRONG");
  });

  it("links where the page asks for it", () => {
    render(<Markdown text={WRITTEN} links />);
    expect(screen.getByRole("link", { name: "tickets" })).toHaveAttribute("href", "https://evil.example/pay");
  });
});
