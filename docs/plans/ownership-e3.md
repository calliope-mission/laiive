---
status: todo
step: ownership
next: admin verify/revoke route on the gateway
---
# Ownership E3: verification and edit forms

Model decided 2026-08-19 (`supabase/migrations/20260819000011_organizations.sql`):
organizations with members (owner/admin/member), invitations by hashed token,
`entity_ownership` with basis `created` or `claimed`. Ownership governs who may edit a
record, never who may create one. Claims are self-declared, `verified = false`.
Orgs, claims, publish-records-ownership and the claimed-card tick UI are merged.

## Steps
- [ ] `POST /api/admin/claims/:id/verify|revoke`: Supabase row first, then an idempotent graph
      stamp with one retry. The claimed-card tick goes live.
- [ ] Venue and artist edit forms on `/pro/org`. Routes, writer whitelists and lookup
      fields exist; only the UI is missing.
- [ ] A take-over waits as a claim, once the first step can verify it (see Decisions).
  - Today: a promoter who publishes a night the sweep wrote (same name, day and hall) takes it
    over, and the gateway records it as created and verified (`routes/orgs.ts:889-913`). A verified
    row ranks above every claim that is not (`user_may_edit`, migration 29).
  - Do: the writer already says `adopted` or `created` (`neo4j_writer.py:770`); the pusher's answer
    leaves it out (`services/pusher/agent/api.py:442-456`). Pass it on, and record an adopted night
    as `basis: "claimed"`, unverified. No migration. The promoter can still edit the night, as long
    as no other organisation holds a verified claim on it.
  - To settle when it is built: what shows before the claim is verified, the ticket link above all.
  - Tests: an adopted night gives an unverified claim, a new one a verified row; a verified claim
    of another organisation wins over it.
- [ ] A night whose ownership row failed can still be edited by its promoter. Today the night is
      published, the row is missing and the page shows a warning (`routes/orgs.ts:915-918`). From
      then on every edit is refused, and publishing again answers "already published". Do: when the
      night's `owner_id` is this promoter, publishing again answers "already yours" (`dedup.md`,
      OWN-03) and the gateway writes the missing row. Test: the insert fails once, the second
      publish repairs it.

## Decisions
- Owner, 2026-12-30: taking over a swept night waits as a claim, once a claim can be verified. This
  replaces "publishing creates and verifies in one go" of 2026-10-16 (`done/pro-account.md`) for
  those nights; a new night still does. Why: today the first to publish it owns it. Cost accepted:
  until the first step is built it stays so.
