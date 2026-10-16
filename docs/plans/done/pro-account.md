---
status: done
step: ownership
next: released in v0.12.0 (2026-10-16); what is left is under Follow-ups (photos on cards, the E3 verify route)
---
# Pro account: edit what you manage, a 3-question start, join requests, photos

Owner, 2026-10-16: on `/pro/org` a venue or artist the organisation manages has no
edit option. The page is hard to read ("organisation", "manage"). Sign-up should ask
personal data only, then three questions (what are you, what is it called, where),
then the org form prefilled, then venue and artist management, all editable from
there, with photo upload. If the name already exists, the newcomer asks the current
managers to let them in. Also: how ownership should work when people claim, change
jobs or leave, and how an organisation is recovered.

Supersedes `docs/plans/pro-onboarding.md` (its items fold into PR 3; move it to
`done/` when PR 3 merges) and takes over step 2 of `docs/plans/ownership-e3.md` (the
edit forms). Step 1 of ownership-e3 (admin verify/revoke) stays there.

## Context (read 2026-10-16)

- **Root cause of "no edit option": the UI was never built.** The gateway has
  `PATCH /api/venues/:uid` and `PATCH /api/artists/:uid` (`services/gateway/src/edits.ts`),
  gated by SQL `user_may_edit` (migration 22): any seat of an org holding an active
  claim may edit; `verified` is not required. The writer accepts venue
  `venue_type, address, description, capacity` and artist `description, genres`
  (`services/shared/laiive_shared/neo4j_writer.py:659-661`); no rename. Prefill comes
  from `GET /api/venues?uids=` and `GET /api/artists?uids=` (`VenueHit`, `ArtistHit`
  in `services/shared/ts/protocol.ts:68-95`). The managed list is `Claims` in
  `frontend/src/pages/ProOrg.tsx:511-558`: name, raw type badge, verified/pending
  badge, "stop managing" (owners/admins). Nothing else. Event rows (`EventRow`, 454)
  show "edit" to every seat and open `EventForm mode="edit"` inline; `diffEditable`
  (326) sends only changed fields through `editEvent` (`frontend/src/api/push.ts:138`).
- **Onboarding today:** `/auth?kind=pro` (`frontend/src/pages/Auth.tsx:217-229`) asks
  the organisation name on the sign-up form; it only feeds `promoter_profiles.org_name`
  through `becomePromoter`, which is what grants `pro`. It rides the Google round trip
  (`rememberPromoterOrg`) and the confirm-email path (`rememberPendingPromoter`) in
  `frontend/src/auth/postAuth.ts`, spent by `frontend/src/auth/PostAuthLanding.tsx`.
  Then `OrgIdentity` (`frontend/src/components/OrgIdentity.tsx`, mounted on `/pro`
  and the empty `/pro/org`) asks kind, name again, relation (required), website, and
  calls `becomePromoter` if needed, then RPC `create_organization` (no address param;
  `useUpdateOrg` patches it).
- **Org names are not unique.** Several orgs may claim one entity, silently. Claims
  are never verified yet (admin route still todo). `GET /api/claims?entity_type&uid`
  exists and nothing calls it.
- **Lifecycle gaps:** a seat's role cannot change; nobody can leave; no owner
  transfer; no last-owner guard; eight `auth.users` foreign keys without `on delete`
  (`organizations.created_by`, `organization_invitations.invited_by/accepted_by`,
  `entity_ownership.claimed_by/reviewed_by/revoked_by`, `entity_edits.user_id`,
  `user_roles.granted_by`) block deleting any active pro account; recovery is
  service-role SQL only.
- **Photos:** nothing exists (no bucket, no image fields, no upload).
- Small bugs to fix on the way: `OrgDetails` keeps the previous org's fields when
  switching tabs (no `key={org.id}`, `ProOrg.tsx:84`); the type badge prints the raw
  `entity_type`; "graph" in user copy (`org.claimMissing`).

