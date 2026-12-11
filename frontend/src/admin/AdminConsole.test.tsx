import { fireEvent, screen, waitFor } from "@testing-library/react";
import { Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, onTestFinished, vi } from "vitest";
import { AiTab } from "@/admin/tabs/AiTab";
import { AnswersReview } from "@/admin/reviews/AnswersReview";
import { details, experiments } from "@/admin/tabs/experiments.fixtures";
import { ExperimentsTab } from "@/admin/tabs/ExperimentsTab";
import { ai, product } from "@/admin/tabs/metrics.fixtures";
import { ProductTab } from "@/admin/tabs/ProductTab";
import { ProblemsTab } from "@/admin/tabs/ProblemsTab";
import { ReviewsTab } from "@/admin/reviews/ReviewsTab";
import { A } from "./strings";
import { UsageTab } from "@/admin/tabs/UsageTab";
import type { Homework, Problems, Usage } from "@/admin/api/console";
import AdminConsole from "@/admin/AdminConsole";
import { renderWith } from "@/test/renderWith";

const api = vi.hoisted(() => ({ fetch: vi.fn() }));
vi.mock("@/api/client", () => ({
  apiFetch: api.fetch,
  ApiError: class extends Error {},
}));

const USAGE: Usage = {
  window_days: 30,
  users: {
    total: 12,
    by_role: { user: 10, pro: 1, admin: 1 },
    new_in_window: 3,
    new_by_week: [{ week: "2026-10-19", n: 3 }],
    active_7d: 2,
    active_30d: 5,
    active_window: 5,
  },
  pros: [{ email: "pro@x", since: "2026-10-01T00:00:00Z", orgs: "Bar X", published: 4 }],
  interactions: {
    chat_turns: 40,
    anon_turns: 30,
    pro_chat_turns: 6,
    publishes: 4,
    thumbs_up: 2,
    thumbs_down: 5,
    saved_events: 1,
    by_day: [{ day: "2026-10-27", anon: 3, signed: 2, pro_chat: 1 }],
  },
  top_users: [{ email: "fan@x", role: "user", turns: 9, last_seen: "2026-10-27T20:00:00Z" }],
  time_spent: { users: 3, sessions: 7, median_minutes: 4.5, median_turns: 3, total_hours: 1.2 },
  publishers: [{ email: "pro@x", created: 3, refused: 1, last: "2026-10-26T10:00:00Z" }],
  locations: [
    { city: "Bergamo", turns: 8, empty: 6 },
    { city: "Girona", turns: 4, empty: 0 },
  ],
  missed: [{ kind: "artist", value: "Foo", asks: 3 }],
  returning: [
    { week: "2026-10-19", active: 4, returned: 2 },
    { week: "2026-10-26", active: 3, returned: 0 },
  ],
  funnel: { anon_turns: 30, signups: 3, signups_who_chatted: 2, new_pros: 1, publishers: 1 },
  tavily_month: 20,
  costs: {
    by_day: [{ day: "2026-10-27", project: "prod-laiive-retriever", cost: 0.4 }],
    month: 0.4,
    updated_at: "2026-10-28T08:00:00Z",
  },
  graph: {
    events: 1056,
    upcoming: 484,
    venues: 331,
    artists: 904,
    start_time_known_pct: 73,
    price_known_pct: 26,
    by_source: [{ source: "admin_search", n: 1033 }],
    added_by_week: [{ week: "2026-10-19", n: 12 }],
    upcoming_by_city: [
      { city: "Girona", n: 52 },
      { city: "Marseille", n: 288 },
    ],
  },
};

