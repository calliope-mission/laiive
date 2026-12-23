-- Behaviour check for 20261118000040_extraction_cases.sql: a case is one row
-- with its kind pinned, a label is written beside it, the bucket exists, and
-- nobody but the service role reads the table.
--
-- Run it (Docker, ~20s, touches nothing outside the container):
--
--   MSYS_NO_PATHCONV=1 docker run --rm -d --name laiive-mig-test \
--     -v "$PWD/supabase:/sb:ro" -e POSTGRES_PASSWORD=x postgres:16-alpine
--   docker exec -i laiive-mig-test psql -U postgres -v ON_ERROR_STOP=1 -q \
--     < supabase/tests/extraction_cases.test.sql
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

-- Supabase Storage's bucket table, as far as the migration touches it.
create schema storage;
create table storage.buckets (
    id text primary key,
    name text not null,
    public boolean not null default false,
    file_size_limit bigint,
    allowed_mime_types text []  -- noqa: LT01
);

\i /sb/migrations/20261118000040_extraction_cases.sql

insert into public.extraction_cases (id, kind, language, source, today, text, drafts)
values (
    'en-saturday-club-night', 'text', 'en', 'written for the set', '2026-11-17',
    'Saturday 28 November at Druso: THE SLOW DRIFT live.',
    '[{"artists": ["The Slow Drift"], "venue": "Druso"}]'
);

do $$
begin
  assert (select count(*) from public.extraction_cases where expect is null) = 1,
    'a new case waits for its label';
  begin
    insert into public.extraction_cases (id, kind, language, source, today, text)
    values ('x', 'video', 'en', 's', '2026-11-17', 't');
    raise exception 'a kind outside text/image/audio/document was accepted';
  exception when check_violation then null;
  end;
end $$;

update public.extraction_cases
set expect = '{"count": 1, "events": [{"venue": "Druso"}]}',
    note = 'the venue is Druso, Ranica',
    labeled_at = now()
where id = 'en-saturday-club-night';

do $$
begin
  assert (select count(*) from public.extraction_cases where expect is null) = 0,
    'a labelled case leaves the waiting count';
  assert (select expect -> 'events' -> 0 ->> 'venue' from public.extraction_cases) = 'Druso',
    'the label is kept as given';
  assert (select public from storage.buckets where id = 'extraction'),
    'the extraction bucket is public, like flyers';
  assert (select relrowsecurity from pg_class where oid = 'public.extraction_cases'::regclass),
    'row level security is on';
end $$;

-- Supabase grants the API roles the table by default; row level security
-- with no policy is what leaves them nothing to read.
grant select on public.extraction_cases to authenticated;
set role authenticated;
do $$
begin
  assert (select count(*) from public.extraction_cases) = 0,
    'a signed-in user reads nothing: service role only';
end $$;
reset role;

\echo 'extraction_cases: all checks passed'
