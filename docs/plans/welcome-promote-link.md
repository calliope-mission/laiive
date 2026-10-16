---
status: active
step: ownership
next: owner confirms the roadmap step and the route name (/publish), then PR to develop
---
# Welcome chips and the promoter's line

Owner's ask, 2026-10-16: new example queries on the empty chat, a line under them for whoever
is not a promoter ("do you promote live music? are you a musician? click here"), and the page
it opens: how to put an event on laiive, in pictures and a few words, with the free pro
sign-up at the foot.

## Steps
- [x] 1. Chips: electronic music this weekend in Marseille, concerts in Torino next week,
  what's on in Bergamo, in all five languages.
- [x] 2. The line under the chips, hidden from pro and admin accounts, linking to `/publish`.
- [x] 3. `/publish`: three numbered cards (hand over the event as a poster photo, a voice note
  or a text; complete the form and check it; press publish), then the pro door
  (`/auth?kind=pro`) and the way back to the chat.
- [ ] 4. Owner reviews the wording and the step; PR to develop.

## Decisions
- City names stay native (Marseille, Torino, Bergamo) in every language: the chips are sent
  verbatim and those are the names in the graph.
- Step 3 says "press publish", not "upload": that is what the button on /pro reads.
- The pro door reuses `auth.proInvite` / `auth.proCta`; nothing new to translate there.
- No new icon: the "write a text" tile is two letters, because the icon set is closed
  (brand-rules.md) and has no text glyph.
- brand-rules.md bans onboarding copy on the consumer chat; the line under the chips is the
  owner's deliberate exception, like the promoter invite on the auth page.
- The text-link class moved from `Auth.tsx` to `lib/link.ts`, so the chat line, the how-to and
  both doors share one style.
