-- French as a fifth UI language (plans/french-language.md, 2026-10-13).
-- The column check was declared inline in 20260813000001, so Postgres named it
-- profiles_ui_language_check. Same values plus 'fr'; existing rows all pass.

alter table public.profiles
drop constraint profiles_ui_language_check;

alter table public.profiles
add constraint profiles_ui_language_check
check (ui_language in ('en', 'es', 'it', 'ca', 'fr'));
