import { createServer, type IncomingMessage, type Server, type ServerResponse } from "node:http";
import type { AddressInfo } from "node:net";
import { exportJWK, generateKeyPair, SignJWT } from "jose";
import type { GatewayConfig } from "../src/config.js";

/** The experiment id the stub's admin_experiment knows nothing about. */
export const MISSING_EXPERIMENT = "19990101T000000Z";

function listen(server: Server): Promise<number> {
  return new Promise((resolve, reject) => {
    server.listen(0, "127.0.0.1", () => resolve((server.address() as AddressInfo).port));
    server.on("error", reject);
  });
}

function close(server: Server): Promise<void> {
  return new Promise((resolve) => server.close(() => resolve()));
}

/**
 * Stands in for the Supabase project: serves the JWKS, signs tokens with the
 * matching private key, and records inserts into /rest/v1/conversation_logs.
 */
export async function startSupabaseStub() {
  const { publicKey, privateKey } = await generateKeyPair("ES256");
  const jwk = { ...(await exportJWK(publicKey)), kid: "test-key", alg: "ES256", use: "sig" };
  const logInserts: unknown[] = [];
  const feedbackInserts: unknown[] = [];
  const labelInserts: unknown[] = [];
  const traceInserts: unknown[] = [];
  // Two tables the orgs routes read and write. Seeded by the test, mutated by
  // the route under test — enough of PostgREST to make 409-on-duplicate and
  // the withdraw-is-a-revoke path real assertions rather than mock theatre.
  const members: Record<string, unknown>[] = [];
  const ownership: Record<string, unknown>[] = [];
  const invitations: Record<string, unknown>[] = [];
  const memberQueries: string[] = [];
  const promoterProfiles: Record<string, unknown>[] = [];
  // The name match reads organizations and files join requests. `orgQueries`
  // keeps the raw url so a test can see the escaped ilike pattern.
  const organizations: Record<string, unknown>[] = [];
  const joinRequests: Record<string, unknown>[] = [];
  const orgQueries: string[] = [];
  // Every create_organization call, and what it was asked as. The route has to
  // send the *user's* token, not the service key, or auth.uid() is null in the
  // function and it refuses - so the test needs to see which was used.
  const rpcCalls: { fn: string; args: unknown; authorization: string }[] = [];
  // What the user_may_edit RPC answers; tests flip it to exercise the 403.
  const userMayEdit = { value: true };
  const editInserts: unknown[] = [];
  // The auth admin API's users and the profiles table, read by the welcome
  // route: an email by id, a name and a language by id. Seeded by the test.
  const users: { id: string; email: string }[] = [];
  const profiles: Record<string, unknown>[] = [];
  // The publisher's extraction set: seeded by the test, labelled by the route
  // under test (a PATCH by id, applied in place).
  const extractionCases: Record<string, unknown>[] = [];

  /** The filters out of a PostgREST query string, raw: `eq.x`, `in.(a,b)`, `ilike.*x*`. */
  const RESERVED = new Set(["select", "order", "limit", "offset"]);
  const filtersOf = (url: string): Record<string, string> => {
    const out: Record<string, string> = {};
    for (const [key, value] of new URL(url, "http://x").searchParams) {
      if (!RESERVED.has(key)) out[key] = value;
    }
    return out;
  };
  const selectOf = (url: string) => new URL(url, "http://x").searchParams.get("select") ?? "";
  const matches = (row: Record<string, unknown>, f: Record<string, string>) =>
    Object.entries(f).every(([key, filter]) => {
      const cell = String(row[key]);
      if (filter.startsWith("eq.")) return cell === filter.slice(3);
      if (filter.startsWith("in.(") && filter.endsWith(")")) {
        const wanted = filter
          .slice(4, -1)
          .split(",")
          .map((value) => value.replace(/^"|"$/g, ""));
        return wanted.includes(cell);
      }
      if (filter.startsWith("ilike.")) {
        // `*` is PostgREST's `%`; a backslash makes the next character literal.
        const needle = filter.slice(6).replace(/\*/g, "").replace(/\\(.)/g, "$1");
        return cell.toLowerCase().includes(needle.toLowerCase());
      }
      // An operator this stub does not model: let the row through rather than
      // silently filter everything out.
      return true;
    });
  const json = (res: ServerResponse, status: number, body: unknown) => {
    res.statusCode = status;
    res.setHeader("content-type", "application/json");
    res.end(JSON.stringify(body));
  };
  const readBody = (req: IncomingMessage): Promise<string> =>
    new Promise((resolve) => {
      const chunks: Buffer[] = [];
      req.on("data", (chunk: Buffer) => chunks.push(chunk));
      req.on("end", () => resolve(Buffer.concat(chunks).toString("utf8")));
    });

  const server = createServer((req: IncomingMessage, res: ServerResponse) => {
    if (req.url === "/auth/v1/.well-known/jwks.json") {
      res.setHeader("content-type", "application/json");
      res.end(JSON.stringify({ keys: [jwk] }));
      return;
    }
    if (
      (req.url === "/rest/v1/conversation_logs" ||
        req.url === "/rest/v1/turn_feedback" ||
        req.url === "/rest/v1/eval_labels" ||
        req.url === "/rest/v1/trace_batches") &&
      req.method === "POST"
    ) {
      const sink =
        req.url === "/rest/v1/turn_feedback"
          ? feedbackInserts
          : req.url === "/rest/v1/eval_labels"
            ? labelInserts
            : req.url === "/rest/v1/trace_batches"
              ? traceInserts
              : logInserts;
      const chunks: Buffer[] = [];
      req.on("data", (chunk: Buffer) => chunks.push(chunk));
      req.on("end", () => {
        sink.push(JSON.parse(Buffer.concat(chunks).toString("utf8")));
        res.statusCode = 201;
        res.end();
      });
      return;
    }
    if (req.url === "/rest/v1/entity_edits" && req.method === "POST") {
      void readBody(req).then((raw) => {
        editInserts.push(JSON.parse(raw));
        json(res, 201, []);
      });
      return;
    }
    if (req.url?.startsWith("/rest/v1/promoter_profiles") && req.method === "GET") {
      const f = filtersOf(req.url);
      json(res, 200, promoterProfiles.filter((row) => matches(row, f)));
      return;
    }
    if (req.url?.startsWith("/rest/v1/organizations") && req.method === "GET") {
      orgQueries.push(req.url);
      const f = filtersOf(req.url);
      json(res, 200, organizations.filter((row) => matches(row, f)));
      return;
    }
    if (req.url?.startsWith("/rest/v1/organization_join_requests")) {
      const f = filtersOf(req.url);
      if (req.method === "GET") {
        json(res, 200, joinRequests.filter((row) => matches(row, f)));
        return;
      }
      if (req.method === "POST") {
        void readBody(req).then((raw) => {
          const row = JSON.parse(raw) as Record<string, unknown>;
          // The partial unique index: one pending request per person per org.
          const clash = joinRequests.some(
            (existing) =>
              existing["status"] === "pending" &&
              existing["org_id"] === row["org_id"] &&
              existing["user_id"] === row["user_id"],
          );
          if (clash) {
            json(res, 409, { code: "23505", message: "duplicate key value" });
            return;
          }
          const stored = {
            id: `join-${joinRequests.length + 1}`,
            status: "pending",
            decided_by: null,
            decided_at: null,
            ...row,
          };
          joinRequests.push(stored);
          json(res, 201, [stored]);
        });
        return;
      }
      if (req.method === "PATCH") {
        void readBody(req).then((raw) => {
          const changes = JSON.parse(raw) as Record<string, unknown>;
          const hit = joinRequests.filter((row) => matches(row, f));
          for (const row of hit) Object.assign(row, changes);
          res.statusCode = 204;
          res.end();
        });
        return;
      }
    }
    if (req.url?.startsWith("/rest/v1/rpc/") && req.method === "POST") {
      const fn = req.url.slice("/rest/v1/rpc/".length);
      void readBody(req).then((raw) => {
        rpcCalls.push({
          fn,
          args: JSON.parse(raw),
          authorization: String(req.headers.authorization ?? ""),
        });
        if (fn === "user_may_edit") {
          json(res, 200, userMayEdit.value);
          return;
        }
        // The console's counting functions: the route's job is to pass the
        // window and fold in the graph and health, not to count.
        if (fn.startsWith("admin_")) {
          // PostgREST's answer when admin_experiment finds no such id.
          const missing = fn === "admin_experiment" && JSON.parse(raw).p_id === MISSING_EXPERIMENT;
          json(res, 200, missing ? null : { fn });
          return;
        }
        const orgId = `org-${rpcCalls.length}`;
        members.push({ org_id: orgId, user_id: "bootstrapped", role: "owner" });
        json(res, 200, orgId);
      });
      return;
    }
    if (req.url?.startsWith("/rest/v1/organization_members")) {
      const f = filtersOf(req.url);
      if (req.method === "GET") {
        // The raw query, so a test can assert the route asked for a defined
        // order — `seats[0]` decides where a publish is filed, and unordered
        // that is whatever the heap returns.
        memberQueries.push(req.url);
        json(res, 200, members.filter((row) => matches(row, f)));
        return;
      }
      // Redeeming an invitation seats somebody. The composite primary key is
      // (org_id, user_id), so a second accept for the same pair is a 23505 —
      // which is what makes the route's "already a member" branch a real path
      // rather than one the stub is too forgiving to reach.
      if (req.method === "POST") {
        void readBody(req).then((raw) => {
          const row = JSON.parse(raw) as Record<string, unknown>;
          const clash = members.some(
            (existing) =>
              existing["org_id"] === row["org_id"] && existing["user_id"] === row["user_id"],
          );
          if (clash) {
            json(res, 409, { code: "23505", message: "duplicate key value" });
            return;
          }
          members.push(row);
          json(res, 201, [row]);
        });
        return;
      }
    }
    if (req.url?.startsWith("/rest/v1/organization_invitations")) {
      const f = filtersOf(req.url);
      if (req.method === "GET") {
        json(res, 200, invitations.filter((row) => matches(row, f)));
        return;
      }
      if (req.method === "POST") {
        void readBody(req).then((raw) => {
          const row = JSON.parse(raw) as Record<string, unknown>;
          // The partial unique index: one live invitation per address per org,
          // accepted ones kept as history and therefore not in the way.
          const clash = invitations.some(
            (existing) =>
              existing["accepted_at"] == null &&
              existing["org_id"] === row["org_id"] &&
              String(existing["email"]).toLowerCase() === String(row["email"]).toLowerCase(),
          );
          if (clash) {
            json(res, 409, { code: "23505", message: "duplicate key value" });
            return;
          }
          const stored = {
            id: `invite-${invitations.length + 1}`,
            accepted_at: null,
            accepted_by: null,
            ...row,
          };
          invitations.push(stored);
          json(res, 201, [stored]);
        });
        return;
      }
      if (req.method === "PATCH") {
        void readBody(req).then((raw) => {
          const changes = JSON.parse(raw) as Record<string, unknown>;
          const hit = invitations.filter((row) => matches(row, f));
          for (const row of hit) Object.assign(row, changes);
          res.statusCode = 204;
          res.end();
        });
        return;
      }
      if (req.method === "DELETE") {
        const hit = invitations.filter((row) => matches(row, f));
        for (const row of hit) invitations.splice(invitations.indexOf(row), 1);
        res.statusCode = 204;
        res.end();
        return;
      }
    }
    if (req.url?.startsWith("/rest/v1/entity_ownership")) {
      const f = filtersOf(req.url);
      if (req.method === "GET") {
        const rows = ownership.filter((row) => matches(row, f));
        // `organizations(display_name)` in the select: PostgREST embeds the
        // row behind the foreign key; here it is looked up by org_id.
        const embed = selectOf(req.url).includes("organizations(");
        json(
          res,
          200,
          embed
            ? rows.map((row) => ({
                ...row,
                organizations: organizations.find((org) => org["id"] === row["org_id"]) ?? null,
              }))
            : rows,
        );
        return;
      }
      if (req.method === "POST") {
        void readBody(req).then((raw) => {
          const parsed = JSON.parse(raw) as unknown;
          // PostgREST takes either one object or an array; /api/publish sends
          // an array so a partial record is not a state it can end in.
          const incoming = (Array.isArray(parsed) ? parsed : [parsed]) as Record<
            string,
            unknown
          >[];
          const clash = incoming.some((row) =>
            ownership.some(
              (existing) =>
                existing["status"] === "active" &&
                existing["org_id"] === row["org_id"] &&
                existing["entity_type"] === row["entity_type"] &&
                existing["entity_uid"] === row["entity_uid"],
            ),
          );
          if (clash) {
            // What PostgREST returns for a unique index violation.
            json(res, 409, { code: "23505", message: "duplicate key value" });
            return;
          }
          const stored = incoming.map((row, i) => ({
            id: `claim-${ownership.length + i + 1}`,
            ...row,
          }));
          ownership.push(...stored);
          json(res, 201, stored);
        });
        return;
      }
      if (req.method === "PATCH") {
        void readBody(req).then((raw) => {
          const changes = JSON.parse(raw) as Record<string, unknown>;
          const hit = ownership.filter((row) => matches(row, f));
          for (const row of hit) Object.assign(row, changes);
          res.statusCode = 204;
          res.end();
        });
        return;
      }
    }
    const adminUser = /^\/auth\/v1\/admin\/users\/([^/?]+)$/.exec(req.url ?? "");
    if (adminUser && req.method === "GET") {
      const user = users.find((row) => row.id === decodeURIComponent(adminUser[1] ?? ""));
      if (user) json(res, 200, user);
      else json(res, 404, { code: 404, msg: "user not found" });
      return;
    }
    if (req.url?.startsWith("/rest/v1/profiles") && req.method === "GET") {
      json(res, 200, profiles.filter((row) => matches(row, filtersOf(req.url ?? ""))));
      return;
    }
    if (req.url?.startsWith("/rest/v1/extraction_cases")) {
      const rows = extractionCases.filter((row) => matches(row, filtersOf(req.url ?? "")));
      if (req.method === "GET") {
        json(res, 200, rows);
        return;
      }
      if (req.method === "PATCH") {
        void readBody(req).then((raw) => {
          const changes = JSON.parse(raw) as Record<string, unknown>;
          for (const row of rows) Object.assign(row, changes);
          res.statusCode = 204;
          res.end();
        });
        return;
      }
    }
    res.statusCode = 404;
    res.end();
  });

  const port = await listen(server);
  const url = `http://127.0.0.1:${port}`;

  return {
    url,
    logInserts,
    feedbackInserts,
    labelInserts,
    traceInserts,
    userMayEdit,
    editInserts,
    members,
    memberQueries,
    ownership,
    invitations,
    promoterProfiles,
    organizations,
    joinRequests,
    orgQueries,
    rpcCalls,
    users,
    profiles,
    extractionCases,
    signToken: (
      opts: { sub?: string; role?: string; expiresIn?: string; email?: string } = {},
    ) =>
      new SignJWT({
        ...(opts.role === undefined ? {} : { user_role: opts.role }),
        // Omitted unless asked for, so the "token carries no email" branch of
        // the accept route stays reachable from a test.
        ...(opts.email === undefined ? {} : { email: opts.email }),
      })
        .setProtectedHeader({ alg: "ES256", kid: "test-key" })
        .setIssuer(`${url}/auth/v1`)
        .setAudience("authenticated")
        .setSubject(opts.sub ?? "user-1")
        .setIssuedAt()
        .setExpirationTime(opts.expiresIn ?? "1h")
        .sign(privateKey),
    close: () => close(server),
  };
}

