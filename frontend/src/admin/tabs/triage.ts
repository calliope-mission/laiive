import type { Problems, ServiceHealth } from "@/admin/api/console";

/**
 * The Problems tab's summary: fixed rules, in code, so the owner can read why
 * something is on top (docs/plans/done/admin-console.md, Tab 2).
 *
 * Urgent: something is broken for users right now. Important: something to
 * read this week. Every line says what and how many.
 */
export interface Triage {
  urgent: string[];
  important: string[];
}

// Over this share of searches finding nothing, with enough searches to mean it.
const EMPTY_RATE = 0.4;
const EMPTY_MIN_SEARCHES = 5;
const SLOW_P95_MS = 15_000;

function down(name: string, health: ServiceHealth): string | null {
  if (health.status === 200) return null;
  if (health.status === null) return `${name} does not answer.`;
  const failing = Object.entries(health.body?.checks ?? {})
    .filter(([, state]) => state !== "ok")
    .map(([check]) => check);
  return failing.length
    ? `${name} is degraded: ${failing.join(", ")} failing.`
    : `${name} answers ${health.status}.`;
}

export function triage(p: Problems): Triage {
  const urgent: string[] = [];
  const important: string[] = [];

  for (const line of [down("Retriever", p.health.retriever), down("Pusher", p.health.pusher)]) {
    if (line) urgent.push(line);
  }
  if (p.http_5xx_24h > 0) {
    urgent.push(`${p.http_5xx_24h} server errors (5xx) in the last 24 hours.`);
  }
  if (p.publishes_failed_24h > 0) {
    urgent.push(`${p.publishes_failed_24h} publishes refused or failed in the last 24 hours.`);
  }

  const unlabeled = p.downs.filter((d) => !d.labeled).length;
  if (p.downs_7d > 0) {
    important.push(`${p.downs_7d} thumbs-down in the last 7 days, ${unlabeled} not labeled.`);
  }
  if (p.empty.searches >= EMPTY_MIN_SEARCHES && p.empty.empty / p.empty.searches > EMPTY_RATE) {
    const pct = Math.round((p.empty.empty / p.empty.searches) * 100);
    important.push(`${pct}% of searches found nothing (${p.empty.empty} of ${p.empty.searches}).`);
  }
  if (p.errors.length > 0) {
    important.push(`${p.errors.length} answers hit a pipeline error.`);
  }
  const lost = p.health.retriever.body?.telemetry?.eval_records_writes_failed ?? 0;
  if (lost > 0) {
    important.push(`${lost} answer records failed to save since the retriever started.`);
  }
  if (p.sweeps_failed.length > 0) {
    important.push(`${p.sweeps_failed.length} sweeps failed.`);
  }
  if ((p.latency.p95 ?? 0) > SLOW_P95_MS) {
    important.push(`Slow answers: 1 in 20 takes over ${Math.round((p.latency.p95 ?? 0) / 1000)} s.`);
  }
  return { urgent, important };
}
