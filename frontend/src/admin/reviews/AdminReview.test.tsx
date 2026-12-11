import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { EventsReview, RunsPage, SourcesReview } from "./AdminReview";
import { A } from "@/admin/strings";
import { renderWith } from "@/test/renderWith";

const api = vi.hoisted(() => ({ fetch: vi.fn() }));
vi.mock("@/api/client", () => ({
  apiFetch: api.fetch,
  ApiError: class extends Error {},
}));
vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn() } }));

const ITEM = {
  id: "i1",
  city_profile: "bergamo",
  run_id: "job-1",
  source_id: "instagram.com/bolgia.official",
  platform: "instagram",
  post_id: "DfZuXEsIVlQ",
  source_url: "https://www.instagram.com/p/DfZuXEsIVlQ/",
  image_sha256: "abc",
  image_url: "https://x.supabase.co/storage/v1/object/public/flyers/bergamo/DfZuXEsIVlQ.jpg",
  raw_text: "Sabato 21 Novembre dalle ore 23:30 UBOA @ BOLGIA LAB ROOM",
  extraction: {
    name: { value: "UBOA", confidence: 0.9, origin: "caption" },
    artists: { value: ["KOMATSU SAN"], confidence: 0.9, origin: "poster" },
    start_at: { value: "2026-11-21T23:30:00", confidence: 0.95, origin: "caption+poster" },
    venue: { value: "Bolgia Lab Room", confidence: 0.9, origin: "caption" },
    city: { value: "Osio Sopra", confidence: 0.9, origin: "code" },
    doubts: [],
    poster: { read: true, is_poster: true },
  },
  draft: {
    name: "UBOA",
    artists: ["KOMATSU SAN"],
    start_at: "2026-11-21T23:30:00",
    venue: "Bolgia Lab Room",
    city: "Osio Sopra",
    price_min: 20,
  },
  missing: [],
  dedup: { status: "new" },
  confidence: 0.9,
  status: "pending",
  decisions: {},
  reject_reason: null,
  reviewed_by: null,
  reviewed_at: null,
  written_uid: null,
  created_at: "2026-11-10T10:00:00Z",
};

const RUN = {
  id: "r1",
  city_profile: "bergamo",
  stage: "collect",
  kind: "instagram_posts",
  provider: "apify",
  request: {},
  result: {},
  status: "done",
  units: 12,
  usd: 0.031,
  month_units_after: 12,
  month_usd_after: 0.21,
  results: 12,
  new_sources: 0,
  candidates: 3,
  duplicates: 1,
  error: null,
  started_at: "2026-11-10T09:00:00Z",
  finished_at: "2026-11-10T09:01:00Z",
};

const MONTH = [
  { provider: "apify", runs: 1, units: 12, usd: 0.21, month_used: 0.21, month_cap: 4.5, month_left: 4.29, unit: "usd" },
  { provider: "serpapi", runs: 0, units: 0, usd: 0, month_used: 11, month_cap: 200, month_left: 189, unit: "units" },
];

const SOURCE = {
  domain: "instagram.com/bolgia.official",
  name: "Bolgia",
  kind: "venue",
  town: "Osio Sopra",
  city_profile: "bergamo",
  channels: [{ type: "instagram", handle: "bolgia.official", chosen: true }],
  registry_status: "active",
  added_by: "seed",
  found_by_run: null,
  notes: "",
  last_reviewed_at: null,
  trusted: false,
  updated_at: null,
};

function answer(path: string): unknown {
  if (path.endsWith("/cities")) return { cities: ["bergamo"] };
  if (path.includes("/review/reasons")) return { reasons: ["not_music", "past", "other"] };
  if (path.includes("/review/sources")) return { sources: [SOURCE] };
  if (path.includes("/review/missed")) return { id: "m1", status: "missed" };
  if (path.includes("/review/i1")) return { id: "i1", status: "approved", uid: "ev-1", name: "UBOA" };
  if (path.includes("/review?")) return { items: [ITEM] };
  if (path.includes("/runs")) return { runs: [RUN], month: MONTH };
  return {};
}

beforeEach(() => {
  api.fetch.mockReset();
  api.fetch.mockImplementation(async (path: string) => ({ json: async () => answer(path) }));
});

const events = () => renderWith(<EventsReview />, { route: "/admin/reviews/events" });

function sourceCalls() {
  return api.fetch.mock.calls
    .filter(([path]) => String(path).includes("/review/sources/instagram.com/bolgia.official"))
    .map(([, init]) => JSON.parse(init.body));
}

