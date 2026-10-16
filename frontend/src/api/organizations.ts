/**
 * Organizations and claims (phase D3).
 *
 * Two transports on purpose, split the same way `profile.ts` argues for:
 *
 *  - **Reads and org edits go straight to Supabase.** "A member may read their
 *    organization", "an admin may update it" and "a member may read their
 *    ownerships" are already RLS policies in `20260819000011`, enforced by
 *    Postgres at the point of truth. A gateway route would restate them in
 *    TypeScript while holding the service-role key — so a bug in the restated
 *    check leaks every row instead of none.
 *  - **Claims go through the gateway.** Recording one needs two facts a policy
 *    cannot see: that the caller administers the org, and that the entity
 *    exists in the graph, which lives in Neo4j. `services/gateway/src/orgs.ts`
 *    is where both are visible.
 *
 * Founding an org is the third case: a SECURITY DEFINER RPC, called directly,
 * because the pro floor and the owner seat have to be one transaction.
 */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { ArtistHit, VenueHit } from "@shared/protocol";
import { apiFetch } from "./client";
import { fetchEventsByUid } from "./savedEvents";
import { supabase } from "@/auth/supabase";

export type OrgKind = "venue" | "artist" | "promoter" | "agency";
export type OrgRole = "owner" | "admin" | "member";
/** The person's relation to the org — context for a reviewer, never a permission. */
export type MemberRelation = "owner" | "employee" | "freelance" | "member";
export type EntityType = "venue" | "artist" | "event";

export interface Organization {
  id: string;
  kind: OrgKind;
  display_name: string;
  address: string | null;
  website: string | null;
  phone: string | null;
  contact_email: string | null;
}

/** An organization plus the caller's seat in it. */
export interface OrgMembership extends Organization {
  role: OrgRole;
  relation: MemberRelation | null;
}

export interface Claim {
  id: string;
  org_id: string;
  entity_type: EntityType;
  entity_uid: string;
  entity_name: string | null;
  basis: "created" | "claimed";
  verified: boolean;
  status: "active" | "revoked";
  created_at: string;
}

export interface RosterSeat {
  user_id: string;
  role: OrgRole;
  relation: MemberRelation | null;
  created_at: string;
  /** null when the profile is unreadable — see useRoster. */
  display_name: string | null;
}

export const orgKeys = {
  mine: (userId: string) => ["organizations", userId] as const,
  claims: (orgId: string) => ["org-claims", orgId] as const,
  events: (orgId: string, uids: string[]) => ["org-events", orgId, uids] as const,
  roster: (orgId: string) => ["org-roster", orgId] as const,
  invitations: (orgId: string) => ["org-invitations", orgId] as const,
  entitySearch: (type: EntityType, q: string) => ["entity-search", type, q] as const,
  entities: (type: EntityType, uids: string[]) => ["org-entities", type, uids] as const,
  myJoinRequests: (userId: string) => ["my-join-requests", userId] as const,
  joinRequests: (orgId: string) => ["org-join-requests", orgId] as const,
};

/**
 * Membership rows plus their embedded organization, flattened.
 *
 * The filter is not defensive noise: `organizations` comes back null when the
 * embedded row is invisible to the caller's policies, which happens the
 * instant a seat outlives the org it points at. Mapping that to
 * `{...null, role}` would put a roleless, nameless entry on the screen.
 */
export function toMemberships(data: unknown): OrgMembership[] {
  type Row = { role: OrgRole; relation: MemberRelation | null; organizations: Organization | null };
  const rows = (data ?? []) as Row[];
  return rows
    .filter((row): row is Row & { organizations: Organization } => Boolean(row.organizations))
    .map((row) => ({ ...row.organizations, role: row.role, relation: row.relation ?? null }));
}

/**
 * The organizations this account belongs to, with its seat in each.
 *
 * One query rather than two: the membership row carries the role and the
 * embedded organization carries the rest, and PostgREST resolves the foreign
 * key. Both tables are behind "member" policies, so this returns nothing for
 * an account that belongs to nothing — which is the state /pro/org opens in.
 */
export function useMyOrgs(userId: string | undefined) {
  return useQuery({
    queryKey: orgKeys.mine(userId ?? "anonymous"),
    enabled: Boolean(userId),
    queryFn: async (): Promise<OrgMembership[]> => {
      const { data, error } = await supabase
        .from("organization_members")
        .select(
          "role, relation, organizations (id, kind, display_name, address, website, phone, contact_email)",
        )
        .eq("user_id", userId!);
      if (error) throw new Error(error.message);
      return toMemberships(data);
    },
  });
}

