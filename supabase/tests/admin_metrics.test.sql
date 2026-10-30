-- Behaviour check for 20261029000034_admin_metrics.sql: admin_ai and
-- admin_product count what the AI and Product tabs say they count, the
-- previous window sits beside the current one, admin turns stay out, the eval
-- runs come back latest-and-previous per suite, and nobody but the service
-- role can call them.
--
-- Run it (Docker, ~20s, touches nothing outside the container). The supabase
-- folder is mounted so the migrations are applied as written:
--
--   MSYS_NO_PATHCONV=1 docker run --rm -d --name laiive-mig-test \
--     -v "$PWD/supabase:/sb:ro" -e POSTGRES_PASSWORD=x postgres:16-alpine
--   docker exec -i laiive-mig-test psql -U postgres -v ON_ERROR_STOP=1 -q \
--     < supabase/tests/admin_metrics.test.sql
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
    moment text,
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
    latency_ms integer,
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

\echo '=== applying 33 and 34 ==='
\i /sb/migrations/20261028000033_admin_console.sql
\i /sb/migrations/20261029000034_admin_metrics.sql

\echo '=== seeding ==='
-- fan signed up 3 days ago, pro 40 days ago, owner 90, newbie 10.
insert into auth.users (id, email, created_at) values
  ('00000000-0000-0000-0000-000000000001', 'fan@x', now() - interval '3 days'),
  ('00000000-0000-0000-0000-000000000002', 'pro@x', now() - interval '40 days'),
  ('00000000-0000-0000-0000-000000000003', 'owner@x', now() - interval '90 days'),
  ('00000000-0000-0000-0000-000000000004', 'new@x', now() - interval '10 days');
insert into public.user_roles (user_id, role) values
  ('00000000-0000-0000-0000-000000000001', 'user'),
  ('00000000-0000-0000-0000-000000000002', 'pro'),
  ('00000000-0000-0000-0000-000000000003', 'admin'),
  ('00000000-0000-0000-0000-000000000004', 'user');

-- fan: an empty turn, a hit ten minutes later (one session, reformulated,
-- found on turn 2); a lone failed turn a day later (a second session that
-- ended on a failure); and a hit 40 days ago (the previous window).
-- newbie: one hit yesterday, nine days after signing up.
insert into public.conversation_logs (request_id, user_id, user_role, route, status, duration_ms, payload, created_at) values
  ('r1', '00000000-0000-0000-0000-000000000001', 'user', '/api/chat/stream', 200, 1500,
   '{"messages":[{"role":"user","content":"jazz near me"}]}', now() - interval '1 day 2 hours'),
  ('r2', '00000000-0000-0000-0000-000000000001', 'user', '/api/chat/stream', 200, 2500,
   '{"messages":[{"role":"user","content":"jazz in Bergamo"}]}', now() - interval '1 day 1 hour 50 minutes'),
  ('r3', '00000000-0000-0000-0000-000000000001', 'user', '/api/chat/stream', 200, 900,
   '{"messages":[{"role":"user","content":"rock"}]}', now() - interval '1 hour'),
  ('r4', null, 'anon', '/api/chat/stream', 503, 20, '{"messages":[{"role":"user","content":"hi"}]}', now() - interval '2 hours'),
  ('r5', '00000000-0000-0000-0000-000000000002', 'pro', '/api/push/chat/stream', 200, 3000, null, now() - interval '5 hours'),
  ('r6', '00000000-0000-0000-0000-000000000003', 'admin', '/api/chat/stream', 200, 100,
   '{"messages":[{"role":"user","content":"test"}]}', now() - interval '3 hours'),
  ('r7', '00000000-0000-0000-0000-000000000004', 'user', '/api/chat/stream', 200, 2000,
   '{"messages":[{"role":"user","content":"techno tonight"}]}', now() - interval '1 day'),
  ('r8', '00000000-0000-0000-0000-000000000001', 'user', '/api/chat/stream', 200, 2000,
   '{"messages":[{"role":"user","content":"folk"}]}', now() - interval '40 days');