describe("the events review", () => {
  it("shows one event: its flyer and caption left, each field with its origin right", async () => {
    events();
    const image = await screen.findByRole("img", { name: "the flyer" });
    expect(image.getAttribute("src")).toBe(ITEM.image_url);
    expect(screen.getByText(/Sabato 21 Novembre/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "Open the post" }).getAttribute("href")).toBe(ITEM.source_url);
    expect(screen.getByText(A.reviews.position(1, 1))).toBeTruthy();
    // Every field read shows where it came from and how sure the read was.
    expect(screen.getByText("caption+poster · 95%")).toBeTruthy();
    expect(screen.getByText("90% sure")).toBeTruthy();
    // Description and ticket link always have a row: this post gave neither.
    expect(screen.getAllByText(A.review.notInPost)).toHaveLength(2);
    expect(screen.getByText("20")).toBeTruthy();
    expect(screen.getByRole("link", { name: A.reviews.runs }).getAttribute("href")).toBe("/admin/reviews/runs?city=bergamo");
  });

  it("approve sends the per-field decisions, with a change and a comment typed in", async () => {
    const user = userEvent.setup();
    events();
    await screen.findByRole("img", { name: "the flyer" });
    await user.click(screen.getByRole("button", { name: "venue change" }));
    const input = screen.getByRole("textbox", { name: "venue value" });
    await user.clear(input);
    await user.type(input, "Bolgia, Lab Room");
    await user.click(screen.getByRole("button", { name: "name ok" }));
    await user.click(screen.getByRole("button", { name: "city comment" }));
    await user.type(screen.getByRole("textbox", { name: "city comment" }), "it is Osio Sotto");
    await user.click(screen.getByRole("button", { name: /approve and write/i }));
    await waitFor(() => {
      const call = api.fetch.mock.calls.find(([path]) => String(path).endsWith("/review/i1"));
      expect(call).toBeTruthy();
      const body = JSON.parse(call![1].body);
      expect(body.status).toBe("approved");
      expect(body.decisions.venue).toEqual({ verdict: "changed", value: "Bolgia, Lab Room" });
      expect(body.decisions.name).toEqual({ verdict: "ok" });
      expect(body.decisions.city).toEqual({ verdict: "ok", comment: "it is Osio Sotto" });
    });
  }, 15_000); // 2 s alone, up to 5.1 s inside the full run on this machine

  it("lists the category's events on the left; all asks for every status", async () => {
    const user = userEvent.setup();
    events();
    const entry = await screen.findByRole("button", { name: /UBOA/ });
    expect(entry.getAttribute("aria-current")).toBe("true");
    await user.selectOptions(screen.getByRole("combobox", { name: A.review.status }), "");
    await waitFor(() =>
      expect(api.fetch.mock.calls.some(([path]) => String(path).includes("status=&"))).toBe(true),
    );
  });

  it("reject needs a reason first", async () => {
    const user = userEvent.setup();
    events();
    await screen.findByRole("img", { name: "the flyer" });
    const reject = screen.getByRole("button", { name: "Reject" });
    expect(reject.hasAttribute("disabled")).toBe(true);
    await screen.findByRole("option", { name: "not music" });
    await user.selectOptions(screen.getByRole("combobox", { name: "Reason" }), "not_music");
    await user.click(reject);
    await waitFor(() => {
      const call = api.fetch.mock.calls.find(([path]) => String(path).endsWith("/review/i1"));
      expect(JSON.parse(call![1].body)).toMatchObject({ status: "rejected", reject_reason: "not_music" });
    });
  });

  it("records a missed event", async () => {
    const user = userEvent.setup();
    events();
    await screen.findByRole("img", { name: "the flyer" });
    await user.click(screen.getByRole("button", { name: A.review.missed.heading }));
    await user.type(screen.getByLabelText("Name"), "Secret gig");
    await user.type(screen.getByLabelText("Date (YYYY-MM-DD)"), "2026-11-14");
    await user.type(screen.getByLabelText("Venue"), "Druso");
    await user.click(screen.getByRole("button", { name: /add missed event/i }));
    await waitFor(() => {
      const call = api.fetch.mock.calls.find(([path]) => String(path).includes("/review/missed"));
      expect(JSON.parse(call![1].body)).toMatchObject({ city: "bergamo", name: "Secret gig", date: "2026-11-14", venue: "Druso" });
    });
  });
});

describe("runs and sources", () => {
  it("shows the month per provider and the run rows", async () => {
    renderWith(<RunsPage />, { route: "/admin/reviews/runs?city=bergamo" });
    expect(await screen.findByText("0.21 of 4.5 usd")).toBeTruthy();
    expect(screen.getByText("11 of 200 units")).toBeTruthy();
    expect(screen.getByText("instagram_posts")).toBeTruthy();
    expect(screen.getByText("12 results · 3 candidates · 1 duplicates")).toBeTruthy();
  });

  it("an active source nobody reviewed opens first, its channel a link", async () => {
    const user = userEvent.setup();
    renderWith(<SourcesReview />, { route: "/admin/reviews/sources" });
    expect(await screen.findByRole("heading", { name: "Bolgia" })).toBeTruthy();
    expect(screen.getByText(A.review.sources.neverReviewed)).toBeTruthy();
    expect(screen.getByRole("link", { name: "@bolgia.official" }).getAttribute("href")).toBe(
      "https://www.instagram.com/bolgia.official/",
    );
    await user.click(screen.getByRole("button", { name: A.review.sources.keep }));
    await waitFor(() => expect(sourceCalls().at(-1)).toEqual({ reviewed: true }));
  });

  it("a source's status and trust flag post to the registry, each a review", async () => {
    const user = userEvent.setup();
    renderWith(<SourcesReview />, { route: "/admin/reviews/sources" });
    await user.click(await screen.findByRole("button", { name: "silent" }));
    await waitFor(() => expect(sourceCalls().at(-1)).toEqual({ registry_status: "silent", reviewed: true }));
    await user.click(screen.getByRole("checkbox", { name: A.review.sources.colTrusted }));
    await waitFor(() => expect(sourceCalls().at(-1)).toEqual({ trusted: true, reviewed: true }));
  });
});
