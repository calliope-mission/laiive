-- Behaviour check for 20261028000033_admin_console.sql: the three console
-- functions count what the tabs say they count, admin turns stay out, a label
-- takes a turn out of the homework queue, and nobody but the service role can
-- call them.
--
-- Run it (Docker, ~20s, touches nothing outside the container). The supabase
-- folder is mounted so the migration is applied as written, not as a copy:
--
--   MSYS_NO_PATHCONV=1 docker run --rm -d --name laiive-mig-test \
--     -v "$PWD/supabase:/sb:ro" -e POSTGRES_PASSWORD=x postgres:16-alpine
--   docker exec -i laiive-mig-test psql -U postgres -v ON_ERROR_STOP=1 -q \
--     < supabase/tests/admin_console.test.sql
--   docker rm -f laiive-mig-test
--
-- Every check is an assert; a failure aborts under ON_ERROR_STOP=1.

\set ON_ERROR_STOP on
\echo '=== stubbing the Supabase surface ==='
create schema auth;
create table auth.users (
    id uuid primary key,
    email text,
    created_at timestamptz not null default now()
);

do $$
begin
  execute 'create role anon';
  execute 'create role authenticated';
  execute 'create role service_role';
exception when duplicate_object then null;
end $$;

create schema cron;
create table cron.jobs (name text primary key, schedule text, command text);
create function cron.schedule(job text, sched text, command text) returns bigint
language sql as $$
  insert into cron.jobs values (job, sched, command)
  on conflict (name) do update set schedule = excluded.schedule, command = excluded.command;
  select 1::bigint;
$$;

-- The columns the functions read, as the earlier migrations left them.
create type public.app_role as enum ('user', 'pro', 'admin');
create table public.user_roles (
    user_id uuid primary key references auth.users (id),
    role public.app_role not null default 'user',
    updated_at timestamptz not null default now()
);
create table public.conversation_logs (
    id bigint generated always as identity primary key,
    request_id text not null,
    user_id uuid,
    user_role text not null,
    route text not null,
    status integer,
    duration_ms integer,
    payload jsonb,
    created_at timestamptz not null default now()
);
create table public.eval_records (
    id bigint generated always as identity primary key,
    request_id text not null,
    final_text text,
    query_type text,
    row_count integer,
    latency_ms integer,
    errors text [],
    created_at timestamptz not null default now()
);
create table public.turn_feedback (
    id bigint generated always as identity primary key,
    request_id text not null,
    user_id uuid,
    reason text,
    rating text not null default 'down',
    created_at timestamptz not null default now()
);
create table public.push_records (
    id bigint generated always as identity primary key,
    request_id text not null,
    user_id uuid,
    kind text not null,
    writer_verdict text not null,
    entity_name text,
    message text,
    created_at timestamptz not null default now()
);
create table public.search_reports (
    id uuid primary key default gen_random_uuid(),
    city text not null,
    status text not null,
    kind text not null default 'sweep',
    stats jsonb not null default '{}'::jsonb,
    error text,
    created_at timestamptz not null default now()
);
create table public.organizations (id uuid primary key, display_name text not null);
create table public.organization_members (org_id uuid, user_id uuid);
create table public.saved_events (
    user_id uuid, event_uid text, saved_at timestamptz not null default now()
);

\echo '=== applying 20261028000033_admin_console.sql ==='
\i /sb/migrations/20261028000033_admin_console.sql

\echo '=== seeding ==='
insert into auth.users (id, email, created_at) values
  ('00000000-0000-0000-0000-000000000001', 'fan@x', now() - interval '3 days'),
  ('00000000-0000-0000-0000-000000000002', 'pro@x', now() - interval '40 days'),
  ('00000000-0000-0000-0000-000000000003', 'owner@x', now() - interval '90 days');
insert into public.user_roles (user_id, role) values
  ('00000000-0000-0000-0000-000000000001', 'user'),
  ('00000000-0000-0000-0000-000000000002', 'pro'),
  ('00000000-0000-0000-0000-000000000003', 'admin');
