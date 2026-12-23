---
status: done
step: launch
next: none
---
# Share event card

Branch `feat/share-event-card`, rebased on develop 2026-10-13.
Share icon on the card: WhatsApp, Instagram (copies + opens the app), Facebook (sheet on
phones), device sheet, copy link. The link is `laiive.com/?event=<uid>`.

## Steps
- [x] Push and PR (2026-10-13). Owner, same day: the share icon sits before tickets;
      map and save are icons only; the card reads name / artists not in the name /
      genres · place · date.
- [x] `/api/events` becomes anonymous GET-only; the live gateway still answers 401. Deploy the
      gateway before or with the SPA.
- [x] Add a Simple Icons (CC0) line to `THIRD_PARTY_NOTICES.md`.
- [x] (owner, 2026-11-11: checked on the phone, finished) Test on real phones: WhatsApp from iPhone Safari, the Facebook icon on an iPhone with the
      app, a link inside Instagram's in-app browser on Android.