export interface CreateOrgInput {
  kind: OrgKind;
  display_name: string;
  relation?: MemberRelation | null;
  website?: string | null;
  phone?: string | null;
  contact_email?: string | null;
}

export function useCreateOrg(userId: string | undefined) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: CreateOrgInput): Promise<string> => {
      // p_ prefixes: plpgsql resolves a bare `display_name` inside the
      // function's INSERT to the parameter rather than the column, so the
      // migration names them apart and PostgREST mirrors that here.
      const { data, error } = await supabase.rpc("create_organization", {
        p_kind: input.kind,
        p_display_name: input.display_name,
        p_website: input.website ?? null,
        p_phone: input.phone ?? null,
        p_contact_email: input.contact_email ?? null,
        p_relation: input.relation ?? null,
      });
      if (error) throw new Error(error.message);
      return data as string;
    },
    onSuccess: () => {
      if (userId) void queryClient.invalidateQueries({ queryKey: orgKeys.mine(userId) });
    },
  });
}

export type OrgPatch = Partial<
  Pick<Organization, "display_name" | "address" | "website" | "phone" | "contact_email">
>;

export function useUpdateOrg(userId: string | undefined) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ orgId, patch }: { orgId: string; patch: OrgPatch }) => {
      // Column grants (migration 22) mean `kind` and `created_by` are refused
      // by Postgres even if this ever tried to send them.
      const { error } = await supabase
        .from("organizations")
        .update({ ...patch, updated_at: new Date().toISOString() })
        .eq("id", orgId);
      if (error) throw new Error(error.message);
    },
    onSuccess: () => {
      if (userId) void queryClient.invalidateQueries({ queryKey: orgKeys.mine(userId) });
    },
  });
}

/** Your own seat's relation. The row is yours by policy and `relation` its only granted column. */
export function useSetRelation(userId: string | undefined) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ orgId, relation }: { orgId: string; relation: MemberRelation }) => {
      const { error } = await supabase
        .from("organization_members")
        .update({ relation })
        .eq("org_id", orgId)
        .eq("user_id", userId!);
      if (error) throw new Error(error.message);
    },
    onSuccess: () => {
      if (userId) void queryClient.invalidateQueries({ queryKey: orgKeys.mine(userId) });
    },
  });
}

/** Live claims held by one organization. Revoked rows stay out of the screen. */
export function useOrgClaims(orgId: string | undefined) {
  return useQuery({
    queryKey: orgKeys.claims(orgId ?? "none"),
    enabled: Boolean(orgId),
    queryFn: async (): Promise<Claim[]> => {
      const { data, error } = await supabase
        .from("entity_ownership")
        .select(
          "id, org_id, entity_type, entity_uid, entity_name, basis, verified, status, created_at",
        )
        .eq("org_id", orgId!)
        .eq("status", "active")
        .order("created_at", { ascending: false });
      if (error) throw new Error(error.message);
      return (data ?? []) as Claim[];
    },
  });
}

/**
 * Full cards for the events an organisation owns.
 *
 * `entity_ownership` denormalizes only a name, which is enough for a review
 * queue and not enough for a promoter checking their own calendar - a list of
 * bare titles cannot tell two dates of the same night apart. The uids are
 * exchanged for cards through the read path /saved already uses.
 */
export function useOrgEvents(orgId: string | undefined, uids: string[]) {
  return useQuery({
    queryKey: orgKeys.events(orgId ?? "none", uids),
    enabled: Boolean(orgId) && uids.length > 0,
    queryFn: () => fetchEventsByUid(uids),
  });
}

/**
 * The seats in one organization, each with the person's name.
 *
 * Two statements, not one embed: organization_members.user_id references
 * auth.users, not public.profiles, and the auth schema is not exposed, so
 * PostgREST has no relationship to traverse. One query key, one cache entry.
 *
 * A name is null whenever the profile is unreadable, which the caller renders
 * as the uid exactly as it did before migration 25. That is deliberate — this
 * degrades on an environment where the policy has not been applied yet rather
 * than failing, so the two can ship in either order.
 *
 * Adding a seat is still not possible here; that arrives with invitations.
 */
