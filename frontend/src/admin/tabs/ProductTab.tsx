import { Link } from "react-router-dom";
import {
  change,
  ms,
  pct,
  pointsChange,
  productOpportunities,
  ratio,
  rates,
  retention,
} from "@/admin/tabs/metrics";
import { A } from "@/admin/strings";
import {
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
import { Panel } from "@/components/ui/Panel";
import { useProduct, type GraphStats, type Product } from "@/admin/api/console";
import { genreFamily } from "@/lib/genreFamily";

const P = A.console.product;

const Sub = ({ children }: { children: React.ReactNode }) => (
  <p className="font-mono text-2xs uppercase tracking-[0.11em] text-pro-dim">{children}</p>
);

const LINK = "self-start text-sm text-pro-accent underline underline-offset-2 hover:opacity-80";

/**
 * Product analytics (docs/plans/done/admin-metrics.md): who comes and comes back,
 * whether they find a night, how the conversation feels, and whether
 * promoters keep the supply up. People are signed-in users until the browser
 * carries an anonymous id (phase 2); what nothing measures says so.
 */
export function ProductTab() {
  const [days, setDays] = useDays();
  const { data, isLoading, isError, refetch } = useProduct(days);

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
      {data && <ProductReport product={data} />}
    </>
  );
}

/** Upcoming events per colour family; a night with no genre is "no genre". */
function families(rows: GraphStats["upcoming_by_genre"]): [string, number][] {
  const out = new Map<string, number>();
  for (const row of rows ?? []) {
    const family = row.genre ? genreFamily([row.genre]) : "no genre";
    out.set(family, (out.get(family) ?? 0) + row.n);
  }
  return [...out.entries()].sort((a, b) => b[1] - a[1]);
}

/** One cohort cell: "40%" of the users whose period is over, "—" while none is. */
const cohortCell = (back: number, size: number) => (size ? pct(back / size) : "—");

