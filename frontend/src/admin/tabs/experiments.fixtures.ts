import type {
  EvalCase,
  Experiment,
  ExperimentDetail,
  Experiments,
  Manifest,
  SuiteSums,
} from "@/admin/api/console";
import { bench } from "./bench.fixtures";

const role = (model: string, prompt = "a") => ({
  prompt_version: "v1",
  prompt_sha256: prompt.repeat(64),
  model,
  reasoning: null,
  temperature: null,
});

/** A setup: four roles, two datasets, one setting. */
export function manifest(over: Partial<Manifest> = {}): Manifest {
  return {
    git_sha: "aaa1111",
    dirty: false,
    roles: {
      classifier: role("haiku"),
      clarifier: role("haiku"),
      query_builder: role("luna"),
      composer: role("terra"),
    },
    embeddings_model: "emb-3",
    datasets: {
      "turns/test_cases.json": { version: "1.0", sha256: "d".repeat(64) },
      "classifier/test_cases.json": { version: null, sha256: "c".repeat(64) },
    },
    retrieval: { vector_k: 20 },
    ...over,
  };
}

export function sums(suite: string, passed: number, failed: number, over: Partial<SuiteSums> = {}): SuiteSums {
  return {
    ran_at: "2026-11-07T09:00:00Z",
    suite,
    prompt_version: null,
    model: null,
    git_sha: "aaa1111",
    passed,
    failed,
    xfailed: 0,
    skipped: 0,
    duration_ms: 1000,
    ms: null,
    calls: null,
    uncosted_calls: null,
    usd: null,
    ...over,
  };
}

function experiment(id: string, over: Partial<Experiment>): Experiment {
  const at = `${id.slice(0, 4)}-${id.slice(4, 6)}-${id.slice(6, 8)}T${id.slice(9, 11)}:${id.slice(11, 13)}:00Z`;
  return {
    id,
    started_at: at,
    kind: "eval",
    label: null,
    setup_hash: "1".repeat(64),
    manifest: manifest(),
    git_sha: "aaa1111",
    dirty: null,
    partial: false,
    backfilled: true,
    suites: [sums("turns", 8, 2), sums("classifier", 30, 6)],
    ...over,
  };
}

const composerMoved = manifest({
  git_sha: "bbb2222",
  roles: { ...manifest().roles, composer: role("luna") },
});

/** The classifier's prompt edited with no bump, and new turns labels. */
const promptMoved = manifest({
  git_sha: "ccc3333",
  roles: { ...composerMoved.roles, classifier: role("haiku", "b") },
  datasets: {
    ...manifest().datasets,
    "turns/test_cases.json": { version: "1.1", sha256: "e".repeat(64) },
  },
});

/**
 * Two repeats of one setup, then the composer's model, then the classifier's
 * prompt (no bump) with a new turns dataset: a live run after E4, so it has a
 * cost and a time.
 */
export function experiments(): Experiments {
  return {
    window_days: 30,
    experiments: [
      experiment("20261107T085444Z", {}),
      experiment("20261107T092217Z", {
        suites: [sums("turns", 9, 1), sums("classifier", 30, 6)],
      }),
      experiment("20261108T200522Z", {
        setup_hash: "2".repeat(64),
        manifest: composerMoved,
        git_sha: "bbb2222",
        suites: [sums("turns", 10, 0), sums("classifier", 31, 5)],
      }),
      experiment("20261110T123453Z", {
        setup_hash: "3".repeat(64),
        manifest: promptMoved,
        git_sha: "ccc3333",
        label: "smoke",
        dirty: false,
        backfilled: false,
        suites: [
          sums("turns", 9, 1, { ms: 60_000, calls: 40, uncosted_calls: 0, usd: 0.05 }),
          sums("classifier", 33, 3, { ms: 20_000, calls: 36, uncosted_calls: 0, usd: 0.01 }),
        ],
      }),
    ],
    bench: bench().runs,
  };
}

const cases = (...outcomes: [string, EvalCase["outcome"]][]): EvalCase[] =>
  outcomes.map(([id, outcome]) => ({ id, outcome, tags: [] }));

/** The last two experiments with their cases: on turns, `a` broke and `b` was fixed. */
export function details(): [ExperimentDetail, ExperimentDetail] {
  const [, , older, newer] = experiments().experiments;
  const turn = (detail: Experiment | undefined, list: EvalCase[]): ExperimentDetail => {
    if (!detail) throw new Error("the fixture has four experiments");
    return { ...detail, suites: [{ ...sums("turns", 1, 1), cases: list }], bench: [] };
  };
  return [
    turn(older, cases(["a", "passed"], ["b", "failed"], ["c", "passed"])),
    turn(newer, cases(["a", "failed"], ["b", "passed"], ["c", "passed"])),
  ];
}