insert into public.organizations values ('10000000-0000-0000-0000-000000000001', 'Bar X');
insert into public.organization_members values
  ('10000000-0000-0000-0000-000000000001', '00000000-0000-0000-0000-000000000002');

-- fan: two turns 10 minutes apart, then one two hours later (two sessions).
insert into public.conversation_logs (request_id, user_id, user_role, route, status, payload, created_at) values
  ('r1', '00000000-0000-0000-0000-000000000001', 'user', '/api/chat/stream', 200,
   '{"messages":[{"role":"user","content":"jazz in Bergamo"}]}', now() - interval '1 day 2 hours'),
  ('r2', '00000000-0000-0000-0000-000000000001', 'user', '/api/chat/stream', 200,
   '{"messages":[{"role":"user","content":"jazz in Bergamo"},{"role":"assistant","content":"none"},{"role":"user","content":"and Foo?"}]}',
   now() - interval '1 day 1 hour 50 minutes'),
  ('r3', '00000000-0000-0000-0000-000000000001', 'user', '/api/chat/stream', 200,
   '{"messages":[{"role":"user","content":"rock tonight"}],"location":{"city":"Girona"}}', now() - interval '1 hour'),
  ('r4', null, 'anon', '/api/chat/stream', 503, '{"messages":[{"role":"user","content":"hi"}]}', now() - interval '2 hours'),
  ('r5', '00000000-0000-0000-0000-000000000002', 'pro', '/api/push/chat/stream', 200, null, now() - interval '5 hours'),
  ('r6', '00000000-0000-0000-0000-000000000003', 'admin', '/api/chat/stream', 200,
   '{"messages":[{"role":"user","content":"test"}]}', now() - interval '3 hours');
insert into public.eval_records (request_id, final_text, query_type, row_count, latency_ms, errors, asked) values
  ('r1', 'Nothing found', 'event_search', 0, 900, null,
   '{"queries":[{"city":"Bergamo","genre":"jazz"}],"language":"en"}'),
  ('r2', 'Nothing found', 'event_search', 0, 1200, '{"executor: timeout"}',
   '{"queries":[{"city":"Bergamo","artist":"Foo"}],"language":"en"}'),
  ('r3', 'Two shows', 'event_search', 2, 3000, null, null),
  ('r6', 'Nothing found', 'event_search', 0, 800, null, '{"queries":[{"city":"Testville"}]}');
insert into public.turn_feedback (request_id, user_id, reason, rating) values
  ('r1', '00000000-0000-0000-0000-000000000001', null, 'down'),
  ('r1', '00000000-0000-0000-0000-000000000001', 'there is jazz there', 'down'),
  ('r3', '00000000-0000-0000-0000-000000000001', null, 'up');
insert into public.push_records (request_id, user_id, kind, writer_verdict, entity_name, message) values
  ('p1', '00000000-0000-0000-0000-000000000002', 'create', 'created', 'Gig', null),
  ('p2', '00000000-0000-0000-0000-000000000002', 'create', 'invalid', 'Gig 2', 'no venue');
insert into public.search_reports (city, status, stats, error) values
  ('Bergamo', 'failed', '{"tavily_credits": 12}', 'worker died'),
  ('Girona', 'dry_run', '{"tavily_credits": 8}', null);
insert into public.daily_costs (day, project, cost_usd) values
  (current_date, 'prod-laiive-retriever', 0.42);

