import { useState } from "react";
import { BenchSection } from "@/admin/tabs/BenchSection";
import { dollars } from "@/admin/tabs/bench";
import {
  bands,
  firstAt,
  flipped,
  setupDiff,
  suiteNames,
  timeline,
  type Column,
} from "@/admin/tabs/experiments";
import { ms, passRate, pct } from "@/admin/tabs/metrics";
import { A } from "@/admin/strings";
import {
  AdminButton,
  adminWhen,
  Empty,
  Line,
  Section,
  useDays,
  WindowSwitch,
} from "@/admin/ui";
import { Badge } from "@/components/ui/Badge";
import { Panel } from "@/components/ui/Panel";
import {
  useExperiment,
  useExperiments,
  type Experiment,
  type Experiments,
} from "@/admin/api/console";

const T = A.console.experiments;
const SUB = "font-mono text-2xs uppercase tracking-[0.11em] text-pro-dim";

/**
 * Every `make evals` run as an experiment (X4 of
 * docs/plans/done/evals-and-monitoring.md): a suite's pass rate over time with the
 * setup changes marked, the runs to pick two from, the compare of those two,
 * and the model bench. The arithmetic is in admin/tabs/experiments.ts.
 */
export function ExperimentsTab() {
  const [days, setDays] = useDays();
  const { data, isLoading, isError, refetch } = useExperiments(days);
  return (
    <>
      <WindowSwitch days={days} onChange={setDays} />
      {isLoading && <Empty>{A.console.loading}</Empty>}
      {isError && (
        <Panel>
          <Empty>
            <p className="mb-3">{A.console.failed}</p>
            <AdminButton onClick={() => refetch()}>{A.console.retry}</AdminButton>
          </Empty>
        </Panel>
      )}
      {data && <Report data={data} />}
    </>
  );
}

function Report({ data }: { data: Experiments }) {
  const names = suiteNames(data.experiments);
  const [chosen, setChosen] = useState<string | null>(null);
  const suite = chosen && names.includes(chosen) ? chosen : (names[0] ?? null);
  const [picked, setPicked] = useState<string[]>([]);
  const pick = (id: string) =>
    setPicked((now) =>
      now.includes(id) ? now.filter((p) => p !== id) : [...now, id].slice(-2),
    );
  const columns = suite ? timeline(data.experiments, suite) : [];
  const last = columns.at(-1);
  const byId = new Map(data.experiments.map((e) => [e.id, e]));
  const [older, newer] = picked
    .map((id) => byId.get(id))
    .filter((e): e is Experiment => e !== undefined)
    .sort((a, b) => a.started_at.localeCompare(b.started_at));

  return (
    <>
      {data.experiments.length === 0 ? (
        <Panel>
          <Empty>{T.none}</Empty>
        </Panel>
      ) : (
        <>
          <div className="flex flex-wrap gap-2" role="group" aria-label={T.suite}>
            {names.map((name) => (
              <AdminButton
                key={name}
                variant={name === suite ? "primary" : "quiet"}
                aria-pressed={name === suite}
                onClick={() => setChosen(name)}
              >
                {name}
              </AdminButton>
            ))}
          </div>
          <Section
            title={T.timeline}
            hint={`${suite}: ${columns.length} setup${columns.length === 1 ? "" : "s"}, latest ${pct(last?.mean ?? null)}`}
            open
          >
            {suite && <Timeline suite={suite} columns={columns} />}
            <p className="font-mono text-2xs text-pro-dim">{T.timelineNote}</p>
            <p className="font-mono text-2xs text-pro-dim">
              {last && (last.usd !== null || last.ms !== null)
                ? T.spent(dollars(last.usd), ms(last.ms))
                : T.spentNone}
            </p>
          </Section>
          <Section title={T.list} hint={T.listNote} open>
            {[...data.experiments]
              .sort((a, b) => b.started_at.localeCompare(a.started_at))
              .map((e) => (
                <Run key={e.id} experiment={e} picked={picked.includes(e.id)} onPick={pick} />
              ))}
          </Section>
          <Section
            title={T.compare}
            hint={older && newer ? `${older.id} → ${newer.id}` : T.pickTwo}
            open
          >
            {older && newer ? (
              <Compare older={older.id} newer={newer.id} />
            ) : (
              <Empty>{T.pickTwo}</Empty>
            )}
          </Section>
        </>
      )}
      <p className={SUB}>{T.bench}</p>
      <p className="font-mono text-2xs text-pro-dim">{T.benchNote}</p>
      <BenchSection runs={data.bench} />
    </>
  );
}