const PROBLEMS: Problems = {
  window_days: 30,
  turns: 40,
  http: [{ status: 503, route: "/api/chat/stream", n: 2, last: "2026-10-28T07:00:00Z" }],
  http_5xx_24h: 2,
  errors: [],
  downs: [
    {
      request_id: "r1",
      created_at: "2026-10-27T21:00:00Z",
      reason: "there is jazz there",
      question: "jazz in Bergamo",
      answer: "Nothing found",
      row_count: 0,
      role: "anon",
      labeled: false,
    },
  ],
  downs_7d: 1,
  empty: { searches: 10, empty: 6, by_city: [{ city: "Bergamo", n: 6 }], recent: [] },
  latency: { p50: 2000, p95: 6000, max: 9000 },
  slow: [],
  publishes_failed: [],
  publishes_failed_24h: 0,
  sweeps_failed: [],
  telemetry: { last_log: "2026-10-28T07:00:00Z", last_eval_record: "2026-10-28T07:00:00Z" },
  health: {
    retriever: { status: 503, body: { checks: { api: "ok", neo4j: "error", openai: "ok" } } },
    pusher: { status: 200, body: { checks: { api: "ok" } } },
  },
};

const HOMEWORK: Homework = {
  counts: { to_label: 3, labeled: 4, labeled_7d: 1, sweeps_waiting: 0 },
  queue: [
    {
      request_id: "r1",
      created_at: "2026-10-27T21:00:00Z",
      kind: "down",
      reason: "there is jazz there",
      role: "anon",
      messages: [{ role: "user", content: "jazz in Bergamo" }],
      answer: "Nothing found",
      row_count: 0,
      query_type: "event_search",
      errors: null,
      asked: { language: "en", queries: [{ city: "Bergamo", genre: "jazz" }] },
    },
    {
      request_id: "r3",
      created_at: "2026-10-25T21:00:00Z",
      kind: "down",
      reason: "wrong day",
      role: "user",
      messages: [{ role: "user", content: "blues tomorrow" }],
      answer: "Blues at Druso tonight",
      row_count: 1,
      query_type: "event_search",
      errors: null,
      asked: null,
    },
    {
      request_id: "r2",
      created_at: "2026-10-26T21:00:00Z",
      kind: "empty",
      reason: null,
      role: "user",
      messages: [{ role: "user", content: "rock in Salt" }],
      answer: "Nothing found",
      row_count: 0,
      query_type: "event_search",
      errors: null,
      asked: null,
    },
  ],
};

const json = (body: unknown) => ({ json: async () => body });
const T = A.console.experiments;

function console_(route: string) {
  return renderWith(
    <Routes>
      <Route path="/admin" element={<AdminConsole />}>
        <Route path="usage" element={<UsageTab />} />
        <Route path="ai" element={<AiTab />} />
        <Route path="experiments" element={<ExperimentsTab />} />
        <Route path="product" element={<ProductTab />} />
        <Route path="problems" element={<ProblemsTab />} />
        <Route path="reviews" element={<ReviewsTab />} />
        <Route path="reviews/answers/:kind" element={<AnswersReview />} />
      </Route>
    </Routes>,
    { route },
  );
}

beforeEach(() => {
  api.fetch.mockImplementation(async (path: string, init?: RequestInit) => {
    if (init?.method === "POST") return { ok: true };
    if (path.includes("/usage")) return json(USAGE);
    if (path.includes("/problems")) return json(PROBLEMS);
    if (path.includes("/homework")) return json(HOMEWORK);
    if (path.includes("/extraction")) return json({ cases: [] });
    if (path.includes("/console/ai")) return json(ai());
    if (path.includes("/console/product")) return json(product());
    const one = path.match(/\/console\/experiments\/(\w+)$/);
    if (one) return json(details().find((d) => d.id === one[1]));
    if (path.includes("/console/experiments")) return json(experiments());
    throw new Error(`unexpected ${path}`);
  });
});

