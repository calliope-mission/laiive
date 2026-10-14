---
status: active
step: launch
next: owner pushes the migration and merges
---
# French as a fifth language

Owner (2026-10-13): French to talk to laiive, the same as en/es/it/ca. Marseille is now the
biggest city in the graph (411 upcoming events).

## What already works
- The chat already answers in French: the classifier decides the reply language per turn
  from the user's words, and `laiive_shared/language.py` names French. Nothing to change
  in the retriever or the pusher.
- Genre names on cards are slugs in every language (`EventCardView.tsx`), so the genre
  tree needs no French labels for this.

## Steps
- [x] 1. Frontend: `fr` in `Language` and `LANGUAGES`, "français" in Account's picker, and a
      full `fr` dictionary in `translations.ts` (about 285 strings, every key the others
      have; the type checker refuses a missing one). Welcome examples tied to Marseille.
      A browser set to French gets French on first visit (existing `navigator.language`).
- [x] 2. Supabase: `20261013000028_profiles_french.sql` swaps `profiles_ui_language_check`
      for one with 'fr'. Run on a throwaway Postgres 16: 'fr' accepted, an existing 'ca' row
      kept, 'de' still refused. Owner pushes it; until then a signed-in user cannot save
      French (anonymous and browser-language French work at once).
- [x] 3. One French case in the retriever's answer-quality evals (reply in fr).
- [x] 4. Frontend typecheck clean (it refuses a missing key), 235 tests pass; retriever
      268 pass. The new eval case was not run: it calls the model, and evals run by hand
      (`make evals`).
- [ ] 5. Owner: push the migration, merge. (`make evals` run 2026-10-14: 60 passed, French case included.)

## Decisions
- `supabase/tests/ownership_claims.test.sql` keeps en/es/it/ca: it replays the table as it
  was at migration 25, which is history, not the current check.
- Informal "tu" throughout, as the Spanish, Italian and Catalan copies do.