\echo '=== checks ==='
do $$
declare u jsonb := public.admin_usage(30);
begin
  assert (u -> 'interactions' ->> 'chat_turns')::int = 4, 'chat turns, admin left out: ' || (u -> 'interactions' ->> 'chat_turns');
  assert (u -> 'interactions' ->> 'anon_turns')::int = 1, 'anon turns';
  assert (u -> 'interactions' ->> 'pro_chat_turns')::int = 1, 'pro chat turns';
  assert (u -> 'interactions' ->> 'thumbs_down')::int = 1, 'a down and its reason are one thumb';
  assert (u -> 'interactions' ->> 'thumbs_up')::int = 1, 'thumbs up';
  assert (u -> 'users' ->> 'total')::int = 3, 'users total';
  assert (u -> 'users' -> 'by_role' ->> 'pro')::int = 1, 'one pro';
  assert (u -> 'users' ->> 'new_in_window')::int = 1, 'one sign-up in 30 days';
  assert (u -> 'time_spent' ->> 'sessions')::int = 3, 'fan has two sessions, pro one: ' || (u -> 'time_spent')::text;
  assert u -> 'pros' -> 0 ->> 'orgs' = 'Bar X', 'pro shows its org';
  assert (u -> 'pros' -> 0 ->> 'published')::int = 1, 'pro published one';
  assert (u -> 'publishers' -> 0 ->> 'refused')::int = 1, 'one refused publish';
  assert u -> 'locations' -> 0 ->> 'city' = 'Bergamo', 'Bergamo leads';
  assert (u -> 'locations' -> 0 ->> 'empty')::int = 2, 'both Bergamo asks were empty';
  assert exists (select 1 from jsonb_array_elements(u -> 'locations') l where l ->> 'city' = 'Girona'),
    'shared-location city counts when asked has none';
  assert not exists (select 1 from jsonb_array_elements(u -> 'locations') l where l ->> 'city' = 'Testville'),
    'admin asks stay out';
  assert exists (select 1 from jsonb_array_elements(u -> 'missed') m
                  where m ->> 'kind' = 'artist' and m ->> 'value' = 'Foo'), 'missed artist';
  assert (u -> 'funnel' ->> 'publishers')::int = 1, 'one publisher';
  assert (u ->> 'tavily_month')::numeric = 20, 'tavily credits this month';
  assert (u -> 'costs' ->> 'month')::numeric = 0.42, 'cost this month';
  raise notice 'PASS admin_usage';
end $$;

do $$
declare p jsonb := public.admin_problems(7);
begin
  assert (p ->> 'http_5xx_24h')::int = 1, '5xx in a day';
  assert jsonb_array_length(p -> 'errors') = 1, 'one turn with errors';
  assert p -> 'errors' -> 0 ->> 'question' = 'and Foo?', 'question is the last user message';
  assert p -> 'downs' -> 0 ->> 'reason' = 'there is jazz there', 'reason carried';
  assert (p -> 'downs' -> 0 ->> 'labeled')::boolean = false, 'not labeled yet';
  assert (p -> 'empty' ->> 'empty')::int = 2 and (p -> 'empty' ->> 'searches')::int = 3, 'empty rate';
  assert jsonb_array_length(p -> 'publishes_failed') = 1, 'one failed publish';
  assert jsonb_array_length(p -> 'sweeps_failed') = 1, 'one failed sweep';
  raise notice 'PASS admin_problems';
end $$;

do $$
declare h jsonb := public.admin_homework(20);
begin
  assert (h -> 'counts' ->> 'to_label')::int = 2, 'the down and the error turn: ' || (h -> 'counts')::text;
  assert h -> 'queue' -> 0 ->> 'request_id' = 'r1', 'downs come first';
  assert h -> 'queue' -> 1 ->> 'kind' = 'error', 'then the error turn';
  assert (h -> 'counts' ->> 'sweeps_waiting')::int = 1, 'one sweep waiting';
  insert into public.eval_labels (request_id, verdict, failure_mode)
  values ('r1', 'wrong', 'database-access');
  h := public.admin_homework(20);
  assert (h -> 'counts' ->> 'to_label')::int = 1, 'a label takes the turn out';
  assert (public.admin_problems(7) -> 'downs' -> 0 ->> 'labeled')::boolean, 'problems sees the label';
  raise notice 'PASS admin_homework';
end $$;

do $$
begin
  assert (select command from cron.jobs where name = 'retention-eval-records') like '%eval_labels%',
    'retention keeps labeled turns';
  set local role authenticated;
  begin
    perform public.admin_usage(7);
    assert false, 'authenticated must not call admin_usage';
  exception when insufficient_privilege then null;
  end;
  reset role;
  raise notice 'PASS grants and retention';
end $$;
