-- The AI and Product tabs of the admin console (docs/plans/admin-metrics.md).
--
-- Two more one-JSON functions, the migration 33 way: admin_ai counts the
-- retriever's and the pusher's outcomes and reads the eval runs, admin_product
-- counts people, sessions and discoveries. Each answers the window asked for
-- and the one before it ("now" and "prev"), so a tile can show its change.
-- Service role only; turns by the admin role are left out, as in 33.
--
-- Numbering: 33 is the admin console. This is 34.

-- One row per suite per `make evals` run, posted by agent/scripts/eval_runs.py.
-- The accuracy numbers on the AI tab come from here and only from here: a
-- labeled dataset, never live traffic. `cases` is [{id, outcome, tags}], so a
-- case that passed last time and fails now can be named.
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
create index eval_runs_suite_idx on public.eval_runs (suite, ran_at desc);
alter table public.eval_runs enable row level security;

create function public.admin_ai(p_days integer)
returns jsonb
language sql
stable
security definer
set search_path = ''
as $$
with
win as (select now() - make_interval(days => p_days) as since,
               now() - make_interval(days => 2 * p_days) as before),
logs as (
  select c.*, case when c.created_at >= win.since then 1 else 0 end as period
    from public.conversation_logs c, win
   where c.created_at >= win.before and c.user_role <> 'admin'
),
chat as (select * from logs where route = '/api/chat/stream'),
answers as (
  select e.*, c.period,
         e.query_type = 'event_search' as search,
         cardinality(coalesce(e.errors, '{}')) > 0 as errored
    from public.eval_records e
    join chat c using (request_id)
),
-- The latest verdict per turn, given in the window; skips are not verdicts.
labels as (
  select distinct on (l.request_id) l.request_id, l.verdict, l.failure_mode
    from public.eval_labels l, win
   where l.created_at >= win.since and l.verdict <> 'skip'
   order by l.request_id, l.created_at desc
),
pushes as (
  select p.*, case when p.created_at >= win.since then 1 else 0 end as period
    from public.push_records p, win
   where p.created_at >= win.before
),
runs as (
  select r.*, row_number() over (partition by suite order by ran_at desc) as nth
    from public.eval_runs r
)
select jsonb_build_object(
  'window_days', p_days,
  'retriever', jsonb_build_object(
    'turns', (select jsonb_build_object('now', count(*) filter (where period = 1),
                                        'prev', count(*) filter (where period = 0))
                from answers where search),
    'success', (select jsonb_build_object('now', count(*) filter (where period = 1),
                                          'prev', count(*) filter (where period = 0))
                  from answers where search and row_count > 0 and not errored),
    'empty', (select jsonb_build_object('now', count(*) filter (where period = 1),
                                        'prev', count(*) filter (where period = 0))
                from answers where search and row_count = 0 and not errored),
    'errored', (select jsonb_build_object('now', count(*) filter (where period = 1),
                                          'prev', count(*) filter (where period = 0))
                  from answers where errored),
    'all_turns', (select jsonb_build_object('now', count(*) filter (where period = 1),
                                            'prev', count(*) filter (where period = 0))
                    from answers),
    'clarified', (select jsonb_build_object('now', count(*) filter (where period = 1),
                                            'prev', count(*) filter (where period = 0))
                    from answers where moment = 'ambiguous'),
    'timeouts', (select jsonb_build_object('now', count(*) filter (where period = 1),
                                           'prev', count(*) filter (where period = 0))
                   from answers a
                  where exists (select 1 from unnest(coalesce(a.errors, '{}')) x (err)
                                 where x.err ilike '%timeout%')),
    'by_day', (
      select coalesce(jsonb_agg(jsonb_build_object(
               'day', day, 'turns', turns, 'success', success, 'empty', empty, 'errored', errored
             ) order by day), '[]'::jsonb)
        from (select created_at::date as day,
                     count(*) filter (where search) as turns,
                     count(*) filter (where search and row_count > 0 and not errored) as success,
                     count(*) filter (where search and row_count = 0 and not errored) as empty,
                     count(*) filter (where errored) as errored
                from answers where period = 1 group by 1) x),
    'error_kinds', (
      select coalesce(jsonb_agg(jsonb_build_object('kind', kind, 'n', n) order by n desc), '[]'::jsonb)
        from (select split_part(x.err, ':', 1) as kind, count(*) as n
                from answers a
               cross join lateral unnest(coalesce(a.errors, '{}')) x (err)
               where a.period = 1
               group by 1 order by n desc limit 15) k),
    'latency', (
      select jsonb_build_object('p50', p[1], 'p95', p[2], 'p99', p[3])
        from (select percentile_cont(array[0.5, 0.95, 0.99]) within group (order by latency_ms) as p
                from answers where period = 1 and latency_ms is not null) x),
    'latency_prev', (
      select jsonb_build_object('p50', p[1], 'p95', p[2], 'p99', p[3])
        from (select percentile_cont(array[0.5, 0.95, 0.99]) within group (order by latency_ms) as p
                from answers where period = 0 and latency_ms is not null) x),
    'gateway_latency', (
      select jsonb_build_object('p50', p[1], 'p95', p[2], 'p99', p[3])
        from (select percentile_cont(array[0.5, 0.95, 0.99]) within group (order by duration_ms) as p
                from chat where period = 1 and status = 200 and duration_ms is not null) x),
    'http', jsonb_build_object(
      'requests', (select jsonb_build_object('now', count(*) filter (where period = 1),
                                             'prev', count(*) filter (where period = 0))
                     from logs),
      'failed', (select jsonb_build_object('now', count(*) filter (where period = 1),
                                           'prev', count(*) filter (where period = 0))
                   from logs where status >= 400),
      'server_errors', (select jsonb_build_object('now', count(*) filter (where period = 1),
                                                  'prev', count(*) filter (where period = 0))
                          from logs where status >= 500)),
    'labels', jsonb_build_object(
      'right', (select count(*) from labels where verdict = 'right'),
      'wrong', (select count(*) from labels where verdict = 'wrong'),
      'by_mode', (
        select coalesce(jsonb_agg(jsonb_build_object('mode', mode, 'n', n) order by n desc), '[]'::jsonb)
          from (select coalesce(failure_mode, '(none)') as mode, count(*) as n
                  from labels where verdict = 'wrong' group by 1) x))
  ),
  'publisher', jsonb_build_object(
    'creates', (select jsonb_build_object('now', count(*) filter (where period = 1),
                                          'prev', count(*) filter (where period = 0))
                  from pushes where kind = 'create'),
    'published', (select jsonb_build_object('now', count(*) filter (where period = 1),
                                            'prev', count(*) filter (where period = 0))
                    from pushes where kind = 'create' and writer_verdict in ('created', 'adopted')),
    'edits', (select jsonb_build_object('now', count(*) filter (where period = 1),
                                        'prev', count(*) filter (where period = 0))
                from pushes where kind = 'edit'),
    'edits_ok', (select jsonb_build_object('now', count(*) filter (where period = 1),
                                           'prev', count(*) filter (where period = 0))
                   from pushes where kind = 'edit' and writer_verdict = 'updated'),
    'by_verdict', (
      select coalesce(jsonb_agg(jsonb_build_object('kind', kind, 'verdict', verdict, 'n', n) order by n desc), '[]'::jsonb)
        from (select kind, writer_verdict as verdict, count(*) as n
                from pushes where period = 1 group by 1, 2) x),
    'by_day', (
      select coalesce(jsonb_agg(jsonb_build_object('day', day, 'published', published, 'refused', refused) order by day), '[]'::jsonb)
        from (select created_at::date as day,
                     count(*) filter (where writer_verdict in ('created', 'adopted', 'updated')) as published,
                     count(*) filter (where writer_verdict not in ('created', 'adopted', 'updated')) as refused
                from pushes where period = 1 group by 1) x),
    'latency', (
      select jsonb_build_object('p50', p[1], 'p95', p[2], 'p99', p[3])
        from (select percentile_cont(array[0.5, 0.95, 0.99]) within group (order by latency_ms) as p
                from pushes where period = 1 and latency_ms is not null) x)
  ),
  'costs', jsonb_build_object(
    'total', (select coalesce(sum(cost_usd), 0) from public.daily_costs d, win where d.day >= win.since::date),
    'tokens', (select coalesce(sum(tokens), 0) from public.daily_costs d, win where d.day >= win.since::date),
    'by_project', (
      select coalesce(jsonb_agg(jsonb_build_object('project', project, 'cost', cost, 'tokens', tokens) order by cost desc), '[]'::jsonb)
        from (select project, sum(cost_usd) as cost, sum(tokens) as tokens
                from public.daily_costs d, win where d.day >= win.since::date group by 1) x),
    'days', (select count(distinct day) from public.daily_costs d, win where d.day >= win.since::date),
    'updated_at', (select max(updated_at) from public.daily_costs)
  ),
  'evals', jsonb_build_object(
    'latest', (select coalesce(jsonb_agg((to_jsonb(r) - 'id' - 'nth') order by r.suite), '[]'::jsonb)
                 from runs r where nth = 1),
    'previous', (select coalesce(jsonb_agg((to_jsonb(r) - 'id' - 'nth') order by r.suite), '[]'::jsonb)
                   from runs r where nth = 2),
    'runs', (select coalesce(jsonb_agg((to_jsonb(r) - 'id' - 'nth' - 'cases') order by r.ran_at desc), '[]'::jsonb)
               from (select * from runs order by ran_at desc limit 80) r)
  )
)
$$;