## Decisions (owner, 2026-10-16)

- Edit on every managed row, for every seat (matches the server and the event rows).
  "stop managing" moves into the opened form's footer (owners/admins), so edit never
  sits beside it in the row (commit 7647796's rule).
- The sign-up page keeps personal data only. The three questions run in `OrgIdentity`
  (same mount points): what are you, what is it called, where are you based (city).
  The relation question leaves onboarding (still on the roster). "other" maps to the
  `agency` kind, labelled "other (agency, label, collective…)". No new org kind.
- One gateway match route for signed-in users (not yet pro): same-name organisations
  plus graph venues/artists by name (venues narrowed by city), each hit saying who
  manages it. A match leads to a join request to that organisation's owners/admins.
  "No, mine is different" creates a second org with the same name (allowed).
- Join requests: a new table, invitations in the other direction. Accept reuses the
  seat insertion of `/api/invitations/accept`; the trigger grants `pro`. No email (no
  mail provider); the request shows on `/pro/org`.
- Lifecycle by RLS and one trigger: owners set roles, anyone leaves, the last owner
  cannot leave or be demoted, foreign keys to `auth.users` become `on delete set null`.
- Claim conflict: a pending claim grants no edit right while another org holds a
  verified claim on the same entity. "A pending claim may edit" stays for the
  uncontested case.
- Photos go browser → public Supabase Storage bucket `media` (bucket caps size and
  type; RLS on `storage.objects` reuses `user_may_edit` on the object path); the node
  stores `image_url`; the gateway refuses an `image_url` outside this entity's folder.
  Cards render photos in a follow-up PR.

## PR 1 `fix/managed-entity-edit`: venue and artist edit forms (frontend, one gateway test)

Done 2026-10-16. The kind badge now prints the translated label; in English that is
the same word as the raw `entity_type`, so no test asserts it.

- [x] `frontend/src/api/push.ts`: `editEvent` → `editEntity(plural, uid, fields)` and
      `EventEditResult` → `EditResult`; one caller (`ProOrg.tsx:359`).
- [x] `frontend/src/api/organizations.ts`: `useEntitiesByUid(type, uids)` (pattern:
      `useEntitySearch` 285-299, `useOrgEvents` 220), key `orgKeys.entities`.
- [x] `ProOrg.tsx`: `key={org.id}` on `OrgDetails`; `diffEditable(before, after, keys)`;
      `Claims` row = name · translated type badge · status badge · the 26px "edit" pill
      from `EventRow` (every seat); opened row renders `EntityEditForm` (one component
      for both types: fetch by uid, `EntityFields` seeded from the hit, save → diff →
      `editEntity`, warnings as `toast.warning`). Controls: `venue_type`, `address`,
      `genres` (comma-separated) as `Input tone="pro"`; `capacity` as
      `type="number" min=0`; `description` as a native textarea with `PRO_FIELD`.
      Footer: save (cream) · cancel · `ml-auto` "stop managing" (`mayEdit`, existing
      `useWithdrawClaim`).
- [x] `frontend/src/i18n/translations.ts` (interface + en/es/it/ca/fr): new `org.venueType`,
      `capacityField`, `description`, `genres`, `genresPlaceholder`. Copy fixes:
      `claimsTitle` "your venues and artists", `searchTitle` "add a venue or an artist",
      `claim` "add", `claimDone`, `claimConflict` "that one is already yours",
      `claimMissing` "we could not find that one" (no "graph"), `searchNote` without
      "the mark" jargon. Keep `withdraw` "stop managing".
- [x] Tests `frontend/src/pages/ProOrg.test.tsx` (mock `useEntitiesByUid`, `@/api/push`):
      every seat sees edit; prefilled venue sends only the changed field; artist genres
      go up as a list; a no-op save closes without a call; the badge is translated;
      switching org tabs shows that org's details; withdraw only inside the open form.
- [x] Gateway `services/gateway/test/edits.test.ts`: `it.each(["venues","artists"])`
      403 with `userMayEdit=false` and the pusher untouched (proves the edit route beats
      the proxy wildcard); 200 with a live row, `user_may_edit` called with the right
      `p_entity_type`, audit row written.

## PR 2 `feat/org-join-requests`: migration 029 + gateway routes

Done 2026-10-16. One addition: the trigger also refuses an admin seat removing an
owner (the follow-up listed below), since it was one more clause. The behaviour test
ran in Docker, 18 of 18. `db push` is the owner's.

- [x] `supabase/migrations/20261016000029_org_lifecycle_join_requests.sql`:
      1. `is_org_owner(org, uid)` (shape of `is_org_admin`, migration 11:126).
      2. `grant update (role) on organization_members to authenticated`; policy
         "owners set roles" (update, `is_org_owner`); policy "members leave" (delete,
         `user_id = auth.uid()`). "admins remove members" stays.
      3. Trigger `guard_member_seat` BEFORE UPDATE OR DELETE on `organization_members`:
         passes when `auth.role()` is not `authenticated` (gateway, migrations, auth
         admin cascade); refuses a role change by a non-owner (`42501`, closes the
         own-row escalation the column grant would open); refuses removing or demoting
         the org's only owner (`23514`).
      4. Table `organization_join_requests(id, org_id → orgs cascade, user_id → users
         cascade, message ≤500, status pending|accepted|declined, created_at,
         decided_by → users set null, decided_at)`; partial unique `(org_id, user_id)
         where status='pending'`; RLS select for the requester or `is_org_admin`; no
         user writes. Policy on `profiles` so admins read pending requesters' names
         (mirrors migration 25).
      5. `user_may_edit` recreated with the conflict rule: a row counts when
         `o.verified` or no other org holds a verified active row on the entity. Same
         signature, grants survive.
      6. The eight `auth.users` FKs → `on delete set null` (`created_by`, `invited_by`
         become nullable). Header comment documents the recovery statement (run as
         `postgres`): `insert into organization_members (org_id, user_id, role) values
         (…, 'owner') on conflict (org_id, user_id) do update set role = 'owner'`.
- [x] `services/gateway/src/orgs.ts`: helpers `retrieverJson(path)` (replaces the three
      internal-key fetch copies at 113-116 and 538-541) and `seatMember(orgId, userId,
      role) → already` (used by `/api/invitations/accept` 461-474 and by accept below).
      Routes:
      - `GET /api/orgs/match?kind&name&city` (`user`): name trimmed 2-100 chars; orgs via
        `organizations?kind=eq.&display_name=ilike.*<esc>*&limit=10` (escape `\ % _`);
        for venue/artist kinds, hits from `venues?q=&city=` / `artists?q=`, each with
        `managed_by: {org_id, display_name} | null` from one query
        `entity_ownership?select=org_id,entity_uid,verified,organizations(display_name)
        &entity_uid=in.(…)&status=eq.active&order=verified.desc,created_at.asc`, first
        row per uid. Retriever down → orgs still answer, `hits: []`.
      - `POST /api/orgs/:orgId/join-requests` (`user`): 201; 404 unknown org (select
        first); 409 already a member; 409 pending exists.
      - `POST /api/join-requests/:id/accept` (`pro`, administers; platform `admin`
        bypasses): body `{role?}` default member, `owner` only for platform admin (the
        recovery path); seat first, stamp `status, decided_by, decided_at` second.
      - `POST /api/join-requests/:id/decline` (`pro`, administers): 204; 409 if decided.
- [x] `services/gateway/test/helpers.ts`: filters `eq.`, `in.(…)`, `ilike.`; arrays for
      `organizations` and `organization_join_requests` (23505 on a second pending);
      embedded `organizations(display_name)` on `entity_ownership` selects; upstream
      stub answers `q=` from seeded `entities`.
- [x] `services/gateway/test/join-requests.test.ts`: match (401, 400, case-insensitive
      with escaping, `managed_by` prefers verified, promoter kind sends no retriever
      call); join (201, 409 member, 409 duplicate, 404 org); accept (seat + stamp,
      404 stranger, 409 decided, owner role 400 from org owner / 200 from platform
      admin, `already`); decline (204, 409 twice). `invitations.test.ts` still green.
- [x] `supabase/tests/ownership_claims.test.sql`: cases 13-18 (last owner cannot
      leave/demote as `authenticated`, passes as service; non-owner role change
      refused; conflict rule; founder/inviter/claimer account deletable; join
      request visibility and the one-open-request index).
- [ ] Owner: `npx supabase db push` (or the `--db-url` form in `DEPLOY.md:23`). No new
      auth hook.

## PR 3 `feat/pro-start`: personal sign-up, the 3 questions, roster controls (frontend)

Done 2026-10-16. Decisions: the three questions sit on one screen (the name's label
follows the first answer); one "none of these, mine is new" button covers both the
org and the hit lists; "create your own instead" from the waiting note goes back to
the questions, since a request restored from an earlier visit has no answers in
hand; a failed name check falls through to the form rather than blocking.

- [x] `Auth.tsx`: delete `orgName` state, the org input, both `orgRequired` guards, the
      `becomePromoter` block and `rememberPromoterOrg`; `rememberPendingPromoter(email)`.
      `postAuth.ts`: drop the org stash; the pending stash keeps `{email, at}` and
      `takePendingPromoter(email) → boolean`. `PostAuthLanding.tsx`: no grant, no
      toast; target = destination ?? (wantedPro ? "/pro" : callback ? "/" : null).
      `becomePromoter.ts` unchanged (the wizard calls it with the typed name).
      Delete strings `auth.orgPlaceholder`, `orgRequired`, `promoterSetupFailed`.
- [x] `OrgIdentity.tsx` as a stepped flow, `step: ask | match | waiting | form`:
      - `ask`: Q1 pills musician / promoter / venue / other → kind artist / promoter /
        venue / agency; Q2 input whose label follows the pill ("your band is called",
        "your company is called", "your venue is called", "your organisation is
        called"), seeded from `promoter_profiles.org_name`; Q3 "where are you based?"
        (city, `Input`, autocomplete `address-level2`); continue (disabled until name
        and city). One screen, three questions.
      - continue → `useOrgMatch` (`GET /api/orgs/match`); nothing found → `form`.
      - `match`: per org "«Name» is already on laiive" · ask to join (→ `useRequestJoin`
        → `waiting`) · "no, mine is different" (→ `form`); per hit "is this you?" ·
        name · city; unmanaged → "that's me" (remember `claimHit`) → `form`; managed →
        "already run by «org»" · ask to join them. "none of these" → `form`.
      - `waiting`: "Your request to join is waiting for their answer." · "create your
        own instead". On mount, a pending row from `useMyJoinRequests(user.id)` (RLS
        on the new table) starts here.
      - `form`: name (editable), kind badge, contact email seeded from `user.email`,
        website, phone, address seeded with the city. Submit: `becomePromoter` if not
        pro → `create_organization` (no relation) → `useUpdateOrg` for address →
        `useCreateClaim` if `claimHit` (failure = toast, not fatal) → `navigate("/pro/org")`.
        `PromoterRefreshError` → `t.auth.promoterSessionStale`.
- [x] Roster (`ProOrg.tsx`): pending join requests (`usePendingJoinRequests(orgId)`,
      direct select; names via the new profiles policy) with accept / decline
      (`useDecideJoinRequest`, gateway); owner sees a role select per other seat
      (`useSetRole`, direct update of `role`); "leave" on your own seat (`useLeaveOrg`,
      direct delete; a trigger refusal shows its message); owners/admins keep "remove"
      (`useRemoveMember`). A denied RLS write is a silent 0-row result: check `count`.
      Nudge when the org has one owner and two or more seats: "add a second owner so
      the organisation is never locked".
- [x] Strings (interface + 5 blocks): `org.askTitle`, `askArtist`, `askPromoter`,
      `askVenue`, `askOther`, `nameArtist`, `namePromoter`, `nameVenue`, `nameAgency`,
      `cityQuestion`, `continue`, `orgExists(n)`, `askJoin`, `notMine`, `isThisYou`,
      `thatsMe`, `noneOfThese`, `runBy(o)`, `askJoinThem`, `joinSent`, `joinWaiting`,
      `joinOwnInstead`, `joinFailed`, `joinRequestsTitle`, `joinAccept`, `joinDecline`,
      `role`, `leave`, `remove`, `lastOwnerNote`, `secondOwnerNudge`. Reword
      `noneNote`: "An organisation is the venue, band, promoter or agency you act for.
      It owns what you publish and decides who can edit it."
- [x] Tests: `Auth.test.tsx` (no org arg, no grant, confirm-mail stash is `true`),
      `postAuth.test.ts`, `PostAuthLanding.test.tsx` (forwards a pro sign-up to `/pro`),
      `OrgIdentity.test.tsx` (pill → name → city → continue → create without relation,
      contact email seeded, address patched, same-name org → join → waiting → own
      instead, picked hit claimed after create, managed hit offers join not claim,
      pending request resumes waiting, lands on `/pro/org`), `ProOrg.test.tsx`
      (founding without relation; join request accept/decline; role select owner-only;
      leave calls delete), `ProSubmit.test.tsx` mock additions, `Account.test.tsx:52`.

## PR 4 `feat/entity-photos`: migration 030 + writer + retriever + gateway + form

Done 2026-10-16. The photo rides the form's save (picked file uploaded then, URL in
the same PATCH; "remove photo" sends null), so nothing is written on pick alone.
`update_artist` now shares `_apply_scalars` and `_commit` with the venue path.

