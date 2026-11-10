-- Experiments (docs/plans/evals-and-monitoring.md, X1): one row per
-- `make evals` run, and later per `make bench`, the parent of its suite rows.
-- The id is the run's stamp (20261109T065908Z), the key the eval spans
-- (laiive.eval.run_id) and the run file already carry. No uuid.
--
-- `manifest` is the setup the run measured, built by code (tests/manifest.py,
-- X2), never by hand: git sha and dirty flag, each role's prompt version and
-- prompt hash, model, reasoning and temperature, each dataset's version and
-- hash, the settings that move retrieval. `setup_hash` is the sha256 of it:
-- same hash, same arm. A backfilled run (X3) rebuilt its manifest from its git
-- sha; its dirty flag cannot be rebuilt and stays null.
--
-- Like eval_runs (migration 34): service role only, no policy. No retention:
-- this is the record every later change is read against.
--
-- Numbering: 36 is the session id; 37 is the discovery pipeline's, on its own
-- branch. This is 38.

create table public.experiment_runs (
    id text primary key,
    started_at timestamptz not null,
    kind text not null check (kind in ('eval', 'bench')),
    label text,
    setup_hash text not null,
    manifest jsonb not null,
    git_sha text,
    dirty boolean,
    partial boolean not null default false,
    backfilled boolean not null default false
);
create index experiment_runs_started_at_idx on public.experiment_runs (started_at desc);
alter table public.experiment_runs enable row level security;

-- Null on the rows from before: the backfill (X3) fills eval_runs, and the
-- bench posts its parent when it next runs. The poster sends the parent first.
alter table public.eval_runs add column experiment_id text references public.experiment_runs (id);
alter table public.model_bench_runs add column experiment_id text
references public.experiment_runs (id);

-- The Experiments tab's timeline: every experiment in the window, oldest
-- first, with its suite rows and without their cases. E4 keeps time, calls
-- and cost per case only, so each suite's sums are added up here; each is
-- null when no case carries it (a run from before E4; an untraced run has
-- `ms` only). `usd` leaves out the uncosted calls and the harness. The bench
-- runs come as admin_model_bench gives them, for the tab's bench section.
create function public.admin_experiments(p_days integer)
returns jsonb
language sql
stable
security definer
set search_path = ''
as $$
select jsonb_build_object(
  'window_days', p_days,
  'experiments', coalesce(
    (select jsonb_agg(
              to_jsonb(e) || jsonb_build_object('suites', coalesce(
                (select jsonb_agg(
                          (to_jsonb(s) - 'id' - 'experiment_id' - 'cases')
                          || (select jsonb_build_object(
                                'ms', sum((c ->> 'ms')::bigint),
                                'calls', sum((c ->> 'calls')::integer),
                                'uncosted_calls', sum(coalesce((c ->> 'uncosted_calls')::integer, 0))
                                                    filter (where c ? 'calls'),
                                'usd', sum((c ->> 'usd')::numeric))
                                from jsonb_array_elements(s.cases) c)
                          order by s.suite)
                   from public.eval_runs s
                  where s.experiment_id = e.id),
                '[]'::jsonb))
              order by e.started_at)
       from public.experiment_runs e
      where e.started_at >= now() - make_interval(days => p_days)),
    '[]'::jsonb
  ),
  'bench', coalesce(
    (select jsonb_agg(to_jsonb(r) - 'id' order by r.ran_at, r.role, r.model, r.repeat)
       from public.model_bench_runs r
      where r.ran_at >= now() - make_interval(days => p_days)),
    '[]'::jsonb
  )
);
$$;

-- One experiment with its suite rows and their cases, for the compare view
-- (the cases that flipped). Null when no experiment has that id.
create function public.admin_experiment(p_id text)
returns jsonb
language sql
stable
security definer
set search_path = ''
as $$
select to_jsonb(e) || jsonb_build_object(
  'suites', coalesce(
    (select jsonb_agg(to_jsonb(s) - 'id' - 'experiment_id' order by s.suite)
       from public.eval_runs s
      where s.experiment_id = e.id),
    '[]'::jsonb
  ),
  'bench', coalesce(
    (select jsonb_agg(to_jsonb(r) - 'id' - 'experiment_id' order by r.role, r.model, r.repeat)
       from public.model_bench_runs r
      where r.experiment_id = e.id),
    '[]'::jsonb
  )
)
  from public.experiment_runs e
 where e.id = p_id;
$$;

revoke execute on function public.admin_experiments(integer) from public, anon, authenticated;
revoke execute on function public.admin_experiment(text) from public, anon, authenticated;
grant execute on function public.admin_experiments(integer) to service_role;
grant execute on function public.admin_experiment(text) to service_role;
