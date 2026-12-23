import { timingSafeEqual } from "node:crypto";
import type { FastifyInstance } from "fastify";
import type { GatewayConfig } from "../config.js";
import { createSupabaseAdmin } from "../supabaseAdmin.js";

export const TRACES_PATH = "/api/otlp/v1/traces";

// A batch is at most 512 spans; with prompts on them that stays well under this.
const MAX_BATCH_BYTES = 8 * 1024 * 1024;

/**
 * The production trace inbox (docs/plans/done/production-tracing.md).
 *
 * The retriever and pusher post OTLP here exactly as they would to Phoenix:
 * PHOENIX_COLLECTOR_ENDPOINT is this URL and PHOENIX_API_KEY is the internal
 * key, which phoenix.otel sends as a bearer. The body is stored untouched in
 * `trace_batches`; `make traces` replays it into the owner's local Phoenix.
 * The JWT hook skips this path (auth.ts), so the key check here is the gate.
 */
export function registerTraces(app: FastifyInstance, config: GatewayConfig): void {
  const db = createSupabaseAdmin(config);
  const expected = Buffer.from(`Bearer ${config.internalApiKey}`);

  app.register(async (scope) => {
    scope.addContentTypeParser(
      ["application/x-protobuf", "application/json"],
      { parseAs: "buffer", bodyLimit: MAX_BATCH_BYTES },
      (_request, body, done) => done(null, body),
    );

    scope.post(TRACES_PATH, async (request, reply) => {
      const given = Buffer.from(request.headers.authorization ?? "");
      const allowed =
        config.internalApiKey !== "" &&
        given.length === expected.length &&
        timingSafeEqual(given, expected);
      if (!allowed) return reply.code(401).send({ error: "unauthorized" });

      const body = request.body as Buffer;
      await db.insertMinimal("trace_batches", {
        content_type: String(request.headers["content-type"] ?? "application/x-protobuf"),
        content_encoding: request.headers["content-encoding"] ?? null,
        body: body.toString("base64"),
      });
      // An empty ExportTraceServiceResponse: the exporter only reads the status.
      return reply.code(200).header("content-type", "application/x-protobuf").send(Buffer.alloc(0));
    });
  });
}