- [x] `supabase/migrations/20261016000030_media_bucket.sql`: `insert into storage.buckets
      (id, name, public, file_size_limit, allowed_mime_types) values ('media','media',
      true, 2097152, '{image/jpeg,image/png,image/webp}') on conflict do nothing`;
      policy "owners manage entity photos" on `storage.objects for all to authenticated`
      using/with check `bucket_id='media' and split_part(name,'/',1) in ('venue','artist')
      and public.user_may_edit(split_part(name,'/',1), split_part(name,'/',2), auth.uid())`.
      Public bucket: downloads skip RLS, no select policy. Owner: `db push`; if the
      hosted project refuses writes to `storage.*`, create the bucket in the dashboard
      (Storage → New bucket `media`, public, 2 MB, those three types) and paste the
      policy under Storage → Policies.
- [x] `neo4j_writer.py`: `image_url` in `_VENUE_EDITABLE` and `_ARTIST_EDITABLE` (not a
      text field: no re-embed); `update_venue` loads `cur_image_url` and parses it with
      `_parse_str(v, clear_to=None)`; `update_artist` switches its hand-rolled
      description/SET to `_apply_scalars` + `_commit(extra_clause=genre_clause)`.
      `cards.py`: `image_url: str | None = None` on `VenueHit`, `ArtistHit`;
      `ts/protocol.ts` mirror (`test_ts_contract.py` checks it).
