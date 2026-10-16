import type { FastifyInstance } from "fastify";
import { afterAll, beforeAll, beforeEach, describe, expect, it } from "vitest";
import { buildServer } from "../src/server.js";
import { startSupabaseStub, startUpstreamStub, testConfig } from "./helpers.js";

/**
 * The 3-question start's two backend halves: the name match a newcomer runs
 * before founding anything, and the join request it leads to. Both are open to
 * a plain `user` — the newcomer is not a promoter yet; being seated is what
 * makes them one — so the seat checks on the decision routes are the whole of
 * the authorization.
 */
const OWNER = "d3b07384-d9a0-4c9a-8f4e-000000000011";
const ADMIN_SEAT = "d3b07384-d9a0-4c9a-8f4e-000000000012";
const MEMBER = "d3b07384-d9a0-4c9a-8f4e-000000000013";
const NEWCOMER = "d3b07384-d9a0-4c9a-8f4e-000000000014";
const STRANGER = "d3b07384-d9a0-4c9a-8f4e-000000000015";
const PLATFORM_ADMIN = "d3b07384-d9a0-4c9a-8f4e-000000000016";
const ORG = "org-apolo";
const RIVAL = "org-100";

let supabase: Awaited<ReturnType<typeof startSupabaseStub>>;
let retriever: Awaited<ReturnType<typeof startUpstreamStub>>;
let app: FastifyInstance;

beforeAll(async () => {
  supabase = await startSupabaseStub();
  retriever = await startUpstreamStub();
  app = await buildServer(
    testConfig({
      supabaseUrl: supabase.url,
      retrieverUrl: retriever.url,
      internalApiKey: "sekrit", // pragma: allowlist secret
    }),
  );
  await app.ready();
});

afterAll(async () => {
  await app.close();
  await Promise.all([supabase.close(), retriever.close()]);
});

beforeEach(() => {
  supabase.members.length = 0;
  supabase.ownership.length = 0;
  supabase.organizations.length = 0;
  supabase.joinRequests.length = 0;
  supabase.orgQueries.length = 0;
  retriever.seen.length = 0;
  retriever.entities.venues.length = 0;
  retriever.entities.artists.length = 0;
  supabase.organizations.push(
    { id: ORG, display_name: "Sala Apolo", kind: "venue" },
    { id: RIVAL, display_name: "100% Rock", kind: "promoter" },
  );
  supabase.members.push(
    { org_id: ORG, user_id: OWNER, role: "owner" },
    { org_id: ORG, user_id: ADMIN_SEAT, role: "admin" },
    { org_id: ORG, user_id: MEMBER, role: "member" },
  );
});

const token = (sub: string, role: string) => supabase.signToken({ sub, role });

const match = async (query: string, who?: string) =>
  app.inject({
    method: "GET",
    url: `/api/orgs/match?${query}`,
    headers: who ? { authorization: `Bearer ${who}` } : {},
  });

const ask = async (who: string, orgId = ORG, body: unknown = {}) =>
  app.inject({
    method: "POST",
    url: `/api/orgs/${orgId}/join-requests`,
    headers: { authorization: `Bearer ${who}` },
    payload: body,
  });

const decide = async (who: string, id: string, verb: "accept" | "decline", body: unknown = {}) =>
  app.inject({
    method: "POST",
    url: `/api/join-requests/${id}/${verb}`,
    headers: { authorization: `Bearer ${who}` },
    payload: body,
  });

/** A pending request from the newcomer, as the roster would list it. */
async function seedRequest(): Promise<string> {
  const res = await ask(await token(NEWCOMER, "user"));
  return (res.json() as { id: string }).id;
}

describe("GET /api/orgs/match", () => {
  it("401s anonymous and 400s a bad kind or a short name", async () => {
    expect((await match("kind=venue&name=Sala")).statusCode).toBe(401);
    const who = await token(NEWCOMER, "user");
    expect((await match("kind=wizard&name=Sala", who)).statusCode).toBe(400);
    expect((await match("kind=venue&name=S", who)).statusCode).toBe(400);
    expect((await match(`kind=venue&name=${"x".repeat(101)}`, who)).statusCode).toBe(400);
  });

  it("matches the organisation name case-insensitively, escaping the pattern characters", async () => {
    const who = await token(NEWCOMER, "user");
    const lower = await match("kind=venue&name=sala%20apolo", who);
    expect(lower.statusCode).toBe(200);
    expect(lower.json().orgs).toEqual([{ id: ORG, display_name: "Sala Apolo", kind: "venue" }]);

    // A typed `%` must mean itself, not "anything": the pattern PostgREST
    // receives carries it escaped, and the match is on the literal name.
    const percent = await match("kind=promoter&name=100%25", who);
    expect(percent.json().orgs).toEqual([{ id: RIVAL, display_name: "100% Rock", kind: "promoter" }]);
    expect(decodeURIComponent(supabase.orgQueries.at(-1) ?? "")).toContain("ilike.*100\\%*");
  });

  it("names who manages each graph hit, the verified claim first", async () => {
    retriever.entities.venues.push({ uid: "v-1", name: "Sala Apolo" }, { uid: "v-2", name: "Sala Apolo 2" });
    supabase.ownership.push(
      { org_id: RIVAL, entity_type: "venue", entity_uid: "v-1", status: "active", verified: false },
      { org_id: ORG, entity_type: "venue", entity_uid: "v-1", status: "active", verified: true },
      { org_id: ORG, entity_type: "venue", entity_uid: "v-2", status: "revoked", verified: true },
    );
    const res = await match("kind=venue&name=Sala&city=Barcelona", await token(NEWCOMER, "user"));
    expect(res.statusCode).toBe(200);
    expect(res.json().hits).toEqual([
      { uid: "v-1", name: "Sala Apolo", managed_by: { org_id: ORG, display_name: "Sala Apolo" } },
      { uid: "v-2", name: "Sala Apolo 2", managed_by: null },
    ]);
    // The city narrows the venue search and the internal key travels with it.
    const asked = retriever.seen.find((r) => r.url.startsWith("/venues?"));
    expect(asked?.url).toContain("city=Barcelona");
    expect(asked?.headers["x-internal-key"]).toBe("sekrit");
  });

  it("asks the graph nothing for a promoter or an agency", async () => {
    const res = await match("kind=promoter&name=Rock", await token(NEWCOMER, "user"));
    expect(res.statusCode).toBe(200);
    expect(res.json().hits).toEqual([]);
    expect(retriever.seen).toHaveLength(0);
  });
});