export function useRoster(orgId: string | undefined) {
  return useQuery({
    queryKey: orgKeys.roster(orgId ?? "none"),
    enabled: Boolean(orgId),
    queryFn: async (): Promise<RosterSeat[]> => {
      const { data, error } = await supabase
        .from("organization_members")
        .select("user_id, role, relation, created_at")
        .eq("org_id", orgId!);
      if (error) throw new Error(error.message);
      const seats = (data ?? []) as Omit<RosterSeat, "display_name">[];
      if (!seats.length) return [];

      const { data: profiles, error: nameError } = await supabase
        .from("profiles")
        .select("id, display_name")
        .in(
          "id",
          seats.map((seat) => seat.user_id),
        );
      // A failed name lookup is not a failed roster: the seats are the answer,
      // the names are the courtesy.
      if (nameError) return seats.map((seat) => ({ ...seat, display_name: null }));

      const named = new Map(
        ((profiles ?? []) as { id: string; display_name: string | null }[]).map((row) => [
          row.id,
          row.display_name,
        ]),
      );
      return seats.map((seat) => ({
        ...seat,
        display_name: named.get(seat.user_id) ?? null,
      }));
    },
  });
}

/**
 * Venue or artist search for the claim picker, through the gateway's pro-gated
 * proxy to the retriever. Events are not searchable by name here: a promoter
 * claims the room or the act, and their events follow from publishing.
 */
export function useEntitySearch(type: Exclude<EntityType, "event">, query: string) {
  const fragment = query.trim();
  return useQuery({
    queryKey: orgKeys.entitySearch(type, fragment),
    // The retriever refuses a one-character fragment; asking anyway would
    // spend a round trip to be told so.
    enabled: fragment.length >= 2,
    queryFn: async (): Promise<(VenueHit | ArtistHit)[]> => {
      const path = type === "venue" ? "venues" : "artists";
      const response = await apiFetch(`/api/${path}?q=${encodeURIComponent(fragment)}`);
      const body = (await response.json()) as Record<string, (VenueHit | ArtistHit)[]>;
      return body[path] ?? [];
    },
  });
}

/**
 * The venues or artists behind a list of claims, by uid — what the edit form
 * seeds from. The same gateway proxies as the search, asked with `uids=`
 * instead of `q=`, so the answer carries the owner-editable facts.
 *
 * ponytail: one form is open at a time, so this is asked for one uid and the
 * retriever's 50-uid cap never comes up. Chunk like useOrgEvents if it does.
 */
export function useEntitiesByUid(type: Exclude<EntityType, "event">, uids: string[]) {
  return useQuery({
    queryKey: orgKeys.entities(type, uids),
    enabled: uids.length > 0,
    queryFn: async (): Promise<(VenueHit | ArtistHit)[]> => {
      const path = type === "venue" ? "venues" : "artists";
      const query = uids.map((uid) => encodeURIComponent(uid)).join(",");
      const response = await apiFetch(`/api/${path}?uids=${query}`);
      const body = (await response.json()) as Record<string, (VenueHit | ArtistHit)[]>;
      return body[path] ?? [];
    },
  });
}

export interface ClaimInput {
  org_id: string;
  entity_type: EntityType;
  entity_uid: string;
}

export function useCreateClaim(orgId: string | undefined) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: ClaimInput): Promise<Claim> => {
      const response = await apiFetch("/api/claims", {
        method: "POST",
        body: JSON.stringify(input),
      });
      return (await response.json()) as Claim;
    },
    onSuccess: () => {
      if (orgId) void queryClient.invalidateQueries({ queryKey: orgKeys.claims(orgId) });
    },
  });
}

export function useWithdrawClaim(orgId: string | undefined) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (claimId: string) => {
      await apiFetch(`/api/claims/${encodeURIComponent(claimId)}`, { method: "DELETE" });
    },
    onSuccess: () => {
      if (orgId) void queryClient.invalidateQueries({ queryKey: orgKeys.claims(orgId) });
    },
  });
}

/** A pending invitation, as the roster lists it. Never the token or its hash. */
export interface PendingInvitation {
  id: string;
  email: string;
  role: OrgRole;
  expires_at: string;
  created_at: string;
}

/** What POST answers with — `token` is readable here and nowhere ever again. */
export interface IssuedInvitation extends Omit<PendingInvitation, "created_at"> {
  token: string;
}

/** Email only: every invitation is a member seat. The gateway defaults to
 *  `member` and refuses `owner` outright, so the role was never worth sending. */
export interface InviteInput {
  email: string;
}