export interface SeenRequest {
  method: string;
  url: string;
  headers: Record<string, string | string[] | undefined>;
  body: string;
}

/**
 * Stub backend service. POST /chat/stream answers with a chunked SSE stream;
 * every other route echoes what it received (and records it in `seen`).
 */
export async function startUpstreamStub() {
  const seen: SeenRequest[] = [];
  // What POST /validate-event answers with. Left null, the request falls
  // through to the echo, so the existing proxy tests are unaffected.
  const publishState: { current: { status: number; body: unknown } | null } = {
    current: null,
  };
  // What PATCH /events|venues|artists/{uid} answers. Left null, the request
  // falls through to the echo.
  const editState: { current: { status: number; body: unknown } | null } = {
    current: null,
  };
  // The retriever's by-uid entity lookups, which the claim route consults
  // before recording anything. Seeded by the test; an absent uid answers with
  // an empty list, which is the real endpoint's contract for a stale pointer.
  const entities: Record<string, { uid: string; name: string }[]> = {
    venues: [],
    artists: [],
    events: [],
  };

  const server = createServer((req: IncomingMessage, res: ServerResponse) => {
    const chunks: Buffer[] = [];
    req.on("data", (chunk: Buffer) => chunks.push(chunk));
    req.on("end", () => {
      const record: SeenRequest = {
        method: req.method ?? "",
        url: req.url ?? "",
        headers: req.headers,
        body: Buffer.concat(chunks).toString("utf8"),
      };
      seen.push(record);

      // Answering a lookup is opt-in: only a table the test seeded is served
      // here, by uid or by name fragment. Everything else - an unseeded `q=`
      // or `uids=` - falls through to the echo, which is what the proxy tests
      // assert the query string survived intact.
      const lookup = /^\/(venues|artists|events)\?/.exec(req.url ?? "");
      const table = lookup?.[1] as keyof typeof entities | undefined;
      const params = new URL(req.url ?? "", "http://x").searchParams;
      const asked = params.get("uids");
      const fragment = params.get("q");
      if (table && req.method === "GET" && entities[table].length > 0 && asked !== null) {
        const wanted = new Set(asked.split(",").filter(Boolean));
        res.writeHead(200, { "content-type": "application/json" });
        res.end(
          JSON.stringify({
            [table]: entities[table].filter((row) => wanted.has(row.uid)),
          }),
        );
        return;
      }
      if (table && req.method === "GET" && entities[table].length > 0 && fragment !== null) {
        const needle = fragment.toLowerCase();
        res.writeHead(200, { "content-type": "application/json" });
        res.end(
          JSON.stringify({
            [table]: entities[table].filter((row) => row.name.toLowerCase().includes(needle)),
          }),
        );
        return;
      }

      if (
        req.url === "/validate-event" &&
        req.method === "POST" &&
        publishState.current !== null
      ) {
        res.writeHead(publishState.current.status, { "content-type": "application/json" });
        res.end(JSON.stringify(publishState.current.body));
        return;
      }

      if (
        req.method === "PATCH" &&
        /^\/(events|venues|artists)\/[^/]+$/.test(req.url ?? "") &&
        editState.current !== null
      ) {
        res.writeHead(editState.current.status, { "content-type": "application/json" });
        res.end(JSON.stringify(editState.current.body));
        return;
      }

      if (req.url === "/chat/stream" && req.method === "POST") {
        res.writeHead(200, {
          "content-type": "text/event-stream",
          "cache-control": "no-cache",
        });
        const frames = ['data: {"delta": "hello"}\n\n', 'data: {"delta": " world"}\n\n', "data: [DONE]\n\n"];
        let i = 0;
        const timer = setInterval(() => {
          const frame = frames[i++];
          if (frame === undefined) {
            clearInterval(timer);
            res.end();
            return;
          }
          res.write(frame);
        }, 40);
        return;
      }

      res.writeHead(200, { "content-type": "application/json" });
      res.end(JSON.stringify(record));
    });
  });

  const port = await listen(server);
  return {
    url: `http://127.0.0.1:${port}`,
    seen,
    entities,
    publish: publishState,
    edit: editState,
    close: () => close(server),
  };
}

