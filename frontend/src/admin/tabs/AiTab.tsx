import { Link } from "react-router-dom";
import {
  aiOpportunities,
  legs,
  ms,
  passRate,
  pct,
  pointsChange,
  ratio,
  rates,
  regressionRate,
  suites,
  suitesRate,
  tagRate,
  usd,
  type Suite,
} from "@/admin/tabs/metrics";
import { A } from "@/admin/strings";
import {
  adminWhen,
  AdminButton,
  Columns,
  Empty,
  Findings,
  Line,
  Pairs,
  Rows,
  Section,
  Tile,
  Unavailable,
  useDays,
  WindowSwitch,
} from "@/admin/ui";
import { Badge } from "@/components/ui/Badge";
import { Panel } from "@/components/ui/Panel";
import { useAi, type Ai, type Percentiles } from "@/admin/api/console";

const T = A.console.ai;

/** Small mono heading inside a section. */
const Sub = ({ children }: { children: React.ReactNode }) => (
  <p className="font-mono text-2xs uppercase tracking-[0.11em] text-pro-dim">{children}</p>
);

const LINK = "self-start text-sm text-pro-accent underline underline-offset-2 hover:opacity-80";

/**
 * AI engineering metrics (docs/plans/done/admin-metrics.md): how well the
 * retriever and the publisher do their jobs, how reliable and costly they
 * are, and what the labeled eval runs say. Accuracy comes only from labeled
 * cases; live rates are labelled proxies; what nothing measures yet says so.
 */
export function AiTab() {
  const [days, setDays] = useDays();
  const { data, isLoading, isError, refetch } = useAi(days);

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
      {data && <AiReport ai={data} />}
    </>
  );
}

/** "12 classifier cases", or why there is no number. */
const cases = (n: number, what: string) => (n ? `${n} ${what} cases` : "no run stored yet");

function LatencyTable({ rows }: { rows: { label: string; p: Percentiles }[] }) {
  return (
    <div className="grid grid-cols-[minmax(0,1fr)_auto_auto_auto] gap-x-4 gap-y-2 text-sm">
      <span className="font-mono text-2xs text-pro-dim">timed</span>
      <span className="text-right font-mono text-2xs text-pro-dim">p50</span>
      <span className="text-right font-mono text-2xs text-pro-dim">p95</span>
      <span className="text-right font-mono text-2xs text-pro-dim">p99</span>
      {rows.map((row) => (
        <div key={row.label} className="contents">
          <span className="min-w-0 truncate text-pro-fg">{row.label}</span>
          <span className="text-right tabular-nums text-pro-muted">{ms(row.p.p50)}</span>
          <span className="text-right tabular-nums text-pro-fg">{ms(row.p.p95)}</span>
          <span className="text-right tabular-nums text-pro-muted">{ms(row.p.p99)}</span>
        </div>
      ))}
    </div>
  );
}

function SuiteTable({ all }: { all: Suite[] }) {
  return (
    <div className="grid grid-cols-[minmax(0,1fr)_auto_auto_auto] gap-x-4 gap-y-2 text-sm">
      <span className="font-mono text-2xs text-pro-dim">suite</span>
      <span className="text-right font-mono text-2xs text-pro-dim">cases</span>
      <span className="text-right font-mono text-2xs text-pro-dim">pass</span>
      <span className="text-right font-mono text-2xs text-pro-dim">before</span>
      {all.map((s) => (
        <div key={s.name} className="contents">
          <span className="flex min-w-0 items-center gap-2 truncate text-pro-fg">
            {s.name}
            {s.broke.length > 0 && <Badge tone="warn">{s.broke.length} broke</Badge>}
          </span>
          <span className="text-right tabular-nums text-pro-muted">
            {s.latest.passed + s.latest.failed + s.latest.xfailed}
          </span>
          <span className="text-right tabular-nums text-pro-fg">{pct(s.rate)}</span>
          <span className="text-right tabular-nums text-pro-muted">{pct(s.previousRate)}</span>
        </div>
      ))}
    </div>
  );
}

