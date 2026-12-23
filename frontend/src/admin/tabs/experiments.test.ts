import { describe, expect, it } from "vitest";
import { bands, flatten, flipped, marks, setupDiff, suiteNames, timeline } from "./experiments";
import { details, experiments, manifest } from "./experiments.fixtures";

describe("the experiments timeline", () => {
  it("stacks the repeats of a setup in one column, with their mean", () => {
    const columns = timeline(experiments().experiments, "turns");
    expect(columns.map((c) => c.points.length)).toEqual([2, 1, 1]);
    expect(columns[0]?.mean).toBeCloseTo(0.85);
    expect(columns[0]?.points.map((p) => p.id)).toEqual(["20261107T085444Z", "20261107T092217Z"]);
    expect(columns[2]?.label).toBe("smoke");
  });

  it("marks only what the suite exercises", () => {
    const turns = timeline(experiments().experiments, "turns");
    expect(turns.map((c) => c.marks)).toEqual([[], ["M", "C"], ["P", "C"]]);
    // The composer's model is no business of the classifier's: the code moved, nothing else.
    const classifier = timeline(experiments().experiments, "classifier");
    expect(classifier.map((c) => c.marks)).toEqual([[], ["C"], ["P", "C"]]);
  });

  it("a prompt edit with no version bump is still a P", () => {
    const before = manifest();
    const composer = before.roles.composer!;
    const after = manifest({
      roles: { ...before.roles, composer: { ...composer, prompt_sha256: "f".repeat(64) } },
    });
    expect(marks(before, after, "answer_quality")).toEqual(["P"]);
    expect(marks(before, after, "retrieval")).toEqual([]);
    expect(marks(before, { ...before, embeddings_model: "emb-4" }, "retrieval_vector")).toEqual(["M"]);
  });

  it("a new dataset hash starts a new band, named by its version", () => {
    const turns = timeline(experiments().experiments, "turns");
    expect(bands(turns)).toEqual([
      { from: 0, to: 1, version: "1.0" },
      { from: 2, to: 2, version: "1.1" },
    ]);
    // The classifier's labels did not move: one band, unversioned.
    expect(bands(timeline(experiments().experiments, "classifier"))).toEqual([
      { from: 0, to: 2, version: null },
    ]);
  });

  it("cost and time come from the runs that have them, else null", () => {
    const [first, , last] = timeline(experiments().experiments, "turns");
    expect(first?.usd).toBeNull();
    expect(first?.ms).toBeNull();
    expect(last?.usd).toBe(0.05);
    expect(last?.ms).toBe(60_000);
  });

  it("orders the suites end to end first, then by stage", () => {
    expect(suiteNames(experiments().experiments)).toEqual(["turns", "classifier"]);
  });
});

describe("comparing two experiments", () => {
  it("lists the setup lines that differ, hashes cut short", () => {
    const [older, newer] = details();
    expect(setupDiff(older.manifest, newer.manifest)).toEqual([
      { path: "datasets.turns/test_cases.json.sha256", before: "dddddddddddd", after: "eeeeeeeeeeee" },
      { path: "datasets.turns/test_cases.json.version", before: "1.0", after: "1.1" },
      { path: "git_sha", before: "bbb2222", after: "ccc3333" },
      { path: "roles.classifier.prompt_sha256", before: "aaaaaaaaaaaa", after: "bbbbbbbbbbbb" },
    ]);
    expect(setupDiff(older.manifest, older.manifest)).toEqual([]);
    expect(flatten({ a: null, b: [1, 2] })).toEqual({ a: "—", b: "[1,2]" });
  });

  it("names the cases that broke and the ones fixed, per suite", () => {
    const [older, newer] = details();
    expect(flipped(older, newer)).toEqual([{ suite: "turns", broke: ["a"], fixed: ["b"] }]);
    expect(flipped(older, older)).toEqual([]);
  });
});
