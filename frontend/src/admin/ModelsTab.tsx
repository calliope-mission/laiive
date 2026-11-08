import { useState } from "react";
import {
  baselineOf,
  cheapestNearBaseline,
  differences,
  dollars,
  options,
  pareto,
  pointsVs,
  ROLES,
  select,
  stats,
  timesVs,
  type Filters,
  type ModelStat,
  type Role,
} from "@/admin/bench";
import { ms, pct } from "@/admin/metrics";
import { A } from "@/admin/strings";
import {
  AdminButton,
  Badge,
  Empty,
  Line,
  Panel,
  Rows,
  Section,
  Tile,
  useDays,
  WindowSwitch,
} from "@/admin/ui";
import { useModels, type BenchRun } from "@/api/console";

const T = A.console.models;

const FIELD =
  "w-full rounded-[14px] border border-pro-border bg-pro-elevated px-3 py-2 text-md text-pro-fg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-pro-accent";

/**
 * The model bench (docs/plans/done/model-bench.md): for each LLM role, every model
 * the bench tried, against the role's production model. The runs come from
 * `make bench`; the arithmetic is in admin/bench.ts. No chart library: the
 * scatter is a hand-drawn SVG, the bars are the console's `Rows`.
 */
export function ModelsTab() {
  const [days, setDays] = useDays();
  const [role, setRole] = useState<Role>("classifier");
  const [filters, setFilters] = useState<Filters>({ sha: "", version: "" });
  const { data, isLoading, isError, refetch } = useModels(days);

  const pick = (next: Role) => {
    setRole(next);
    setFilters({ sha: "", version: "" });
  };

  return (
    <>
      <WindowSwitch days={days} onChange={setDays} />
      <div className="flex flex-wrap gap-2" role="group" aria-label="Role">
        {ROLES.map((r) => (
          <AdminButton
            key={r}
            variant={role === r ? "primary" : "quiet"}
            aria-pressed={role === r}
            onClick={() => pick(r)}
          >
            {T.roles[r]}
          </AdminButton>
        ))}
      </div>
      {isLoading && <Empty>{A.console.loading}</Empty>}
      {isError && (
        <Panel>
          <Empty>
            <p className="mb-3">{A.console.failed}</p>
            <AdminButton onClick={() => refetch()}>{A.console.retry}</AdminButton>
          </Empty>
        </Panel>
      )}
      {data && (
        <RoleReport runs={data.runs} role={role} filters={filters} onFilters={setFilters} />
      )}
    </>
  );
}