function AiReport({ ai }: { ai: Ai }) {
  const days = ai.window_days;
  const r = ai.retriever;
  const p = ai.publisher;
  const improve = aiOpportunities(ai);
  const all = suites(ai);
  const regression = regressionRate(all);
  const lastRun = ai.evals.latest.map((run) => run.ran_at).sort().at(-1);
  const evalRate = passRate(ai.evals.latest);
  const classifier = ai.evals.latest.find((run) => run.suite === "classifier");

  const success = rates(r.success, r.turns);
  const labeled = ratio(r.labels.right, r.labels.right + r.labels.wrong);
  const intent = suitesRate(ai, ["classifier"]);
  const query = suitesRate(ai, ["query_generation", "retrieval", "retrieval_vector"]);
  const multi = tagRate(classifier, "multi_turn");
  const clarifier = suitesRate(ai, ["clarifier"]);
  const askBack = tagRate(classifier, "clarification");
  const grounded = suitesRate(ai, ["answer_quality"]);
  const resolver = suitesRate(ai, ["resolver"]);
  const coverage = legs(ai);

  const published = rates(p.published, p.creates);
  const refused = rates(
    { now: p.creates.now - p.published.now, prev: p.creates.prev - p.published.prev },
    p.creates,
  );
  const editsOk = rates(p.edits_ok, p.edits);
  const clean = rates(
    { now: r.all_turns.now - r.errored.now, prev: r.all_turns.prev - r.errored.prev },
    r.all_turns,
  );
  const errors = rates(r.errored, r.all_turns);
  const timeouts = rates(r.timeouts, r.all_turns);
  const http = rates(r.http.failed, r.http.requests);

  // Production only: the local projects (evals, sweeps, dev) cost money too,
  // but none of it is a user's task.
  const prod = ai.costs.by_project.filter((c) => c.project.startsWith("prod-"));
  const prodCost = prod.reduce((n, c) => n + Number(c.cost), 0);
  const prodTokens = prod.reduce((n, c) => n + Number(c.tokens ?? 0), 0);
  const tasks = r.success.now + p.published.now;
  const perTask = ai.costs.updated_at ? ratio(prodCost, tasks) : null;
  const tokensPerTask = ai.costs.updated_at && prodTokens ? ratio(prodTokens, tasks) : null;

  const runsBySuite = new Map<string, Ai["evals"]["runs"]>();
  for (const run of ai.evals.runs) {
    runsBySuite.set(run.suite, [...(runsBySuite.get(run.suite) ?? []), run]);
  }

  return (
    <>
      <Findings title={T.improve} none={T.improveNone} note={T.improveNote} items={improve} />

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Tile
          label="task success · live"
          value={pct(success.now)}
          hint={pointsChange(success.now, success.prev, days)}
        />
        <Tile
          label="eval pass rate"
          value={pct(evalRate)}
          hint={lastRun ? `last run ${adminWhen(lastRun, false)}` : "no run stored yet"}
          tone={lastRun ? undefined : "attention"}
        />
        <Tile
          label="answer time · p95"
          value={ms(r.latency.p95)}
          hint={`before: ${ms(r.latency_prev.p95)}`}
        />
        <Tile
          label="publication success"
          value={pct(published.now)}
          hint={pointsChange(published.now, published.prev, days)}
        />
      </div>
      <p className="font-mono text-2xs text-pro-dim">{A.console.adminLeftOut}</p>

      <Section
        title={T.retriever}
        hint={`${r.turns.now} searches · ${pct(success.now)} found events · intent ${pct(intent.rate)}`}
        open
      >
        <p className="text-sm text-pro-muted">{T.proxyNote}</p>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Tile
            label="task success · live"
            value={pct(success.now)}
            hint={`${r.success.now} of ${r.turns.now} searches`}
          />
          <Tile
            label="task success · labeled"
            value={pct(labeled)}
            hint={`${r.labels.right + r.labels.wrong} turns you judged`}
          />
          <Tile label="intent accuracy" value={pct(intent.rate)} hint={cases(intent.n, "classifier")} />
          <Tile label="entity P / R / F1" value="—" hint="no per-field result yet" />
          <Tile
            label="query and parameters"
            value={pct(query.rate)}
            hint={cases(query.n, "query and retrieval")}
          />
          <Tile
            label="multi-turn constraints"
            value={pct(multi?.rate ?? null)}
            hint={multi ? `${multi.n} cases with a history` : "no run stored yet"}
          />
          <Tile
            label="clarification"
            value={pct(clarifier.rate)}
            hint={
              cases(clarifier.n, "clarifier") +
              (askBack ? ` · asking back ${pct(askBack.rate)} of ${askBack.n}` : "")
            }
          />
          <Tile label="grounded answers" value={pct(grounded.rate)} hint={cases(grounded.n, "composer")} />
        </div>
        <Line aside={`${pct(ratio(r.clarified.now, r.turns.now))} of searches`}>
          Live, the chat asked back {r.clarified.now} times
        </Line>

        <Sub>template coverage · labeled retrieval cases per leg</Sub>
        {coverage.length > 0 ? (
          <Rows
            items={coverage.map((l) => ({
              key: l.leg,
              label: l.leg,
              value: l.n,
              hint: `${l.n} cases · ${pct(l.rate)} pass`,
            }))}
          />
        ) : (
          <Empty>No retrieval run stored yet.</Empty>
        )}

        <Sub>outcomes · this window and the one before</Sub>
        <Pairs
          items={[
            { key: "found", label: "found events", now: r.success.now, prev: r.success.prev },
            { key: "empty", label: "found nothing", now: r.empty.now, prev: r.empty.prev },
            { key: "error", label: "pipeline error", now: r.errored.now, prev: r.errored.prev },
          ]}
        />
        {r.by_day.length > 0 && (
          <Columns
            ariaLabel="searches per day"
            items={r.by_day.map((d) => ({
              key: d.day,
              value: d.turns,
              title: `${d.day}: ${d.turns} searches, ${d.success} found events, ${d.empty} empty, ${d.errored} errors`,
            }))}
          />
        )}
      </Section>

      <Section
        title={T.publisher}
        hint={`${p.creates.now} publishes · ${pct(published.now)} published · ${p.edits.now} edits`}
      >
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Tile
            label="publication success"
            value={pct(published.now)}
            hint={`${p.published.now} of ${p.creates.now} · ${pointsChange(published.now, published.prev, days)}`}
          />
          <Tile
            label="rejection rate"
            value={pct(refused.now)}
            hint={`${p.creates.now - p.published.now} refused by the writer`}
          />
          <Tile label="edits saved" value={pct(editsOk.now)} hint={`${p.edits_ok.now} of ${p.edits.now}`} />
          <Tile label="human corrections" value="—" hint="extracted draft not kept" />
          <Tile label="first-pass acceptance" value="—" hint="extracted draft not kept" />
          <Tile label="field-level accuracy" value="—" hint="extracted draft not kept" />
          <Tile label="multimodal extraction F1" value="—" hint="no labeled set" />
          <Tile
            label="entity resolution F1"
            value="—"
            hint={resolver.n ? `nearest: resolver cases ${pct(resolver.rate)}` : "no labeled matches"}
          />
          <Tile label="dedup P / R / F1" value="—" hint="no verdicts yet" />
        </div>
        <Sub>writer verdicts in this window</Sub>
        {p.by_verdict.length > 0 ? (
          <Rows
            items={p.by_verdict.map((v) => ({
              key: `${v.kind}:${v.verdict}`,
              label: `${v.kind} · ${v.verdict}`,
              value: v.n,
            }))}
          />
        ) : (
          <Empty>No publish or edit in this window.</Empty>
        )}
        {p.by_day.length > 0 && (
          <Columns
            ariaLabel="publishes per day"
            items={p.by_day.map((d) => ({
              key: d.day,
              value: d.published + d.refused,
              title: `${d.day}: ${d.published} written, ${d.refused} refused`,
            }))}
          />
        )}
      </Section>

      <Section
        title={T.reliability}
        hint={`errors ${pct(errors.now)} · p95 ${ms(r.latency.p95)} · ${perTask !== null ? `${usd(perTask)} per task` : "cost unknown"}`}
      >
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Tile
            label="turns without error"
            value={pct(clean.now)}
            hint={pointsChange(clean.now, clean.prev, days)}
          />
          <Tile label="error rate" value={pct(errors.now)} hint={`${r.errored.now} of ${r.all_turns.now} turns`} />
          <Tile label="timeout rate" value={pct(timeouts.now)} hint={`${r.timeouts.now} timed out`} />
          <Tile
            label="failed requests"
            value={pct(http.now)}
            hint={`${r.http.failed.now} of ${r.http.requests.now} · ${r.http.server_errors.now} 5xx`}
          />
          <Tile label="retry rate" value="—" hint="retries are not counted" />
          <Tile
            label="cost per successful task"
            value={perTask !== null ? usd(perTask) : "—"}
            hint={ai.costs.updated_at ? `${usd(prodCost)} over ${tasks} tasks` : "no cost recorded"}
          />
          <Tile
            label="tokens per successful task"
            value={tokensPerTask !== null ? String(Math.round(tokensPerTask)) : "—"}
            hint={ai.costs.updated_at ? `${prodTokens} tokens` : "no cost recorded"}
          />
          <Tile label="human review time" value="—" hint="the form is not timed" />
        </div>
        <Sub>latency</Sub>
        <LatencyTable
          rows={[
            { label: "retriever turn", p: r.latency },
            { label: "retriever turn, window before", p: r.latency_prev },
            { label: "whole answer (gateway)", p: r.gateway_latency },
            { label: "publish write", p: p.latency },
          ]}
        />
        {r.error_kinds.length > 0 && (
          <>
            <Sub>errors by kind</Sub>
            <Rows items={r.error_kinds.map((e) => ({ key: e.kind, label: e.kind, value: e.n }))} />
          </>
        )}
        <Sub>model cost by project · this window</Sub>
        <p className="text-sm text-pro-muted">{T.costNote}</p>
        {ai.costs.by_project.length > 0 ? (
          <Rows
            items={ai.costs.by_project.map((c) => ({
              key: c.project,
              label: c.project,
              value: Number(c.cost),
              hint: usd(Number(c.cost)),
            }))}
          />
        ) : (
          <Empty>No model cost recorded in this window.</Empty>
        )}
      </Section>

      <Section
        title={T.evals}
        hint={
          all.length
            ? `${all.length} suites · ${pct(evalRate)} pass · regressions ${pct(regression.rate)}`
            : T.noRuns
        }
        tone={regression.broke > 0 ? "warn" : undefined}
        open={regression.broke > 0}
      >
        <p className="text-sm text-pro-muted">{T.evalsNote}</p>
        {all.length === 0 ? (
          <Empty>{T.noRuns}</Empty>
        ) : (
          <>
            <SuiteTable all={all} />
            <Line aside={`${regression.broke} of ${regression.held}`}>
              Regression rate: of the cases that passed in the run before, {pct(regression.rate)} fail now
            </Line>
            {all
              .filter((s) => s.broke.length > 0 || s.fixed.length > 0 || s.latest.failed > 0)
              .map((s) => (
                <div key={s.name} className="flex flex-col gap-1.5">
                  <Sub>{s.name}</Sub>
                  {s.broke.length > 0 && <Line aside="broke">{s.broke.join(", ")}</Line>}
                  {s.fixed.length > 0 && <Line aside="fixed">{s.fixed.join(", ")}</Line>}
                  {s.latest.cases.filter((c) => c.outcome === "failed").length > 0 && (
                    <Line aside="failing">
                      {s.latest.cases
                        .filter((c) => c.outcome === "failed")
                        .map((c) => c.id)
                        .join(", ")}
                    </Line>
                  )}
                </div>
              ))}
          </>
        )}
      </Section>

      <Section title={T.versions} hint={`${ai.evals.runs.length} runs stored`}>
        <p className="text-sm text-pro-muted">{T.versionsNote}</p>
        {[...runsBySuite.entries()].map(([suite, runs]) => (
          <div key={suite} className="flex flex-col gap-2">
            <Sub>{suite}</Sub>
            <Rows
              items={runs.slice(0, 6).map((run) => {
                const rate = passRate([run]);
                return {
                  key: `${suite}:${run.ran_at}`,
                  label: `${adminWhen(run.ran_at, false)} · ${[run.prompt_version, run.model, run.git_sha].filter(Boolean).join(" · ") || "no version"}`,
                  value: rate === null ? 0 : rate * 100,
                  hint: pct(rate),
                };
              })}
            />
          </div>
        ))}
        {ai.evals.runs.length === 0 && <Empty>{T.noRuns}</Empty>}
      </Section>

      <Section title={T.labels} hint={`${r.labels.right} right · ${r.labels.wrong} wrong`}>
        <p className="text-sm text-pro-muted">{T.labelsNote}</p>
        {r.labels.by_mode.length > 0 && (
          <Rows items={r.labels.by_mode.map((m) => ({ key: m.mode, label: m.mode, value: m.n }))} />
        )}
        <Link to="/admin/reviews" className={LINK}>
          Label more turns in Reviews
        </Link>
      </Section>

      <Section title={T.unavailable} hint={`${T.unavailableList.length + (ai.costs.updated_at ? 0 : 1)} metrics`}>
        <p className="text-sm text-pro-muted">{T.unavailableNote}</p>
        <Unavailable items={T.unavailableList} />
        {!ai.costs.updated_at && (
          <Unavailable
            items={[
              {
                metric: "Token use and cost per successful task",
                why: "no model cost is recorded",
                unlock: "Fly tracing secrets, then make traces (production-tracing.md)",
              },
            ]}
          />
        )}
      </Section>
    </>
  );
}
