-- Who may change a seat, who may leave, and how a stranger asks in.
--
-- Three gaps the pro screens kept running into, all around
-- organization_members:
--
--  1. A seat's role could never change and nobody could leave. 20260905000023
--     granted `relation` and nothing else, so the founder stayed the only
--     owner for ever and a booker who moved on kept their seat. Owners now set
--     roles, anybody may delete their own seat, and one trigger keeps every
--     organization with at least one owner -- the one rule a policy cannot
--     express, because a row-level rule sees one row at a time.
--
--  2. Nothing let a newcomer ask to join. Invitations go one way (an admin
--     makes a link); somebody who signs up and types the name of a venue that
--     is already on laiive had no door but founding a duplicate. A join request
--     is the invitation in the other direction: the newcomer files it, an owner
--     or admin accepts or declines it through the gateway, and accepting seats
--     them exactly as an invitation would (same insert, same pro grant).
--
--  3. Eight foreign keys to auth.users carried no `on delete`, so deleting any
--     account that had founded, invited, claimed or edited anything failed on
--     the first of them. They become `on delete set null`: the row is a record
--     of what happened, and "by somebody who has since left" is still a record.
--
-- Also here, because it is one clause in the function it changes: a pending
-- claim yields to another organization's verified one. 20260827000022 let a
-- pending claim edit so that review latency never blocks an uncontested
-- promoter; that still holds. What it must not do is let a second organization
-- edit a venue the first has already been verified for.
--
-- Recovery, when no owner of an organization can sign in any more: the
-- newcomer files a join request and a platform admin accepts it with
-- role = 'owner' through the gateway; the request row is the audit. Only when
-- nobody can sign in at all, by hand as postgres (the trigger lets it through):
--
--   insert into public.organization_members (org_id, user_id, role)
--   values ('<org>', '<user>', 'owner')
--   on conflict (org_id, user_id) do update set role = 'owner';
--
-- Numbering: 27 is push_records, 28 is profiles_french. This is 29, and its
-- date prefix sorts after every applied migration.


-- ---------------------------------------------------------------------------
-- 1 - the owner question
-- ---------------------------------------------------------------------------

-- is_org_admin answers "owner or admin"; role changes need the narrower one.
-- Same shape as its siblings in 20260819000011: a definer, so a policy on
-- organization_members can ask about organization_members without recursing.
create function public.is_org_owner(org uuid, uid uuid)
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select exists (
    select 1 from public.organization_members m
    where m.org_id = org and m.user_id = uid and m.role = 'owner'
  );
$$;

revoke execute on function public.is_org_owner(uuid, uuid) from public, anon;
grant execute on function public.is_org_owner(uuid, uuid) to authenticated;


-- ---------------------------------------------------------------------------
-- 2 - owners set roles, anybody leaves
-- ---------------------------------------------------------------------------

-- Column privileges accumulate (20260908000025:79), so this adds `role` beside
-- the `relation` that 20260905000023 granted. The grant is table-wide, which
-- means "members describe their own seat" now reaches `role` too; the trigger
-- in section 3 is what refuses a role change from anyone but an owner. The
-- policy and the grant alone would let a member promote themselves.
grant update (role) on public.organization_members to authenticated;

create policy "owners set roles"
on public.organization_members for update
using (public.is_org_owner(org_id, auth.uid()))
with check (public.is_org_owner(org_id, auth.uid()));

-- "admins remove members" (20260819000011) stays. This is the other half:
-- your own seat is yours to give up.
create policy "members leave"
on public.organization_members for delete
using (user_id = auth.uid());


-- ---------------------------------------------------------------------------
-- 3 - every organization keeps an owner
-- ---------------------------------------------------------------------------

-- A policy decides one row at a time and cannot say "unless this is the last
-- owner", so the invariant lives in a trigger. It also carries the two
-- refusals the OR-ed policies above cannot express: only an owner changes a
-- role, and only an owner removes an owner (an admin seat could otherwise
-- clear the owner's seat and take the organization).
--
-- End users only. auth.role() is 'authenticated' for a PostgREST call under a
-- user's JWT (the frontend's direct writes, and rpcAsUser), 'service_role' for
-- the gateway, and null for migrations, the dashboard and the auth admin's
-- delete cascade. Everything that is not 'authenticated' passes: those are
-- the recovery paths, and the invariant must never stop an account from being
-- deleted.
create function public.guard_member_seat()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
    if auth.role() is distinct from 'authenticated' then
        if tg_op = 'DELETE' then
            return old;
        end if;
        return new;
    end if;

    if tg_op = 'UPDATE'
       and new.role is distinct from old.role
       and not public.is_org_owner(old.org_id, auth.uid()) then
        raise exception 'only an owner may change a seat''s role'
        using errcode = '42501';
    end if;

    if tg_op = 'DELETE'
       and old.role = 'owner'
       and old.user_id <> auth.uid()
       and not public.is_org_owner(old.org_id, auth.uid()) then
        raise exception 'only an owner may remove an owner'
        using errcode = '42501';
    end if;

    if old.role = 'owner'
       and (tg_op = 'DELETE' or new.role <> 'owner')
       and not exists (
           select 1 from public.organization_members m
           where m.org_id = old.org_id
             and m.role = 'owner'
             and m.user_id <> old.user_id
       ) then
        raise exception 'an organization keeps at least one owner'
        using errcode = '23514';
    end if;

    if tg_op = 'DELETE' then
        return old;
    end if;
    return new;
end;
$$;

create trigger guard_member_seat
before update or delete on public.organization_members
for each row execute function public.guard_member_seat();

