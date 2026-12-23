-- The publisher's extraction set, labelled in the admin console
-- (docs/plans/admin-reviews.md, part 2, step 8): one row per case, what the
-- pusher read beside the input, and the owner's label beside that.
--
-- The rows come from the owner's laptop (services/pusher/agent/scripts/
-- extraction_cases.py: the set's texts first, then a flyer, a voice note or a
-- document at a time); the console reads them through the gateway and writes
-- the label; the same script exports the labelled rows into
-- services/pusher/evals/datasets/extraction/test_cases.json, which
-- `make evals-pusher` reads live. Service role only, like eval_labels.
--
-- Numbering: 39 drops admin_model_bench. This is 40.

create table public.extraction_cases (
    -- The dataset's case id, "en-saturday-club-night".
    id text primary key,
    kind text not null check (kind in ('text', 'image', 'audio', 'document')),
    language text not null,
    -- Where the input came from, for the reader; never a promoter's name.
    source text not null,
    -- The day the text is read on: a relative date resolves against it.
    today date not null,
    -- The input as text: typed, transcribed, read off the flyer, or the
    -- document's text layer. For a file, the pusher's own reading of it.
    text text not null,
    -- The file in the `extraction` bucket, for a flyer, voice note or document.
    media_path text,
    media_type text,
    -- What the pusher read (EventDraft[] as JSON), and with which model and prompt.
    drafts jsonb not null default '[]'::jsonb,
    read_with jsonb,
    -- The owner's label in the set's vocabulary, {count, events: [...]};
    -- null until labelled.
    expect jsonb,
    note text,
    labeled_by uuid,
    labeled_at timestamptz,
    created_at timestamptz not null default now()
);
alter table public.extraction_cases enable row level security;

-- The files, public like `flyers` (migration 37): the console shows a flyer and
-- plays a voice note by URL. 25 MiB holds a voice note of a few minutes. No
-- policy: the owner's script uploads with the service role.
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values (
    'extraction', 'extraction', true, 26214400,
    array[
        'image/jpeg', 'image/png', 'image/webp',
        'audio/webm', 'audio/ogg', 'audio/mpeg', 'audio/mp4', 'audio/x-m4a', 'audio/wav',
        'application/pdf',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        'text/plain'
    ]
)
on conflict (id) do nothing;
