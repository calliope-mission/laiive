import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";
import { ReviewBox } from "./ReviewBox";
import { A } from "@/admin/strings";

const api = vi.hoisted(() => ({ fetch: vi.fn() }));
vi.mock("@/api/client", () => ({
  apiFetch: api.fetch,
  ApiError: class extends Error {},
}));

const SPANISH = "Debería decir que no tiene eventos de este artista.";
const ENGLISH = "It should say it has no events for this artist.";

function Box({ to }: { to: string }) {
  const [value, setValue] = useState("");
  return <ReviewBox aria-label="note" rows={2} value={value} onChange={setValue} to={to} />;
}

describe("a review box", () => {
  it("offers the set's language when the box is left, and takes it on a click", async () => {
    api.fetch.mockResolvedValue({ json: async () => ({ text: ENGLISH }) });
    render(<Box to="en" />);
    const box = screen.getByLabelText("note");
    fireEvent.change(box, { target: { value: SPANISH } });
    fireEvent.blur(box);
    expect(await screen.findByText(ENGLISH)).toBeInTheDocument();
    expect(api.fetch).toHaveBeenCalledWith("/api/admin/push/translate", expect.objectContaining({ method: "POST" }));
    const [, init] = api.fetch.mock.calls[0] as [string, RequestInit];
    expect(JSON.parse(init.body as string)).toEqual({ text: SPANISH, to: "en" });
    // Nothing moved on its own.
    expect(box).toHaveValue(SPANISH);
    fireEvent.click(screen.getByRole("button", { name: A.reviews.box.use }));
    expect(box).toHaveValue(ENGLISH);
    expect(screen.queryByText(A.reviews.box.use)).not.toBeInTheDocument();
    // Taken: leaving the box again asks nothing.
    fireEvent.blur(box);
    expect(api.fetch).toHaveBeenCalledTimes(1);
  });

  it("asks nothing in the owner's own language", () => {
    render(<Box to="es" />);
    const box = screen.getByLabelText("note");
    fireEvent.change(box, { target: { value: "una nota" } });
    fireEvent.blur(box);
    expect(api.fetch).not.toHaveBeenCalled();
  });

  it("keeps the owner's words when the suggestion fails", async () => {
    api.fetch.mockRejectedValueOnce(new Error("down"));
    render(<Box to="en" />);
    const box = screen.getByLabelText("note");
    fireEvent.change(box, { target: { value: "same words" } });
    fireEvent.blur(box);
    await waitFor(() => expect(api.fetch).toHaveBeenCalledTimes(1));
    expect(screen.queryByRole("button", { name: A.reviews.box.use })).not.toBeInTheDocument();
    expect(box).toHaveValue("same words");
  });

  it("says nothing when the answer is the text itself", async () => {
    api.fetch.mockResolvedValue({ json: async () => ({ text: "Already English." }) });
    render(<Box to="en" />);
    const box = screen.getByLabelText("note");
    fireEvent.change(box, { target: { value: "Already English." } });
    fireEvent.blur(box);
    await waitFor(() => expect(api.fetch).toHaveBeenCalledTimes(1));
    expect(screen.queryByRole("button", { name: A.reviews.box.use })).not.toBeInTheDocument();
  });
});
