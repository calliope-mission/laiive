-- The admin console (docs/plans/admin-console.md) and production tracing
-- (docs/plans/production-tracing.md).
--
-- One call per console tab: admin_usage, admin_problems and admin_homework
-- each answer one JSON document, counted here rather than in the gateway,
-- because PostgREST pages at 1000 rows and the gateway would count a page.
-- Service role only, like every telemetry table they read.
--
-- Turns by the admin role are left out of every count: they are the owner
-- testing, and the local gateway writes to this same project.
--
-- Numbering: 32 is drop quotas. This is 33.

-- What a turn asked for, per sub-query (city, genre, artist, venue, group,
-- dates, near me) plus the language. The retriever writes it from this
-- migration on; older turns have none and fall back to the shared location.
alter table public.eval_records add column asked jsonb;

-- The owner's verdict on a turn, from the console's homework tab. Appended,
-- never updated: the latest row for a request_id is the label, the older ones
-- are history. 'skip' takes a turn out of the queue without judging it.
create table public.eval_labels (
    id bigint generated always as identity primary key,
    request_id text not null,
    verdict text not null check (verdict in ('right', 'wrong', 'skip')),
    failure_mode text,
    dataset text
    check (dataset in ('classifier', 'answer_quality', 'retrieval', 'none')),
    expected text,
    note text,
    labeled_by uuid,
    created_at timestamptz not null default now()
);
create index eval_labels_request_idx on public.eval_labels (request_id);
alter table public.eval_labels enable row level security;

-- Production spans, exactly as the OTLP exporter posted them to the gateway
-- (base64 of the body). `make traces` replays them into the owner's local
-- Phoenix and deletes them.
create table public.trace_batches (
    id bigint generated always as identity primary key,
    content_type text not null,
    content_encoding text,
    body text not null,
    created_at timestamptz not null default now()
);
alter table public.trace_batches enable row level security;

-- Model cost per Phoenix project and day, as Phoenix priced it. Written by
-- `make traces` on the owner's laptop; read by the console.
create table public.daily_costs (
    day date not null,
    project text not null,
    cost_usd numeric not null,
    tokens bigint,
    updated_at timestamptz not null default now(),
    primary key (day, project)
);
alter table public.daily_costs enable row level security;

-- Retention: a labeled turn is a dataset candidate, so it is kept like a
-- thumbs-down. Scheduling under an existing job name replaces that job.
select cron.schedule(
    'retention-conversation-logs',
    '45 4 * * *',
    $$
  delete from public.conversation_logs c
   where c.created_at < now() - interval '90 days'
     and not exists (
       select 1 from public.turn_feedback f
        where f.request_id = c.request_id and f.rating = 'down'
     )
     and not exists (
       select 1 from public.eval_labels l where l.request_id = c.request_id
     )
    $$
);

select cron.schedule(
    'retention-eval-records',
    '50 4 * * *',
    $$
  delete from public.eval_records e
   where e.created_at < now() - interval '90 days'
     and not exists (
       select 1 from public.turn_feedback f
        where f.request_id = e.request_id and f.rating = 'down'
     )
     and not exists (
       select 1 from public.eval_labels l where l.request_id = e.request_id
     )
    $$
);

-- A safety net for a laptop that never pulls: the free tier has 500 MB.
select cron.schedule(
    'retention-trace-batches',
    '0 5 * * *',
    $$
  delete from public.trace_batches where created_at < now() - interval '30 days'
    $$
);

-- The last thing a user typed in a logged request, or null.
create function public.admin_question(payload jsonb)
returns text
language sql
immutable
set search_path = ''
as $$
  select m.item ->> 'content'
    from jsonb_array_elements(
           case when jsonb_typeof(payload -> 'messages') = 'array'
                then payload -> 'messages' else '[]'::jsonb end
         ) with ordinality as m (item, n)
   where m.item ->> 'role' = 'user'
   order by m.n desc
   limit 1
$$;

