import { flips, passRate } from "@/admin/tabs/metrics";
import type { Experiment, ExperimentDetail, Manifest } from "@/admin/api/console";

/**
 * The Experiments tab's arithmetic (X4 of docs/plans/done/evals-and-monitoring.md):
 * a suite's timeline, where one column is one setup (its repeats stacked), the
 * marks where the setup changed from the column before, the bands of the
 * suite's dataset; and the compare of two experiments.
 */

/** The roles whose model and prompt a suite exercises. The code suites
 * (retrieval, resolver, safety) have none: only their commit moves them.
 * Query generation is retired (2026-12-28); it stays here for the old runs. */
const SUITE_ROLES: Record<string, string[]> = {
  classifier: ["classifier"],
  clarifier: ["clarifier"],
  query_generation: ["query_builder"],
  answer_quality: ["composer"],
  turns: ["classifier", "clarifier", "composer"],
};

/** The file under evals/datasets holding a suite's labels. */
const SUITE_DATASET: Record<string, string> = {
  classifier: "classifier/test_cases.json",
  clarifier: "clarifier/test_cases.json",
  answer_quality: "answer_quality/test_cases.json",
  query_generation: "query_generation/test_cases.json",
  retrieval: "retrieval/test_cases.json",
  retrieval_vector: "retrieval/vector_cases.json",
  safety: "safety/test_cases.json",
  turns: "turns/test_cases.json",
};

/** The end-to-end suite first, then each stage in pipeline order. */
const ORDER = [
  "turns",
  "classifier",
  "clarifier",
  "resolver",
  "query_generation",
  "retrieval",
  "retrieval_vector",
  "answer_quality",
  "safety",
];

export type Mark = "M" | "P" | "C";

/** What changed between two setups, as far as `suite` can tell. */
export function marks(before: Manifest, after: Manifest, suite: string): Mark[] {
  const roles = SUITE_ROLES[suite] ?? [];
  const field = (m: Manifest, role: string, key: "model" | "prompt_sha256" | "prompt_version") =>
    m.roles[role]?.[key] ?? null;
  const moved = (key: "model" | "prompt_sha256" | "prompt_version") =>
    roles.some((role) => field(before, role, key) !== field(after, role, key));
  const out: Mark[] = [];
  const embeddings =
    suite === "retrieval_vector" && before.embeddings_model !== after.embeddings_model;
  if (moved("model") || embeddings) out.push("M");
  if (moved("prompt_sha256") || moved("prompt_version")) out.push("P");
  if (before.git_sha !== after.git_sha) out.push("C");
  return out;
}

export interface Point {
  id: string;
  at: string;
  rate: number | null;
  dirty: boolean | null;
  partial: boolean;
}

/** One setup on a suite's timeline: its runs, their mean, what it changed. */
export interface Column {
  key: string;
  label: string | null;
  setup: string;
  manifest: Manifest;
  points: Point[];
  mean: number | null;
  usd: number | null;
  ms: number | null;
  marks: Mark[];
  /** The suite's dataset in this setup: a new hash starts a new band. */
  dataset: { version: string | null; sha256: string | null };
}

const mean = (values: (number | null)[]): number | null => {
  const known = values.filter((v): v is number => v !== null);
  return known.length ? known.reduce((a, b) => a + b, 0) / known.length : null;
};

export function suiteNames(experiments: Experiment[]): string[] {
  const names = new Set(experiments.flatMap((e) => e.suites.map((s) => s.suite)));
  const rank = (name: string) => (ORDER.includes(name) ? ORDER.indexOf(name) : ORDER.length);
  return [...names].sort((a, b) => rank(a) - rank(b) || a.localeCompare(b));
}

/**
 * The suite's columns, oldest first. Repeats (same label, same setup hash)
 * share a column wherever they fall in time, so an interleaved A/B day reads
 * as two columns. A column sits where its first run did.
 */
