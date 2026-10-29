/**
 * The admin console's reads and its one write, all through the gateway's
 * /api/admin/console routes (docs/plans/admin-console.md). One call per tab:
 * the rate limit is per user across /api/*, so nothing here refetches on an
 * interval.
 *
 * The shapes mirror migration 20261028000033's admin_* functions plus what the
 * gateway folds in (the graph, the services' health).
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "./client";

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
  graph:
    | { error: string }
    | {
        events: number;
        upcoming: number;
        venues: number;
        artists: number;
        start_time_known_pct: number | null;
        price_known_pct: number | null;
        by_source: { source: string; n: number }[];
        added_by_week: { week: string; n: number }[];
        upcoming_by_city: { city: string; n: number }[];
      };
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
