import { randomUUID } from "node:crypto";
import cors from "@fastify/cors";
import rateLimit from "@fastify/rate-limit";
import Fastify, { type FastifyInstance } from "fastify";
import { Redis } from "ioredis";
import { registerAdmin } from "./routes/admin.js";
import { callerAddress } from "./address.js";
import { registerAuth } from "./auth.js";
import type { GatewayConfig } from "./config.js";
import { createDailyCeiling } from "./daily.js";
import { registerFeedback } from "./routes/feedback.js";
import { registerEdits } from "./routes/edits.js";
import { registerOrgs } from "./routes/orgs.js";
import { registerConversationLogging } from "./logging.js";
import { registerProxies, SESSION_HEADER } from "./proxy.js";
import { registerTraces, TRACES_PATH } from "./routes/traces.js";
import { registerWelcome } from "./routes/welcome.js";
import "./types.js";

// Health checks (Fly, compose) cannot authenticate, so the probe is exempt from
// the rate limit. It is also the only route that must answer while a dependency
// is down.
const PROBE_PATHS = new Set(["/healthz"]);

// What the chat answers while CHAT_DISABLED is on, in the UI's languages.
const MAINTENANCE_NOTE: Record<string, string> = {
  en: "We're doing some maintenance on laiive right now, so the chat is paused. Please come back a little later.",
  es: "Estamos haciendo tareas de mantenimiento en laiive y el chat está en pausa. Vuelve un poco más tarde.",
  it: "Stiamo facendo dei lavori di manutenzione su laiive e la chat è in pausa. Torna un po' più tardi.",
  ca: "Estem fent tasques de manteniment a laiive i el xat està en pausa. Torna una mica més tard.",
  fr: "Nous faisons des travaux de maintenance sur laiive et le chat est en pause. Revenez un peu plus tard.",
};

