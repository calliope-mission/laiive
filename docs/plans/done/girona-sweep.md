---
status: done
step: supply
next: none; whether Girona joins the weekly schedule is the owner's call
---
# Girona and Banyoles sweep

Owner (2026-10-25): a search for Girona and Banyoles for the next weeks. Fires de Sant Narcís
(Girona, 23 Oct - 1 Nov, barraques at La Copa) and the Festa Major de Sant Martirià
(Banyoles, 22-26 Oct, barraques).

## What the code said
- Neither city was in `FOREIGN_CITIES`, so both would have been swept in Italian with
  `country=italy` (the Marseille lesson: wrong-language queries reach 2-3/9 local sites).
- The extractor's date check knew Catalan months and "d'octubre" (2026-10-20) but no Catalan
  weekday, and a title-first page is read as one 12,000-character head cut.

## Steps
- [x] 1. Catalan set in `services/search/agent/discovery.py`: `CATALAN_TEMPLATES` (6 Catalan,
      1 Spanish), `CATALAN_MONTHS`, Girona and Banyoles in `FOREIGN_CITIES` with
      `country=spain`, `language=ca`. Same learning-store bypass as French.
- [x] 2. Vouched sources in `SEED_SOURCES`: the council's Fires programme
      (web2.girona.cat/fires, advanced), La Mirona in Salt (lamirona.cat/concerts), Surt de
      Casa's Girona music agenda and the Banyoles culture agenda's Festa Major page.
      Not readable: firesdegirona.com, auditorigirona.org, canalajuntament.cat (DNS flaps
      on this box); web2.girona.cat/agenda is JavaScript ("Carregant..."); festesbanyoles.cat
      loses its day headings in Tavily's text (16 dates in 50,000 chars), so it is refused.
- [x] 3. Test: both cities are searched in Catalan, in Spain, and teach the store nothing.
- [x] 4. Container rebuilt with `SEARCH_SWEEP_AUTO_WRITE=false` (scratchpad override).
      Census before: 1019 events, 545 upcoming; Girona 25 upcoming (6 in 14 days), Salt 26,
      Banyoles 1.
- [x] 5. Dry runs. First try failed at extraction: the OpenAI key in the root `.env` had
      expired (401). Owner rotated it; container recreated.
      Second try: Girona 70 candidates (50 exists, 20 new), Banyoles 11 (9 new). Checked
      against the official programme: the Fires page yielded only 2 of its ~45 concerts
      (title-first, so only the first 12,000 chars were read, which end on 25 Oct), and the
      timeout.cat copies of the barraques nights said 22:00 where the programme says 22.30.