create function public.admin_product(p_days integer)
returns jsonb
language sql
stable
security definer
set search_path = ''
as $$
with
win as (select now() - make_interval(days => p_days) as since,
               now() - make_interval(days => 2 * p_days) as before),
logs as (
  select c.*, case when c.created_at >= win.since then 1 else 0 end as period
    from public.conversation_logs c, win
   where c.created_at >= win.before and c.user_role <> 'admin'
),
chat as (select * from logs where route = '/api/chat/stream'),
people as (
  select u.id, u.created_at, coalesce(r.role::text, 'user') as role, r.updated_at as role_at,
         case when u.created_at >= win.since then 1 else 0 end as period
    from auth.users u
    left join public.user_roles r on r.user_id = u.id, win
   where coalesce(r.role::text, 'user') <> 'admin'
),
answers as (
  select e.request_id, e.row_count, e.query_type, e.moment, e.asked, e.created_at,
         c.period, c.user_id,
         e.query_type = 'event_search' as search,
         cardinality(coalesce(e.errors, '{}')) > 0 as errored
    from public.eval_records e
    join chat c using (request_id)
),
-- Signed-in chat turns cut into sessions at 30 minutes of silence, as Usage does.
turns as (
  select c.request_id, c.user_id, c.created_at, c.period,
         e.row_count, e.query_type, e.moment,
         cardinality(coalesce(e.errors, '{}')) > 0 as errored
    from chat c
    left join public.eval_records e using (request_id)
   where c.user_id is not null
),
gaps as (
  select *, case when created_at - lag(created_at) over w <= interval '30 minutes'
                 then 0 else 1 end as starts
    from turns
  window w as (partition by user_id order by created_at)
),
numbered as (
  select *, sum(starts) over (partition by user_id order by created_at) as session
    from gaps
),
seq as (
  select *, row_number() over (partition by user_id, session order by created_at) as idx,
            count(*) over (partition by user_id, session) as len
    from numbered
),
sessions as (
  select user_id, session, min(period) as period, max(len) as turns,
         min(idx) filter (where query_type = 'event_search' and row_count > 0 and not errored) as first_success,
         bool_or(idx = len and query_type = 'event_search' and (row_count = 0 or errored)) as ended_failed,
         bool_or(idx < len and query_type = 'event_search' and row_count = 0) as reformulated,
         count(*) filter (where moment = 'ambiguous') as clarifications
    from seq
   group by user_id, session
),
-- Every signed-in chat day over the whole retention, for the cohorts.
activity as (
  select distinct user_id, created_at::date as day
    from public.conversation_logs
   where user_id is not null and route = '/api/chat/stream'
),
pro_turns as (
  select user_id, created_at, period,
         case when created_at - lag(created_at) over w <= interval '30 minutes'
              then 0 else 1 end as starts
    from logs
   where route = '/api/push/chat/stream' and user_id is not null
  window w as (partition by user_id order by created_at)
),
pushes as (
  select p.*, case when p.created_at >= win.since then 1 else 0 end as period
    from public.push_records p, win
   where p.created_at >= win.before and p.kind = 'create'
)
select jsonb_build_object(
  'window_days', p_days,
  'users', jsonb_build_object(
    'new', (select jsonb_build_object('now', count(*) filter (where period = 1),
                                      'prev', count(*) filter (where period = 0))
              from people),
    'wau', jsonb_build_object(
      'now', (select count(distinct user_id) from chat
               where user_id is not null and created_at >= now() - interval '7 days'),
      'prev', (select count(distinct user_id) from chat
                where user_id is not null
                  and created_at >= now() - interval '14 days'
                  and created_at < now() - interval '7 days')),
    'mau', jsonb_build_object(
      'now', (select count(distinct user_id) from public.conversation_logs
               where user_id is not null and user_role <> 'admin' and route = '/api/chat/stream'
                 and created_at >= now() - interval '30 days'),
      'prev', (select count(distinct user_id) from public.conversation_logs
                where user_id is not null and user_role <> 'admin' and route = '/api/chat/stream'
                  and created_at >= now() - interval '60 days'
                  and created_at < now() - interval '30 days')),
    'dau_avg', (
      select jsonb_build_object(
               'now', round((count(distinct (user_id, created_at::date)) filter (where period = 1))::numeric / p_days, 1),
               'prev', round((count(distinct (user_id, created_at::date)) filter (where period = 0))::numeric / p_days, 1))
        from chat where user_id is not null),
    'by_day', (
      select coalesce(jsonb_agg(jsonb_build_object('day', day, 'users', users, 'anon_turns', anon_turns) order by day), '[]'::jsonb)
        from (select created_at::date as day,
                     count(distinct user_id) as users,
                     count(*) filter (where user_id is null) as anon_turns
                from chat where period = 1 group by 1) x),
    'activation', jsonb_build_object(
      'signups', (select jsonb_build_object('now', count(*) filter (where period = 1),
                                            'prev', count(*) filter (where period = 0))
                    from people),
      'activated', (
        select jsonb_build_object('now', count(*) filter (where p.period = 1),
                                  'prev', count(*) filter (where p.period = 0))
          from people p
         where exists (select 1 from answers a
                        where a.user_id = p.id and a.search and a.row_count > 0 and not a.errored
                          and a.created_at between p.created_at and p.created_at + interval '7 days'))),
    -- By sign-up week: of the users whose first N days are over (size_dN),
    -- how many chatted again within them (dN). A user still inside the
    -- period counts in neither, so a young cohort reads "—", not a low rate.
    'cohorts', (
      select coalesce(jsonb_agg(jsonb_build_object(
               'week', week, 'size', size, 'size_d1', size_d1, 'size_d7', size_d7, 'size_d30', size_d30,
               'd1', d1, 'd7', d7, 'd30', d30) order by week), '[]'::jsonb)
        from (select date_trunc('week', p.created_at)::date as week,
                     count(*) as size,
                     count(*) filter (where p.created_at <= now() - interval '1 day') as size_d1,
                     count(*) filter (where p.created_at <= now() - interval '7 days') as size_d7,
                     count(*) filter (where p.created_at <= now() - interval '30 days') as size_d30,
                     count(*) filter (where p.created_at <= now() - interval '1 day'
                                        and exists (select 1 from activity a
                                                     where a.user_id = p.id and a.day = p.created_at::date + 1)) as d1,
                     count(*) filter (where p.created_at <= now() - interval '7 days'
                                        and exists (select 1 from activity a
                                                     where a.user_id = p.id
                                                       and a.day between p.created_at::date + 1 and p.created_at::date + 7)) as d7,
                     count(*) filter (where p.created_at <= now() - interval '30 days'
                                        and exists (select 1 from activity a
                                                     where a.user_id = p.id
                                                       and a.day between p.created_at::date + 1 and p.created_at::date + 30)) as d30
                from people p
               where p.created_at >= now() - interval '12 weeks'
               group by 1) x)
  ),
  'sessions', jsonb_build_object(
    'sessions', (select jsonb_build_object('now', count(*) filter (where period = 1),
                                           'prev', count(*) filter (where period = 0))
                   from sessions),
    'with_success', (select jsonb_build_object('now', count(*) filter (where period = 1),
                                               'prev', count(*) filter (where period = 0))
                       from sessions where first_success is not null),
    'abandoned', (select jsonb_build_object('now', count(*) filter (where period = 1),
                                            'prev', count(*) filter (where period = 0))
                    from sessions where ended_failed),
    'reformulated', (select jsonb_build_object('now', count(*) filter (where period = 1),
                                               'prev', count(*) filter (where period = 0))
                       from sessions where reformulated),
    'turns_to_success_median', (select percentile_cont(0.5) within group (order by first_success)
                                  from sessions where period = 1 and first_success is not null),
    'turns_per_session_median', (select percentile_cont(0.5) within group (order by turns)
                                   from sessions where period = 1),
    'clarifications_per_session', (select round(coalesce(sum(clarifications), 0)::numeric / greatest(count(*), 1), 2)
                                     from sessions where period = 1)
  ),
  'discovery', jsonb_build_object(
    'searches', (select jsonb_build_object('now', count(*) filter (where period = 1),
                                           'prev', count(*) filter (where period = 0))
                   from answers where search),
    'with_results', (select jsonb_build_object('now', count(*) filter (where period = 1),
                                               'prev', count(*) filter (where period = 0))
                       from answers where search and row_count > 0 and not errored),
    'empty', (select jsonb_build_object('now', count(*) filter (where period = 1),
                                        'prev', count(*) filter (where period = 0))
                from answers where search and row_count = 0 and not errored),
    'saved', (select jsonb_build_object(
                       'now', count(*) filter (where s.saved_at >= win.since),
                       'prev', count(*) filter (where s.saved_at < win.since))
                from public.saved_events s, win where s.saved_at >= win.before),
    'thumbs', (select jsonb_build_object(
                        'now', count(distinct f.request_id) filter (where f.created_at >= win.since),
                        'prev', count(distinct f.request_id) filter (where f.created_at < win.since))
                 from public.turn_feedback f, win where f.created_at >= win.before),
    'by_day', (
      select coalesce(jsonb_agg(jsonb_build_object('day', day, 'searches', searches, 'empty', empty) order by day), '[]'::jsonb)
        from (select created_at::date as day,
                     count(*) as searches,
                     count(*) filter (where row_count = 0 and not errored) as empty
                from answers where period = 1 and search group by 1) x),
    'by_kind', (
      select coalesce(jsonb_agg(jsonb_build_object('kind', kind, 'searches', searches, 'empty', empty) order by searches desc), '[]'::jsonb)
        from (select case when (asked -> 'queries' -> 0 ->> 'near_me') = 'true' then 'near me'
                          when coalesce(asked -> 'queries' -> 0 ->> 'artist', '') <> '' then 'artist'
                          when coalesce(asked -> 'queries' -> 0 ->> 'venue', '') <> '' then 'venue'
                          when coalesce(asked -> 'queries' -> 0 ->> 'group', '') <> '' then 'event'
                          when coalesce(asked -> 'queries' -> 0 ->> 'genre', '') <> '' then 'genre'
                          when coalesce(asked -> 'queries' -> 0 ->> 'city', '') <> '' then 'city'
                          else 'other' end as kind,
                     count(*) as searches,
                     count(*) filter (where row_count = 0 and not errored) as empty
                from answers where period = 1 and search group by 1) x)
  ),
  'latency', (
    select jsonb_build_object('p50', p[1], 'p95', p[2], 'p99', p[3])
      from (select percentile_cont(array[0.5, 0.95, 0.99]) within group (order by duration_ms) as p
              from chat where period = 1 and status = 200 and duration_ms is not null) x),
  'latency_prev', (
    select jsonb_build_object('p50', p[1], 'p95', p[2], 'p99', p[3])
      from (select percentile_cont(array[0.5, 0.95, 0.99]) within group (order by duration_ms) as p
              from chat where period = 0 and status = 200 and duration_ms is not null) x),
  'errors', jsonb_build_object(
    'requests', (select jsonb_build_object('now', count(*) filter (where period = 1),
                                           'prev', count(*) filter (where period = 0))
                   from logs),
    'failed', (select jsonb_build_object('now', count(*) filter (where period = 1),
                                         'prev', count(*) filter (where period = 0))
                 from logs where status >= 400),
    'by_route', (
      select coalesce(jsonb_agg(jsonb_build_object('route', route, 'status', status, 'n', n) order by n desc), '[]'::jsonb)
        from (select route, status, count(*) as n
                from logs where period = 1 and status >= 400 group by 1, 2) x)
  ),
  'publishers', jsonb_build_object(
    'pros', (select count(*) from people where role = 'pro'),
    'new_pros', (select jsonb_build_object(
                          'now', count(*) filter (where role_at >= win.since),
                          'prev', count(*) filter (where role_at < win.since))
                   from people, win where role = 'pro' and role_at >= win.before),
    'active', (select jsonb_build_object('now', count(distinct user_id) filter (where period = 1),
                                         'prev', count(distinct user_id) filter (where period = 0))
                 from logs where route in ('/api/push/chat/stream', '/api/publish') and user_id is not null),
    'returning', (select count(*) from (
                    select user_id from logs
                     where route in ('/api/push/chat/stream', '/api/publish') and user_id is not null
                     group by user_id having bool_or(period = 1) and bool_or(period = 0)) x),
    'submissions', (select jsonb_build_object('now', count(*) filter (where period = 1 and starts = 1),
                                              'prev', count(*) filter (where period = 0 and starts = 1))
                      from pro_turns),
    'publishes', (select jsonb_build_object('now', count(*) filter (where period = 1),
                                            'prev', count(*) filter (where period = 0))
                    from pushes),
    'published', (select jsonb_build_object('now', count(*) filter (where period = 1),
                                            'prev', count(*) filter (where period = 0))
                    from pushes where writer_verdict in ('created', 'adopted'))
  )
)
$$;

revoke execute on function public.admin_ai(integer) from public, anon, authenticated;
revoke execute on function public.admin_product(integer) from public, anon, authenticated;
grant execute on function public.admin_ai(integer) to service_role;
grant execute on function public.admin_product(integer) to service_role;