export function timeline(experiments: Experiment[], suite: string): Column[] {
  const columns = new Map<string, Column>();
  const usd = new Map<string, (number | null)[]>();
  const time = new Map<string, (number | null)[]>();
  const file = SUITE_DATASET[suite];
  const sorted = [...experiments].sort((a, b) => a.started_at.localeCompare(b.started_at));
  for (const e of sorted) {
    const row = e.suites.find((s) => s.suite === suite);
    if (!row) continue;
    const key = `${e.label ?? ""}|${e.setup_hash}`;
    let column = columns.get(key);
    if (!column) {
      const dataset = file ? e.manifest.datasets[file] : undefined;
      column = {
        key,
        label: e.label,
        setup: e.setup_hash,
        manifest: e.manifest,
        points: [],
        mean: null,
        usd: null,
        ms: null,
        marks: [],
        dataset: { version: dataset?.version ?? null, sha256: dataset?.sha256 ?? null },
      };
      columns.set(key, column);
    }
    column.points.push({
      id: e.id,
      at: e.started_at,
      rate: passRate([row]),
      dirty: e.dirty,
      partial: e.partial,
    });
    usd.set(key, [...(usd.get(key) ?? []), row.usd]);
    time.set(key, [...(time.get(key) ?? []), row.ms]);
  }
  const ordered = [...columns.values()];
  let previous: Column | undefined;
  for (const column of ordered) {
    column.mean = mean(column.points.map((p) => p.rate));
    column.usd = mean(usd.get(column.key) ?? []);
    column.ms = mean(time.get(column.key) ?? []);
    column.marks = previous ? marks(previous.manifest, column.manifest, suite) : [];
    previous = column;
  }
  return ordered;
}

/** Runs of neighbouring columns on one dataset hash: the timeline's bands. */
export function bands(columns: Column[]): { from: number; to: number; version: string | null }[] {
  const out: { from: number; to: number; version: string | null }[] = [];
  let sha: string | null | undefined;
  columns.forEach((column, i) => {
    const last = out.at(-1);
    if (last && sha === column.dataset.sha256) last.to = i;
    else out.push({ from: i, to: i, version: column.dataset.version });
    sha = column.dataset.sha256;
  });
  return out;
}

/** When a column's first run started. */
export const firstAt = (column: Column): string => column.points[0]?.at ?? "";

const HASH = /^[0-9a-f]{64}$/;

/** Every leaf of a manifest as "path: text"; a sha256 is cut to 12 characters. */
export function flatten(value: unknown, path = ""): Record<string, string> {
  if (value !== null && typeof value === "object" && !Array.isArray(value)) {
    return Object.entries(value).reduce<Record<string, string>>(
      (out, [key, inner]) => ({ ...out, ...flatten(inner, path ? `${path}.${key}` : key) }),
      {},
    );
  }
  const text =
    value === null || value === undefined
      ? "—"
      : typeof value === "string"
        ? HASH.test(value)
          ? value.slice(0, 12)
          : value
        : JSON.stringify(value);
  return { [path]: text };
}

/** The lines of two setups that differ, older first. */
export function setupDiff(
  before: Manifest,
  after: Manifest,
): { path: string; before: string; after: string }[] {
  const a = flatten(before);
  const b = flatten(after);
  return [...new Set([...Object.keys(a), ...Object.keys(b)])]
    .sort()
    .filter((path) => a[path] !== b[path])
    .map((path) => ({ path, before: a[path] ?? "—", after: b[path] ?? "—" }));
}

/** Per suite, the cases that passed in the older run and fail in the newer one, and back. */
export function flipped(
  older: ExperimentDetail,
  newer: ExperimentDetail,
): { suite: string; broke: string[]; fixed: string[] }[] {
  const before = new Map(older.suites.map((s) => [s.suite, s]));
  return newer.suites
    .map((s) => {
      const { broke, fixed } = flips(s, before.get(s.suite));
      return { suite: s.suite, broke, fixed };
    })
    .filter((f) => f.broke.length > 0 || f.fixed.length > 0);
}
