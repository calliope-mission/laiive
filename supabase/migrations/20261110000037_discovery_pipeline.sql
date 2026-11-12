-- The city discovery pipeline (docs/plans/city-discovery-pipeline.md): the
-- source registry, the run registry, the posts already read, the flyer dataset
-- and the review queue. Written only by the search service with the service
-- role: RLS on with no user policies, like search_reports.
--
-- The registry extends search_sources rather than starting a second table
-- (owner, 2026-11-10): one row per source, keyed as before by `domain`. A
-- source with its own website keeps its domain, so the rows the Tavily sweeps
-- already rank (dastebergamo.com, ecodibergamo.it) become registry rows too; a
-- source with no site of its own is keyed `instagram.com/<handle>`,
-- `facebook.com/<page>` or a name-town slug (agent/pipeline/profile.py). The
-- sweep's columns (status, the decayed counters, cities) are untouched;
-- `registry_status` is the pipeline's own.
--
-- Numbering: 36 is the session id. This is 37.

alter table public.search_sources
add column name text,
add column kind text
check (kind in ('venue', 'collective', 'association', 'agenda', 'festival', 'municipality')),
add column town text,
add column city_profile text,
-- [{type: website|instagram|facebook|agenda_page, url, handle, last_post_at,
--   posts_per_month, info: text|flyer|both, method: tavily_extract|apify_ig|
--   browser|none, chosen: bool, checked_at}]
add column channels jsonb not null default '[]'::jsonb,
add column registry_status text
check (registry_status in ('candidate', 'active', 'silent', 'dropped')),
add column added_by text check (added_by in ('discovery', 'seed', 'manual')),
add column found_by_run uuid,
add column notes text not null default '',
add column last_reviewed_at timestamptz,
-- The owner's flag: a trusted source's new, complete, confident items are
-- written without review (SEARCH_TRUSTED_CONFIDENCE). Every source starts false.
add column trusted boolean not null default false,
add column updated_at timestamptz;

create index search_sources_registry_idx
on public.search_sources (city_profile, registry_status);

-- One row per provider call or batch of calls: what was asked, what it cost,
-- what came back. Accepted and rejected per run are read off review_items by
-- run_id, never counted here, so there is no counter to drift.
create table public.discovery_runs (
    id uuid primary key default gen_random_uuid(),
    city_profile text not null,
    stage text not null
    check (stage in ('discover', 'profile', 'collect', 'extract', 'eval')),
    -- The taxonomy's kind of search (venue_discovery, source_probe, web_agenda,
    -- instagram_posts, caption_read, flyer_read, eval) and who answered it
    -- (serpapi, tavily, apify, anthropic, openai, code).
    kind text not null,
    provider text not null,
    request jsonb not null default '{}'::jsonb,
    result jsonb not null default '{}'::jsonb,
    status text not null default 'running'
    check (status in ('running', 'done', 'failed', 'budget_stop')),
    -- Searches, credits, posts or images, and what they cost. The provider's
    -- own counter after the run is the truth the budget line is drawn against;
    -- local sums are what the guard has between two reads of it.
    units real not null default 0,
    usd real not null default 0,
    month_units_after real,
    month_usd_after real,
    results integer not null default 0,
    new_sources integer not null default 0,
    candidates integer not null default 0,
    duplicates integer not null default 0,
    error text,
    started_at timestamptz not null default now(),
    finished_at timestamptz
);
create index discovery_runs_month_idx on public.discovery_runs (provider, started_at desc);
alter table public.discovery_runs enable row level security;

-- The posts a collector has already read, so an incremental run asks the
-- actor only for what is newer than the last one and pays only for that.
create table public.seen_posts (
    source_id text not null references public.search_sources (domain),
    platform text not null,
    post_id text not null,
    posted_at timestamptz not null,
    seen_at timestamptz not null default now(),
    run_id uuid,
    primary key (source_id, platform, post_id)
);
alter table public.seen_posts enable row level security;

-- The flyer dataset's metadata: one row per distinct image, keyed by content
-- hash. The file itself sits under the same path in the local data folder and
-- in the `flyers` bucket below. The corrected labels come from review_items
-- (image_sha256), which is what turns this into a training set.
create table public.flyer_images (
    sha256 text primary key,
    path text not null,
    bytes integer not null,
    media_type text not null,
    width integer,
    height integer,
    city_profile text not null,
    source_id text,
    platform text,
    post_id text,
    post_url text,
    posted_at timestamptz,
    caption text,
    location_name text,
    reader jsonb,
    extraction jsonb,
    usd real not null default 0,
    collected_at timestamptz not null default now()
);
alter table public.flyer_images enable row level security;

-- The review queue, the gold set and the missed events in one table: a
-- candidate waits as 'pending'; the owner's per-field decisions are its
-- labels; an event the pipeline never saw is a row the owner adds as 'missed'.
create table public.review_items (
    id uuid primary key default gen_random_uuid(),
    city_profile text not null,
    run_id uuid,
    source_id text,
    platform text,
    post_id text,
    source_url text,
    image_sha256 text,
    raw_text text,
    -- Per field: {value, confidence, origin: caption|poster|code}.
    extraction jsonb not null default '{}'::jsonb,
    -- The EventDraft as code resolved it (dates, merge of caption and poster).
    draft jsonb not null default '{}'::jsonb,
    missing text[] not null default '{}',  -- noqa: LT01
    -- {status: new|exists|similar, matched_uid, matched_name, similarity}.
    dedup jsonb not null default '{}'::jsonb,
    -- Computed in code from the field confidences, the caption/poster
    -- agreement, the dedup verdict and the source's record so far.
    confidence real,
    status text not null default 'pending'
    check (status in ('pending', 'approved', 'rejected', 'duplicate', 'missed')),
    -- Per field: {verdict: ok|changed, value, comment}.
    decisions jsonb not null default '{}'::jsonb,
    reject_reason text,
    reviewed_by uuid,
    reviewed_at timestamptz,
    written_uid text,
    created_at timestamptz not null default now()
);
create index review_items_queue_idx
on public.review_items (city_profile, status, created_at desc);
alter table public.review_items enable row level security;

-- The flyer images, public like `media` (migration 30): a poster is public
-- post media, and the review page shows it by URL. 4 MiB covers an Instagram
-- display image several times over. No policy: the service role uploads.
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('flyers', 'flyers', true, 4194304, '{image/jpeg,image/png,image/webp}')
on conflict (id) do nothing;