- [x] 6. Fix, measured on the page's real Tavily text before the rerun:
      - `_entry_chunks` cuts at a date line even behind table or list markup ("| Dissabte
        24 d'octubre |"); Catalan weekdays join `_WEEKDAYS`.
      - With day chunks alone the model dated every row of "Dijous 29 d'octubre" today, in
        two runs out of two. So `preparse.stamp_day_headings` writes the heading's ISO date
        onto each row in code (the weekday picks the year, as the Ink Club resolver does);
        the seed flag is `day_headings`. After it: 50 drafts, every spot-checked date and time
        equal to the programme (Nyisquels 29 Oct 13 h, Teràpia de shock + Els Amics de les
        Arts + El Diluvi 29 Oct 22.30, Hartz 31 Oct 13 h, Orquestra Maribel 1 Nov 17.30).
- [x] 7. Girona rerun (`ba7370ba`): 100 candidates, 49 exists, 51 new. Approved 36 by index:
      4 La Mirona nights, 31 Fires concerts from the official programme, Martirio (Temporada
      Alta, 7 Nov), Alejandro Esperanza Trio (Sunset Jazz Club, Instagram, unconfirmed).
      Skipped: the timeout.cat and concerts.cat copies of programme rows (worse times or
      names), a talk ("Ana Ibáñez"), four rows without venue, a 27 Oct Falzon jam the
      programme does not carry. Banyoles (`5d84684d`): approved 1 (Cor de Cambra Noctes,
      29 Nov); the rest had no venue, a series name as venue, or were Instagram posts.
      37 created, 0 failed. 8 venues fell to the city centroid (Sunset Jazz Club, Envelat,
      La Copeta, Plaça de Sant Pere...).
- [x] 8. Census after: 1056 events, 570 upcoming; Girona 55 upcoming (37 in 14 days), Salt 30,
      Banyoles 2. Container back without the override.
- [x] 9. Commit on `feat/girona-sweep`, PR #225 to `develop`.
- [x] 10. Owner (2026-10-25): geocode the venues. Four sat on the centroid (Sunset Jazz Club,
      La Copeta, Envelat (plaça Miquel de Palol), Teatre Municipal de Girona): OSM has no POI
      for them by name. Given a street address through `PATCH /api/venues/{uid}` on the prod
      gateway as admin, the writer's chain re-geocoded each to `venue` precision: Carrer de
      Jaume Pons i Martí 12, Plaça de Miquel de Palol, Passeig de la Devesa, Plaça del Vi 1.
      Plaça de Sant Pere, La Copa, Parc del Migdia and the rest were already placed right.
- [x] 11. "Concerts at barraques de Girona?" found nothing (owner, 2026-10-26). Read:
      the classifier files "barraques de Girona", "fires de Girona", "festes de Girona" and
      "fires de sant narcis" as `group` (live, 4 of 4; "barraques de girona tonight" lost the
      name and became Girona tonight, which lists the same nights). The graph's group is
      `Fires de Girona` (festival, ES:girona, 30 nights, 28 upcoming) with NO aliases, so the
      resolver matched none of the other names and sent them to the vector leg. The fix is
      data: the group's aliases. The writer's `update_event` ignored an edit that kept the
      group's name and only added aliases ("Nothing changed"), so now new aliases count as
      a change (`cur_group_aliases` read, `changed["group"].new` lists them; test in
      `test_updates.py`). Offline, with the aliases, the resolver reads every phrasing as
      `Fires de Girona`. The edit itself is an Aura write, run by the owner through the
      writer's edit path (one night is enough, the clause appends the aliases to the group):
      `cd services/retriever && uv run --no-sync python -m agent.scripts.backfill_group
      '{"name": "Fires de Girona", "kind": "festival", "aliases": ["Fires de Sant Narcís",
      "Fires i Festes de Sant Narcís", "Festes de Girona", "Barraques de Girona",
      "Barraques"]}' b05e6312-f04c-4a4e-aed0-eee0d8697aad`.
      Not in the group: Pink Martini, Cobla La Principal de la Bisbal, Música Antiga de
      Girona, Cor Maragall (Palau de Congressos, from its own agenda) and the Sunset's
      Alejandro Esperanza Trio (its own group `JAZZ FIRES`); left as they are.
      Ran 2026-10-26 (owner's OK) with six names: Barraques, Barraques de Girona, Festes de
      Girona, Festes de Sant Narcís, Fires de Sant Narcís, Girona Fires; the group kept its
      30 nights. Live through the pipeline: "Concerts at barraques de Girona?" and "festes de
      sant narcis concerts" both answer the 28 upcoming Fires nights. Word order ("girona
      fires") is plans/name-aliases.md.
- [x] 12. Owner (2026-10-30): sweep Girona and Banyoles again. Dry runs, approved by index.
      Census before: Girona 37 upcoming (21 in 14 days), Salt 29, Banyoles 1.
      - Girona `81013139`: 81 candidates, 29 "new", but 20 of La Mirona's were already in
        the graph: told "Sala La Mirona, Salt (Girona)", the model wrote Girona as the city,
        the graph holds them in Salt as "La Mirona" / "Mirona Clubs", and the probe keys on
        the hall or the town. Surt de Casa's three rows were in Olot and Blanes, at halls
        the model made up. Approved 3: Drakofarra (Fires, 30 Oct), and two Sala Las Vegas
        nights, which turned out to be in Sant Feliu de Guíxols (see the last step).
      - Fixed the source notes (La Mirona: venue and city outright; Surt de Casa: its town
        line is the city, no venue) and moved Banyoles to the culture agenda's home page.
        Measured on the live text, three runs each: 31 of 31 La Mirona nights in Salt; Surt
        de Casa in Olot and Blanes with no venue; Banyoles 0, rightly (talks, cinema).
      - Girona `f4500c0d`: 88 candidates, 71 exists. Approved La Mirona's 3 new nights
        (Primera Gresca, Radikal Fest, The Tyets), on the existing Salt hall. Skipped
        Temporada Alta's rows: dated 1-4 Nov in a row, the invented-dates pattern; the graph
        has Momi Maiga on 8 Nov and the Black Heritage Choir on 8 Dec from better pages.
      - Banyoles `07b55efd`: 4 new, none writable (no venue, an Instagram handle as venue).
        Not swept again: the new page has no music this fortnight.
      Census after: Girona 40 upcoming (24 in 14 days), Salt 32, Banyoles 1.
- [x] 13. Sala Las Vegas is in Sant Feliu de Guíxols (Carrer de Cristòfol Colom 11), ~35 km
      out, yet its two nights were written in Girona (691d1775 Halloween Techno Party,
      4ef80a18 Seattle Supersonics): its own page names no town and the draft takes the
      swept city. The edit route keeps an event in its city, so both were hidden (status
      `cancelled`, owner OK, 2026-10-30); the probe still matches them, so no sweep
      writes them again.
- [x] 14. Songkick's Girona page as a source (owner OK, 2026-10-30), read for its
      schema.org events like Bergamo's: 12 shows, 7 in Girona, 7 of 7 read right. It puts
      La Mirona in Girona; a note saying Salt lost to the row's own city three runs of three,
      so its La Mirona rows are left out at review (lamirona.cat carries them). Girona
      `ad7fa5f7`: 5 written (Marco Mezquida and Ara Malikian at the Auditori, Paxòfon &
      Covers twice at McKiernans, Orchestra Fireluche at La Planeta).

## Decisions
- Closed by the owner, 2026-11-07.
- Not added to the weekly schedule (`city_sweep.py`); the owner owns that list. The
  `DEFAULT_CITIES` note "Girona is no longer swept; its events stay" still holds.
- Tavily credits: 11 per Girona sweep, 11 per Banyoles; three Girona runs and two Banyoles
  runs today (one pair failed on the key), 55 credits.
- The barraques nights are written under the programme's names ("Carmen 113 + León Benavente
  + Ypnosi"), not the headliner alone, because that is what the page says and the time is
  right there.
