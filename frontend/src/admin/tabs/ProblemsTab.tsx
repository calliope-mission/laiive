import { Link } from "react-router-dom";
import { A } from "@/admin/strings";
import { triage } from "@/admin/tabs/triage";
import {
  adminWhen,
  AdminButton,
  Empty,
  Line,
  Rows,
  Section,
  useDays,
  WindowSwitch,
} from "@/admin/ui";
import { Badge } from "@/components/ui/Badge";
import { Panel } from "@/components/ui/Panel";
import { useProblems, type Problems, type ServiceHealth } from "@/admin/api/console";

const P = A.console.problems;
const FLY = ["laiive-gateway", "laiive-retriever", "laiive-pusher"];

const seconds = (ms: number | null) => (ms == null ? "—" : `${(ms / 1000).toFixed(1)} s`);

function Health({ name, health }: { name: string; health: ServiceHealth }) {
  const checks = Object.entries(health.body?.checks ?? {});
  return (
    <Line aside={health.status ?? "no answer"}>
      <span className="flex flex-wrap items-center gap-2">
        {name}
        {checks.map(([check, state]) => (
          <Badge key={check} tone={state === "ok" ? "good" : "bad"}>
            {check}
          </Badge>
        ))}
        {health.status === null && <Badge tone="bad">down</Badge>}
      </span>
    </Line>
  );
}

export function ProblemsTab() {
  const [days, setDays] = useDays();
  const { data, isLoading, isError, refetch } = useProblems(days);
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
      {data && <ProblemsReport p={data} />}
    </>
  );
}