describe("POST /api/orgs/:orgId/join-requests", () => {
  it("files a pending request for a plain user", async () => {
    const res = await ask(await token(NEWCOMER, "user"), ORG, { message: "I book the Tuesdays" });
    expect(res.statusCode).toBe(201);
    expect(res.json()).toMatchObject({ org_id: ORG, user_id: NEWCOMER, status: "pending" });
    expect(supabase.joinRequests[0]).toMatchObject({ message: "I book the Tuesdays" });
  });

  it("409s somebody already seated, and a second open request", async () => {
    expect((await ask(await token(MEMBER, "pro"))).statusCode).toBe(409);
    const who = await token(NEWCOMER, "user");
    expect((await ask(who)).statusCode).toBe(201);
    expect((await ask(who)).statusCode).toBe(409);
    expect(supabase.joinRequests).toHaveLength(1);
  });

  it("404s an organization that does not exist, 400s a message that is too long", async () => {
    const who = await token(NEWCOMER, "user");
    expect((await ask(who, "org-nope")).statusCode).toBe(404);
    expect((await ask(who, ORG, { message: "x".repeat(501) })).statusCode).toBe(400);
    expect(supabase.joinRequests).toHaveLength(0);
  });
});

describe("POST /api/join-requests/:id/accept|decline", () => {
  it("an owner accepts: the seat lands first, then the request is stamped", async () => {
    const id = await seedRequest();
    const res = await decide(await token(OWNER, "pro"), id, "accept");
    expect(res.statusCode).toBe(200);
    expect(res.json()).toEqual({ org_id: ORG, user_id: NEWCOMER, role: "member", already: false });
    expect(supabase.members).toContainEqual({ org_id: ORG, user_id: NEWCOMER, role: "member" });
    expect(supabase.joinRequests[0]).toMatchObject({ status: "accepted", decided_by: OWNER });
  });

  it("an admin seat decides too; a member seat and a stranger get 404", async () => {
    const id = await seedRequest();
    expect((await decide(await token(MEMBER, "pro"), id, "decline")).statusCode).toBe(404);
    expect((await decide(await token(STRANGER, "pro"), id, "accept")).statusCode).toBe(404);
    expect(supabase.joinRequests[0]).toMatchObject({ status: "pending" });
    const res = await decide(await token(ADMIN_SEAT, "pro"), id, "accept", { role: "admin" });
    expect(res.statusCode).toBe(200);
    expect(res.json().role).toBe("admin");
  });

  it("409s a request that was already decided", async () => {
    const id = await seedRequest();
    const who = await token(OWNER, "pro");
    expect((await decide(who, id, "accept")).statusCode).toBe(200);
    expect((await decide(who, id, "accept")).statusCode).toBe(409);
    expect((await decide(who, id, "decline")).statusCode).toBe(409);
  });

  it("the owner seat: 400 from an organization's own owner, 200 from a platform admin", async () => {
    // Recovery: nobody who runs the organization can sign in any more, the
    // newcomer asks, and the platform admin seats them as owner.
    const id = await seedRequest();
    expect((await decide(await token(OWNER, "pro"), id, "accept", { role: "owner" })).statusCode).toBe(400);
    const res = await decide(await token(PLATFORM_ADMIN, "admin"), id, "accept", { role: "owner" });
    expect(res.statusCode).toBe(200);
    expect(supabase.members).toContainEqual({ org_id: ORG, user_id: NEWCOMER, role: "owner" });
    expect(supabase.joinRequests[0]).toMatchObject({ status: "accepted", decided_by: PLATFORM_ADMIN });
  });

  it("reports already: true when the person was seated meanwhile, and seats nobody twice", async () => {
    const id = await seedRequest();
    supabase.members.push({ org_id: ORG, user_id: NEWCOMER, role: "member" });
    const res = await decide(await token(OWNER, "pro"), id, "accept");
    expect(res.statusCode).toBe(200);
    expect(res.json().already).toBe(true);
    expect(supabase.members.filter((seat) => seat["user_id"] === NEWCOMER)).toHaveLength(1);
  });

  it("declining stamps the request and seats nobody", async () => {
    const id = await seedRequest();
    const res = await decide(await token(OWNER, "pro"), id, "decline");
    expect(res.statusCode).toBe(204);
    expect(supabase.joinRequests[0]).toMatchObject({ status: "declined", decided_by: OWNER });
    expect(supabase.members.some((seat) => seat["user_id"] === NEWCOMER)).toBe(false);
  });

  it("refuses an unknown role and a plain user before reading anything", async () => {
    const id = await seedRequest();
    expect((await decide(await token(OWNER, "pro"), id, "accept", { role: "wizard" })).statusCode).toBe(400);
    expect((await decide(await token(NEWCOMER, "user"), id, "accept")).statusCode).toBe(403);
    expect(supabase.joinRequests[0]).toMatchObject({ status: "pending" });
  });
});
