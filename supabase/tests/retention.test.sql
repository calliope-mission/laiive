-- Behaviour check for 20270101000041_retention_one_year.sql: each nightly job
-- is run as scheduled, over rows of every age, and leaves what the privacy page
-- says is kept.
--
-- Run it (Docker, touches nothing outside the container), from the repo root:
--
--   MSYS_NO_PATHCONV=1 docker run --rm -d --name laiive-mig-test \
--     -v "$PWD/supabase:/sb:ro" -e POSTGRES_PASSWORD=x postgres:16-alpine
--   docker exec -i laiive-mig-test psql -U postgres -v ON_ERROR_STOP=1 -q \
--     < supabase/tests/retention.test.sql
--   docker rm -f laiive-mig-test
--
-- Every check is an assert; a failure aborts under ON_ERROR_STOP=1.

\set ON_ERROR_STOP on
create schema cron;
create table cron.jobs (name text primary key, schedule text, command text);
create function cron.schedule(job text, sched text, command text) returns bigint
language sql as $$
  insert into cron.jobs values (job, sched, command)
  on conflict (name) do update set schedule = excluded.schedule, command = excluded.command;
  select 1::bigint;
$$;

-- The columns the jobs read.
create table public.conversation_logs (request_id text, created_at timestamptz);
create table public.eval_records (request_id text, created_at timestamptz);
create table public.turn_feedback (request_id text, rating text, created_at timestamptz);
create table public.eval_labels (request_id text, created_at timestamptz);
create table public.push_records (request_id text, writer_verdict text, created_at timestamptz);
create table public.organization_invitations (email text, expires_at timestamptz, accepted_at timestamptz);

\echo '=== applying 20270101000041_retention_one_year.sql ==='
\i /sb/migrations/20270101000041_retention_one_year.sql

-- One turn per name: its age in days, and what marks it.
create temp table turn (name text, age integer, feedback text, label_age integer);
insert into turn values
  ('new', 89, null, null),
  ('plain', 91, null, null),
  ('up', 91, 'up', null),
  ('down', 91, 'down', null),
  ('labeled', 91, null, 91),
  ('down-old', 367, 'down', null),
  ('labeled-late', 367, null, 290);
insert into public.conversation_logs select name, now() - make_interval(days => age) from turn;
insert into public.eval_records select name, now() - make_interval(days => age) from turn;
insert into public.turn_feedback
  select name, feedback, now() - make_interval(days => age) from turn where feedback is not null;
insert into public.eval_labels
  select name, now() - make_interval(days => label_age) from turn where label_age is not null;
insert into public.eval_labels values ('never-logged', now() - interval '10 days');
insert into public.push_records values
  ('clean', 'created', now() - interval '91 days'),
  ('clean-new', 'updated', now() - interval '89 days'),
  ('refused', 'duplicate', now() - interval '91 days'),
  ('refused-old', 'error', now() - interval '367 days');
insert into public.organization_invitations values
  ('open', now() + interval '14 days', null),
  ('ended', now() - interval '89 days', null),
  ('ended-old', now() - interval '91 days', null),
  ('joined', now() - interval '400 days', now() - interval '410 days');

-- Every job, in the order of the night.
do $$
declare job record;
begin
  for job in select command from cron.jobs order by split_part(schedule, ' ', 2)::int, split_part(schedule, ' ', 1)::int
  loop
    execute job.command;
  end loop;
end $$;

create function pg_temp.kept(tbl text) returns text language plpgsql as $$
declare names text;
begin
  execute format('select string_agg(request_id, '' '' order by request_id) from public.%I', tbl) into names;
  return names;
end $$;

do $$
begin
  assert (select count(*) from cron.jobs) = 6, 'six jobs';
  assert pg_temp.kept('conversation_logs') = 'down labeled new', pg_temp.kept('conversation_logs');
  assert pg_temp.kept('eval_records') = 'down labeled new', pg_temp.kept('eval_records');
  assert pg_temp.kept('turn_feedback') = 'down up', pg_temp.kept('turn_feedback');
  assert pg_temp.kept('eval_labels') = 'labeled never-logged', pg_temp.kept('eval_labels');
  assert pg_temp.kept('push_records') = 'clean-new refused', pg_temp.kept('push_records');
  assert (select string_agg(email, ' ' order by email) from public.organization_invitations)
    = 'ended joined open', 'invitations';
  raise notice 'PASS retention';
end $$;
