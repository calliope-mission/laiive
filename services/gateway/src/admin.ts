import type { FastifyInstance } from "fastify";
import { requireRole } from "./auth.js";
import type { GatewayConfig } from "./config.js";
import { createSupabaseAdmin } from "./supabaseAdmin.js";

const VERDICTS = new Set(["right", "wrong", "skip"]);
const DATASETS = new Set(["classifier", "answer_quality", "retrieval", "none"]);
/** An experiment's id: the stamp of its run, 20261109T065908Z. */
const STAMP = /^\d{8}T\d{6}Z$/;

/** 1-90 days, 30 when absent or unreadable: 90 is the log retention. */
function windowDays(query: unknown): number {
  const days = Number((query as { days?: unknown } | null)?.days);
  return Number.isInteger(days) && days >= 1 && days <= 90 ? days : 30;
}

/**
 * The admin console: one call per tab (docs/plans/admin-console.md; the AI
 * and Product tabs, docs/plans/admin-metrics.md).
 *
 * The counting is in Postgres (migration 33's admin_* functions); this file
 * only adds what the database cannot see, the graph and the services' health,
 * and stores the owner's labels. A part that cannot be read comes back as
 * `{ error }` in its slot, so one paused Aura does not blank the whole tab.
 */
export function registerAdmin(app: FastifyInstance, config: GatewayConfig): void {
  const db = createSupabaseAdmin(config);
  const admin = { preHandler: requireRole("admin") };

  async function service(url: string): Promise<{ status: number | null; body: unknown }> {
    const headers: Record<string, string> = {};
    if (config.internalApiKey) headers["x-internal-key"] = config.internalApiKey;
    try {
      const response = await fetch(url, { headers, signal: AbortSignal.timeout(8000) });
      return { status: response.status, body: await response.json().catch(() => null) };
    } catch (error) {
      return { status: null, body: { error: String(error) } };
    }
  }

  app.get("/api/admin/console/usage", admin, async (request) => {
    const [usage, graph] = await Promise.all([
      db.rpc<Record<string, unknown>>("admin_usage", { p_days: windowDays(request.query) }),
      service(`${config.retrieverUrl}/admin/graph-stats`),
    ]);
    return {
      ...usage,
      graph: graph.status === 200 ? graph.body : { error: "graph unreachable" },
    };
  });

  app.get("/api/admin/console/problems", admin, async (request) => {
    const [problems, retriever, pusher] = await Promise.all([
      db.rpc<Record<string, unknown>>("admin_problems", { p_days: windowDays(request.query) }),
      service(`${config.retrieverUrl}/health`),
      service(`${config.pusherUrl}/health`),
    ]);
    return { ...problems, health: { retriever, pusher } };
  });

  // AI quality: the turns' and publishes' outcomes plus the eval runs, all in
  // Postgres (migration 34), so nothing to fold in.
  app.get("/api/admin/console/ai", admin, async (request) =>
    db.rpc("admin_ai", { p_days: windowDays(request.query) }),
  );

  // Experiments: every eval run in the window with its setup and suite rows,
  // and the model bench's runs (migration 38, docs/plans/evals-and-monitoring.md).
  // The tab does the arithmetic; nothing to fold in.
  app.get("/api/admin/console/experiments", admin, async (request) =>
    db.rpc("admin_experiments", { p_days: windowDays(request.query) }),
  );

  // One experiment with its cases, for the compare view. The id is a run stamp.
  app.get<{ Params: { id: string } }>(
    "/api/admin/console/experiments/:id",
    admin,
    async (request, reply) => {
      const { id } = request.params;
      if (!STAMP.test(id)) return reply.code(400).send({ error: "id must be a run stamp" });
      const experiment = await db.rpc<unknown>("admin_experiment", { p_id: id });
      if (experiment === null) return reply.code(404).send({ error: "no such experiment" });
      return experiment;
    },
  );

  // Product: people and sessions from Postgres, supply from the graph.
  app.get("/api/admin/console/product", admin, async (request) => {
    const [product, graph] = await Promise.all([
      db.rpc<Record<string, unknown>>("admin_product", { p_days: windowDays(request.query) }),
      service(`${config.retrieverUrl}/admin/graph-stats`),
    ]);
    return {
      ...product,
      graph: graph.status === 200 ? graph.body : { error: "graph unreachable" },
    };
  });

  app.get("/api/admin/console/homework", admin, async () =>
    db.rpc("admin_homework", { p_limit: 100 }),
  );

  app.post("/api/admin/console/labels", admin, async (request, reply) => {
    const body = (request.body ?? {}) as Record<string, unknown>;
    const text = (value: unknown, max: number) =>
      typeof value === "string" && value.trim() ? value.trim().slice(0, max) : null;
    const requestId = text(body.request_id, 128);
    if (!requestId) return reply.code(400).send({ error: "request_id required" });
    if (!VERDICTS.has(String(body.verdict))) {
      return reply.code(400).send({ error: "verdict must be right, wrong or skip" });
    }
    if (body.dataset != null && !DATASETS.has(String(body.dataset))) {
      return reply.code(400).send({ error: "unknown dataset" });
    }
    await db.insertMinimal("eval_labels", {
      request_id: requestId,
      verdict: body.verdict,
      failure_mode: text(body.failure_mode, 80),
      dataset: body.dataset ?? null,
      expected: text(body.expected, 4000),
      note: text(body.note, 4000),
      labeled_by: request.user!.id,
    });
    return reply.code(204).send();
  });
}
