import type { IncomingHttpHeaders } from "node:http";
import httpProxy, { type FastifyHttpProxyOptions } from "@fastify/http-proxy";
import type { FastifyInstance } from "fastify";
import type { GatewayConfig } from "./config.js";
import type { DailyCeiling } from "./daily.js";
import { requireRole } from "./auth.js";

/**
 * The chat's session id (docs/plans/done/evals-and-monitoring.md, "Session id"): one
 * conversation, a uuid v4 the browser mints. Client input, so it is kept only in
 * exactly that shape; anything else (a second copy, a longer string, another
 * uuid version) is dropped without an error, never a 4xx. A label that joins the
 * turns of one chat, never identity: no auth, rate limit or role reads it.
 */
export const SESSION_HEADER = "x-session-id";
const SESSION_ID = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

export function sessionIdOf(headers: IncomingHttpHeaders): string | undefined {
  const raw = headers[SESSION_HEADER];
  return typeof raw === "string" && SESSION_ID.test(raw) ? raw.toLowerCase() : undefined;
}

/**
 * The largest chat turn the gateway accepts. Twenty messages (what the chat
 * sends) at the input's 2,000 characters, two bytes each, are about 80 kB; the
 * biggest real one in a month was 3.6 kB (docs/plans/done/chat-and-voice-limits.md).
 */
export const CHAT_MAX_BYTES = 100 * 1024;

/**
 * The same for the promoter's chat, which carries the open forms too. The last
 * turn of a 25-event walk, with one correction on each, measured 52 kB
 * (docs/plans/promoter-limits.md, Findings).
 */
export const PUSH_MAX_BYTES = 200 * 1024;