export function testConfig(overrides: Partial<GatewayConfig> & { supabaseUrl: string }): GatewayConfig {
  return {
    host: "127.0.0.1",
    port: 0,
    logLevel: "silent",
    retrieverUrl: "http://127.0.0.1:1",
    pusherUrl: "http://127.0.0.1:1",
    searchUrl: "http://127.0.0.1:1",
    writesDisabled: false,
    chatDisabled: false,
    supabaseServiceRoleKey: "test-service-role-key",
    jwksUrl: `${overrides.supabaseUrl}/auth/v1/.well-known/jwks.json`,
    jwtIssuer: `${overrides.supabaseUrl}/auth/v1`,
    jwtAudience: "authenticated",
    corsAllowOrigins: ["http://localhost:8081"],
    internalApiKey: "",
    // No Redis in unit tests: the in-memory store is correct for one process.
    // Cross-replica quota is proved against a real cluster, not here.
    redisUrl: "",
    rateLimitWindowMs: 60_000,
    rateLimitAnonMax: 1000,
    rateLimitUserMax: 1000,
    rateLimitProMax: 1000,
    rateLimitAdminMax: 1000,
    onFly: false,
    dailyChatAnonMax: 1000,
    dailyChatAddressMax: 1000,
    dailyChatAccountMax: 1000,
    dailyVoiceAnonMax: 1000,
    dailyVoiceAddressMax: 1000,
    dailyVoiceAccountMax: 1000,
    dailyPushAccountMax: 1000,
    dailyPushTotalMax: 1000,
    dailyFilesAccountMax: 1000,
    // Small on purpose: the oversize test sends a few kB rather than 10 MB.
    uploadMaxBytes: 4096,
    conversationLogging: false,
    // No mail provider and no hook secret: the welcome route refuses
    // everything unless a test hands it both.
    resendUrl: "http://127.0.0.1:1",
    resendApiKey: "",
    welcomeHookSecret: "",
    ...overrides,
  };
}