describe("admin console", () => {
  it("usage shows the headline numbers and flags a city asked for with too little", async () => {
    console_("/admin/usage?days=7");
    expect((await screen.findAllByText("484")).length).toBeGreaterThan(0);
    expect(api.fetch).toHaveBeenCalledWith("/api/admin/console/usage?days=7");
    // Bergamo: 8 asks, 6 empty, nothing upcoming in the graph.
    expect(screen.getByText(/cities asked for with too little: Bergamo/)).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: A.console.tabs.problems })).toHaveLength(1);
  });

  it("has seven tabs, the metric tabs after Usage", async () => {
    console_("/admin/usage");
    await screen.findAllByText("484");
    const names = [
      A.console.tabs.usage,
      A.console.tabs.ai,
      A.console.tabs.experiments,
      A.console.tabs.product,
      A.console.tabs.problems,
    ];
    for (const name of names) {
      expect(screen.getByRole("link", { name })).toBeInTheDocument();
    }
    expect(screen.getByRole("link", { name: A.console.tabs.ai }).getAttribute("href")).toBe("/admin/ai");
  });

  it("ai shows accuracy from the eval runs and lists what is not measured", async () => {
    // The fixture's evals ran on 2026-10-28; past 14 days the tab calls them stale.
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date("2026-10-29T12:00:00Z"));
    onTestFinished(() => {
      vi.useRealTimers();
    });
    console_("/admin/ai?days=30");
    expect(await screen.findByText(A.console.ai.improveNone)).toBeInTheDocument();
    expect(api.fetch).toHaveBeenCalledWith("/api/admin/console/ai?days=30");
    // 30 of 40 searches found events.
    expect(screen.getAllByText("75%").length).toBeGreaterThan(0);
    // 32 passes over 33 judged cases (the classifier's known gap counts against).
    expect(screen.getAllByText("97%").length).toBeGreaterThan(0);
    expect(screen.getByText("Multimodal extraction F1")).toBeInTheDocument();
    // A missing metric is a dash, never a number.
    expect(screen.getAllByText("—").length).toBeGreaterThan(5);
  });

  it("experiments draws each suite over time and compares two runs", async () => {
    console_("/admin/experiments?days=30");
    expect(api.fetch).toHaveBeenCalledWith("/api/admin/console/experiments?days=30");
    // The end-to-end suite first: three setups, the repeats in one column.
    expect(
      await screen.findByRole("img", { name: "turns: 11-07 85%; 11-08 100% MC; 11-10 90% PC" }),
    ).toBeInTheDocument();
    expect(screen.getByText(T.spent("$0.05", "60 s"))).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "classifier" }));
    expect(screen.getByRole("img", { name: /^classifier: 11-07 83%; 11-08 86% C;/ })).toBeInTheDocument();
    expect(screen.getAllByText(T.rebuilt)).toHaveLength(3);

    expect(screen.getAllByText(T.pickTwo).length).toBeGreaterThan(0);
    fireEvent.click(screen.getByRole("button", { name: `${T.compare} 20261110T123453Z` }));
    fireEvent.click(screen.getByRole("button", { name: `${T.compare} 20261108T200522Z` }));
    // Older first, whatever the order they were picked in.
    expect(await screen.findByText("roles.classifier.prompt_sha256")).toBeInTheDocument();
    expect(api.fetch).toHaveBeenCalledWith("/api/admin/console/experiments/20261108T200522Z");
    expect(screen.getByText("bbb2222 → ccc3333")).toBeInTheDocument();
    expect(screen.getByText(`${T.broke}: a`)).toBeInTheDocument();
    expect(screen.getByText(`${T.fixed}: b`)).toBeInTheDocument();
  });

  it("the model bench lives on inside the experiments tab", async () => {
    console_("/admin/experiments?days=30");
    // The classifier role opens first: one run, no baseline.
    expect(await screen.findByText(A.console.bench.noBaseline)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: A.console.bench.roles.composer }));
    expect(await screen.findByText(A.console.bench.partial(1))).toBeInTheDocument();
    // Cheap at 83% is 17 points under: the suggestion stays on the baseline.
    expect(screen.getByText("the baseline is already the cheapest")).toBeInTheDocument();
    expect(screen.getByText("−16.7 pts")).toBeInTheDocument();
    expect(screen.getByText("×0.067")).toBeInTheDocument();
    expect(screen.getAllByText("front")).toHaveLength(2);
    expect(screen.getByRole("img", { name: /Quality vs cost: Cheap 83% at \$0.002/ })).toBeInTheDocument();
    expect(screen.getByText("answer_quality/c")).toBeInTheDocument();
    expect(screen.getByText("✓✓ → ✓✗")).toBeInTheDocument();
  });

  it("product shows growth, cohorts and supply by genre family", async () => {
    console_("/admin/product?days=30");
    expect(await screen.findByText(A.console.product.improveNone)).toBeInTheDocument();
    expect(api.fetch).toHaveBeenCalledWith("/api/admin/console/product?days=30");
    expect(screen.getAllByText("484").length).toBeGreaterThan(0);
    // The mature cohort: 2 of 5 back within a week; the young one reads a dash.
    expect(screen.getByText("2026-10-12")).toBeInTheDocument();
    expect(screen.getAllByText("40%").length).toBeGreaterThan(0);
    // techno is the electronic family; a night with no genre says so.
    expect(screen.getByText("electronic")).toBeInTheDocument();
    expect(screen.getByText("no genre")).toBeInTheDocument();
  });

  it("problems puts the paused graph and the server errors on top", async () => {
    console_("/admin/problems");
    expect(await screen.findByText("Retriever is degraded: neo4j failing.")).toBeInTheDocument();
    expect(screen.getByText("2 server errors (5xx) in the last 24 hours.")).toBeInTheDocument();
    expect(screen.getByText("60% of searches found nothing (6 of 10).")).toBeInTheDocument();
  });

  it("reviews lists each set with its service, how many wait and the newest", async () => {
    console_("/admin/reviews");
    expect(await screen.findByText(A.reviews.labeled(1, 4))).toBeInTheDocument();
    const downs = screen.getByRole("link", { name: A.reviews.sets.down });
    expect(downs.getAttribute("href")).toBe("/admin/reviews/answers/down");
    const row = downs.closest("tr")!;
    expect(row.textContent).toContain(A.reviews.services.retriever);
    expect(row.textContent).toContain("2");
    expect(row.textContent).toContain("27 Oct");
    // The search service is not reachable here: its sets say so, they do not fail.
    const events = screen.getByRole("link", { name: A.reviews.sets.events("—") });
    await waitFor(() => expect(events.closest("tr")!.textContent).toContain(A.reviews.localOnly));
    // The sidebar counts what waits: two thumbs down and one empty answer.
    expect(screen.getByRole("link", { name: `${A.console.tabs.reviews} 3` })).toBeInTheDocument();
  });

  it("a thumbs-down review moves to the next item and back", async () => {
    console_("/admin/reviews/answers/down");
    expect(await screen.findByText("“there is jazz there”")).toBeInTheDocument();
    expect(screen.getByText(A.reviews.position(1, 2))).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: A.reviews.next }));
    expect(await screen.findByText("“wrong day”")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: A.reviews.next })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: A.reviews.previous }));
    expect(await screen.findByText("“there is jazz there”")).toBeInTheDocument();
  });

  it("a thumbs-down review lists every entry on the left, a click opens one", async () => {
    console_("/admin/reviews/answers/down");
    const first = await screen.findByRole("button", { name: /jazz in Bergamo/ });
    expect(first.getAttribute("aria-current")).toBe("true");
    fireEvent.click(screen.getByRole("button", { name: /blues tomorrow/ }));
    expect(await screen.findByText("“wrong day”")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /blues tomorrow/ }).getAttribute("aria-current")).toBe("true");
  });

  it("a thumbs-down review saves a verdict with its failure mode", async () => {
    console_("/admin/reviews/answers/down");
    expect(await screen.findByText("“there is jazz there”")).toBeInTheDocument();
    // A thumbs-down starts as wrong, so the failure fields are already open.
    fireEvent.change(screen.getByLabelText(A.console.homework.failureMode), {
      target: { value: "database-access" },
    });
    fireEvent.change(screen.getByLabelText(A.console.homework.expected), {
      target: { value: "the jazz night at Druso" },
    });
    fireEvent.click(screen.getByRole("button", { name: A.console.homework.save }));
    await waitFor(() =>
      expect(api.fetch).toHaveBeenCalledWith("/api/admin/console/labels", expect.anything()),
    );
    const [, init] = api.fetch.mock.calls.find(([path]) => path === "/api/admin/console/labels")!;
    expect(JSON.parse(init.body)).toEqual({
      request_id: "r1",
      verdict: "wrong",
      failure_mode: "database-access",
      dataset: "none",
      expected: "the jazz night at Druso",
      note: "",
    });
  });
});