-- Reachable only as a trigger, like grant_pro_on_org_membership.
revoke execute on function public.guard_member_seat() from authenticated, anon, public;


-- ---------------------------------------------------------------------------
-- 4 - join requests
-- ---------------------------------------------------------------------------

create table public.organization_join_requests (
    id uuid primary key default gen_random_uuid(),
    org_id uuid not null references public.organizations (id) on delete cascade,
    user_id uuid not null references auth.users (id) on delete cascade,
    -- A line to the people deciding, shown nowhere else.
    message text check (length(message) <= 500),
    status text not null default 'pending'
    check (status in ('pending', 'accepted', 'declined')),
    created_at timestamptz not null default now(),
    decided_by uuid references auth.users (id) on delete set null,
    decided_at timestamptz
);

-- One open request per person per organization. Decided ones stay as history,
-- which is also the audit of who let whom in.
create unique index organization_join_requests_pending_idx
on public.organization_join_requests (org_id, user_id)
where status = 'pending';

create index organization_join_requests_org_idx
on public.organization_join_requests (org_id);

alter table public.organization_join_requests enable row level security;

-- The requester sees their own; the organization's owners and admins see
-- theirs. No write policy: the gateway files, accepts and declines under the
-- service role, re-checking the caller's seat each time, as it does for
-- invitations (20260908000026).
create policy "requesters and admins read join requests"
on public.organization_join_requests for select
using (user_id = auth.uid() or public.is_org_admin(org_id, auth.uid()));

-- The roster shows who is asking by name, not by uuid: a requester's profile
-- becomes readable to whoever can decide on it. A definer, for the reason
-- 20260908000025 gives -- true on its own terms, not through another table's
-- policy.
create function public.awaits_decision_by(requester uuid, uid uuid)
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select exists (
    select 1
    from public.organization_join_requests r
    inner join public.organization_members m on r.org_id = m.org_id
    where r.user_id = requester
      and r.status = 'pending'
      and m.user_id = uid
      and m.role in ('owner', 'admin')
  );
$$;

revoke execute on function public.awaits_decision_by(uuid, uuid) from public, anon;
grant execute on function public.awaits_decision_by(uuid, uuid) to authenticated;

create policy "deciders read pending requesters' profiles"
on public.profiles for select
using (public.awaits_decision_by(id, auth.uid()));


-- ---------------------------------------------------------------------------
-- 5 - a pending claim yields to a verified one
-- ---------------------------------------------------------------------------

-- Same signature as 20260827000022, so `or replace` keeps its grants. The one
-- new clause: a row counts when it is verified, or when no OTHER organization
-- holds a verified live claim on the same entity. An uncontested pending claim
-- still edits at once; a contested one waits for review.
create or replace function public.user_may_edit(
    p_entity_type text,
    p_entity_uid text,
    p_uid uuid
)
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select exists (
    select 1
    from public.entity_ownership o
    inner join public.organization_members m on o.org_id = m.org_id
    where
      o.entity_type = p_entity_type
      and o.entity_uid = p_entity_uid
      and o.status = 'active'
      and m.user_id = p_uid
      and (
        o.verified
        or not exists (
          select 1
          from public.entity_ownership v
          where
            v.entity_type = o.entity_type
            and v.entity_uid = o.entity_uid
            and v.status = 'active'
            and v.verified
            and v.org_id <> o.org_id
        )
      )
  );
$$;


-- ---------------------------------------------------------------------------
-- 6 - an account can be deleted
-- ---------------------------------------------------------------------------

-- The constraint names are the ones Postgres gave the inline references:
-- <table>_<column>_fkey. `set null`, never cascade: an organization outlives
-- its founder, an invitation its sender, a claim its claimant, and the edit
-- audit its editor (22's own argument for entity_edits.org_id).

alter table public.organizations
alter column created_by drop not null;

alter table public.organizations
drop constraint organizations_created_by_fkey;

alter table public.organizations
add constraint organizations_created_by_fkey
foreign key (created_by) references auth.users (id) on delete set null;

alter table public.organization_invitations
alter column invited_by drop not null;

alter table public.organization_invitations
drop constraint organization_invitations_invited_by_fkey;

alter table public.organization_invitations
add constraint organization_invitations_invited_by_fkey
foreign key (invited_by) references auth.users (id) on delete set null;

alter table public.organization_invitations
drop constraint organization_invitations_accepted_by_fkey;

alter table public.organization_invitations
add constraint organization_invitations_accepted_by_fkey
foreign key (accepted_by) references auth.users (id) on delete set null;

alter table public.entity_ownership
drop constraint entity_ownership_claimed_by_fkey;

alter table public.entity_ownership
add constraint entity_ownership_claimed_by_fkey
foreign key (claimed_by) references auth.users (id) on delete set null;

alter table public.entity_ownership
drop constraint entity_ownership_reviewed_by_fkey;

alter table public.entity_ownership
add constraint entity_ownership_reviewed_by_fkey
foreign key (reviewed_by) references auth.users (id) on delete set null;

alter table public.entity_ownership
drop constraint entity_ownership_revoked_by_fkey;

alter table public.entity_ownership
add constraint entity_ownership_revoked_by_fkey
foreign key (revoked_by) references auth.users (id) on delete set null;

alter table public.entity_edits
drop constraint entity_edits_user_id_fkey;

alter table public.entity_edits
add constraint entity_edits_user_id_fkey
foreign key (user_id) references auth.users (id) on delete set null;

alter table public.user_roles
drop constraint user_roles_granted_by_fkey;

alter table public.user_roles
add constraint user_roles_granted_by_fkey
foreign key (granted_by) references auth.users (id) on delete set null;
