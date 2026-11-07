-- Behaviour check for 20261107000035_model_bench_runs.sql: the runs come back
-- in the window and oldest first, a second post of the same run is skipped,
-- a role outside the three is refused, and only the service role can read.
--
-- Run it (Docker, ~20s, touches nothing outside the container):
--
--   MSYS_NO_PATHCONV=1 docker run --rm -d --name laiive-mig-test \
--     -v "$PWD/supabase:/sb:ro" -e POSTGRES_PASSWORD=x postgres:16-alpine
--   docker exec -i laiive-mig-test psql -U postgres -v ON_ERROR_STOP=1 -q \
--     < supabase/tests/model_bench.test.sql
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

\i /sb/migrations/20261107000035_model_bench_runs.sql

insert into public.model_bench_runs
  (ran_at, bench, role, model, repeat, baseline, passed, failed, cost_usd, cases)
values
  (now() - interval '1 hour', 'b2', 'composer', 'vendor/new', 1, false, 16, 1, 0.01,
   '[{"suite": "answer_quality", "id": "a", "outcome": "passed", "ms": 900, "usd": 0.001}]'),
  (now() - interval '2 hours', 'b2', 'composer', 'openai/gpt-4o-2024-08-06', 1, true, 17, 0, 0.08, '[]'),
  (now() - interval '40 days', 'b1', 'classifier', 'vendor/old', 1, false, 100, 16, 0.05, '[]');

-- The poster's re-post: on conflict do nothing (PostgREST's ignore-duplicates).
insert into public.model_bench_runs (bench, role, model, repeat, passed)
values ('b2', 'composer', 'vendor/new', 1, 0)
on conflict (bench, role, model, repeat) do nothing;

do $$
declare r jsonb;
begin
  begin
    insert into public.model_bench_runs (bench, role, model, repeat) values ('b2', 'judge', 'v/m', 1);
    assert false, 'a role outside the three must be refused';
  exception when check_violation then null;
  end;

  assert (select count(*) from public.model_bench_runs) = 3, 'the re-post added nothing';
  assert (select passed from public.model_bench_runs where model = 'vendor/new') = 16,
    'the stored run was kept';

  r := public.admin_model_bench(30);
  assert (r ->> 'window_days')::int = 30, 'window echoed';
  assert jsonb_array_length(r -> 'runs') = 2, 'the 40-day-old run is outside 30 days';
  assert r -> 'runs' -> 0 ->> 'model' = 'openai/gpt-4o-2024-08-06', 'oldest first';
  assert (r -> 'runs' -> 0 ->> 'baseline')::boolean, 'baseline kept';
  assert r -> 'runs' -> 1 -> 'cases' -> 0 ->> 'outcome' = 'passed', 'cases come back';
  assert not (r -> 'runs' -> 0 ? 'id'), 'no identity column';
  assert jsonb_array_length(public.admin_model_bench(90) -> 'runs') = 3, '90 days holds all';
  raise notice 'PASS admin_model_bench';
end $$;

-- Supabase grants table access to authenticated by default; RLS with no
-- policy is what keeps the rows away, so the check grants it the same.
grant select on public.model_bench_runs to authenticated;

do $$
begin
  set local role authenticated;
  begin
    perform public.admin_model_bench(7);
    assert false, 'authenticated must not call admin_model_bench';
  exception when insufficient_privilege then null;
  end;
  assert (select count(*) from public.model_bench_runs) = 0, 'RLS shows authenticated no row';
  reset role;
  raise notice 'PASS grants';
end $$;
