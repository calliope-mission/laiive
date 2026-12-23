---
status: done
step: supply
next: none; the weekly sweeps outside Bergamo wait in scheduler.md for the owner's word
---
# Sweeps of 2026-11-05: Bergamo, Torino, Marseille, San Francisco

A side task (owner, 2026-11-05): feed the graph in the three swept cities, and open San
Francisco, the first city outside Europe, with a "this weekend" chip.

## Steps
- [x] English phrasings for San Francisco (`ENGLISH_TEMPLATES` in `discovery.py`).
- [x] A fourth example chip, "concerts this weekend in San Francisco", in all five languages.
- [x] One dry-run sweep each (6-17 Tavily credits each, 48 in all, plus 8 for the Bergamo re-sweep).
- [x] Approve by index after reading the candidates: 226 events written, 0 errors.
- [x] The chip's question on production answers with this weekend's San Francisco shows.
- [x] Search container back without the dry-run override (auto-write on again).
- [x] PR to `develop`: #259, `make check` passed.
- [x] Merged (#259) and released as v0.19.0 (#260): the chip is on laiive.com.
- [x] `flows/serve.py` started, so the weekly sweeps (San Francisco among them) fire.
      Replaced (owner, 2026-11-12, "we will focus on bergamo by now"): `serve.py` schedules
      the Bergamo sweeps only; San Francisco, Torino and Marseille spend no Tavily credits
      until the owner brings them back (`scheduler.md`).

## Sweeps
- Aura's host stopped resolving in the container during the first four sweeps: 458 of 510
  dedup probes failed. Re-probed read-only in the container afterwards.
- San Francisco (edca5dc7): 100 candidates, 83 written. Dates checked against August Hall's and
  JamBase's pages: all right. Left out: 10 Live Nation rows placed in Budapest, rows with no
  venue, a play, an Instagram row, Countess Luann.
- Torino (545e0619): 95, 41 written. Left out: Milan/Rome/Florence/Bologna rows, the second copy
  of each Blah Blah night, talks. Dates in conflict, left out: Anna Castiglia (guidatorino 5 Nov,
  the venue 6 Nov, the graph holds one), Dov'è Liana (guidatorino 11 Nov, the venue 12 and 13).
  Ariete at "Teatro Concordia, Torino" left out: the hall is in Venaria Reale.
- Marseille (85ebce47): 195, 59 written. Left out: comedians, musicals, Lyon/Geneva/Toulon, rows
  whose venue is the city, "similar" rows that were the same night. Ibeyi: the graph and Songkick
  say 7 Nov, Espace Julien says 21 Nov. Left as is; worth a look. This Will Destroy You: Songkick
  8 Nov, Le Molotov 8 Dec; the Molotov date was written.
- Bergamo, first sweep (c3108281): Druso gave 2 nights of 17. Not approved; left in dry run.
- Bergamo, re-sweep (4ebde584): 156, 43 written, 15 of them Druso's.

## Decisions
- San Francisco is swept weekly (owner, 2026-11-05): `san-francisco-weekly`, Wednesday 13:00
  Madrid time, three hours after Marseille. The schedule fires only while `flows/serve.py` runs.
  Stopped before it ever fired (owner, 2026-11-12): Bergamo only for now.
- Druso is read in the browser (2026-11-05): Tavily's copy of /event-list was September's
  programme. The browser read all 17 upcoming nights (the flea market rightly dropped).
  The tests that used Druso as their Tavily-extracted agenda now use Daste.