function Run({
  experiment: e,
  picked,
  onPick,
}: {
  experiment: Experiment;
  picked: boolean;
  onPick: (id: string) => void;
}) {
  return (
    <Line
      aside={
        <span className="flex flex-col items-end gap-1">
          {pct(passRate(e.suites))} · {e.suites.length} suites
          <AdminButton
            variant={picked ? "primary" : "quiet"}
            aria-pressed={picked}
            aria-label={`${T.compare} ${e.id}`}
            onClick={() => onPick(e.id)}
          >
            {picked ? T.picked : T.compare}
          </AdminButton>
        </span>
      }
    >
      <span className="flex flex-wrap items-center gap-2">
        {adminWhen(e.started_at)}
        {e.label && <span className="text-pro-fg">{e.label}</span>}
        {e.kind === "bench" && <Badge>bench</Badge>}
        {e.backfilled && (
          <span title={T.rebuiltNote}>
            <Badge>{T.rebuilt}</Badge>
          </span>
        )}
        {e.dirty && <Badge tone="warn">{T.dirty}</Badge>}
        {e.partial && <Badge>{T.partial}</Badge>}
      </span>
      <span className="block font-mono text-2xs text-pro-dim">
        {e.id} · setup {e.setup_hash.slice(0, 8)} · {e.git_sha ?? "no commit"}
      </span>
    </Line>
  );
}

function Compare({ older, newer }: { older: string; newer: string }) {
  const a = useExperiment(older);
  const b = useExperiment(newer);
  if (a.isError || b.isError) return <Empty>{A.console.failed}</Empty>;
  if (!a.data || !b.data) return <Empty>{A.console.loading}</Empty>;
  const diff = setupDiff(a.data.manifest, b.data.manifest);
  const cases = flipped(a.data, b.data);
  return (
    <>
      <p className={SUB}>{T.setup}</p>
      {diff.length === 0 ? (
        <p className="text-sm text-pro-muted">{T.sameSetup}</p>
      ) : (
        diff.map((d) => (
          <Line key={d.path} aside={`${d.before} → ${d.after}`}>
            {d.path}
          </Line>
        ))
      )}
      <p className={SUB}>{T.flipped}</p>
      {cases.length === 0 ? (
        <p className="text-sm text-pro-muted">{T.flippedNone}</p>
      ) : (
        cases.map((c) => (
          <Line key={c.suite} aside={`${c.broke.length} ${T.broke} · ${c.fixed.length} ${T.fixed}`}>
            <span className="font-mono text-xs">{c.suite}</span>
            {c.broke.length > 0 && (
              <span className="block text-status-attention">
                {T.broke}: {c.broke.join(", ")}
              </span>
            )}
            {c.fixed.length > 0 && (
              <span className="block text-pro-muted">
                {T.fixed}: {c.fixed.join(", ")}
              </span>
            )}
          </Line>
        ))
      )}
    </>
  );
}

const W = 320;
const H = 170;
const PAD = { left: 34, right: 10, top: 18, bottom: 22 };

