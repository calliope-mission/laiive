import type { FastifyInstance } from "fastify";
import type { GatewayConfig } from "./config.js";
import { sessionIdOf } from "./proxy.js";
import { createSupabaseAdmin } from "./supabaseAdmin.js";

const LOGGED_ROUTES = [
  /^\/api\/chat(\/|$)/,
  /^\/api\/push\/chat(\/|$)/,
  // The pro create path: the submissions themselves.
  /^\/api\/publish(\/|$)/,
];
// /api/chat/feedback sits under the chat prefix but is not a conversation:
// its reason already lands in turn_feedback, and logging it here would store
// that free text twice, under the feedback request's own id rather than the
// turn's.
const EXCLUDED_ROUTE = /^\/api\/chat\/feedback([/?]|$)/;

/**
 * Fire-and-forget conversation capture into Supabase `conversation_logs`
 * (replaces the old validate-conversation edge function). Request-side only:
 * response bodies stream through the proxy and are not buffered here — the
 * answer side is the retriever's eval_records write, joined on request_id.
 * Payload is only available on the chat routes (parsed JSON); upload routes
 * stream past and log metadata only. A refused request (4xx) keeps its row
 * without the payload: nobody answered it, so there is no turn to read back.
 */
export function registerConversationLogging(app: FastifyInstance, config: GatewayConfig): void {
  if (!config.conversationLogging) return;

  // insertMinimal, not insert: this fires on every chat turn and nothing reads
  // the row back, so it must not pull a representation home behind each one.
  const db = createSupabaseAdmin(config);

  app.addHook("onResponse", (request, reply, done) => {
    done();
    if (request.method !== "POST") return;
    if (!LOGGED_ROUTES.some((route) => route.test(request.url))) return;
    if (EXCLUDED_ROUTE.test(request.url)) return;

    const body = request.body;
    const refused = reply.statusCode >= 400 && reply.statusCode < 500;
    const payload =
      !refused && body !== null && typeof body === "object" && !Buffer.isBuffer(body) && !("pipe" in body)
        ? body
        : null;

    db.insertMinimal("conversation_logs", {
      request_id: request.id,
      // The checked value or null, never the raw header (proxy.ts).
      session_id: sessionIdOf(request.headers) ?? null,
      user_id: request.user?.id ?? null,
      user_role: request.user?.role ?? "anon",
      route: request.url.split("?")[0],
      status: reply.statusCode,
      duration_ms: Math.round(reply.elapsedTime),
      payload,
    }).catch((error: unknown) => {
      request.log.warn({ err: error }, "conversation log insert failed");
    });
  });
}