create function public.admin_usage(p_days integer)
returns jsonb
language sql
stable
security definer
set search_path = ''
as $$
with
win as (select now() - make_interval(days => p_days) as since),
logs as (
  select c.*
    from public.conversation_logs c, win
   where c.created_at >= win.since and c.user_role <> 'admin'
),
chat as (select * from logs where route = '/api/chat/stream'),
people as (
  select u.id, u.email, u.created_at,
         coalesce(r.role::text, 'user') as role, r.updated_at as role_at
    from auth.users u
    left join public.user_roles r on r.user_id = u.id
),
answers as (
  select e.request_id, e.row_count, e.query_type, e.asked, c.payload
    from public.eval_records e
    join chat c using (request_id)
),
gaps as (
  select user_id, created_at,
         case when created_at - lag(created_at) over w <= interval '30 minutes'
              then 0 else 1 end as starts
    from logs
   where user_id is not null
  window w as (partition by user_id order by created_at)
),
numbered as (
  select user_id, created_at,
         sum(starts) over (partition by user_id order by created_at) as session
    from gaps
),
sessions as (
  select user_id, session, count(*) as turns,
         extract(epoch from max(created_at) - min(created_at)) / 60.0 as minutes
    from numbered
   group by user_id, session
),
weeks as (
  select distinct user_id, date_trunc('week', created_at)::date as week
    from logs
   where user_id is not null
),
publishes as (
  select p.*
    from public.push_records p, win
   where p.created_at >= win.since and p.kind = 'create'
)
select jsonb_build_object(
  'window_days', p_days,
  'users', jsonb_build_object(
    'total', (select count(*) from people),
    'by_role', (select coalesce(jsonb_object_agg(role, n), '{}'::jsonb)
                  from (select role, count(*) as n from people group by role) x),
    'new_in_window', (select count(*) from people, win where created_at >= win.since),
    'new_by_week', (
      select coalesce(jsonb_agg(jsonb_build_object('week', week, 'n', n) order by week), '[]'::jsonb)
        from (select date_trunc('week', created_at)::date as week, count(*) as n
                from people, win where created_at >= win.since group by 1) x),
    'active_7d', (select count(distinct user_id) from public.conversation_logs
                   where created_at >= now() - interval '7 days'
                     and user_id is not null and user_role <> 'admin'),
    'active_30d', (select count(distinct user_id) from public.conversation_logs
                    where created_at >= now() - interval '30 days'
                      and user_id is not null and user_role <> 'admin'),
    'active_window', (select count(distinct user_id) from logs where user_id is not null)
  ),
  'pros', (
    select coalesce(jsonb_agg(jsonb_build_object(
             'email', p.email,
             'since', p.role_at,
             'orgs', (select string_agg(o.display_name, ', ')
                        from public.organization_members m
                        join public.organizations o on o.id = m.org_id
                       where m.user_id = p.id),
             'published', (select count(*) from public.push_records r
                            where r.user_id = p.id and r.kind = 'create'
                              and r.writer_verdict = 'created')
           ) order by p.role_at desc nulls last), '[]'::jsonb)
      from people p where p.role = 'pro'),
  'interactions', jsonb_build_object(
    'chat_turns', (select count(*) from chat),
    'anon_turns', (select count(*) from chat where user_id is null),
    'pro_chat_turns', (select count(*) from logs where route = '/api/push/chat/stream'),
    'publishes', (select count(*) from logs where route = '/api/publish'),
    'thumbs_up', (select count(distinct f.request_id) from public.turn_feedback f, win
                   where f.created_at >= win.since and f.rating = 'up'),
    'thumbs_down', (select count(distinct f.request_id) from public.turn_feedback f, win
                     where f.created_at >= win.since and f.rating = 'down'),
    'saved_events', (select count(*) from public.saved_events s, win
                      where s.saved_at >= win.since),
    'by_day', (
      select coalesce(jsonb_agg(jsonb_build_object(
               'day', day, 'anon', anon, 'signed', signed, 'pro_chat', pro_chat
             ) order by day), '[]'::jsonb)
        from (select created_at::date as day,
                     count(*) filter (where route = '/api/chat/stream' and user_id is null) as anon,
                     count(*) filter (where route = '/api/chat/stream' and user_id is not null) as signed,
                     count(*) filter (where route = '/api/push/chat/stream') as pro_chat
                from logs group by 1) x)
  ),
  'top_users', (
    select coalesce(jsonb_agg(jsonb_build_object(
             'email', p.email, 'role', p.role, 'turns', x.turns, 'last_seen', x.last_seen
           ) order by x.turns desc), '[]'::jsonb)
      from (select user_id, count(*) as turns, max(created_at) as last_seen
              from logs where user_id is not null
             group by user_id order by turns desc limit 20) x
      join people p on p.id = x.user_id),
  'time_spent', (
    select jsonb_build_object(
             'users', count(distinct user_id),
             'sessions', count(*),
             'median_minutes', round((percentile_cont(0.5) within group (order by minutes))::numeric, 1),
             'median_turns', percentile_cont(0.5) within group (order by turns),
             'total_hours', round((coalesce(sum(minutes), 0) / 60.0)::numeric, 1))
      from sessions),
  'publishers', (
    select coalesce(jsonb_agg(jsonb_build_object(
             'email', p.email, 'created', x.created, 'refused', x.refused, 'last', x.last
           ) order by x.created desc), '[]'::jsonb)
      from (select user_id,
                   count(*) filter (where writer_verdict = 'created') as created,
                   count(*) filter (where writer_verdict <> 'created') as refused,
                   max(created_at) as last
              from publishes group by user_id) x
      left join people p on p.id = x.user_id),
  'locations', (
    select coalesce(jsonb_agg(jsonb_build_object(
             'city', city, 'turns', turns, 'empty', empty
           ) order by turns desc), '[]'::jsonb)
      from (select min(city) as city, count(*) as turns,
                   count(*) filter (where row_count = 0 and query_type = 'event_search') as empty
              from (select coalesce(nullif(asked -> 'queries' -> 0 ->> 'city', ''),
                                    payload -> 'location' ->> 'city') as city,
                           row_count, query_type
                      from answers) a
             where city is not null
             group by lower(city) order by turns desc limit 30) x),
  'missed', (
    select coalesce(jsonb_agg(jsonb_build_object(
             'kind', kind, 'value', value, 'asks', asks
           ) order by asks desc), '[]'::jsonb)
      from (select k.kind, min(k.value) as value, count(*) as asks
              from answers a
             cross join lateral jsonb_array_elements(
                     case when jsonb_typeof(a.asked -> 'queries') = 'array'
                          then a.asked -> 'queries' else '[]'::jsonb end) q (item)
             cross join lateral (values
                     ('artist', q.item ->> 'artist'),
                     ('genre', q.item ->> 'genre'),
                     ('venue', q.item ->> 'venue'),
                     ('event', q.item ->> 'group'),
                     ('city', q.item ->> 'city')) k (kind, value)
             where a.row_count = 0 and a.query_type = 'event_search'
               and coalesce(k.value, '') <> ''
             group by k.kind, lower(k.value)
             order by asks desc limit 30) x),
  'returning', (
    select coalesce(jsonb_agg(jsonb_build_object(
             'week', week, 'active', active, 'returned', returned
           ) order by week), '[]'::jsonb)
      from (select w.week, count(*) as active, count(n.user_id) as returned
              from weeks w
              left join weeks n on n.user_id = w.user_id and n.week = w.week + 7
             group by w.week) x),
  'funnel', jsonb_build_object(
    'anon_turns', (select count(*) from chat where user_id is null),
    'signups', (select count(*) from people, win where created_at >= win.since),
    'signups_who_chatted', (
      select count(distinct p.id) from people p, win
       where p.created_at >= win.since
         and exists (select 1 from chat c where c.user_id = p.id)),
    'new_pros', (select count(*) from people, win
                  where role = 'pro' and role_at >= win.since),
    'publishers', (select count(distinct user_id) from publishes
                    where writer_verdict = 'created')
  ),
  'tavily_month', (
    select coalesce(sum((stats ->> 'tavily_credits')::numeric), 0)
      from public.search_reports
     where created_at >= date_trunc('month', now())
       and stats ->> 'tavily_credits' ~ '^[0-9.]+$'),
  'costs', jsonb_build_object(
    'by_day', (
      select coalesce(jsonb_agg(jsonb_build_object(
               'day', d.day, 'project', d.project, 'cost', d.cost_usd
             ) order by d.day, d.project), '[]'::jsonb)
        from public.daily_costs d, win where d.day >= win.since::date),
    'month', (select coalesce(sum(cost_usd), 0) from public.daily_costs
               where day >= date_trunc('month', now())::date),
    'updated_at', (select max(updated_at) from public.daily_costs)
  )
)
$$;

