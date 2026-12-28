/**
 * The admin console's reads and its one write, all through the gateway's
 * /api/admin/console routes (docs/plans/done/admin-console.md). One call per tab:
 * the rate limit is per user across /api/*, so nothing here refetches on an
 * interval.
 *
 * The shapes mirror migration 20261028000033's admin_* functions (and 34's
 * admin_ai and admin_product) plus what the gateway folds in (the graph, the
 * services' health).
 */
import type { EventDraft } from "@shared/protocol";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "@/api/client";

const BASE = "/api/admin/console";

export interface Usage {
  window_days: number;
  users: {
    total: number;
    by_role: Record<string, number>;
    new_in_window: number;
    new_by_week: { week: string; n: number }[];
    active_7d: number;
    active_30d: number;
    active_window: number;
  };
  pros: { email: string; since: string | null; orgs: string | null; published: number }[];
  interactions: {
    chat_turns: number;
    anon_turns: number;
    pro_chat_turns: number;
    publishes: number;
    thumbs_up: number;
    thumbs_down: number;
    saved_events: number;
    by_day: { day: string; anon: number; signed: number; pro_chat: number }[];
  };
  top_users: { email: string; role: string; turns: number; last_seen: string }[];
  time_spent: {
    users: number;
    sessions: number;
    median_minutes: number | null;
    median_turns: number | null;
    total_hours: number;
  };
  publishers: { email: string | null; created: number; refused: number; last: string }[];
  locations: { city: string; turns: number; empty: number }[];
  missed: { kind: string; value: string; asks: number }[];
  returning: { week: string; active: number; returned: number }[];
  funnel: {
    anon_turns: number;
    signups: number;
    signups_who_chatted: number;
    new_pros: number;
    publishers: number;
  };
  tavily_month: number;
  costs: {
    by_day: { day: string; project: string; cost: number }[];
    month: number;
    updated_at: string | null;
  };
  graph: { error: string } | GraphStats;
}

/** The retriever's /admin/graph-stats, as the gateway folds it in. */
export interface GraphStats {
  events: number;
  upcoming: number;
  venues: number;
  artists: number;
  start_time_known_pct: number | null;
  price_known_pct: number | null;
  by_source: { source: string; n: number }[];
  added_by_week: { week: string; n: number }[];
  upcoming_by_city: { city: string; n: number }[];
  /** Absent from a retriever deployed before the Product tab. */
  upcoming_by_genre?: { genre: string; n: number }[];
}

/** A count in the window asked for, and in the window of the same length before it. */
export interface Pair {
  now: number;
  prev: number;
}

/** Null throughout when the window holds nothing to rank. */
export interface Percentiles {
  p50: number | null;
  p95: number | null;
  p99: number | null;
}

export type CaseOutcome = "passed" | "failed" | "xfailed" | "xpassed" | "skipped";

/** One case of a suite row. Time and cost came with E4; older rows lack them. */
export interface EvalCase {
  id: string;
  outcome: CaseOutcome;
  tags: string[];
  ms?: number;
  calls?: number;
  usd?: number | null;
}

/** One suite of one `make evals` run (table eval_runs). */
export interface EvalRun {
  ran_at: string;
  suite: string;
  prompt_version: string | null;
  model: string | null;
  git_sha: string | null;
  passed: number;
  failed: number;
  xfailed: number;
  skipped: number;
  cases: EvalCase[];
  duration_ms: number | null;
}

export interface Ai {
  window_days: number;
  retriever: {
    turns: Pair;
    success: Pair;
    empty: Pair;
    errored: Pair;
    all_turns: Pair;
    clarified: Pair;
    timeouts: Pair;
    by_day: { day: string; turns: number; success: number; empty: number; errored: number }[];
    error_kinds: { kind: string; n: number }[];
    latency: Percentiles;
    latency_prev: Percentiles;
    gateway_latency: Percentiles;
    http: { requests: Pair; failed: Pair; server_errors: Pair };
    labels: { right: number; wrong: number; by_mode: { mode: string; n: number }[] };
  };
  publisher: {
    creates: Pair;
    published: Pair;
    edits: Pair;
    edits_ok: Pair;
    by_verdict: { kind: string; verdict: string; n: number }[];
    by_day: { day: string; published: number; refused: number }[];
    latency: Percentiles;
  };
  costs: {
    total: number;
    tokens: number;
    by_project: { project: string; cost: number; tokens: number | null }[];
    days: number;
    updated_at: string | null;
  };
  evals: {
    latest: EvalRun[];
    previous: EvalRun[];
    runs: Omit<EvalRun, "cases">[];
  };
}