insert into public.eval_records (request_id, final_text, query_type, moment, row_count, latency_ms, errors, asked, created_at) values
  ('r1', 'Nothing found', 'event_search', 'first_query', 0, 900, null,
   '{"queries":[{"near_me":true,"genre":"jazz"}],"language":"en"}', now() - interval '1 day 2 hours'),
  ('r2', 'Two shows', 'event_search', 'refinement', 2, 1200, null,
   '{"queries":[{"city":"Bergamo","genre":"jazz"}],"language":"en"}', now() - interval '1 day 1 hour 50 minutes'),
  ('r3', 'Which rock?', 'event_search', 'ambiguous', 0, 800, '{"executor: timeout"}', null, now() - interval '1 hour'),
  ('r6', 'Nothing found', 'event_search', 'first_query', 0, 800, null, null, now() - interval '3 hours'),
  ('r7', 'One show', 'event_search', 'first_query', 1, 2000, null, null, now() - interval '1 day'),
  ('r8', 'One show', 'event_search', 'first_query', 1, 2000, null, null, now() - interval '40 days');
insert into public.turn_feedback (request_id, user_id, reason, rating) values
  ('r2', '00000000-0000-0000-0000-000000000001', null, 'up');
insert into public.saved_events (user_id, event_uid) values
  ('00000000-0000-0000-0000-000000000001', 'e1');
insert into public.push_records (request_id, user_id, kind, writer_verdict, entity_name, latency_ms, created_at) values
  ('p1', '00000000-0000-0000-0000-000000000002', 'create', 'created', 'Gig', 300, now() - interval '2 days'),
  ('p2', '00000000-0000-0000-0000-000000000002', 'create', 'duplicate', 'Gig again', 200, now() - interval '2 days'),
  ('p3', '00000000-0000-0000-0000-000000000002', 'edit', 'updated', 'Gig', 150, now() - interval '1 day'),
  ('p4', '00000000-0000-0000-0000-000000000002', 'create', 'created', 'Old gig', 300, now() - interval '45 days');
insert into public.eval_labels (request_id, verdict, failure_mode, created_at) values
  ('r1', 'wrong', 'location-and-distance', now() - interval '1 day'),
  ('r1', 'wrong', 'database-access', now() - interval '12 hours'),
  ('r3', 'right', null, now() - interval '1 day'),
  ('r7', 'skip', null, now() - interval '1 day');
insert into public.eval_runs (ran_at, suite, prompt_version, model, git_sha, passed, failed, xfailed, cases) values
  (now() - interval '8 days', 'classifier', 'v13', 'gpt-4o-mini', 'aaa', 2, 0, 0,
   '[{"id":"a","outcome":"passed","tags":[]},{"id":"b","outcome":"passed","tags":["multi_turn"]}]'),
  (now() - interval '1 day', 'classifier', 'v14', 'gpt-4o-mini', 'bbb', 1, 1, 0,
   '[{"id":"a","outcome":"failed","tags":[]},{"id":"b","outcome":"passed","tags":["multi_turn"]}]'),
  (now() - interval '1 day', 'answer_quality', 'v6', 'gpt-4o', 'bbb', 3, 0, 0,
   '[{"id":"x","outcome":"passed","tags":[]}]');
insert into public.daily_costs (day, project, cost_usd, tokens) values
  (current_date, 'prod-laiive-retriever', 0.42, 1000);

\echo '=== checks ==='
do $$
declare a jsonb := public.admin_ai(30);
        r jsonb;