create function public.admin_problems(p_days integer)
returns jsonb
language sql
stable
security definer
set search_path = ''
as $$
with
win as (select now() - make_interval(days => p_days) as since),
logs as (
  select c.*
    from public.conversation_logs c, win
   where c.created_at >= win.since and c.user_role <> 'admin'
),
answers as (
  select e.*, c.payload, c.user_role
    from public.eval_records e
    join logs c using (request_id)
),
downs as (
  select f.request_id, max(f.created_at) as created_at, max(f.reason) as reason
    from public.turn_feedback f, win
   where f.created_at >= win.since and f.rating = 'down'
   group by f.request_id
)
select jsonb_build_object(
  'window_days', p_days,
  'turns', (select count(*) from answers),
  'http', (
    select coalesce(jsonb_agg(jsonb_build_object(
             'status', status, 'route', route, 'n', n, 'last', last
           ) order by n desc), '[]'::jsonb)
      from (select status, route, count(*) as n, max(created_at) as last
              from logs where status >= 400 group by status, route) x),
  'http_5xx_24h', (select count(*) from logs
                    where status >= 500 and created_at >= now() - interval '24 hours'),
  'errors', (
    select coalesce(jsonb_agg(jsonb_build_object(
             'request_id', request_id, 'created_at', created_at, 'errors', errors,
             'question', public.admin_question(payload), 'query_type', query_type
           ) order by created_at desc), '[]'::jsonb)
      from (select * from answers
             where cardinality(coalesce(errors, '{}')) > 0
             order by created_at desc limit 50) x),
  'downs', (
    select coalesce(jsonb_agg(jsonb_build_object(
             'request_id', d.request_id, 'created_at', d.created_at, 'reason', d.reason,
             'question', public.admin_question(c.payload),
             'answer', left(e.final_text, 600), 'row_count', e.row_count,
             'role', c.user_role,
             'labeled', exists (select 1 from public.eval_labels l
                                 where l.request_id = d.request_id)
           ) order by d.created_at desc), '[]'::jsonb)
      from (select * from downs order by created_at desc limit 50) d
      left join public.conversation_logs c on c.request_id = d.request_id
      left join public.eval_records e on e.request_id = d.request_id
     where coalesce(c.user_role, '') <> 'admin'),
  'downs_7d', (select count(distinct request_id) from public.turn_feedback
                where rating = 'down' and created_at >= now() - interval '7 days'),
  'empty', jsonb_build_object(
    'searches', (select count(*) from answers where query_type = 'event_search'),
    'empty', (select count(*) from answers
               where query_type = 'event_search' and row_count = 0),
    'by_city', (
      select coalesce(jsonb_agg(jsonb_build_object('city', city, 'n', n) order by n desc), '[]'::jsonb)
        from (select min(city) as city, count(*) as n
                from (select coalesce(nullif(asked -> 'queries' -> 0 ->> 'city', ''),
                                      payload -> 'location' ->> 'city', '(no city)') as city
                        from answers
                       where query_type = 'event_search' and row_count = 0) a
               group by lower(city) order by n desc limit 15) x),
    'recent', (
      select coalesce(jsonb_agg(jsonb_build_object(
               'request_id', request_id, 'created_at', created_at,
               'question', public.admin_question(payload)
             ) order by created_at desc), '[]'::jsonb)
        from (select * from answers
               where query_type = 'event_search' and row_count = 0
               order by created_at desc limit 20) x)
  ),
  'latency', (
    select jsonb_build_object(
             'p50', percentile_cont(0.5) within group (order by latency_ms),
             'p95', percentile_cont(0.95) within group (order by latency_ms),
             'max', max(latency_ms))
      from answers where latency_ms is not null),
  'slow', (
    select coalesce(jsonb_agg(jsonb_build_object(
             'request_id', request_id, 'created_at', created_at, 'latency_ms', latency_ms,
             'question', public.admin_question(payload)
           ) order by latency_ms desc), '[]'::jsonb)
      from (select * from answers where latency_ms is not null
             order by latency_ms desc limit 10) x),
  'publishes_failed', (
    select coalesce(jsonb_agg(jsonb_build_object(
             'created_at', p.created_at, 'kind', p.kind, 'verdict', p.writer_verdict,
             'name', p.entity_name, 'message', p.message, 'email', u.email
           ) order by p.created_at desc), '[]'::jsonb)
      from (select r.* from public.push_records r, win
             where r.created_at >= win.since
               and r.writer_verdict not in ('created', 'updated')
             order by r.created_at desc limit 30) p
      left join auth.users u on u.id = p.user_id),
  'publishes_failed_24h', (
    select count(*) from public.push_records
     where created_at >= now() - interval '24 hours'
       and writer_verdict not in ('created', 'updated')),
  'sweeps_failed', (
    select coalesce(jsonb_agg(jsonb_build_object(
             'id', s.id, 'city', s.city, 'created_at', s.created_at, 'error', s.error
           ) order by s.created_at desc), '[]'::jsonb)
      from public.search_reports s, win
     where s.created_at >= win.since and s.status = 'failed'),
  'telemetry', jsonb_build_object(
    'last_log', (select max(created_at) from public.conversation_logs),
    'last_eval_record', (select max(created_at) from public.eval_records)
  )
)
$$;