export interface Product {
  window_days: number;
  users: {
    new: Pair;
    wau: Pair;
    mau: Pair;
    dau_avg: Pair;
    by_day: { day: string; users: number; anon_turns: number }[];
    activation: { signups: Pair; activated: Pair };
    cohorts: {
      week: string;
      size: number;
      size_d1: number;
      size_d7: number;
      size_d30: number;
      d1: number;
      d7: number;
      d30: number;
    }[];
  };
  sessions: {
    sessions: Pair;
    with_success: Pair;
    abandoned: Pair;
    reformulated: Pair;
    turns_to_success_median: number | null;
    turns_per_session_median: number | null;
    clarifications_per_session: number;
  };
  discovery: {
    searches: Pair;
    with_results: Pair;
    empty: Pair;
    saved: Pair;
    thumbs: Pair;
    by_day: { day: string; searches: number; empty: number }[];
    by_kind: { kind: string; searches: number; empty: number }[];
  };
  latency: Percentiles;
  latency_prev: Percentiles;
  errors: { requests: Pair; failed: Pair; by_route: { route: string; status: number; n: number }[] };
  publishers: {
    pros: number;
    new_pros: Pair;
    active: Pair;
    returning: number;
    submissions: Pair;
    publishes: Pair;
    published: Pair;
  };
  graph: { error: string } | GraphStats;
}

export interface ServiceHealth {
  status: number | null;
  body: {
    status?: string;
    checks?: Record<string, string>;
    telemetry?: { eval_records_writes_failed?: number };
    error?: string;
  } | null;
}

export interface Problems {
  window_days: number;
  turns: number;
  http: { status: number; route: string; n: number; last: string }[];
  http_5xx_24h: number;
  errors: {
    request_id: string;
    created_at: string;
    errors: string[];
    question: string | null;
    query_type: string | null;
  }[];
  downs: {
    request_id: string;
    created_at: string;
    reason: string | null;
    question: string | null;
    answer: string | null;
    row_count: number | null;
    role: string | null;
    labeled: boolean;
  }[];
  downs_7d: number;
  empty: {
    searches: number;
    empty: number;
    by_city: { city: string; n: number }[];
    recent: { request_id: string; created_at: string; question: string | null }[];
  };
  latency: { p50: number | null; p95: number | null; max: number | null };
  slow: { request_id: string; created_at: string; latency_ms: number; question: string | null }[];
  publishes_failed: {
    created_at: string;
    kind: string;
    verdict: string;
    name: string | null;
    message: string | null;
    email: string | null;
  }[];
  publishes_failed_24h: number;
  sweeps_failed: { id: string; city: string; created_at: string; error: string | null }[];
  telemetry: { last_log: string | null; last_eval_record: string | null };
  health: { retriever: ServiceHealth; pusher: ServiceHealth };
}

export interface HomeworkItem {
  request_id: string;
  created_at: string;
  kind: "down" | "error" | "empty";
  reason: string | null;
  role: string;
  messages: { role: string; content: string }[] | null;
  answer: string | null;
  row_count: number | null;
  query_type: string | null;
  errors: string[] | null;
  asked: { language?: string; queries?: Record<string, unknown>[] } | null;
}

export interface Homework {
  counts: { to_label: number; labeled: number; labeled_7d: number; sweeps_waiting: number };
  queue: HomeworkItem[];
}

export interface Label {
  request_id: string;
  verdict: "right" | "wrong" | "skip";
  failure_mode?: string | null;
  dataset?: "classifier" | "answer_quality" | "retrieval" | "none" | null;
  expected?: string | null;
  note?: string | null;
}

/** The extraction set's vocabulary (services/pusher/evals/datasets/extraction/
 * test_cases.json): the number of events, and per event the fields pinned. */
export interface ExtractionExpect {
  count?: number;
  events: Record<string, unknown>[];
}

/** One case of the publisher's extraction set (table extraction_cases,
 * migration 40): the input, what the pusher read, the owner's label. */
export interface ExtractionCase {
  id: string;
  kind: "text" | "image" | "audio" | "document";
  language: string;
  source: string;
  today: string;
  text: string;
  media_url: string | null;
  media_type: string | null;
  drafts: Partial<EventDraft>[];
  read_with: { model?: string; prompt_version?: string; at?: string } | null;
  expect: ExtractionExpect | null;
  note: string | null;
  labeled_at: string | null;
  created_at: string;
}

export interface ExtractionLabel {
  id: string;
  expect: ExtractionExpect;
  note: string;
}

/** What the pusher answers when a file joins the set: the case's id, its kind,
 * how many events it read, and the text as it read it. */
export interface ExtractionAdded {
  id: string;
  kind: ExtractionCase["kind"];
  drafts: number;
  text: string;
}

async function read<T>(path: string): Promise<T> {
  const response = await apiFetch(`${BASE}/${path}`);
  return (await response.json()) as T;
}

export function useUsage(days: number) {
  return useQuery({
    queryKey: ["admin", "console", "usage", days],
    staleTime: 60_000,
    queryFn: () => read<Usage>(`usage?days=${days}`),
  });
}

export function useProblems(days: number) {
  return useQuery({
    queryKey: ["admin", "console", "problems", days],
    staleTime: 60_000,
    queryFn: () => read<Problems>(`problems?days=${days}`),
  });
}

export function useAi(days: number) {
  return useQuery({
    queryKey: ["admin", "console", "ai", days],
    staleTime: 60_000,
    queryFn: () => read<Ai>(`ai?days=${days}`),
  });
}