begin
  r := a -> 'retriever';
  assert (r -> 'turns' ->> 'now')::int = 4 and (r -> 'turns' ->> 'prev')::int = 1,
    'event searches now and before, admin left out: ' || (r -> 'turns')::text;
  assert (r -> 'success' ->> 'now')::int = 2, 'two searches found something';
  assert (r -> 'empty' ->> 'now')::int = 1, 'one empty without an error';
  assert (r -> 'errored' ->> 'now')::int = 1, 'one errored turn';
  assert (r -> 'clarified' ->> 'now')::int = 1, 'one clarification';
  assert (r -> 'timeouts' ->> 'now')::int = 1, 'one timeout';
  assert r -> 'error_kinds' -> 0 ->> 'kind' = 'executor', 'error kind is the part before the colon';
  assert (r -> 'latency' ->> 'p50') is not null and (r -> 'latency' ->> 'p99') is not null, 'percentiles';
  assert (r -> 'latency_prev' ->> 'p50')::numeric = 2000, 'previous window latency';
  assert (r -> 'gateway_latency' ->> 'p50') is not null, 'gateway percentiles';
  assert (r -> 'http' -> 'requests' ->> 'now')::int = 6 and (r -> 'http' -> 'requests' ->> 'prev')::int = 1,
    'requests now and before: ' || (r -> 'http')::text;
  assert (r -> 'http' -> 'failed' ->> 'now')::int = 1 and (r -> 'http' -> 'server_errors' ->> 'now')::int = 1, 'the 503';
  assert (r -> 'labels' ->> 'right')::int = 1 and (r -> 'labels' ->> 'wrong')::int = 1,
    'latest verdict per turn, skips out: ' || (r -> 'labels')::text;
  assert r -> 'labels' -> 'by_mode' -> 0 ->> 'mode' = 'database-access', 'the latest label mode wins';
  assert jsonb_array_length(r -> 'by_day') >= 1, 'by day';

  assert (a -> 'publisher' -> 'creates' ->> 'now')::int = 2 and (a -> 'publisher' -> 'creates' ->> 'prev')::int = 1, 'creates';
  assert (a -> 'publisher' -> 'published' ->> 'now')::int = 1, 'one published';
  assert (a -> 'publisher' -> 'edits' ->> 'now')::int = 1 and (a -> 'publisher' -> 'edits_ok' ->> 'now')::int = 1, 'edits';
  assert exists (select 1 from jsonb_array_elements(a -> 'publisher' -> 'by_verdict') v
                  where v ->> 'verdict' = 'duplicate' and (v ->> 'n')::int = 1), 'the duplicate is counted';
  assert (a -> 'publisher' -> 'latency' ->> 'p50') is not null, 'writer latency';

  assert (a -> 'costs' ->> 'total')::numeric = 0.42 and (a -> 'costs' ->> 'tokens')::int = 1000, 'costs';
  assert a -> 'costs' -> 'by_project' -> 0 ->> 'project' = 'prod-laiive-retriever', 'cost by project';

  assert jsonb_array_length(a -> 'evals' -> 'latest') = 2, 'one latest run per suite';
  assert exists (select 1 from jsonb_array_elements(a -> 'evals' -> 'latest') x
                  where x ->> 'suite' = 'classifier' and (x ->> 'failed')::int = 1
                    and x ->> 'prompt_version' = 'v14' and jsonb_array_length(x -> 'cases') = 2),
    'the latest classifier run with its cases';
  assert jsonb_array_length(a -> 'evals' -> 'previous') = 1
     and a -> 'evals' -> 'previous' -> 0 -> 'cases' -> 0 ->> 'outcome' = 'passed',
    'the run before the latest, with its cases';
  assert jsonb_array_length(a -> 'evals' -> 'runs') = 3
     and (a -> 'evals' -> 'runs' -> 0) ? 'cases' = false, 'runs list without cases';
  raise notice 'PASS admin_ai';
end $$;

do $$
declare p jsonb := public.admin_product(30);
        c jsonb;
