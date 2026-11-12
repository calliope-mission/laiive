-- Behaviour check for 20261110000038_experiment_runs.sql: the experiments in
-- the window come back oldest first with their suite rows, without cases, and
-- with the time and cost added up from them; one experiment comes back with
-- its cases; a second post of a run is skipped, an unknown kind or parent is
-- refused, and only the service role can read.
--
-- Run it (Docker, ~20s, touches nothing outside the container):
--
--   MSYS_NO_PATHCONV=1 docker run --rm -d --name laiive-mig-test \
--     -v "$PWD/supabase:/sb:ro" -e POSTGRES_PASSWORD=x postgres:16-alpine
--   docker exec -i laiive-mig-test psql -U postgres -v ON_ERROR_STOP=1 -q \
--     < supabase/tests/experiment_runs.test.sql
--   docker rm -f laiive-mig-test
--
-- Every check is an assert; a failure aborts under ON_ERROR_STOP=1.

\set ON_ERROR_STOP on
do $$
begin
  execute 'create role anon';
  execute 'create role authenticated';
  execute 'create role service_role';
exception when duplicate_object then null;
end $$;

-- eval_runs as migration 34 left it (its functions need the whole surface).
create table public.eval_runs (
    id bigint generated always as identity primary key,
    ran_at timestamptz not null default now(),
    suite text not null,
    prompt_version text,
    model text,
    git_sha text,
    passed integer not null default 0,
    failed integer not null default 0,
    xfailed integer not null default 0,
    skipped integer not null default 0,
    cases jsonb not null default '[]'::jsonb,
    duration_ms integer
);
alter table public.eval_runs enable row level security;

\i /sb/migrations/20261107000035_model_bench_runs.sql
\i /sb/migrations/20261110000038_experiment_runs.sql
\i /sb/migrations/20261110000039_drop_admin_model_bench.sql

do $$
begin
  assert to_regprocedure('public.admin_model_bench(integer)') is null,
    'admin_model_bench is dropped: admin_experiments carries the bench runs';
end $$;

insert into public.experiment_runs
  (id, started_at, kind, label, setup_hash, manifest, git_sha, dirty, backfilled)
values
  ('20261101T100000Z', now() - interval '9 days', 'eval', null, 'h1',
   '{"git_sha": "aaa"}', 'aaa', null, true),
  ('20261109T065908Z', now() - interval '1 day', 'eval', 'smoke', 'h2',
   '{"git_sha": "bbb", "roles": {"composer": {"model": "m"}}}', 'bbb', false, false),
  ('20261110T090000Z', now() - interval '2 hours', 'bench', null, 'h3', '{}', 'ccc', false, false),
  ('20260901T100000Z', now() - interval '40 days', 'eval', null, 'h0', '{}', 'zzz', null, true);

-- The poster's re-post: on conflict do nothing (PostgREST's ignore-duplicates).
insert into public.experiment_runs (id, started_at, kind, setup_hash, manifest)
values ('20261109T065908Z', now(), 'eval', 'other', '{}')
on conflict (id) do nothing;

insert into public.eval_runs (ran_at, suite, passed, cases, experiment_id) values
  -- After E4, traced: two cases, one with a model that has no price.
  (now() - interval '1 day', 'turns', 2,
   '[{"id": "a", "outcome": "passed", "ms": 500, "calls": 3, "usd": 0.001, "uncosted_calls": 1},
     {"id": "b", "outcome": "passed", "ms": 300, "calls": 1, "usd": 0.0002}]',
   '20261109T065908Z'),
  -- Before E4: outcomes only.
  (now() - interval '1 day', 'classifier', 1, '[{"id": "x", "outcome": "passed"}]',
   '20261109T065908Z'),
  -- After E4, untraced: time only.
  (now() - interval '1 day', 'clarifier', 1, '[{"id": "y", "outcome": "passed", "ms": 200}]',
   '20261109T065908Z'),
  (now() - interval '9 days', 'turns', 1, '[{"id": "a", "outcome": "passed"}]',
   '20261101T100000Z'),
  -- Not yet backfilled: in no experiment.
  (now() - interval '3 days', 'turns', 1, '[]', null);

insert into public.model_bench_runs (ran_at, bench, role, model, repeat, passed, experiment_id) values
  (now() - interval '3 hours', 'b2', 'composer', 'v/a', 1, 16, null),
  (now() - interval '2 hours', 'b3', 'composer', 'v/b', 1, 17, '20261110T090000Z'),
  (now() - interval '40 days', 'b1', 'classifier', 'v/c', 1, 100, null);

do $$
declare
  r jsonb;
  e jsonb;
  one jsonb;
