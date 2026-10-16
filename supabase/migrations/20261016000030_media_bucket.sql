-- Photos for venues and artists: one public bucket, and the edit question
-- deciding uploads the way it decides edits.
--
-- The browser uploads straight to Supabase Storage; nothing passes through
-- the gateway. What the gateway sees afterwards is a PATCH with `image_url`,
-- which it accepts only under this bucket and this entity's own folder
-- (services/gateway/src/edits.ts). The node carries the URL as a plain string
-- property; the writer whitelists it beside the other editable facts.
--
-- Object paths are <entity_type>/<uid>/<random>.<ext>, so the policy can ask
-- user_may_edit (20260827000022, 20261016000029) about the path's first two
-- segments: whoever may edit the venue may give it a photo, and nobody else.
-- The bucket, not the app, caps size (2 MiB) and type (jpeg, png, webp).
--
-- Public bucket: a photo is for the card, and downloads through
-- /object/public/ skip row-level security, so no select policy is needed.
-- Replacing a photo leaves the old object behind (1 GB over 2 MiB is five
-- hundred replacements before it matters; a cleanup is a `remove` under this
-- same policy).
--
-- If the hosted project refuses writes to storage.* from `db push`, the same
-- two things are done in the dashboard: Storage -> New bucket `media`, public,
-- 2 MB, those three types; then this policy under Storage -> Policies. The
-- `on conflict` keeps a re-run harmless either way.
--
-- Numbering: 29 is org lifecycle and join requests. This is 30.

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('media', 'media', true, 2097152, '{image/jpeg,image/png,image/webp}')
on conflict (id) do nothing;

create policy "owners manage entity photos"
on storage.objects for all to authenticated
using (
    bucket_id = 'media'
    and split_part(name, '/', 1) in ('venue', 'artist')
    and public.user_may_edit(split_part(name, '/', 1), split_part(name, '/', 2), auth.uid())
)
with check (
    bucket_id = 'media'
    and split_part(name, '/', 1) in ('venue', 'artist')
    and public.user_may_edit(split_part(name, '/', 1), split_part(name, '/', 2), auth.uid())
);