begin
  assert (p -> 'users' -> 'new' ->> 'now')::int = 2 and (p -> 'users' -> 'new' ->> 'prev')::int = 1,
    'sign-ups now and before, admin out: ' || (p -> 'users' -> 'new')::text;
  assert (p -> 'users' -> 'wau' ->> 'now')::int = 2, 'fan and newbie this week';
  assert (p -> 'users' -> 'mau' ->> 'now')::int = 2 and (p -> 'users' -> 'mau' ->> 'prev')::int = 1, 'mau now and before';
  assert (p -> 'users' -> 'dau_avg' ->> 'now')::numeric > 0, 'dau average';
  assert jsonb_array_length(p -> 'users' -> 'by_day') >= 1, 'users by day';
  assert (p -> 'users' -> 'activation' -> 'signups' ->> 'now')::int = 2, 'two sign-ups to activate';
  assert (p -> 'users' -> 'activation' -> 'activated' ->> 'now')::int = 1,
    'fan found something within a week, newbie did not: ' || (p -> 'users' -> 'activation')::text;
  assert jsonb_array_length(p -> 'users' -> 'cohorts') = 3, 'three sign-up weeks in 12 weeks';
  select x into c from jsonb_array_elements(p -> 'users' -> 'cohorts') x
   where (x ->> 'week')::date = date_trunc('week', now() - interval '10 days')::date;
  assert (c ->> 'size')::int = 1 and (c ->> 'size_d7')::int = 1 and (c ->> 'd7')::int = 0,
    'newbie came back after a week, not within one: ' || c::text;
  assert (c ->> 'size_d30')::int = 0 and (c ->> 'd30')::int = 0,
    'newbie is still inside 30 days, so the return on day 9 does not count yet: ' || c::text;

  assert (p -> 'sessions' -> 'sessions' ->> 'now')::int = 3 and (p -> 'sessions' -> 'sessions' ->> 'prev')::int = 1,
    'three signed-in sessions now, one before: ' || (p -> 'sessions')::text;
  assert (p -> 'sessions' -> 'with_success' ->> 'now')::int = 2, 'two sessions found something';
  assert (p -> 'sessions' -> 'abandoned' ->> 'now')::int = 1, 'one session ended on a failure';
  assert (p -> 'sessions' -> 'reformulated' ->> 'now')::int = 1, 'one session asked again after nothing';
  assert (p -> 'sessions' ->> 'turns_to_success_median')::numeric = 1.5, 'turns to the first hit';
  assert (p -> 'sessions' ->> 'clarifications_per_session')::numeric = 0.33, 'clarifications per session';

  assert (p -> 'discovery' -> 'searches' ->> 'now')::int = 4, 'searches';
  assert (p -> 'discovery' -> 'with_results' ->> 'now')::int = 2, 'with results';
  assert (p -> 'discovery' -> 'empty' ->> 'now')::int = 1, 'one search found nothing, the errored one is not empty';
  assert (p -> 'discovery' -> 'saved' ->> 'now')::int = 1 and (p -> 'discovery' -> 'thumbs' ->> 'now')::int = 1, 'saved and thumbs';
  assert exists (select 1 from jsonb_array_elements(p -> 'discovery' -> 'by_kind') k
                  where k ->> 'kind' = 'near me' and (k ->> 'searches')::int = 1 and (k ->> 'empty')::int = 1),
    'near me asks, and how many came back empty';
  assert exists (select 1 from jsonb_array_elements(p -> 'discovery' -> 'by_kind') k
                  where k ->> 'kind' = 'other' and (k ->> 'searches')::int = 2), 'asks with nothing recorded are other';
  assert (p -> 'latency' ->> 'p95') is not null, 'gateway latency';
  assert (p -> 'errors' -> 'failed' ->> 'now')::int = 1 and p -> 'errors' -> 'by_route' -> 0 ->> 'status' = '503', 'api errors';

  assert (p -> 'publishers' ->> 'pros')::int = 1, 'one pro';
  assert (p -> 'publishers' -> 'new_pros' ->> 'now')::int = 1, 'the pro seat is new';
  assert (p -> 'publishers' -> 'active' ->> 'now')::int = 1 and (p -> 'publishers' ->> 'returning')::int = 0, 'active, not returning';
  assert (p -> 'publishers' -> 'submissions' ->> 'now')::int = 1, 'one pro chat session';
  assert (p -> 'publishers' -> 'publishes' ->> 'now')::int = 2 and (p -> 'publishers' -> 'published' ->> 'now')::int = 1,
    'two tries, one published';
  raise notice 'PASS admin_product';
end $$;

do $$
begin
  set local role authenticated;
  begin
    perform public.admin_ai(7);
    assert false, 'authenticated must not call admin_ai';
  exception when insufficient_privilege then null;
  end;
  begin
    perform public.admin_product(7);
    assert false, 'authenticated must not call admin_product';
  exception when insufficient_privilege then null;
  end;
  reset role;
  raise notice 'PASS grants';
end $$;
