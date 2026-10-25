---
status: active
step: supply
next: owner merges PR; decide whether Girona joins the weekly schedule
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

## Decisions
- Not added to the weekly schedule (`city_sweep.py`); the owner owns that list. The
  `DEFAULT_CITIES` note "Girona is no longer swept; its events stay" still holds.
- Tavily credits: 11 per Girona sweep, 11 per Banyoles; three Girona runs and two Banyoles
  runs today (one pair failed on the key), 55 credits.
- The barraques nights are written under the programme's names ("Carmen 113 + León Benavente
  + Ypnosi"), not the headliner alone, because that is what the page says and the time is
  right there.
