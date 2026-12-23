import { A } from "@/admin/strings";
import {
  adminWhen,
  AdminButton,
  Columns,
  Empty,
  Line,
  Rows,
  Section,
  Tile,
  useDays,
  WindowSwitch,
} from "@/admin/ui";
import { Badge } from "@/components/ui/Badge";
import { Panel } from "@/components/ui/Panel";
import { useUsage, type Usage } from "@/admin/api/console";

const U = A.console.usage;

const pct = (part: number, whole: number) => (whole ? `${Math.round((part / whole) * 100)}%` : "—");
const usd = (n: number) => `$${n.toFixed(2)}`;
const day = (iso: string) => iso.slice(5, 10);

function sumBy<T>(rows: T[], key: (row: T) => string, value: (row: T) => number) {
  const out = new Map<string, number>();
  for (const row of rows) out.set(key(row), (out.get(key(row)) ?? 0) + value(row));
  return [...out.entries()];
}

/** Asks per city next to what the graph holds there: where to sweep next. */
function demandRows(usage: Usage) {
  const upcoming = "error" in usage.graph ? [] : usage.graph.upcoming_by_city;
  const supply = new Map(upcoming.map((c) => [c.city.toLowerCase(), c.n]));
  const rows = usage.locations.map((l) => ({
    city: l.city,
    asks: l.turns,
    empty: l.empty,
    upcoming: supply.get(l.city.toLowerCase()) ?? 0,
  }));
  const asked = new Set(rows.map((r) => r.city.toLowerCase()));
  for (const c of upcoming.slice(0, 10)) {
    if (!asked.has(c.city.toLowerCase())) rows.push({ city: c.city, asks: 0, empty: 0, upcoming: c.n });
  }
  return rows;
}

export function UsageTab() {
  const [days, setDays] = useDays();
  const { data, isLoading, isError, refetch } = useUsage(days);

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
      {data && <UsageReport usage={data} />}
    </>
  );
}

