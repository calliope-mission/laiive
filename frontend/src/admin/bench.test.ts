import { describe, expect, it } from "vitest";
import { bench, benchRun } from "./bench.fixtures";
import {
  baselineOf,
  cheapestNearBaseline,
  differences,
  dollars,
  flaky,
  options,
  pareto,
  pointsVs,
  select,
  stats,
  timesVs,
} from "./bench";

const composer = () => select(bench().runs, "composer", { sha: "", version: "" });
const one = (model: string) => stats(composer().runs).find((s) => s.model === model)!;

describe("the model bench arithmetic", () => {
  it("keeps one role's whole runs and counts the partial ones apart", () => {
    const chosen = composer();
    expect(chosen.runs).toHaveLength(6);
    expect(chosen.partial).toBe(1);
    expect(chosen.versions).toBe(1);
    expect(select(bench().runs, "classifier", { sha: "abc1234", version: "" }).runs).toHaveLength(0);
    expect(options(bench().runs, "classifier", "git_sha")).toEqual(["def5678"]);
  });

  it("folds the repeats into one line per model, cheapest first", () => {
    const all = stats(composer().runs);
    expect(all.map((s) => s.model)).toEqual(["vendor/cheap", "openai/gpt-4o-2024-08-06", "vendor/dear"]);
    const cheap = one("vendor/cheap");
    const dear = one("vendor/dear");
    expect(cheap.rate).toBeCloseTo(5 / 6);
    expect(cheap.rateMin).toBeCloseTo(2 / 3);
    expect(cheap.rateMax).toBe(1);
    expect(cheap.flaky).toBe(1);
    expect(cheap.costPerRun).toBeCloseTo(0.002);
    expect(cheap.costPer100).toBeCloseTo((0.004 / 6) * 100);
    expect(cheap.costPerPass).toBeCloseTo(0.004 / 5);
    expect(cheap.errorRate).toBeCloseTo(1 / 6);
    expect(cheap.latencyP50).toBe(600);
    expect(cheap.ttftP50).toBe(250);
    // A known gap is a miss; the partial run is not counted.
    expect(dear.rate).toBeCloseTo(2 / 3);
    expect(dear.runs).toHaveLength(2);
    expect(dear.flaky).toBe(0);
  });

  it("finds the flaky cases from the verdicts, skips aside", () => {
    const pass = benchRun();
    const miss = benchRun({ cases: [{ suite: "answer_quality", id: "a", outcome: "failed", ms: 1, usd: 0 }] });
    const skip = benchRun({ cases: [{ suite: "answer_quality", id: "b", outcome: "skipped", ms: 1, usd: 0 }] });
    expect(flaky([pass, miss, skip])).toEqual(["answer_quality/a"]);
  });

  it("marks the Pareto front and suggests the cheapest model near the baseline", () => {
    const all = stats(composer().runs);
    expect([...pareto(all)].sort()).toEqual(["openai/gpt-4o-2024-08-06", "vendor/cheap"]);
    // 83% is 17 points under the baseline's 100%: not within 2, so the baseline stands.
    expect(cheapestNearBaseline(all)?.model).toBe("openai/gpt-4o-2024-08-06");
    expect(cheapestNearBaseline(all, 20)?.model).toBe("vendor/cheap");
    expect(cheapestNearBaseline(all.filter((s) => !s.baseline))).toBeNull();
  });

  it("names the cases a model judges differently from the baseline, per repeat", () => {
    const all = stats(composer().runs);
    const base = baselineOf(all)!;
    const cheap = all.find((s) => s.model === "vendor/cheap")!;
    expect(differences(cheap, base)).toEqual([
      { key: "answer_quality/c", baseline: ["pass", "pass"], model: ["pass", "miss"] },
    ]);
    expect(differences(base, base)).toEqual([]);
  });

  it("writes money, points and ratios without inventing digits", () => {
    expect(dollars(null)).toBe("—");
    expect(dollars(0)).toBe("$0");
    expect(dollars(0.00042)).toBe("$0.00042");
    expect(dollars(0.0315)).toBe("$0.032");
    expect(dollars(2.5)).toBe("$2.50");
    expect(pointsVs(0.9, 0.95)).toBe("−5.0 pts");
    expect(pointsVs(1, 0.95)).toBe("+5.0 pts");
    expect(pointsVs(null, 0.9)).toBe("—");
    expect(timesVs(0.002, 0.03)).toBe("×0.067");
    expect(timesVs(1, 0)).toBe("—");
  });
});