/**
 * Invitations still waiting on someone, newest first.
 *
 * Read straight from Supabase like the claims list, because the policy for it
 * already exists: "admins read invitations" (20260819000011) scopes this to
 * organizations the caller administers, so a member seat gets an empty list
 * rather than a 403. The three columns that matter are named explicitly —
 * `token_hash` is uninteresting but there is no reason to pull it over the
 * wire, and `select *` would.
 *
 * Accepted invitations are kept as history and deliberately not shown: the
 * person is in the roster above, which is the better answer to "did they join".
 */
export function usePendingInvitations(orgId: string | undefined) {
  return useQuery({
    queryKey: orgKeys.invitations(orgId ?? "none"),
    enabled: Boolean(orgId),
    queryFn: async (): Promise<PendingInvitation[]> => {
      const { data, error } = await supabase
        .from("organization_invitations")
        .select("id, email, role, expires_at, created_at")
        .eq("org_id", orgId!)
        .is("accepted_at", null)
        .order("created_at", { ascending: false });
      if (error) throw new Error(error.message);
      return (data ?? []) as PendingInvitation[];
    },
  });
}

/**
 * Invite an address. The response carries the token once; there is no way to
 * read it again, by design, so the caller must do something with it there and
 * then. Revoke and re-invite is the way back to a live link.
 */
export function useInvite(orgId: string | undefined) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: InviteInput): Promise<IssuedInvitation> => {
      const response = await apiFetch(`/api/orgs/${encodeURIComponent(orgId!)}/invitations`, {
        method: "POST",
        body: JSON.stringify(input),
      });
      return (await response.json()) as IssuedInvitation;
    },
    onSuccess: () => {
      if (orgId) void queryClient.invalidateQueries({ queryKey: orgKeys.invitations(orgId) });
    },
  });
}

export function useRevokeInvitation(orgId: string | undefined) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (invitationId: string) => {
      await apiFetch(`/api/invitations/${encodeURIComponent(invitationId)}`, { method: "DELETE" });
    },
    onSuccess: () => {
      if (orgId) void queryClient.invalidateQueries({ queryKey: orgKeys.invitations(orgId) });
    },
  });
}

/** What the invite page shows once a link has been redeemed. */
export interface AcceptedInvitation {
  org_id: string;
  role: OrgRole;
  /** True when the seat was already there — a second click on the same link. */
  already: boolean;
}

/**
 * Redeem a link. A plain function rather than a hook because its one caller is
 * an effect on a route, not a control someone presses — same shape as
 * `fetchClaimState`.
 */
export async function acceptInvitation(token: string): Promise<AcceptedInvitation> {
  const response = await apiFetch("/api/invitations/accept", {
    method: "POST",
    body: JSON.stringify({ token }),
  });
  return (await response.json()) as AcceptedInvitation;
}

// ── The 3-question start: the name match, and asking to join ───────────────

/** A venue or artist the graph knows by that name, and who speaks for it. */
export interface MatchHit {
  uid: string;
  name: string;
  city?: string | null;
  managed_by: { org_id: string; display_name: string } | null;
}

export interface OrgMatch {
  orgs: Pick<Organization, "id" | "display_name" | "kind">[];
  hits: MatchHit[];
}

/**
 * Is this name already on laiive? Asked once, on the way from the questions to
 * the form, which is why it is a mutation rather than a query: the answer is
 * acted on, not watched.
 */
export function useOrgMatch() {
  return useMutation({
    mutationFn: async (input: { kind: OrgKind; name: string; city: string }): Promise<OrgMatch> => {
      const query =
        `kind=${input.kind}&name=${encodeURIComponent(input.name)}` +
        `&city=${encodeURIComponent(input.city)}`;
      const response = await apiFetch(`/api/orgs/match?${query}`);
      return (await response.json()) as OrgMatch;
    },
  });
}

export interface JoinRequest {
  id: string;
  org_id: string;
  status: "pending" | "accepted" | "declined";
}

/** The requests this account has waiting, read under its own policy. */
export function useMyJoinRequests(userId: string | undefined) {
  return useQuery({
    queryKey: orgKeys.myJoinRequests(userId ?? "anonymous"),
    enabled: Boolean(userId),
    queryFn: async (): Promise<JoinRequest[]> => {
      const { data, error } = await supabase
        .from("organization_join_requests")
        .select("id, org_id, status")
        .eq("user_id", userId!)
        .eq("status", "pending");
      if (error) throw new Error(error.message);
      return (data ?? []) as JoinRequest[];
    },
  });
}