/** Pass rate up, one column per setup across; hand-drawn, like the bench's scatter. */
function Timeline({ suite, columns }: { suite: string; columns: Column[] }) {
  const rates = columns.flatMap((c) => c.points.map((p) => p.rate)).filter((r): r is number => r !== null);
  if (rates.length === 0) return <Empty>{T.none}</Empty>;
  const yLo = Math.max(0, Math.floor((Math.min(...rates) - 0.05) * 10) / 10);
  const step = (W - PAD.left - PAD.right) / columns.length;
  const x = (i: number) => PAD.left + step * (i + 0.5);
  const y = (rate: number) => PAD.top + (1 - (rate - yLo) / (1 - yLo || 1)) * (H - PAD.top - PAD.bottom);
  const line = columns
    .map((c, i) => (c.mean === null ? null : `${x(i)},${y(c.mean)}`))
    .filter(Boolean)
    .join(" ");
  const day = (iso: string) => iso.slice(5, 10);
  const labelled = (i: number) => columns.length <= 8 || i === 0 || i === columns.length - 1;

  return (
    <svg
      viewBox={`0 0 ${W} ${H}`}
      className="h-auto w-full"
      role="img"
      aria-label={`${suite}: ${columns
        .map((c) => `${day(firstAt(c))} ${pct(c.mean)}${c.marks.length ? ` ${c.marks.join("")}` : ""}`)
        .join("; ")}`}
    >
      {bands(columns).map((band, i) => (
        <g key={band.from}>
          <rect
            x={PAD.left + step * band.from}
            y={PAD.top}
            width={step * (band.to - band.from + 1)}
            height={H - PAD.top - PAD.bottom}
            className={i % 2 === 0 ? "fill-pro-elevated" : "fill-transparent"}
          />
          <text x={PAD.left + step * band.from + 2} y={H - PAD.bottom - 3} className="fill-pro-dim font-mono" fontSize={6}>
            {band.version ? `v${band.version}` : "dataset"}
          </text>
        </g>
      ))}
      {[yLo, (yLo + 1) / 2, 1].map((r) => (
        <g key={r}>
          <line x1={PAD.left} x2={W - PAD.right} y1={y(r)} y2={y(r)} className="stroke-pro-border" strokeWidth={0.5} />
          <text x={PAD.left - 4} y={y(r) + 3} textAnchor="end" className="fill-pro-dim font-mono" fontSize={8}>
            {pct(r)}
          </text>
        </g>
      ))}
      {line && <polyline points={line} className="fill-none stroke-pro-accent" strokeWidth={1} />}
      {columns.map((c, i) => (
        <g key={c.key}>
          <title>
            {[
              `${adminWhen(firstAt(c))}${c.label ? ` · ${c.label}` : ""}`,
              `${pct(c.mean)} over ${c.points.length} run${c.points.length === 1 ? "" : "s"}`,
              `setup ${c.setup.slice(0, 8)}`,
              c.marks.length ? `changed: ${c.marks.join(" ")}` : "",
            ]
              .filter(Boolean)
              .join("\n")}
          </title>
          {c.points.map(
            (p) =>
              p.rate !== null && (
                <circle key={p.id} cx={x(i)} cy={y(p.rate)} r={2} className="fill-pro-muted" />
              ),
          )}
          {c.mean !== null && (
            <line
              x1={x(i) - Math.min(step / 3, 8)}
              x2={x(i) + Math.min(step / 3, 8)}
              y1={y(c.mean)}
              y2={y(c.mean)}
              className="stroke-pro-accent"
              strokeWidth={2}
            />
          )}
          {c.marks.length > 0 && (
            <text x={x(i)} y={PAD.top - 6} textAnchor="middle" className="fill-pro-fg font-mono" fontSize={7}>
              {c.marks.join("")}
            </text>
          )}
          {labelled(i) && (
            <text x={x(i)} y={H - 8} textAnchor="middle" className="fill-pro-dim font-mono" fontSize={7}>
              {day(firstAt(c))}
            </text>
          )}
        </g>
      ))}
    </svg>
  );
}
