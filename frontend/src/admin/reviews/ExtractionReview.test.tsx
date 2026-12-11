import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ExtractionReview, fromExpect, parse, toExpect } from "./ExtractionReview";
import { A } from "@/admin/strings";
import type { ExtractionCase } from "@/admin/api/console";
import { renderWith } from "@/test/renderWith";

const api = vi.hoisted(() => ({ fetch: vi.fn() }));
vi.mock("@/api/client", () => ({
  apiFetch: api.fetch,
  ApiError: class extends Error {},
}));
vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn() } }));

const X = A.reviews.extraction;

const TEXT_CASE: ExtractionCase = {
  id: "en-saturday-club-night",
  kind: "text",
  language: "en",
  source: "written for the set, 2026-11-17",
  today: "2026-11-17",
  text: "Saturday 28 November at Druso, Ranica: THE SLOW DRIFT live. Doors 21:30, tickets 12€.",
  media_url: null,
  media_type: null,
  drafts: [
    {
      artists: ["The Slow Drift"],
      venue: "Druso",
      city: "Ranica",
      start_at: "2026-11-28T21:30:00",
      price_min: 12,
      genre: "indie-rock",
    },
  ],
  read_with: { model: "gpt-6-luna", prompt_version: "v1" },
  expect: null,
  note: null,
  labeled_at: null,
  created_at: "2026-11-18T09:00:00Z",
};

const FLYER_CASE: ExtractionCase = {
  id: "it-bolgia-flyer",
  kind: "image",
  language: "it",
  source: "a flyer the owner photographed",
  today: "2026-11-18",
  text: "Poster: Nuvola Nera al Bolgia, venerdì 20 novembre, ore 00:30",
  media_url: "https://x.supabase.co/storage/v1/object/public/extraction/it-bolgia-flyer/flyer.jpg",
  media_type: "image/jpeg",
  drafts: [{ artists: ["Nuvola Nera"], venue: "Bolgia", start_at: "2026-11-20T00:30:00" }],
  read_with: null,
  expect: { count: 1, events: [{ venue: "Bolgia", start_at: "2026-11-21T00:30:00" }] },
  note: "half past midnight is Saturday's",
  labeled_at: "2026-11-18T10:00:00Z",
  created_at: "2026-11-18T09:05:00Z",
};

const json = (body: unknown) => ({ json: async () => body });

function mock(cases: ExtractionCase[]) {
  api.fetch.mockImplementation(async (path: string, init?: RequestInit) => {
    if (path.endsWith("/push/extraction-cases")) return json({ id: "it-flyer", kind: "image", drafts: 1, text: "Poster" });
    if (init?.method === "POST") return { ok: true };
    if (path.endsWith("/console/extraction")) return json({ cases });
    throw new Error(`unexpected ${path}`);
  });
}

describe("the label's shape", () => {
  it("reads a typed value in the set's vocabulary", () => {
    expect(parse("venue", "  Druso ")).toBe("Druso");
    expect(parse("genre", "")).toBeNull();
    expect(parse("address", "any")).toBe("any");
    expect(parse("artists", "Mira Tanaka, The Low Tide Quartet")).toEqual(["Mira Tanaka", "The Low Tide Quartet"]);
    expect(parse("price_min", "12,5")).toBe(12.5);
  });

  it("pins what the pusher read on ok, the typed value on change, nothing when undecided", () => {
    const drafts = TEXT_CASE.drafts;
    const expect_ = toExpect(drafts, { 0: { venue: { verdict: "ok", value: "Druso" }, price_max: { verdict: "changed", value: "" } } }, 1);
    expect(expect_).toEqual({ count: 1, events: [{ venue: "Druso", price_max: null }] });
    // A saved label comes back as decisions: a pinned value the pusher also
    // read (an empty price_max included) is an ok, a different one a change.
    const back = fromExpect(drafts, expect_);
    expect(back[0]!.venue).toEqual({ verdict: "ok", value: "Druso" });
    expect(back[0]!.price_max).toEqual({ verdict: "ok", value: "" });
    expect(back[0]!.genre).toBeUndefined();
    expect(fromExpect(drafts, { events: [{ venue: "Druso, Ranica" }] })[0]!.venue).toEqual({
      verdict: "changed",
      value: "Druso, Ranica",
    });
  });
});