export function registerProxies(
  app: FastifyInstance,
  config: GatewayConfig,
  daily: DailyCeiling,
): void {
  /**
   * The services trust identity headers because they are unreachable except
   * through the gateway — and, when INTERNAL_API_KEY is set, because they check.
   * Client-sent copies of everything the gateway asserts are dropped first;
   * `x-internal-key` belongs in that strip-list precisely because it is what
   * protects the rest.
   */
  const replyOptions: FastifyHttpProxyOptions["replyOptions"] = {
    rewriteRequestHeaders: (request, headers) => {
      const out = { ...headers };
      delete out["x-user-id"];
      delete out["x-user-role"];
      delete out["x-request-id"];
      delete out["x-internal-key"];
      delete out[SESSION_HEADER];
      delete out.authorization;
      out["x-request-id"] = String(request.id);
      const sessionId = sessionIdOf(request.headers);
      if (sessionId) out[SESSION_HEADER] = sessionId;
      if (config.internalApiKey) out["x-internal-key"] = config.internalApiKey;
      if (request.user) {
        out["x-user-id"] = request.user.id;
        out["x-user-role"] = request.user.role;
      }
      return out;
    },
  };

  // Chat proxies parse the JSON body (proxyPayloads: false) so conversation
  // logging can capture it; everything else streams bodies through untouched
  // (audio/file uploads must not be buffered or parsed here).

  // /api/chat/* → retriever /chat/* — anonymous allowed (D7)
  // The body is parsed here, so Fastify's own limit applies, to a chunked body
  // too: past it, a 413 and the retriever is never called. The plugin takes no
  // bodyLimit, hence the hook; the scope keeps every other route on the default.
  app.register(async (scope) => {
    scope.addHook("onRoute", (route) => {
      route.bodyLimit = CHAT_MAX_BYTES;
    });
    scope.addHook("preHandler", daily("chat"));
    scope.register(httpProxy, {
      upstream: config.retrieverUrl,
      prefix: "/api/chat",
      rewritePrefix: "/chat",
      proxyPayloads: false,
      replyOptions,
    });
  });

  // /api/transcribe → retriever /transcribe — anonymous allowed: voice input is
  // public (D7). Multipart audio streams through unparsed, and the anonymous
  // per-IP quota and the daily ceiling bound the Whisper spend (the service also
  // caps size and seconds).
  app.register(async (scope) => {
    scope.addHook("preHandler", daily("voice"));
    scope.register(httpProxy, {
      upstream: config.retrieverUrl,
      prefix: "/api/transcribe",
      rewritePrefix: "/transcribe",
      replyOptions,
    });
  });

  // /api/events → retriever /events — anonymous allowed, read only.
  //
  // It was signed-in only while the saved list was its one caller. A shared
  // link (laiive.com/?event=<uid>) is the second, and whoever taps one is
  // usually signed out. Nothing new is exposed: anonymous chat (D7) already
  // returns these same cards, the retriever caps a request at 50 uids, and the
  // per-IP quota above bounds the rest. Saving still needs an account — that
  // rule is the RLS policy on saved_events, which is where the list lives.
  // GET only, so an open prefix can never become an open write.
  app.register(httpProxy, {
    upstream: config.retrieverUrl,
    prefix: "/api/events",
    rewritePrefix: "/events",
    httpMethods: ["GET"],
    replyOptions,
  });

  // /api/venues, /api/artists → retriever lookups — pro only. The consumers
  // are the pro event form and the coming org screen; the venue base stays
  // off the anonymous surface.
  app.register(async (scope) => {
    scope.addHook("preHandler", requireRole("pro"));
    scope.register(httpProxy, {
      upstream: config.retrieverUrl,
      prefix: "/api/venues",
      rewritePrefix: "/venues",
      replyOptions,
    });
    scope.register(httpProxy, {
      upstream: config.retrieverUrl,
      prefix: "/api/artists",
      rewritePrefix: "/artists",
      replyOptions,
    });
  });

  // /api/push/* → pusher — pro and admin only, and EXPLICIT routes rather than
  // a catch-all. The old `prefix: "/api/push", rewritePrefix: ""` exposed every
  // pusher route, present and future, behind one pro gate — which turns into a
  // hole the moment the pusher grows endpoints the gateway must authorize
  // per-entity (the ownership edit routes). A new pusher endpoint now has to be
  // named here to exist at all.
  app.register(async (scope) => {
    scope.addHook("onRoute", (route) => {
      route.bodyLimit = PUSH_MAX_BYTES;
    });
    scope.addHook("preHandler", requireRole("pro"));
    scope.addHook("preHandler", daily("push"));
    scope.register(httpProxy, {
      upstream: config.pusherUrl,
      prefix: "/api/push/chat",
      rewritePrefix: "/chat",
      proxyPayloads: false,
      replyOptions,
    });
  });
  app.register(async (scope) => {
    scope.addHook("preHandler", requireRole("pro"));
    scope.addHook("preHandler", daily("files"));
    // No /api/push/validate-event: the pusher's write is reached only through
    // /api/publish (routes/orgs.ts), which checks the org seat and records ownership.
    // A direct proxy wrote events nobody owned.
    scope.register(httpProxy, {
      upstream: config.pusherUrl,
      prefix: "/api/push/ingest",
      rewritePrefix: "/ingest",
      replyOptions,
    });
  });

  // /api/admin/search/* → search service; the review boxes' translation and the
  // extraction set's files → the pusher (docs/plans/admin-reviews.md, part 2)
  // — admin only. The pusher routes are named, like every /api/push/* route: a
  // catch-all would open its write.
  app.register(async (scope) => {
    scope.addHook("preHandler", requireRole("admin"));
    scope.register(httpProxy, {
      upstream: config.searchUrl,
      prefix: "/api/admin/search",
      rewritePrefix: "",
      replyOptions,
    });
    scope.register(httpProxy, {
      upstream: config.pusherUrl,
      prefix: "/api/admin/push/translate",
      rewritePrefix: "/translate",
      replyOptions,
    });
    // A flyer, voice note or document into the publisher's extraction set
    // (step 10): the pusher reads it and keeps it. An upload route, capped in
    // server.ts like /api/push/ingest.
    scope.register(httpProxy, {
      upstream: config.pusherUrl,
      prefix: "/api/admin/push/extraction-cases",
      rewritePrefix: "/extraction-cases",
      replyOptions,
    });
  });
}
