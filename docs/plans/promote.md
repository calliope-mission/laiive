---
status: active
step: promote
next: release; then the next job on the promoter's way in
---
# Promote: the promoter's way in

Owner's ask, 2026-10-16: new example queries on the empty chat, a line under them for whoever
is not a promoter ("do you promote live music? are you a musician? click here"), and the page
it opens: how to put an event on laiive, in pictures and a few words, with the free pro
sign-up at the foot. The `promote` step holds this and the later jobs on the same way in.

## Steps
- [x] 1. Chips: electronic music this weekend in Marseille, concerts in Torino next week,
  what's on in Bergamo, in all five languages.
- [x] 2. The line under the chips, hidden from pro and admin accounts, linking to `/promote`.
- [x] 3. `/promote`: three numbered cards (hand over the event as a poster photo, a voice note
  or a text; complete the form and check it; press publish), then the pro door
  (`/auth?kind=pro`) and the way back to the chat.
- [x] 4. Owner's review (2026-10-16): the route is `/promote`, "press publish" stays, the line
  stays hidden from pro and admin, the exception goes into brand-rules.md, `promote` is a new
  roadmap step before `launch`.
- [x] 5. PR #189 to develop, merged 2026-10-16.
- [ ] 6. Release.

## Decisions
- City names stay native (Marseille, Torino, Bergamo) in every language: the chips are sent
  verbatim and those are the names in the graph. A reader who types the name in their own
  language is covered already, with no dictionary: the resolver asks Nominatim for the local
  name before it fuzzes, so "Marsella" reaches Marseille
  (`services/retriever/agent/resolver.py`, proved by
  `tests/test_resolver.py::test_an_exonym_is_the_local_name_nominatim_gives`).
- The route is `/promote`, not `/publish` (owner, 2026-10-16): the word is reusable for the
  later jobs on this way in. The third card says "press publish", because that is what the
  button on /pro reads.
- The pro door reuses `auth.proInvite` / `auth.proCta`; nothing new to translate there.
- No new icon: the "write a text" tile is two letters, because the icon set is closed
  (brand-rules.md) and has no text glyph.
- brand-rules.md bans onboarding copy on the consumer chat; the line under the chips is the
  owner's exception, written there on 2026-10-16.
- The text-link class moved from `Auth.tsx` to `lib/link.ts`, so the chat line, `/promote` and
  both doors share one style.
- Second review (owner, 2026-10-16): the three steps wear cyan, the colour of where they lead,
  the one cyan on the consumer side (written into brand-rules.md); the title says "3 fases" and
  the first step "sube tu evento" ("upload"), in every language; `auth.proCta` now reads
  "regístrate gratis como pro y tus conciertos entran directos en laiive y se muestran en
  primera línea", on the auth door and on `/promote` alike.