- [x] `services/retriever/agent/executor.py`: `image_url` in the RETURN of
      `build_venue_search`, `build_venues_by_uid`, `build_artist_search`,
      `build_artists_by_uid` (rows map with `VenueHit(**row)`, no other change).
- [x] `edits.ts`, before `user_may_edit`: a non-null `fields.image_url` must be a string
      starting with `${config.supabaseUrl}/storage/v1/object/public/media/<type>/<uid>/`,
      else 400 (also stops pointing at a sibling's photo).
- [x] `frontend/src/api/media.ts`: `IMAGE_ACCEPT`, `IMAGE_MAX_BYTES`,
      `uploadEntityImage(type, uid, file)` → `supabase.storage.from("media").upload(
      "<type>/<uid>/<randomUUID>.<ext>", file, {contentType, upsert:false})` →
      `getPublicUrl`. `ponytail:` the old object is never deleted; cleanup when storage
      bills. Edit form: current `<img>` from `hit.image_url`, a file input (size check →
      `t.org.photoTooLarge`), upload then PATCH `{image_url}`; "remove photo" sends
      `{image_url: null}`.
- [x] Tests: `services/shared/tests/test_updates.py` (set, clear, bad type, for venue and
      artist; genre clause still in the `_commit` query; event refuses `image_url`),
      `services/retriever/tests/test_api_endpoints.py` (field round-trips),
      `edits.test.ts` (foreign host 400, sibling folder 400, own prefix and null 200),
      `frontend/src/api/media.test.ts`, the form test (file → upload → PATCH; 3 MB → toast,
      no upload). Pusher: nothing new (the browser uploads; `conftest.py` untouched).

## Follow-ups (not in this plan)

- Photos on event cards: `venue_image_url` + first artist image in `STANDARD_RETURN`,
  `rows_to_cards`, `EventCard` (+ TS mirror), an `<img>` in `EventCardView`. Own PR.
- Admin verify/revoke route and the claimed-card tick: `ownership-e3.md` step 1.
- Cheap auto-verify: contact email or website domain equal to the entity's site.
- Warn at claim time when another org already holds the entity (`GET /api/claims`
  exists, unused). Email delivery for join requests. Genre autocomplete in the
  artist form (the writer warns on unknown names for now).

## Ownership: how it should work (for the owner, 2026-10-16)

- **Create vs claim.** Publishing creates and verifies in one go (`basis='created'`).
  Claiming is a statement about something that already exists and starts pending.
  Ownership governs who may edit, never who may create (migration 11 header, no venue
  veto). Both rules stay.
- **Several claims on one entity stay allowed** (a venue and its resident promoter is
  real), but never silent: the match route shows who manages a hit, and the newcomer
  is steered to join rather than to duplicate. First come wins only through
  verification, not through order.
- **Verification tiers, cheapest first:** created by publishing (exists); email or
  website domain match (follow-up, one SQL rule); manual review with evidence (the E3
  route). An uncontested pending claim may edit; a contested one yields to the
  verified org (PR 2). Review latency never blocks an uncontested account.
- **People hold seats; the organisation persists.** When someone changes job, their
  seat is removed or they leave; what the org owns does not move. Keep two owners
  (nudge, not a constraint). Transfer = promote the other, then leave; the trigger
  makes that order mandatory.
- **Recovery** when no owner is reachable: the newcomer files a join request and the
  laiive admin accepts it as `owner`; the request row is the audit. Hand SQL only when
  nobody can sign in.
- **Not now:** disputes between two verified orgs, org deletion, legal identity,
  demotion from pro on leaving.

## Verification

- Frontend: `cd frontend && npm test && npm run typecheck`.
- Gateway: `cd services/gateway && npm test`.
- Shared, pusher, retriever: `cd services/<svc> && uv run --no-sync python -m pytest -q`
  (retriever with `-m "not integration"`; `/verify-retriever` after PR 4).
- SQL: the docker three-liner in `supabase/tests/ownership_claims.test.sql` (owner, by hand).
- Manual, after each PR, on `npx vite --port 8081 --strictPort` with the gateway up,
  checking the DOM and network (screenshots are not viewable here): open `/pro/org`,
  edit a managed venue's capacity, see the PATCH body carry only `capacity`; sign up a
  fresh account at `/auth?kind=pro`, answer the three questions with an existing venue
  name, see the match, create, land on `/pro/org` with the claim pending; from a second
  account request to join, accept it from the first, see the seat; upload a 1 MB jpeg,
  see the object in the bucket and `image_url` on the node (`GET /api/venues?uids=`).
- `make test-all` before each PR.