function RoleReport({
  runs,
  role,
  filters,
  onFilters,
}: {
  runs: BenchRun[];
  role: Role;
  filters: Filters;
  onFilters: (f: Filters) => void;
}) {
  const shas = options(runs, role, "git_sha");
  const versions = options(runs, role, "prompt_version");
  const chosen = select(runs, role, filters);
  const all = stats(chosen.runs);
  const base = baselineOf(all);
  const front = pareto(all);
  const hint = cheapestNearBaseline(all);
  const uncosted = all.reduce((n, s) => n + s.uncosted, 0);

  return (
    <>
      <p className="font-mono text-2xs text-pro-dim">{T.roleNote[role]}</p>
      <div className="grid gap-2 sm:grid-cols-2">
        <label className="flex flex-col gap-1 font-mono text-2xs text-pro-dim">
          git sha
          <select
            className={FIELD}
            value={filters.sha}
            onChange={(e) => onFilters({ ...filters, sha: e.target.value })}
          >
            <option value="">{T.everySha}</option>
            {shas.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1 font-mono text-2xs text-pro-dim">
          prompt version
          <select
            className={FIELD}
            value={filters.version}
            onChange={(e) => onFilters({ ...filters, version: e.target.value })}
          >
            <option value="">{T.everyVersion}</option>
            {versions.map((v) => (
              <option key={v} value={v}>
                {v}
              </option>
            ))}
          </select>
        </label>
      </div>

      {chosen.partial > 0 && <p className="font-mono text-2xs text-pro-dim">{T.partial(chosen.partial)}</p>}
      {(chosen.versions > 1 || chosen.suites > 1) && (
        <p className="text-sm text-status-attention">{T.mixed}</p>
      )}
      {uncosted > 0 && <p className="text-sm text-status-attention">{T.uncosted(uncosted)}</p>}

      {all.length === 0 ? (
        <Panel>
          <Empty>{T.none}</Empty>
        </Panel>
      ) : (
        <>
          {!base && <p className="text-sm text-status-attention">{T.noBaseline}</p>}
          {base && hint && (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <Tile
                label={T.suggestion}
                value={hint.label}
                hint={
                  hint.baseline
                    ? "the baseline is already the cheapest"
                    : `${pct(hint.rate)} vs ${pct(base.rate)}, ${timesVs(hint.costPerRun, base.costPerRun)} the cost`
                }
              />
              <Tile label="baseline" value={base.label} hint={`${pct(base.rate)} pass`} />
              <Tile label="cases per run" value={String(base.cases)} hint={`${base.runs.length} runs`} />
              <Tile label="models" value={String(all.length)} hint={`${chosen.runs.length} runs`} />
            </div>
          )}
          {base && hint && <p className="font-mono text-2xs text-pro-dim">{T.suggestionNote}</p>}

          <Section title={T.table} hint={T.tableNote} open>
            <ModelTable all={all} base={base} front={front} role={role} />
          </Section>

          <Section title={T.scatter} hint={T.scatterNote} open>
            <Scatter all={all} front={front} />
          </Section>

          <Section title={T.latency} hint={T.latencyNote}>
            <Rows
              items={all.map((s) => ({
                key: s.model,
                label: s.label,
                value: s.latencyP50 ?? 0,
                hint: `${ms(s.latencyP50)} · ${ms(s.latencyP95)}`,
              }))}
            />
            {role === "composer" && (
              <>
                <p className="font-mono text-2xs uppercase tracking-[0.11em] text-pro-dim">
                  {T.firstToken}
                </p>
                <Rows
                  items={all.map((s) => ({
                    key: s.model,
                    label: s.label,
                    value: s.ttftP50 ?? 0,
                    hint: `${ms(s.ttftP50)} · ${ms(s.ttftP95)}`,
                  }))}
                />
              </>
            )}
          </Section>

          {base && (
            <Section title={T.differ} hint={T.differNote}>
              <Differences all={all} base={base} />
            </Section>
          )}
        </>
      )}
    </>
  );
}

const TH = "px-2 py-1 text-right font-mono text-2xs font-normal text-pro-dim whitespace-nowrap";
const TD = "px-2 py-1 text-right tabular-nums text-pro-muted whitespace-nowrap";
const tokens = (n: number | null) => (n === null ? "—" : Math.round(n).toLocaleString("en"));

function ModelTable({
  all,
  base,
  front,
  role,
}: {
  all: ModelStat[];
  base: ModelStat | null;
  front: Set<string>;
  role: Role;
}) {
  return (
    <div className="-mx-2 overflow-x-auto">
      <table className="w-full border-collapse text-sm">
        <thead>
          <tr>
            <th className={`${TH} text-left`}>model</th>
            <th className={TH}>$/M in · out</th>
            <th className={TH}>pass</th>
            <th className={TH}>min–max</th>
            <th className={TH}>vs base</th>
            <th className={TH}>flaky</th>
            <th className={TH}>p50 · p95</th>
            {role === "composer" && <th className={TH}>first token</th>}
            <th className={TH}>tokens in · out · reasoning</th>
            <th className={TH}>$/run</th>
            <th className={TH}>vs base</th>
            <th className={TH}>$/100 cases</th>
            <th className={TH}>$/pass</th>
            <th className={TH}>errors</th>
          </tr>
        </thead>
        <tbody>
          {all.map((s) => (
            <tr key={s.model} className="border-t border-pro-border">
              <td className="px-2 py-1 text-left text-pro-fg">
                <span className="flex items-center gap-2 whitespace-nowrap" title={s.model}>
                  {s.label}
                  {s.baseline && <Badge>baseline</Badge>}
                  {front.has(s.model) && <Badge tone="good">front</Badge>}
                </span>
                <span className="font-mono text-2xs text-pro-dim">
                  {s.reasoning ? `reasoning ${s.reasoning}` : ""}
                </span>
              </td>
              <td className={TD}>
                {s.priceIn ?? "—"} · {s.priceOut ?? "—"}
              </td>
              <td className={`${TD} text-pro-fg`}>{pct(s.rate)}</td>
              <td className={TD}>
                {pct(s.rateMin)}–{pct(s.rateMax)}
              </td>
              <td className={TD}>{s.baseline ? "" : pointsVs(s.rate, base?.rate ?? null)}</td>
              <td className={TD}>{s.flaky}</td>
              <td className={TD}>
                {ms(s.latencyP50)} · {ms(s.latencyP95)}
              </td>
              {role === "composer" && (
                <td className={TD}>
                  {ms(s.ttftP50)} · {ms(s.ttftP95)}
                </td>
              )}
              <td className={TD}>
                {tokens(s.tokensIn)} · {tokens(s.tokensOut)} · {tokens(s.tokensReasoning)}
              </td>
              <td className={`${TD} text-pro-fg`}>{dollars(s.costPerRun)}</td>
              <td className={TD}>
                {s.baseline ? "" : timesVs(s.costPerRun, base?.costPerRun ?? null)}
              </td>
              <td className={TD}>{dollars(s.costPer100)}</td>
              <td className={TD}>{dollars(s.costPerPass)}</td>
              <td className={TD}>{pct(s.errorRate)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const W = 320;
const H = 190;
const PAD = { left: 34, right: 14, top: 10, bottom: 24 };

/** Pass rate up, cost per run across on a log scale (prices span 100x). */
function Scatter({ all, front }: { all: ModelStat[]; front: Set<string> }) {
  const points = all.filter((s) => s.rate !== null && s.costPerRun !== null && s.costPerRun > 0);
  if (points.length === 0) return <Empty>{T.none}</Empty>;
  const logs = points.map((s) => Math.log10(s.costPerRun!));
  let [lo, hi] = [Math.min(...logs), Math.max(...logs)];
  if (hi - lo < 0.2) [lo, hi] = [lo - 0.5, hi + 0.5];
  const yLo = Math.max(0, Math.floor((Math.min(...points.map((s) => s.rate!)) - 0.05) * 10) / 10);
  const x = (cost: number) =>
    PAD.left + ((Math.log10(cost) - lo) / (hi - lo)) * (W - PAD.left - PAD.right);
  const y = (rate: number) =>
    PAD.top + (1 - (rate - yLo) / (1 - yLo || 1)) * (H - PAD.top - PAD.bottom);
  const line = points
    .filter((s) => front.has(s.model))
    .sort((a, b) => a.costPerRun! - b.costPerRun!)
    .map((s) => `${x(s.costPerRun!)},${y(s.rate!)}`)
    .join(" ");

  return (
    <svg
      viewBox={`0 0 ${W} ${H}`}
      className="h-auto w-full"
      role="img"
      aria-label={`${T.scatter}: ${points.map((s) => `${s.label} ${pct(s.rate)} at ${dollars(s.costPerRun)}`).join("; ")}`}
    >
      {[yLo, (yLo + 1) / 2, 1].map((r) => (
        <g key={r}>
          <line
            x1={PAD.left}
            x2={W - PAD.right}
            y1={y(r)}
            y2={y(r)}
            className="stroke-pro-border"
            strokeWidth={0.5}
          />
          <text x={PAD.left - 4} y={y(r) + 3} textAnchor="end" className="fill-pro-dim font-mono" fontSize={8}>
            {pct(r)}
          </text>
        </g>
      ))}
      <text x={PAD.left} y={H - 6} className="fill-pro-dim font-mono" fontSize={8}>
        {dollars(10 ** lo)}
      </text>
      <text x={W - PAD.right} y={H - 6} textAnchor="end" className="fill-pro-dim font-mono" fontSize={8}>
        {dollars(10 ** hi)} per run
      </text>
      {line && (
        <polyline
          points={line}
          className="fill-none stroke-pro-accent"
          strokeWidth={1}
          strokeDasharray="3 2"
        />
      )}
      {points.map((s) => (
        <g key={s.model}>
          <title>{`${s.label}: ${pct(s.rate)} pass, ${dollars(s.costPerRun)} per run`}</title>
          <circle
            cx={x(s.costPerRun!)}
            cy={y(s.rate!)}
            r={s.baseline ? 4.5 : 3.5}
            className={s.baseline ? "fill-pro-bg stroke-pro-fg" : "fill-pro-accent"}
            strokeWidth={s.baseline ? 1.5 : 0}
          />
          <text
            x={x(s.costPerRun!) + 6}
            y={y(s.rate!) + 3}
            className="fill-pro-muted font-mono"
            fontSize={7}
          >
            {s.label}
          </text>
        </g>
      ))}
    </svg>
  );
}

const MARK = { pass: "✓", miss: "✗" } as const;
const marks = (verdicts: ("pass" | "miss" | null)[]) =>
  verdicts.map((v) => (v ? MARK[v] : "·")).join("");

function Differences({ all, base }: { all: ModelStat[]; base: ModelStat }) {
  const others = all.filter((s) => s.model !== base.model);
  const found = others.map((s) => ({ s, diffs: differences(s, base) }));
  if (found.every(({ diffs }) => diffs.length === 0)) return <Empty>{T.differNone}</Empty>;
  return (
    <>
      {found
        .filter(({ diffs }) => diffs.length > 0)
        .map(({ s, diffs }) => (
          <div key={s.model} className="flex flex-col gap-2">
            <p className="font-mono text-2xs uppercase tracking-[0.11em] text-pro-dim">
              {s.label} · {diffs.length}
            </p>
            {diffs.map((d) => (
              <Line key={d.key} aside={`${marks(d.baseline)} → ${marks(d.model)}`}>
                {d.key}
              </Line>
            ))}
          </div>
        ))}
    </>
  );
}