/** One model bench run: a role, a model, a repeat (migration 35,
 * docs/plans/done/model-bench.md). Counts are per run; costs in dollars. */
export interface BenchRun {
  ran_at: string;
  bench: string;
  /** "query_builder" is on old rows only: the role is retired. */
  role: "classifier" | "query_builder" | "composer";
  model: string;
  label: string | null;
  reasoning: string | null;
  repeat: number;
  baseline: boolean;
  git_sha: string | null;
  prompt_version: string | null;
  suites: string | null;
  passed: number;
  failed: number;
  xfailed: number;
  skipped: number;
  calls: number;
  errors: number;
  timeouts: number;
  empty: number;
  invalid_json: number;
  uncosted_calls: number;
  prompt_tokens: number;
  completion_tokens: number;
  reasoning_tokens: number;
  cached_tokens: number;
  cost_usd: number;
  price_in: number | null;
  price_out: number | null;
  latency_p50_ms: number | null;
  latency_p95_ms: number | null;
  ttft_p50_ms: number | null;
  ttft_p95_ms: number | null;
  providers: Record<string, number>;
  harness_calls: number;
  duration_ms: number | null;
  partial: boolean;
  cases: { suite: string; id: string; outcome: string; ms: number | null; usd: number }[];
}

/** The setup a run measured (services/retriever/tests/support/manifest.py). */
export interface Manifest {
  git_sha: string | null;
  /** Null on a run rebuilt from its commit: it cannot be known. */
  dirty: boolean | null;
  roles: Record<
    string,
    {
      prompt_version: string | null;
      prompt_sha256: string | null;
      model: string | null;
      reasoning: string | null;
      temperature: number | null;
    }
  >;
  embeddings_model: string | null;
  datasets: Record<string, { version: string | null; sha256: string }>;
  retrieval: Record<string, unknown>;
}

/** One `make evals` run (table experiment_runs, migration 38); its id is the run stamp. */
interface ExperimentRow {
  id: string;
  started_at: string;
  kind: "eval" | "bench";
  label: string | null;
  setup_hash: string;
  manifest: Manifest;
  git_sha: string | null;
  dirty: boolean | null;
  partial: boolean;
  backfilled: boolean;
}

/** A suite row on the timeline: no cases, and E4's sums added up from them
 * (null on a run from before E4; an untraced one has `ms` only). */
export type SuiteSums = Omit<EvalRun, "cases"> & {
  ms: number | null;
  calls: number | null;
  uncosted_calls: number | null;
  usd: number | null;
};

export interface Experiment extends ExperimentRow {
  suites: SuiteSums[];
}

export interface Experiments {
  window_days: number;
  experiments: Experiment[];
  bench: BenchRun[];
}

/** One experiment with its cases, for the compare view. */
export interface ExperimentDetail extends ExperimentRow {
  suites: EvalRun[];
  bench: BenchRun[];
}

export function useExperiments(days: number) {
  return useQuery({
    queryKey: ["admin", "console", "experiments", days],
    staleTime: 60_000,
    queryFn: () => read<Experiments>(`experiments?days=${days}`),
  });
}

/** A run never changes once posted, so it is read once. */
export function useExperiment(id: string | null) {
  return useQuery({
    queryKey: ["admin", "console", "experiment", id],
    enabled: id !== null,
    staleTime: Infinity,
    queryFn: () => read<ExperimentDetail>(`experiments/${id}`),
  });
}

export function useProduct(days: number) {
  return useQuery({
    queryKey: ["admin", "console", "product", days],
    staleTime: 60_000,
    queryFn: () => read<Product>(`product?days=${days}`),
  });
}

export function useHomework() {
  return useQuery({
    queryKey: ["admin", "console", "homework"],
    staleTime: 60_000,
    queryFn: () => read<Homework>("homework"),
  });
}

export function useSaveLabel() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (label: Label) => {
      await apiFetch(`${BASE}/labels`, { method: "POST", body: JSON.stringify(label) });
    },
    // The queue moved, and so did the problems tab's "labeled" marks.
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin", "console"] }),
  });
}

export function useExtractionCases() {
  return useQuery({
    queryKey: ["admin", "console", "extraction"],
    staleTime: 60_000,
    queryFn: async () => (await read<{ cases: ExtractionCase[] }>("extraction")).cases,
  });
}

export function useSaveExtractionLabel() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, ...label }: ExtractionLabel) => {
      await apiFetch(`${BASE}/extraction/${encodeURIComponent(id)}`, {
        method: "POST",
        body: JSON.stringify(label),
      });
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin", "console", "extraction"] }),
  });
}

/** One flyer, voice note or document into the set (admin-reviews.md part 2,
 * step 10): the form's fields as multipart, straight to the pusher through the
 * gateway's admin-only upload route. The pusher reads it, keeps the file and
 * queues the case unlabelled. */
export function useAddExtractionCase() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (form: FormData) => {
      const response = await apiFetch("/api/admin/push/extraction-cases", { method: "POST", body: form });
      return (await response.json()) as ExtractionAdded;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin", "console", "extraction"] }),
  });
}