describe("the extraction review", () => {
  it("shows a waiting text case, pins two fields and saves the label", async () => {
    mock([TEXT_CASE, FLYER_CASE]);
    renderWith(<ExtractionReview />, { route: "/admin/reviews/extraction" });
    expect(await screen.findByText(TEXT_CASE.text)).toBeInTheDocument();
    // The flyer case is labelled: not in the waiting set.
    expect(screen.queryByText(FLYER_CASE.text)).not.toBeInTheDocument();
    expect(screen.getByText(A.reviews.position(1, 1))).toBeInTheDocument();
    expect(screen.getByText("Druso")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: `venue ${A.review.ok}` }));
    fireEvent.click(screen.getByRole("button", { name: `price_min ${A.review.change}` }));
    fireEvent.change(screen.getByLabelText("price_min value"), { target: { value: "15" } });
    fireEvent.change(screen.getByLabelText(X.note), { target: { value: "the price is at the door" } });
    fireEvent.click(screen.getByRole("button", { name: X.save }));

    await waitFor(() =>
      expect(api.fetch).toHaveBeenCalledWith("/api/admin/console/extraction/en-saturday-club-night", expect.anything()),
    );
    const [, init] = api.fetch.mock.calls.find(([path]) => String(path).endsWith("/en-saturday-club-night"))!;
    expect(JSON.parse((init as RequestInit).body as string)).toEqual({
      expect: { count: 1, events: [{ venue: "Druso", price_min: 15 }] },
      note: "the price is at the door",
    });
  });

  it("shows a labelled flyer with its image and the label as given", async () => {
    mock([TEXT_CASE, FLYER_CASE]);
    renderWith(<ExtractionReview />, { route: "/admin/reviews/extraction?status=labelled" });
    expect(await screen.findByText(FLYER_CASE.text)).toBeInTheDocument();
    expect(screen.getByRole("img", { name: X.kinds.image })).toHaveAttribute("src", FLYER_CASE.media_url);
    // The saved start_at differs from what the pusher read: it comes back as a change.
    expect(screen.getByLabelText("start_at value")).toHaveValue("2026-11-21T00:30:00");
    expect(screen.getByText(X.was("2026-11-20T00:30:00"))).toBeInTheDocument();
    expect(screen.getByRole("button", { name: `venue ${A.review.ok}` }).getAttribute("aria-pressed")).toBe("true");
    expect(screen.getByLabelText(X.note)).toHaveValue("half past midnight is Saturday's");
  });

  it("adds a flyer from the browser: the file, its language and its source go to the pusher", async () => {
    mock([TEXT_CASE]);
    renderWith(<ExtractionReview />, { route: "/admin/reviews/extraction" });
    await screen.findByText(TEXT_CASE.text);
    const file = new File(["jpeg bytes"], "flyer.jpg", { type: "image/jpeg" });
    fireEvent.change(screen.getByLabelText(X.add.file), { target: { files: [file] } });
    fireEvent.change(screen.getByLabelText(X.add.language), { target: { value: "it" } });
    fireEvent.change(screen.getByLabelText(X.add.source), { target: { value: "a flyer from Druso's window" } });
    // Submitted on the form: a test's DOM has no browser to run the required
    // checks and press the button for us.
    fireEvent.submit(screen.getByLabelText(X.add.source).closest("form")!);

    await waitFor(() => expect(api.fetch).toHaveBeenCalledWith("/api/admin/push/extraction-cases", expect.anything()));
    const [, init] = api.fetch.mock.calls.find(([path]) => path === "/api/admin/push/extraction-cases")!;
    const body = (init as RequestInit).body as FormData;
    expect(body).toBeInstanceOf(FormData);
    expect((body.get("file") as File).name).toBe("flyer.jpg");
    expect(body.get("language")).toBe("it");
    expect(body.get("source")).toBe("a flyer from Druso's window");
    expect(body.get("today")).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  });
});