export async function buildServer(config: GatewayConfig): Promise<FastifyInstance> {
  const app = Fastify({
    logger: { level: config.logLevel },
    genReqId: () => randomUUID(),
    // SSE responses must not idle out mid-stream while the composer thinks
    connectionTimeout: 0,
    requestTimeout: 0,
    // One hop, for an ingress that appends the caller last. Fly does not: there
    // the quotas read `callerAddress` (address.ts). Without this, `request.ip` is the ingress pod's address
    // and every anonymous user on earth shares a single rate-limit bucket. Not
    // `true`: that would trust a client-supplied X-Forwarded-For chain of any
    // length, which is a rate-limit bypass. Requires the ingress to preserve the
    // client IP (externalTrafficPolicy: Local).
    // Spelled as a predicate because fastify 5.12 dropped the numeric hop count
    // from both the types and the runtime, silently: `trustProxy: 1` there reads
    // the socket address and the bucket collapses. `hop < 1` is the same rule.
    trustProxy: (_address, hop) => hop < 1,
  });

  await app.register(cors, {
    origin: config.corsAllowOrigins,
    methods: ["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    // The session id must be allowed here before the chat sends it: a header
    // the preflight does not allow makes the browser drop the whole request.
    allowedHeaders: ["content-type", "authorization", SESSION_HEADER],
    exposedHeaders: ["x-request-id"],
  });

  registerAuth(app, config);

  // Quota has to be one bucket per identity across every replica, not per
  // process — with the default in-memory store, N replicas silently grant N×
  // everyone's quota. Redis is the only distributed store this plugin supports.
  // Unset REDIS_URL keeps the in-memory store, so local runs and the tests need
  // no new infrastructure.
  const redis = config.redisUrl
    ? new Redis(config.redisUrl, {
        connectTimeout: 500,
        maxRetriesPerRequest: 1,
        // Fail loudly instead of queueing commands against a dead Redis.
        enableOfflineQueue: false,
      })
    : undefined;
  if (redis) {
    redis.on("error", (error: Error) => app.log.error({ err: error }, "redis"));
    app.addHook("onClose", async () => {
      await redis.quit().catch(() => redis.disconnect());
    });
  }

  await app.register(rateLimit, {
    global: true,
    timeWindow: config.rateLimitWindowMs,
    max: (request) => {
      if (!request.user) return config.rateLimitAnonMax;
      if (request.user.role === "admin") return config.rateLimitAdminMax;
      if (request.user.role === "pro") return config.rateLimitProMax;
      return config.rateLimitUserMax;
    },
    keyGenerator: (request) => request.user?.id ?? callerAddress(request, config),
    // The trace inbox is a service posting batches, gated on the internal key:
    // a quota there would drop production traces, not slow a person down.
    allowList: (request) => PROBE_PATHS.has(request.url) || request.url === TRACES_PATH,
    redis,
    nameSpace: "rl:",
    // A Redis outage must not take the product down. Losing quota enforcement
    // for the duration is the cheaper failure — the upstream APIs are still
    // protected by UPLOAD_MAX_BYTES and by auth on the write routes.
    skipOnError: true,
    errorResponseBuilder: (request, context) => ({
      statusCode: 429,
      error: "Too Many Requests",
      message: request.user
        ? `rate limit exceeded, retry in ${context.after}`
        : `anonymous rate limit exceeded, retry in ${context.after} — sign in for a higher quota`,
    }),
  });

  // Upload routes are proxied as raw streams, which means Fastify's body limit
  // never sees them. Reject oversized bodies on the declared length before any
  // of it reaches Whisper or the vision model, and a body that declares none:
  // the services read an upload whole into memory. Matched on the route the
  // router chose, not on the URL, which a query string changes.
  const UPLOAD_ROUTES =
    /^\/api\/(transcribe|push\/ingest|admin\/push\/extraction-cases)(\/|$)/;
  app.addHook("onRequest", async (request, reply) => {
    if (request.method !== "POST") return;
    if (!UPLOAD_ROUTES.test(request.routeOptions.url ?? "")) return;
    const length = request.headers["content-length"];
    if (length === undefined) {
      return reply.code(411).send({ error: "upload must declare its length" });
    }
    const declared = Number(length);
    if (declared > config.uploadMaxBytes) {
      return reply
        .code(413)
        .send({ error: `upload exceeds ${Math.floor(config.uploadMaxBytes / 1024)} kB` });
    }
  });

  // Every route that turns model output into a permanent graph node: the pro
  // publish and the admin sweep's approve/backfill. The writer has no
  // delete path, so "stop writing" is the only reversible move there is — and
  // it stops here, at the one door both the pusher and search paths cross,
  // rather than in either service. Reads keep serving on purpose: a switch
  // that also kills chat is a worse outage than what made you reach for it.
  // The search entry is the whole prefix, not approve|backfill: that proxy is a
  // catch-all, so naming two paths means the next write route added behind it is
  // live while the switch reads "off". Over-blocking here costs a paused sweep
  // and a paused dismiss for as long as the switch is on, which is the cheap
  // direction — you flipped it because something was already wrong.
  const WRITE_ROUTES = [
    /^\/api\/publish(\/|\?|$)/,
    /^\/api\/admin\/search(\/|\?|$)/,
    // The owner edit routes: a PATCH writes to the graph like a publish does,
    // so the switch's own rule ("every route that turns model output into a
    // permanent graph node") covers them.
    /^\/api\/(events|venues|artists)\/[^/?]+(\?|$)/,
  ];
  app.addHook("onRequest", async (request, reply) => {
    if (!config.writesDisabled) return;
    if (request.method !== "POST" && request.method !== "PATCH") return;
    if (!WRITE_ROUTES.some((route) => route.test(request.url))) return;
    request.log.warn({ url: request.url }, "writes disabled");
    return reply.code(503).send({ error: "publishing is paused" });
  });

  // The chat kill switch, for when the graph's answers cannot be trusted: every
  // chat turn gets a maintenance note and the retriever is never called. It is
  // a normal reply stream, not a 503, so the chat shows it as an answer. The
  // language follows the browser's, as the UI's default does.
  app.addHook("onRequest", async (request, reply) => {
    if (!config.chatDisabled) return;
    if (request.method !== "POST" || !/^\/api\/chat\/stream(\?|$)/.test(request.url)) return;
    const language = (request.headers["accept-language"] ?? "").slice(0, 2).toLowerCase();
    const text = MAINTENANCE_NOTE[language] ?? MAINTENANCE_NOTE.en;
    return reply
      .header("content-type", "text/event-stream")
      .send(
        `event: message.delta\ndata: ${JSON.stringify({ text })}\n\n` +
          `event: done\ndata: ${JSON.stringify({ request_id: request.id })}\n\n`,
      );
  });

  app.addHook("onSend", async (request, reply) => {
    reply.header("x-request-id", request.id);
  });

  // Liveness: is the process wedged? Checks nothing on purpose — a liveness
  // probe that touches a dependency turns someone else's outage into a restart
  // loop. Same rule as the Python services' /livez in laiive_shared.health.
  app.get("/healthz", async () => ({ status: "ok", service: "gateway" }));

  registerFeedback(app, config);
  registerAdmin(app, config);
  registerTraces(app, config);
  registerOrgs(app, config);
  registerEdits(app, config);
  registerProxies(app, config, createDailyCeiling(config, redis));
  registerConversationLogging(app, config);
  registerWelcome(app, config);

  return app;
}