begin
  begin
    insert into public.experiment_runs (id, started_at, kind, setup_hash, manifest)
    values ('20261110T000000Z', now(), 'judge', 'h', '{}');
    assert false, 'a kind outside eval and bench must be refused';
  exception when check_violation then null;
  end;
  begin
    insert into public.eval_runs (suite, experiment_id) values ('turns', 'no-such-run');
    assert false, 'a suite row whose experiment was never posted must be refused';
  exception when foreign_key_violation then null;
  end;
  assert (select label from public.experiment_runs where id = '20261109T065908Z') = 'smoke',
    'the re-post kept the stored run';

  r := public.admin_experiments(30);
  assert (r ->> 'window_days')::int = 30, 'window echoed';
  assert jsonb_array_length(r -> 'experiments') = 3, 'the 40-day-old run is outside 30 days';
  assert r -> 'experiments' -> 0 ->> 'id' = '20261101T100000Z', 'oldest first';
  assert (r -> 'experiments' -> 0 ->> 'backfilled')::boolean, 'backfilled kept';
  assert r -> 'experiments' -> 0 ->> 'dirty' is null, 'a rebuilt dirty flag stays null';

  e := r -> 'experiments' -> 1;
  assert e ->> 'label' = 'smoke' and e ->> 'setup_hash' = 'h2', 'label and hash';
  assert e -> 'manifest' -> 'roles' -> 'composer' ->> 'model' = 'm', 'the manifest comes back';
  assert jsonb_array_length(e -> 'suites') = 3, 'its three suites, not the unlinked row';
  assert e -> 'suites' -> 0 ->> 'suite' = 'clarifier', 'suites by name';
  assert not (e -> 'suites' -> 0 ? 'cases'), 'no cases in the list';
  assert not (e -> 'suites' -> 0 ? 'id') and not (e -> 'suites' -> 0 ? 'experiment_id'),
    'no identity, no parent key';

  -- turns: two traced cases.
  assert (e -> 'suites' -> 2 ->> 'passed')::int = 2, 'the row''s own counts';
  assert (e -> 'suites' -> 2 ->> 'ms')::int = 800, 'ms added up';
  assert (e -> 'suites' -> 2 ->> 'calls')::int = 4, 'calls added up';
  assert (e -> 'suites' -> 2 ->> 'uncosted_calls')::int = 1, 'uncosted calls added up';
  assert (e -> 'suites' -> 2 ->> 'usd')::numeric = 0.0012, 'usd added up';
  -- clarifier: untraced, time only.
  assert (e -> 'suites' -> 0 ->> 'ms')::int = 200, 'an untraced run keeps its time';
  assert e -> 'suites' -> 0 ->> 'calls' is null and e -> 'suites' -> 0 ->> 'usd' is null
    and e -> 'suites' -> 0 ->> 'uncosted_calls' is null, 'and has no cost';
  -- classifier: from before E4.
  assert e -> 'suites' -> 1 ->> 'ms' is null and e -> 'suites' -> 1 ->> 'usd' is null,
    'a run from before E4 has neither';

  assert jsonb_array_length(r -> 'experiments' -> 2 -> 'suites') = 0, 'a bench run has no suites';
  assert jsonb_array_length(r -> 'bench') = 2, 'the bench runs in the window';
  assert r -> 'bench' -> 0 ->> 'model' = 'v/a', 'bench oldest first';
  assert jsonb_array_length(public.admin_experiments(90) -> 'experiments') = 4, '90 days holds all';

  one := public.admin_experiment('20261109T065908Z');
  assert one ->> 'label' = 'smoke', 'one experiment';
  assert jsonb_array_length(one -> 'suites') = 3, 'with its suites';
  assert jsonb_array_length(one -> 'suites' -> 2 -> 'cases') = 2, 'and their cases';
  assert one -> 'suites' -> 2 -> 'cases' -> 0 ->> 'id' = 'a', 'cases as posted';
  assert not (one -> 'suites' -> 0 ? 'id'), 'no identity';
  assert jsonb_array_length(one -> 'bench') = 0, 'an eval has no bench rows';
  assert public.admin_experiment('20261110T090000Z') -> 'bench' -> 0 ->> 'model' = 'v/b',
    'a bench experiment carries its runs';
  assert public.admin_experiment('no-such-run') is null, 'an unknown id is null';
  raise notice 'PASS admin_experiments, admin_experiment';
end $$;

-- Supabase grants table access to authenticated by default; RLS with no
-- policy is what keeps the rows away, so the check grants it the same.
grant select on public.experiment_runs to authenticated;

do $$
begin
  set local role authenticated;
  begin
    perform public.admin_experiments(7);
    assert false, 'authenticated must not call admin_experiments';
  exception when insufficient_privilege then null;
  end;
  begin
    perform public.admin_experiment('20261109T065908Z');
    assert false, 'authenticated must not call admin_experiment';
  exception when insufficient_privilege then null;
  end;
  assert (select count(*) from public.experiment_runs) = 0, 'RLS shows authenticated no row';
  reset role;
  raise notice 'PASS grants';
end $$;