function UsageReport({ usage }: { usage: Usage }) {
  const { users, interactions: it, time_spent: time, funnel, costs } = usage;
  const graph = "error" in usage.graph ? null : usage.graph;
  const demand = demandRows(usage);
  const gaps = demand.filter((r) => r.asks > 0 && (r.upcoming === 0 || r.empty / r.asks > 0.5));
  const costByDay = sumBy(costs.by_day, (c) => c.day, (c) => Number(c.cost));
  const costByProject = sumBy(costs.by_day, (c) => c.project, (c) => Number(c.cost));
  const lastWeek = usage.returning.at(-1)?.week;

  return (
    <>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Tile
          label="upcoming events"
          value={graph ? String(graph.upcoming) : "—"}
          hint={graph ? `${graph.events} in the graph` : U.graphDown}
          tone={graph ? undefined : "attention"}
        />
        <Tile label="active users · 7 days" value={String(users.active_7d)} hint={`${users.total} accounts`} />
        <Tile
          label={`chat turns · ${usage.window_days} days`}
          value={String(it.chat_turns)}
          hint={`${pct(it.anon_turns, it.chat_turns)} anonymous`}
        />
        <Tile
          label="model cost · month"
          value={costs.updated_at ? usd(Number(costs.month)) : "—"}
          hint={`tavily ${usage.tavily_month} credits`}
        />
      </div>
      <p className="font-mono text-2xs text-pro-dim">{A.console.adminLeftOut}</p>

      <Section
        title={U.demand}
        hint={gaps.length ? `${gaps.length} cities asked for with too little: ${gaps.slice(0, 3).map((g) => g.city).join(", ")}` : `${usage.locations.length} cities asked about`}
        tone={gaps.length ? "warn" : undefined}
        open
      >
        <p className="text-sm text-pro-muted">{U.demandNote}</p>
        {demand.length === 0 ? (
          <Empty>No city named yet in this window.</Empty>
        ) : (
          <div className="grid grid-cols-[minmax(0,1fr)_auto_auto_auto] gap-x-4 gap-y-2 text-sm">
            <span className="font-mono text-2xs text-pro-dim">city</span>
            <span className="text-right font-mono text-2xs text-pro-dim">asks</span>
            <span className="text-right font-mono text-2xs text-pro-dim">empty</span>
            <span className="text-right font-mono text-2xs text-pro-dim">upcoming</span>
            {demand.map((r) => {
              const gap = r.asks > 0 && (r.upcoming === 0 || r.empty / r.asks > 0.5);
              return (
                <div key={r.city} className="contents">
                  <span className="flex min-w-0 items-center gap-2 truncate text-pro-fg">
                    {r.city}
                    {gap && <Badge tone="warn">gap</Badge>}
                  </span>
                  <span className="text-right tabular-nums text-pro-fg">{r.asks}</span>
                  <span className="text-right tabular-nums text-pro-muted">{pct(r.empty, r.asks)}</span>
                  <span className="text-right tabular-nums text-pro-muted">{r.upcoming}</span>
                </div>
              );
            })}
          </div>
        )}
      </Section>

      <Section
        title={U.missed}
        hint={usage.missed[0] ? `top: ${usage.missed[0].value} (${usage.missed[0].asks})` : "none recorded"}
      >
        <p className="text-sm text-pro-muted">{U.missedNote}</p>
        {usage.missed.map((m) => (
          <Line key={`${m.kind}:${m.value}`} aside={`${m.asks}×`}>
            <Badge>{m.kind}</Badge> {m.value}
          </Line>
        ))}
      </Section>

      <Section title={U.graph} hint={graph ? `${graph.events} events · ${graph.venues} venues · ${graph.artists} artists` : U.graphDown}>
        {graph ? (
          <>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
              <Tile label="start time known" value={graph.start_time_known_pct != null ? `${graph.start_time_known_pct}%` : "—"} />
              <Tile label="price known" value={graph.price_known_pct != null ? `${graph.price_known_pct}%` : "—"} />
              <Tile label="upcoming" value={String(graph.upcoming)} />
            </div>
            <Columns
              ariaLabel="events added per week"
              items={graph.added_by_week.map((w) => ({ key: w.week, label: day(w.week), value: w.n, title: `${w.week}: ${w.n} added` }))}
            />
            <Rows items={graph.by_source.map((s) => ({ key: s.source, label: s.source, value: s.n }))} />
          </>
        ) : (
          <Empty>{U.graphDown}</Empty>
        )}
      </Section>

      <Section title={U.users} hint={`${users.total} accounts · ${users.new_in_window} new · ${users.active_30d} active in 30 days`}>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Tile label="new in window" value={String(users.new_in_window)} />
          <Tile label="active in window" value={String(users.active_window)} />
          <Tile label="active · 30 days" value={String(users.active_30d)} />
          <Tile label="pro" value={String(users.by_role.pro ?? 0)} hint={`${users.by_role.admin ?? 0} admin`} />
        </div>
        {users.new_by_week.length > 0 && (
          <Columns
            ariaLabel="sign-ups per week"
            items={users.new_by_week.map((w) => ({ key: w.week, label: day(w.week), value: w.n, title: `${w.week}: ${w.n} sign-ups` }))}
          />
        )}
      </Section>

      <Section title={U.interactions} hint={`${it.chat_turns} chat turns · ${it.thumbs_down} down · ${it.thumbs_up} up`}>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Tile label="pro chat turns" value={String(it.pro_chat_turns)} />
          <Tile label="publishes" value={String(it.publishes)} />
          <Tile label="thumbs" value={`${it.thumbs_up} / ${it.thumbs_down}`} hint="up / down" />
          <Tile label="events saved" value={String(it.saved_events)} />
        </div>
        <Columns
          ariaLabel="turns per day"
          items={it.by_day.map((d) => ({
            key: d.day,
            value: d.anon + d.signed + d.pro_chat,
            title: `${d.day}: ${d.anon} anonymous, ${d.signed} signed in, ${d.pro_chat} pro chat`,
          }))}
        />
      </Section>

      <Section title={U.searchesByUser} hint={usage.top_users[0] ? `top: ${usage.top_users[0].turns} turns` : "no signed-in turns"}>
        {usage.top_users.map((u) => (
          <Line key={u.email} aside={`${u.turns} · ${adminWhen(u.last_seen, false)}`}>
            {u.email} {u.role !== "user" && <Badge>{u.role}</Badge>}
          </Line>
        ))}
      </Section>

      <Section title={U.timeSpent} hint={`${time.sessions} sessions · median ${time.median_minutes ?? 0} min`}>
        <p className="text-sm text-pro-muted">{U.signedInOnly} {U.sessionNote}</p>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Tile label="sessions" value={String(time.sessions)} hint={`${time.users} users`} />
          <Tile label="median minutes" value={String(time.median_minutes ?? "—")} />
          <Tile label="median turns" value={String(time.median_turns ?? "—")} />
          <Tile label="total hours" value={String(time.total_hours)} />
        </div>
      </Section>

      <Section
        title={U.returning}
        hint={usage.returning.length ? usage.returning.slice(-3).map((w) => pct(w.returned, w.active)).join(" · ") : "no signed-in weeks yet"}
      >
        <p className="text-sm text-pro-muted">{U.returningNote}</p>
        {usage.returning.map((w) => (
          <Line key={w.week} aside={w.week === lastWeek ? "running" : pct(w.returned, w.active)}>
            week of {w.week}: {w.returned} of {w.active} came back
          </Line>
        ))}
      </Section>

      <Section title={U.funnel} hint={`${funnel.anon_turns} anonymous turns → ${funnel.signups} sign-ups → ${funnel.publishers} publishers`}>
        <Rows
          items={[
            { key: "anon", label: "anonymous chat turns", value: funnel.anon_turns },
            { key: "signups", label: "sign-ups", value: funnel.signups },
            { key: "chatted", label: "sign-ups who chatted", value: funnel.signups_who_chatted },
            { key: "pros", label: "new pros", value: funnel.new_pros },
            { key: "publishers", label: "pros who published", value: funnel.publishers },
          ]}
        />
      </Section>

      <Section title={U.pros} hint={`${usage.pros.length} pros · ${usage.publishers.reduce((n, p) => n + p.created, 0)} events published in window`}>
        {usage.pros.map((p) => (
          <Line key={p.email} aside={`${p.published} published`}>
            {p.email}
            {p.orgs && <span className="text-pro-muted"> · {p.orgs}</span>}
          </Line>
        ))}
        {usage.publishers.length > 0 && <p className="font-mono text-2xs text-pro-dim">in this window</p>}
        {usage.publishers.map((p) => (
          <Line key={p.email ?? "unknown"} aside={adminWhen(p.last, false)}>
            {p.email ?? "unknown"}: {p.created} created{p.refused ? `, ${p.refused} refused` : ""}
          </Line>
        ))}
      </Section>

      <Section title={U.costs} hint={costs.updated_at ? `${usd(Number(costs.month))} this month` : "waiting for make traces"}>
        <p className="text-sm text-pro-muted">
          {costs.updated_at ? U.costsUpdated(adminWhen(costs.updated_at)) : U.costsWaiting} {U.budget}
        </p>
        {costByDay.length > 0 && (
          <Columns
            ariaLabel="model cost per day"
            items={costByDay.map(([d, cost]) => ({ key: d, value: cost, title: `${d}: ${usd(cost)}` }))}
          />
        )}
        <Rows items={costByProject.map(([project, cost]) => ({ key: project, label: project, value: cost, hint: usd(cost) }))} />
        <Line aside={`${usage.tavily_month} credits`}>Tavily (sweeps) this month</Line>
      </Section>
    </>
  );
}
