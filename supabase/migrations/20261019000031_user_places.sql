-- User places (plans/user-places.md, owner 2026-10-18): a home place, up to
-- five usual places and the genres the user likes, for the chat to keep in
-- mind. Names, not coordinates: the retriever turns "Bergamo" into a point the
-- way "near Bergamo" already does (the graph's City centre, else Nominatim),
-- so the account page needs no geocoder and "Turin" still works.
--
-- The user types them on the account page through the browser's own client,
-- so they join the column-level update grant of 20260814000008; the select
-- grant covers the whole row already. The chat sends them with each message;
-- the retriever caps and validates them as client input, like `previous`.
--
-- Numbering: 30 is the media bucket. This is 31.

alter table public.profiles
add column home_place text,
add column usual_places text [] not null default '{}',
add column interests text [] not null default '{}';

alter table public.profiles
add constraint profiles_home_place_length
check (home_place is null or char_length(home_place) <= 80),
add constraint profiles_usual_places_count
check (cardinality(usual_places) <= 5),
add constraint profiles_interests_count
check (cardinality(interests) <= 10);

grant update (home_place, usual_places, interests)
on public.profiles
to authenticated;