export function useRequestJoin(userId: string | undefined) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (orgId: string): Promise<JoinRequest> => {
      const response = await apiFetch(`/api/orgs/${encodeURIComponent(orgId)}/join-requests`, {
        method: "POST",
        body: "{}",
      });
      return (await response.json()) as JoinRequest;
    },
    onSuccess: () => {
      if (userId) void queryClient.invalidateQueries({ queryKey: orgKeys.myJoinRequests(userId) });
    },
  });
}

// ── The roster's side: requests waiting, roles, leaving ─────────────────────

export interface PendingJoinRequest {
  id: string;
  user_id: string;
  message: string | null;
  created_at: string;
  /** null when the profile is unreadable, as on the roster. */
  display_name: string | null;
}

/**
 * Who is asking to join, with their names. Same two statements as useRoster,
 * for the same reason: user_id references auth.users, not profiles.
 */
export function usePendingJoinRequests(orgId: string | undefined) {
  return useQuery({
    queryKey: orgKeys.joinRequests(orgId ?? "none"),
    enabled: Boolean(orgId),
    queryFn: async (): Promise<PendingJoinRequest[]> => {
      const { data, error } = await supabase
        .from("organization_join_requests")
        .select("id, user_id, message, created_at")
        .eq("org_id", orgId!)
        .eq("status", "pending")
        .order("created_at", { ascending: true });
      if (error) throw new Error(error.message);
      const rows = (data ?? []) as Omit<PendingJoinRequest, "display_name">[];
      if (!rows.length) return [];
      const { data: profiles } = await supabase
        .from("profiles")
        .select("id, display_name")
        .in(
          "id",
          rows.map((row) => row.user_id),
        );
      const named = new Map(
        ((profiles ?? []) as { id: string; display_name: string | null }[]).map((row) => [
          row.id,
          row.display_name,
        ]),
      );
      return rows.map((row) => ({ ...row, display_name: named.get(row.user_id) ?? null }));
    },
  });
}

export function useDecideJoinRequest(orgId: string | undefined) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, verb }: { id: string; verb: "accept" | "decline" }) => {
      await apiFetch(`/api/join-requests/${encodeURIComponent(id)}/${verb}`, {
        method: "POST",
        body: "{}",
      });
    },
    onSuccess: () => {
      if (!orgId) return;
      void queryClient.invalidateQueries({ queryKey: orgKeys.joinRequests(orgId) });
      void queryClient.invalidateQueries({ queryKey: orgKeys.roster(orgId) });
    },
  });
}

/**
 * A seat write under the user's own JWT. Migration 29 grants `role`, and its
 * policies and trigger decide: a refused write is either a silent zero rows
 * (a policy) or an error with the trigger's own sentence ("an organization
 * keeps at least one owner"), which the toast shows as is.
 */
function refusedUnless(count: number | null, error: { message: string } | null) {
  if (error) throw new Error(error.message);
  if (!count) throw new Error("not allowed");
}

/** An owner setting somebody's role. */
export function useSetRole(orgId: string | undefined) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ userId, role }: { userId: string; role: OrgRole }) => {
      const { data, error } = await supabase
        .from("organization_members")
        .update({ role })
        .eq("org_id", orgId!)
        .eq("user_id", userId)
        .select("user_id");
      refusedUnless(data?.length ?? 0, error);
    },
    onSuccess: () => {
      if (orgId) void queryClient.invalidateQueries({ queryKey: orgKeys.roster(orgId) });
    },
  });
}

/** Your own seat, given up. The organisation drops out of useMyOrgs. */
export function useLeaveOrg(userId: string | undefined) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (orgId: string) => {
      const { data, error } = await supabase
        .from("organization_members")
        .delete()
        .eq("org_id", orgId)
        .eq("user_id", userId!)
        .select("user_id");
      refusedUnless(data?.length ?? 0, error);
    },
    onSuccess: () => {
      if (userId) void queryClient.invalidateQueries({ queryKey: orgKeys.mine(userId) });
    },
  });
}

/** An owner or admin removing somebody else's seat. */
export function useRemoveMember(orgId: string | undefined) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (userId: string) => {
      const { data, error } = await supabase
        .from("organization_members")
        .delete()
        .eq("org_id", orgId!)
        .eq("user_id", userId)
        .select("user_id");
      refusedUnless(data?.length ?? 0, error);
    },
    onSuccess: () => {
      if (orgId) void queryClient.invalidateQueries({ queryKey: orgKeys.roster(orgId) });
    },
  });
}
