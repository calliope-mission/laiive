---
status: done
step: supply
next: none; the twin halls a weekly Songkick read of Madrid would make wait in dedup.md
---
# Madrid sweep: the weekly slot, and a deeper search by hand

Owner (2026-12-23): "Launch a search for Madrid now, include it at the list of cities that have
usual searches." Then: "do a deeper search to find the concerts at madrid and add them to the 155
rows after checking they were not already there. then review them against the rules and ask me
before to aprove showing me your doubts."

The step is `supply` by the precedent of the Marseille and London sweep plans (not asked).

## Steps
- [x] Madrid on the weekly calendar, in Spanish (PR #352; `scheduler.md` holds that decision).
- [x] First sweep, a dry run: report `fc104e79`, 156 candidates, 155 new, 8 Tavily credits.
- [x] Deeper search from Claude Code, 23 December to 28 February: five searchers (rock and
      indie halls, jazz and songwriter rooms, clubs, city listings and festivals, classical and
      theatres) read each hall's own page where it has one. About 2,650 raw rows.
- [x] Merged with the report and the graph (one upcoming Madrid event, Mon Laferte): 842
      twins dropped, 1,806 rows left beside the report's 156.
- [x] Reviewed against the rules of `done/sweeps-2026-12-13.md`; 130 kept rows opened again
      on their live page, 105 readable, all 105 showing the act and the date.
- [x] Owner's answers on the seven doubts, and the OK to write (Decisions).
- [x] Written through `graph.write_event` in the search container: 1,774 sent, 1,774 created,
      none refused. 11 address lookups (Tavily). Census after, read only: 4,401 events, 2,364
      upcoming; Madrid 1,731 upcoming in 138 halls, 242 of them in the next seven days;
      Humanes de Madrid 9.
- [x] Report `fc104e79` dismissed with the owner's OK (2026-12-23), through the local gateway.
      An approve would have written its rows a second time under Songkick's hall names
      ("Cafe Berlin - Old Location"), as twin halls.
- [x] PR #352 merged (owner, 2026-12-23).
- Moved to `dedup.md`: before `madrid-weekly` first fires with auto-write on, Songkick's
  spellings of a hall are not the graph's, and a twin night under another wording of its
  name passes the probe.

## What was left out (187 rows)
- 116 nightly listings with no act named ("Concierto de Blues" at La Coquette 59 times,
  "Noches de Piano Jazz", "Noche de versiones", open mics with no name).
- 16 dance-led shows (Teatro Real's Flamenco Real, the Ateneo's dance evenings, a tablao).
- 10 club nights whose hall's town nothing confirmed; 9 nights at Fulanita de Tal, where
  nothing says the act is music.
- Family shows, a listening party, a record presentation, a fashion show, a date printed as
  2026, rows that clash with the hall's own page, twins found by hand.
- From the report: Marmozets twice (Muse's opening act), "Disney", "Cabaret" at 08:46, Bresh
  (a party brand), a row named after its hall, three twins, "Piano Jazz" seven times, and
  Martin Bruhn, Simuladores and anti idols, where the hall's own page shows another night.
- Mad Cool Festival, a whole July festival as one row (owner).

## Decisions
- Owner, 2026-12-23, on the doubts. They hold as review rules for Madrid until changed:
  - Candlelight concerts are written, with no performers named (98).
  - A bar set after midnight is filed under the evening before: the listed day at 23:59,
    the real hour in the description (60; Thundercat, Honky Tonk, Rincón del Arte Nuevo).
  - House shows with no performers named are written (47; "Noches de Bohemia" at Recoletos).
  - Staged opera and zarzuela are written (29), format `other`.
  - "Wah!", the nightly dinner show at IFEMA, is written (16).
  - Fabrik is written under its own town, Humanes de Madrid (9), as Oakland is.
  - A festival as one row stays out.
- Every row went through the writer, none through an approve of the report: the writer merges
  a hall on its name, and the report spells halls Songkick's way. Each hall has one name in
  the drafts ("Café Berlín", "Sala But" for Ochoymedio, "Sala Mon Live"). Kept apart on
  purpose: Movistar Arena and La Sala del Movistar Arena, Sala Wagon and LAB theClub, the
  Ateneo and Café Central Ateneo, The Music Station and its Gran Teatro.
- 24 report rows had no hour (Songkick prints none) and took the hour of the hall's own page.
  A row with no hour anywhere is written with its day only.
- Rows of Madrid en Vivo (the halls' own association), conciertos.club, Xceed and a mirror of
  Resident Advisor are written on that one site's word: 462 rows nothing else confirms.
- Artists are left empty where a listing's title is a night's name and not an act's.
- Three halls sit on a town's centre: Fabrik (the geocoder files its street under Madrid and
  the writer refuses a pin outside the town), Global Club and Club Canopy.
- Not read: Resident Advisor, Dice, Time Out and entradas.com refuse automated reads;
  CaixaForum too. Some halls have no agenda of their own (Sala Mon, Vesta, Caracol).