function ProblemsReport({ p }: { p: Problems }) {
  const { urgent, important } = triage(p);
  const healthy = p.health.retriever.status === 200 && p.health.pusher.status === 200;
  const emptyShare = p.empty.searches ? Math.round((p.empty.empty / p.empty.searches) * 100) : 0;

  return (
    <>
      <Panel className="flex flex-col gap-3 p-5">
        {urgent.length === 0 && important.length === 0 && (
          <p className="text-md text-status-published">{P.allClear}</p>
        )}
        {urgent.length > 0 && (
          <div role="alert" className="flex flex-col gap-1.5">
            <Badge tone="bad">{P.urgent}</Badge>
            {urgent.map((line) => (
              <p key={line} className="text-md leading-[1.45] text-status-rejected">{line}</p>
            ))}
          </div>
        )}
        {important.length > 0 && (
          <div className="flex flex-col gap-1.5">
            <Badge tone="warn">{P.important}</Badge>
            {important.map((line) => (
              <p key={line} className="text-md leading-[1.45] text-pro-fg">{line}</p>
            ))}
          </div>
        )}
      </Panel>
      <p className="font-mono text-2xs text-pro-dim">{A.console.adminLeftOut}</p>

      <Section title={P.health} hint={healthy ? "all services answer" : "a service is down"} tone={healthy ? undefined : "bad"} open={!healthy}>
        <Health name="Retriever" health={p.health.retriever} />
        <Health name="Pusher" health={p.health.pusher} />
        <Line aside={adminWhen(p.telemetry.last_eval_record)}>last answer recorded</Line>
        <Line aside={adminWhen(p.telemetry.last_log)}>last request logged</Line>
      </Section>

      <Section
        title={P.downs}
        hint={`${p.downs.length} in window · ${p.downs.filter((d) => !d.labeled).length} not labeled`}
        tone={p.downs.some((d) => !d.labeled) ? "warn" : undefined}
      >
        {p.downs.length === 0 && <Empty>No thumbs-down in this window.</Empty>}
        {p.downs.map((d) => (
          <Line key={d.request_id} aside={adminWhen(d.created_at, false)}>
            <p className="font-medium">{d.question ?? "(no question)"}</p>
            {d.reason && <p className="text-status-attention">“{d.reason}”</p>}
            {d.answer && <p className="line-clamp-3 text-pro-muted">{d.answer}</p>}
            <p className="mt-1 flex items-center gap-2">
              <Badge>{d.row_count ?? 0} events</Badge>
              {d.labeled ? (
                <Badge tone="good">labeled</Badge>
              ) : (
                <Link to="/admin/reviews/answers/down" className="text-pro-accent underline-offset-2 hover:underline">
                  {P.label}
                </Link>
              )}
            </p>
          </Line>
        ))}
      </Section>

      <Section title={P.errors} hint={`${p.errors.length} answers with errors`} tone={p.errors.length ? "warn" : undefined}>
        {p.errors.length === 0 && <Empty>No pipeline errors in this window.</Empty>}
        {p.errors.map((e) => (
          <Line key={e.request_id} aside={adminWhen(e.created_at, false)}>
            <p>{e.question ?? "(no question)"}</p>
            <p className="font-mono text-2xs text-status-rejected">{e.errors.join(" · ")}</p>
          </Line>
        ))}
      </Section>

      <Section title={P.http} hint={`${p.http.reduce((n, h) => n + h.n, 0)} requests failed · ${p.http_5xx_24h} server errors today`} tone={p.http_5xx_24h ? "bad" : undefined}>
        {p.http.length === 0 && <Empty>No failed requests in this window.</Empty>}
        {p.http.map((h) => (
          <Line key={`${h.status}${h.route}`} aside={`${h.n}× · ${adminWhen(h.last, false)}`}>
            <Badge tone={h.status >= 500 ? "bad" : h.status === 429 ? "quiet" : "warn"}>{h.status}</Badge> {h.route}
          </Line>
        ))}
      </Section>

      <Section title={P.empty} hint={`${emptyShare}% of ${p.empty.searches} searches found nothing`} tone={emptyShare > 40 ? "warn" : undefined}>
        <Rows items={p.empty.by_city.map((c) => ({ key: c.city, label: c.city, value: c.n }))} />
        {p.empty.recent.map((e) => (
          <Line key={e.request_id} aside={adminWhen(e.created_at, false)}>{e.question ?? "(no question)"}</Line>
        ))}
      </Section>

      <Section title={P.slow} hint={`half under ${seconds(p.latency.p50)} · 1 in 20 over ${seconds(p.latency.p95)}`}>
        {p.slow.map((s) => (
          <Line key={s.request_id} aside={seconds(s.latency_ms)}>{s.question ?? "(no question)"}</Line>
        ))}
      </Section>

      <Section title={P.publishes} hint={`${p.publishes_failed.length} in window · ${p.publishes_failed_24h} today`} tone={p.publishes_failed_24h ? "bad" : undefined}>
        {p.publishes_failed.length === 0 && <Empty>No failed publishes in this window.</Empty>}
        {p.publishes_failed.map((f) => (
          <Line key={`${f.created_at}${f.name}`} aside={adminWhen(f.created_at, false)}>
            <Badge tone="bad">{f.verdict}</Badge> {f.name ?? f.kind} · {f.email ?? "unknown"}
            {f.message && <p className="text-pro-muted">{f.message}</p>}
          </Line>
        ))}
      </Section>

      <Section title={P.sweeps} hint={`${p.sweeps_failed.length} failed`} tone={p.sweeps_failed.length ? "warn" : undefined}>
        {p.sweeps_failed.length === 0 && <Empty>No failed sweeps in this window.</Empty>}
        {p.sweeps_failed.map((s) => (
          <Line key={s.id} aside={adminWhen(s.created_at, false)}>
            {s.city}
            {s.error && <p className="text-pro-muted">{s.error}</p>}
          </Line>
        ))}
      </Section>

      <Section title={P.logs} hint={P.logsNote}>
        {FLY.map((app) => (
          <a
            key={app}
            href={`https://fly.io/apps/${app}/monitoring`}
            target="_blank"
            rel="noopener noreferrer"
            className="text-md text-pro-accent underline-offset-2 hover:underline"
          >
            {app}
          </a>
        ))}
      </Section>
    </>
  );
}
