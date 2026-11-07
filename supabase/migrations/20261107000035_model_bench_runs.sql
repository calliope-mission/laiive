-- The model bench (docs/plans/model-bench.md): one row per role, model and
-- repeat of a bench run, posted by `agent.scripts.model_bench post`. The
-- admin console's Models tab reads it through admin_model_bench.
--
-- Like eval_runs (migration 34): service role only, no policy, no retention.
-- `cases` is [{suite, id, outcome, ms, usd}], so two models can be compared
-- case by case. The unique key makes a second post of the same files a no-op.
--
-- Numbering: 34 is the admin metrics. This is 35.

create table public.model_bench_runs (
    id bigint generated always as identity primary key,
    ran_at timestamptz not null default now(),
    bench text not null,
    role text not null check (role in ('classifier', 'query_builder', 'composer')),
    model text not null,
    label text,
    reasoning text,
    repeat integer not null,
    baseline boolean not null default false,
    git_sha text,
    prompt_version text,
    suites text,
    passed integer not null default 0,
    failed integer not null default 0,
    xfailed integer not null default 0,
    skipped integer not null default 0,
    calls integer not null default 0,
    errors integer not null default 0,
    timeouts integer not null default 0,
    empty integer not null default 0,
    invalid_json integer not null default 0,
    uncosted_calls integer not null default 0,
    prompt_tokens bigint not null default 0,
    completion_tokens bigint not null default 0,
    reasoning_tokens bigint not null default 0,
    cached_tokens bigint not null default 0,
    cost_usd numeric not null default 0,
    price_in numeric,
    price_out numeric,
    latency_p50_ms integer,
    latency_p95_ms integer,
    ttft_p50_ms integer,
    ttft_p95_ms integer,
    providers jsonb not null default '{}'::jsonb,
    harness_calls integer not null default 0,
    duration_ms integer,
    partial boolean not null default false,
    cases jsonb not null default '[]'::jsonb,
    unique (bench, role, model, repeat)
);
create index model_bench_runs_ran_at_idx on public.model_bench_runs (ran_at desc);
alter table public.model_bench_runs enable row level security;

-- Every run in the window, oldest first, without the identity column. The
-- tab does the arithmetic (means over repeats, flaky cases, the Pareto front):
-- a bench is a few hundred rows at most.
create function public.admin_model_bench(p_days integer)
returns jsonb
language sql
stable
security definer
set search_path = ''
as $$
select jsonb_build_object(
  'window_days', p_days,
  'runs', coalesce(
    (select jsonb_agg(to_jsonb(r) - 'id' order by r.ran_at, r.role, r.model, r.repeat)
       from public.model_bench_runs r
      where r.ran_at >= now() - make_interval(days => p_days)),
    '[]'::jsonb
  )
);
$$;

revoke execute on function public.admin_model_bench(integer) from public, anon, authenticated;
grant execute on function public.admin_model_bench(integer) to service_role;