create function public.admin_homework(p_limit integer)
returns jsonb
language sql
stable
security definer
set search_path = ''
as $$
with
labeled as (select distinct request_id from public.eval_labels),
downs as (
  select request_id, max(created_at) as created_at, max(reason) as reason
    from public.turn_feedback
   where rating = 'down'
   group by request_id
),
candidates as (
  select d.request_id, d.created_at, 'down' as kind, d.reason, 0 as rank
    from downs d
  union all
  select e.request_id, e.created_at,
         case when cardinality(coalesce(e.errors, '{}')) > 0 then 'error'
              else 'empty' end,
         null, 1
    from public.eval_records e
   where (cardinality(coalesce(e.errors, '{}')) > 0
          or (e.row_count = 0 and e.query_type = 'event_search'))
     and not exists (select 1 from downs d where d.request_id = e.request_id)
),
queue as (
  select c.*
    from candidates c
    join public.conversation_logs l on l.request_id = c.request_id
   where l.user_role <> 'admin'
     and not exists (select 1 from labeled x where x.request_id = c.request_id)
)
select jsonb_build_object(
  'counts', jsonb_build_object(
    'to_label', (select count(*) from queue),
    'labeled', (select count(*) from labeled),
    'labeled_7d', (select count(distinct request_id) from public.eval_labels
                    where created_at >= now() - interval '7 days'
                      and verdict <> 'skip'),
    'sweeps_waiting', (select count(*) from public.search_reports
                        where status = 'dry_run' and kind = 'sweep')
  ),
  'queue', (
    select coalesce(jsonb_agg(jsonb_build_object(
             'request_id', q.request_id, 'created_at', q.created_at, 'kind', q.kind,
             'reason', q.reason, 'role', l.user_role,
             'messages', l.payload -> 'messages',
             'answer', e.final_text, 'row_count', e.row_count,
             'query_type', e.query_type, 'errors', e.errors, 'asked', e.asked
           ) order by q.rank, q.created_at desc), '[]'::jsonb)
      from (select * from queue order by rank, created_at desc limit p_limit) q
      join public.conversation_logs l on l.request_id = q.request_id
      left join public.eval_records e on e.request_id = q.request_id)
)
$$;

revoke execute on function public.admin_question(jsonb) from public, anon, authenticated;
revoke execute on function public.admin_usage(integer) from public, anon, authenticated;
revoke execute on function public.admin_problems(integer) from public, anon, authenticated;
revoke execute on function public.admin_homework(integer) from public, anon, authenticated;
grant execute on function public.admin_usage(integer) to service_role;
grant execute on function public.admin_problems(integer) to service_role;
grant execute on function public.admin_homework(integer) to service_role;