function ProductReport({ product }: { product: Product }) {
  const days = product.window_days;
  const { users, sessions: s, discovery: d, publishers: pub } = product;
  const improve = productOpportunities(product);
  const graph = "error" in product.graph ? null : product.graph;

  const activation = rates(users.activation.activated, users.activation.signups);
  const d1 = retention(product, 1);
  const d7 = retention(product, 7);
  const d30 = retention(product, 30);
  const zero = rates(d.empty, d.searches);
  const abandoned = rates(s.abandoned, s.sessions);
  const reformulated = rates(s.reformulated, s.sessions);
  const failed = rates(product.errors.failed, product.errors.requests);
  const completion = rates(pub.published, pub.submissions);
  const publisherRetention = ratio(pub.returning, pub.active.prev);
  const genres = families(graph?.upcoming_by_genre);

  return (
    <>
      <Findings title={P.improve} none={P.improveNone} items={improve} />

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Tile label={`new users · ${days} days`} value={String(users.new.now)} hint={change(users.new, days)} />
        <Tile label="active users · 7 days" value={String(users.wau.now)} hint={change(users.wau, 7)} />
        <Tile
          label="activation"
          value={pct(activation.now)}
          hint={`${users.activation.activated.now} of ${users.activation.signups.now} sign-ups`}
        />
        <Tile
          label="searches finding nothing"
          value={pct(zero.now)}
          hint={pointsChange(zero.now, zero.prev, days)}
        />
      </div>
      <p className="font-mono text-2xs text-pro-dim">{A.console.adminLeftOut}</p>

      <Section
        title={P.growth}
        hint={`${users.new.now} new · ${users.wau.now} weekly · ${users.mau.now} monthly · D7 ${pct(d7.rate)}`}
        open
      >
        <p className="text-sm text-pro-muted">{P.signedInNote}</p>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Tile label="new users" value={String(users.new.now)} hint={change(users.new, days)} />
          <Tile label="daily active · average" value={String(users.dau_avg.now)} hint={`before: ${users.dau_avg.prev}`} />
          <Tile label="weekly active" value={String(users.wau.now)} hint={change(users.wau, 7)} />
          <Tile label="monthly active" value={String(users.mau.now)} hint={change(users.mau, 30)} />
          <Tile
            label="activation"
            value={pct(activation.now)}
            hint={`found an event within 7 days · ${pointsChange(activation.now, activation.prev, days)}`}
          />
          <Tile label="D1 retention" value={pct(d1.rate)} hint={`${d1.n} users with a full day`} />
          <Tile label="D7 retention" value={pct(d7.rate)} hint={`${d7.n} users with a full week`} />
          <Tile label="D30 retention" value={pct(d30.rate)} hint={`${d30.n} users with 30 full days`} />
        </div>
        {users.by_day.length > 0 && (
          <Columns
            ariaLabel="signed-in users per day"
            items={users.by_day.map((u) => ({
              key: u.day,
              value: u.users,
              title: `${u.day}: ${u.users} signed-in users, ${u.anon_turns} anonymous turns`,
            }))}
          />
        )}

        <Sub>cohorts by sign-up week</Sub>
        <p className="text-sm text-pro-muted">{P.cohortsNote}</p>
        {users.cohorts.length === 0 ? (
          <Empty>No sign-up in the last 12 weeks.</Empty>
        ) : (
          <div className="grid grid-cols-[minmax(0,1fr)_auto_auto_auto_auto] gap-x-4 gap-y-2 text-sm">
            <span className="font-mono text-2xs text-pro-dim">week</span>
            <span className="text-right font-mono text-2xs text-pro-dim">users</span>
            <span className="text-right font-mono text-2xs text-pro-dim">D1</span>
            <span className="text-right font-mono text-2xs text-pro-dim">D7</span>
            <span className="text-right font-mono text-2xs text-pro-dim">D30</span>
            {users.cohorts.map((c) => (
              <div key={c.week} className="contents">
                <span className="text-pro-fg">{c.week}</span>
                <span className="text-right tabular-nums text-pro-muted">{c.size}</span>
                <span className="text-right tabular-nums text-pro-fg">{cohortCell(c.d1, c.size_d1)}</span>
                <span className="text-right tabular-nums text-pro-fg">{cohortCell(c.d7, c.size_d7)}</span>
                <span className="text-right tabular-nums text-pro-fg">{cohortCell(c.d30, c.size_d30)}</span>
              </div>
            ))}
          </div>
        )}

        <Sub>feature adoption</Sub>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Tile label="events saved" value={String(d.saved.now)} hint={change(d.saved, days)} />
          <Tile label="answers rated" value={String(d.thumbs.now)} hint={change(d.thumbs, days)} />
          <Tile label="map view" value="—" hint="not reported yet" />
          <Tile label="shares" value="—" hint="not reported yet" />
        </div>
        <Link to={`/admin/usage?days=${days}`} className={LINK}>
          Returning users week by week are in Usage
        </Link>
      </Section>

      <Section
        title={P.discovery}
        hint={`${d.with_results.now} discoveries · ${pct(zero.now)} empty · ${s.turns_to_success_median ?? "—"} turns to the first hit`}
      >
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Tile
            label="successful discoveries"
            value={String(d.with_results.now)}
            hint={`searches that found events · ${change(d.with_results, days)}`}
          />
          <Tile label="zero-result rate" value={pct(zero.now)} hint={pointsChange(zero.now, zero.prev, days)} />
          <Tile
            label="turns to first hit"
            value={s.turns_to_success_median === null ? "—" : String(s.turns_to_success_median)}
            hint="median, signed-in conversations"
          />
          <Tile label="conversational searches" value={String(d.searches.now)} hint={change(d.searches, days)} />
          <Tile
            label="search abandonment"
            value={pct(abandoned.now)}
            hint={`${s.abandoned.now} of ${s.sessions.now} conversations`}
          />
          <Tile
            label="asked again"
            value={pct(reformulated.now)}
            hint={`${s.reformulated.now} conversations reformulated`}
          />
          <Tile label="event detail views" value="—" hint="not reported yet" />
          <Tile label="outbound clicks" value="—" hint="not reported yet" />
        </div>

        <Sub>funnel · this window and the one before</Sub>
        <Pairs
          items={[
            { key: "searches", label: "searches", now: d.searches.now, prev: d.searches.prev },
            { key: "found", label: "found events", now: d.with_results.now, prev: d.with_results.prev },
            { key: "saved", label: "saved an event", now: d.saved.now, prev: d.saved.prev },
          ]}
        />
        <p className="text-sm text-pro-muted">{P.sessionsNote}</p>

        <Sub>what people asked for</Sub>
        <p className="text-sm text-pro-muted">{P.kindsNote}</p>
        {d.by_kind.length === 0 ? (
          <Empty>No search in this window.</Empty>
        ) : (
          <div className="grid grid-cols-[minmax(0,1fr)_auto_auto] gap-x-4 gap-y-2 text-sm">
            <span className="font-mono text-2xs text-pro-dim">asked by</span>
            <span className="text-right font-mono text-2xs text-pro-dim">searches</span>
            <span className="text-right font-mono text-2xs text-pro-dim">empty</span>
            {d.by_kind.map((k) => (
              <div key={k.kind} className="contents">
                <span className="text-pro-fg">{k.kind}</span>
                <span className="text-right tabular-nums text-pro-fg">{k.searches}</span>
                <span className="text-right tabular-nums text-pro-muted">{pct(ratio(k.empty, k.searches))}</span>
              </div>
            ))}
          </div>
        )}
        {d.by_day.length > 0 && (
          <Columns
            ariaLabel="searches per day"
            items={d.by_day.map((x) => ({
              key: x.day,
              value: x.searches,
              title: `${x.day}: ${x.searches} searches, ${x.empty} found nothing`,
            }))}
          />
        )}
      </Section>

      <Section
        title={P.ux}
        hint={`p95 ${ms(product.latency.p95)} · ${pct(failed.now)} failed requests · ${s.clarifications_per_session} clarifications per conversation`}
      >
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Tile label="response · p50" value={ms(product.latency.p50)} hint={`before: ${ms(product.latency_prev.p50)}`} />
          <Tile label="response · p95" value={ms(product.latency.p95)} hint={`before: ${ms(product.latency_prev.p95)}`} />
          <Tile label="response · p99" value={ms(product.latency.p99)} hint={`before: ${ms(product.latency_prev.p99)}`} />
          <Tile
            label="clarifications"
            value={String(s.clarifications_per_session)}
            hint="per signed-in conversation"
          />
          <Tile
            label="conversation abandonment"
            value={pct(abandoned.now)}
            hint={pointsChange(abandoned.now, abandoned.prev, days)}
          />
          <Tile
            label="API errors"
            value={pct(failed.now)}
            hint={`${product.errors.failed.now} of ${product.errors.requests.now} requests`}
          />
          <Tile label="time to first token" value="—" hint="not timed yet" />
          <Tile label="first useful result" value="—" hint="not timed yet" />
          <Tile label="tokens per second" value="—" hint="not counted yet" />
          <Tile label="frontend errors" value="—" hint="not reported yet" />
        </div>
        <p className="text-sm text-pro-muted">{P.latencyNote}</p>
        {product.errors.by_route.length > 0 && (
          <>
            <Sub>failed requests by route</Sub>
            <Rows
              items={product.errors.by_route.map((e) => ({
                key: `${e.status}:${e.route}`,
                label: `${e.status} ${e.route}`,
                value: e.n,
              }))}
            />
          </>
        )}
      </Section>

      <Section
        title={P.supply}
        hint={`${pub.active.now} active publishers · ${pub.published.now} published · ${graph ? graph.upcoming : "—"} upcoming`}
      >
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Tile label="pro accounts" value={String(pub.pros)} hint={`${pub.new_pros.now} new · ${change(pub.new_pros, days)}`} />
          <Tile label="active publishers" value={String(pub.active.now)} hint={change(pub.active, days)} />
          <Tile
            label="publisher retention"
            value={pct(publisherRetention)}
            hint={`${pub.returning} of ${pub.active.prev} active before came back`}
          />
          <Tile label="submissions" value={String(pub.submissions.now)} hint={`pro chats · ${change(pub.submissions, days)}`} />
          <Tile label="publications" value={String(pub.published.now)} hint={change(pub.published, days)} />
          <Tile
            label="completion rate"
            value={pct(completion.now)}
            hint={`${pub.published.now} published per ${pub.submissions.now} pro chats`}
          />
          <Tile
            label="upcoming events"
            value={graph ? String(graph.upcoming) : "—"}
            hint={graph ? `${graph.events} in the graph` : A.console.usage.graphDown}
            tone={graph ? undefined : "attention"}
          />
          <Tile
            label="publish attempts"
            value={String(pub.publishes.now)}
            hint={change(pub.publishes, days)}
          />
        </div>
        <p className="text-sm text-pro-muted">{P.supplyNote}</p>
        {graph ? (
          <>
            <Sub>upcoming by city</Sub>
            <Rows items={graph.upcoming_by_city.slice(0, 12).map((c) => ({ key: c.city, label: c.city, value: c.n }))} />
            <Sub>upcoming by genre family</Sub>
            {genres.length > 0 ? (
              <Rows items={genres.map(([family, n]) => ({ key: family, label: family, value: n }))} />
            ) : (
              <Line>Needs the retriever from this release.</Line>
            )}
          </>
        ) : (
          <Empty>{A.console.usage.graphDown}</Empty>
        )}
        <Link to={`/admin/usage?days=${days}`} className={LINK}>
          {P.demandLink}
        </Link>
      </Section>

      <Section title={P.unavailable} hint={`${P.unavailableList.length} metrics`}>
        <p className="text-sm text-pro-muted">{P.unavailableNote}</p>
        <Unavailable items={P.unavailableList} />
      </Section>
    </>
  );
}
