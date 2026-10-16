---
status: done
step: launch
next: nothing; the four nights no page could place stay as they are
---
# Placeless events

Owner, 2026-10-15: some events have no venue, or their "venue" is the town's own name
("Bergamo"), so the map piles them on the city's default point and a reader sees a venue
with twenty gigs. Those nights must not show as they do now. Where the venue or the place
(a square, a park) can be found, write it and fix the graph. Where it cannot, the card
shows with no Google directions link and a note that none was found.

## What the graph holds (read 2026-10-15, 78 upcoming scheduled events)
- 41 at a "venue" that is the town's name, stamped `venue` on the town's point:
  Bergamo 19, Aix-en-Provence 6, Marseille 5, Fuveau 2, and one each in Almenno San
  Bartolomeo, Aubagne, Clusone, Colere, Lambesc, Martigues, Predore, Sotto il Monte,
  Torino. All `admin_search`, off visitbergamo.net and jds.fr listing pages that name
  only the town.
- 10 of those 41 are same-name same-day twins of an event already at a real venue
  (Candlelight ×3 at Centro Congressi Giovanni XXIII, Dire Straits Legacy and Harlem
  Gospel Choir at ChorusLife Arena, Messiah at Teatro Sociale, Le Quattro Stagioni at
  Sala Piatti, Seicento Stravagante at Chiesa di Santa Maria Immacolata, Barocco senza
  Tempo at Chiesa di San Bartolomeo, Elementes at Cineteatro S. Giovanni Bosco).
- 37 at a named venue whose pin is the city centroid (`city_centroid`): the geocoder
  missed. Five of them are at a venue called "club", which is Ink Club (inkclub.bergamo.it).
  Dieci10 Grassobbio and Cinema Teatro Nuovo carry a street address and are still on the
  centroid: a geocoder miss the repair sweep can retry.
- 4 stamped `venue` but sitting on the town's point with the town's name as address
  ("Like it", Cenate Sotto ×3; "Fondaco del Sale", Bergamo): mis-stamped, not caught by
  any precision rule.

## Steps
- [x] 1. Code: the retriever sends no coordinates for a `city_centroid` pin or for a venue
      named after its city (`rows_to_cards`, same door as `suspect`); the map places only
      exact pins and counts the rest in the sheet's "without a place" line; the card's
      directions link needs a place (`hasPlace` in `lib/eventText.ts`): to the door when
      the pin is the venue's own, to the venue's name otherwise, and a note
      (`cards.noDirections`, five languages) when there is none. Tests on all three.
- [x] 2. Research (2026-10-15, a background agent, 72 page reads): the source pages for
      the 31 lone town-venue events. What it found, by what to do with it:

      **Venue found, date matches (relink, step 3c).** "high" is the event's own detail
      page; "medium" is a search snippet of a page that refused the fetch.
      | event | city, date | venue found | address | conf. |
      |---|---|---|---|---|
      | Magic Malik Orchestra | Aix, 16 Oct | Le Petit Duc | 35 rue Emile Tavan | high |
      | Concert - Wuppertaler Kurrende | Aix, 20 Oct | Cathédrale Saint-Sauveur | 34 place des Martyrs de la Résistance | high |
      | Concert - Anne Sylvestre | Aix, 24 Oct | La Mareschale, maison de quartier d'Encagnane | 27 avenue de Tübingen | high |
      | Concert - NKA POP-TRAD des Balkans | Aix, 17 Oct | La Mareschale | | medium |
      | Tchitchoubal | Aix, 25 Oct | Parc Jourdan (a park; rain fallback brasserie AquaeMaltae) | | medium |
      | Concert pour la Paix | Aubagne, 17 Oct | Théâtre Comœdia | | medium |
      | Extravagant 17th Century | Bergamo, 16 Oct | Beata Vergine del Giglio | viale Papa Giovanni XXIII 13 | high; its Italian twin Seicento Stravagante already sits at Chiesa di Santa Maria Immacolata (dedup plan) |
      | Papa Roach – Rise Of The Roach | Bergamo, 14 Nov | ChorusLife | via Carlo Serassi 26 | high |
      | La morte del cor penitente | Clusone, 24 Oct | Piazza del Paradiso (a square) | | high; its English twin sits at Chiesa della Beata Vergine del Paradiso, centroid |
      | Des Rivages | Fuveau, 19 Oct | Salle La Galerie | rue Marius Moustier | high |
      | Concert Jazztet | Lambesc, 24 Oct | Espace Sévigné | place des Etats Généraux | high |
      | Just listen! #5 | Marseille, 16 Oct | Salle Musicatreize | | medium |
      | Les concertos d'azur | Marseille, 18 Oct | PIC Télémaque | 36 montée Antoine Castejon, 13016 | medium |
      | Des rivages de Maluca Beleza | Marseille, 21 Oct | Espace musical Hypérion | 2bis avenue Maréchal Foch | high |
      | VIREVOLTE | Martigues, 24 Oct | Salle Jacques Prévert | | medium |
      | L'arpa di Letizia Belmondo | Torino, 19 Oct | Teatro Juvarra | via Filippo Juvarra 13 | high |
      | the five "club" nights | Bergamo | Ink Club | via Carducci 4/b | high (the site's own page) |

      **Address found, venue is a twin already in the graph (cancel the town copy, give
      the twin its address, step 3a/3b).** Notte della Cultura sul Lago d'Iseo (Bergamo
      17 Oct) and Culture Night on Lake Iseo (Predore 17 Oct): via Arrio Muciano 14,
      Predore, no venue name on the page; the graph's third copy is at Auditorium Civico
      Predore (centroid). Concerto Organistico: John Challenger (Sotto il Monte 17 Oct):
      via Colombera 5; the page's "venue" is the organ's name; the twin at PIME (centroid)
      is the building.

      **The graph row is wrong beyond the venue: the detail page gives another date, and
      often another town.** Relinking would leave a wrong night; cancel and re-sweep from
      the detail pages instead (the visitbergamo listing extraction shifts dates, which is
      the extraction-optimizer plan's problem, not this one's).
      | event | graph says | page says |
      |---|---|---|
      | Ararat Ensemble Orchestra live | Bergamo, 18 Oct 21:00 | Casnigo, 17 Oct 21:30, Circolo Fratellanza di Casnigo, via Trento 10 |
      | Acclamazioni devote | Bergamo, 23 Oct | Clusone, 17 Oct 20:45, Chiesa di San Defendente |
      | Zuzana Ferjenčíková | Bergamo, 24 Oct | 23 Oct 21:00, Basilica di Santa Maria Maggiore, piazza Duomo |
      | Trovesi & Remondini | Bergamo, 4 Nov | Sarnico, 24 Oct 21:00, Pinacoteca Gianni Bellini, via San Paolo 8 |
      | Vivaldi's Four Seasons | Bergamo, 14 Nov | 7 Nov 20:30, Sala Piatti; the Italian twin of 7 Nov is already at Sala Piatti, so this one is a wrong-date duplicate |
      | Fiorella Mannoia | Bergamo, 25 Nov | 21 Nov 21:00, ChorusLife |
      | Gigi D'Alessio | Bergamo, 4 Dec 20:30 | 25 Nov 21:00, ChorusLife Arena |
      | New Year's Choral Concert in the Scalve Valley | Colere, 4 Dec | 4 Jan 2027 20:30, the parish church, piazza Risorgimento |

      **Not found (leave; the card says "no directions found").** Chilly Gonzales en
      concert (Aix 16 Oct: not on the day page, jds lists only Bordeaux 24 Oct; likely a
      phantom), Récital Gabriel Fauré Requiem (Fuveau 18 Oct: one snippet says église de
      Fuveau 17h, unconfirmed), GMG trio (Marseille 17 Oct), Récital de piano à quatre
      mains (Marseille 18 Oct).
- [x] 3. The relink door (owner OK'd 1-4 on 2026-10-15): `update_event` takes `venue`
      (+ `address` beside it), MERGEs the venue by name in the event's own city with the
      writer's geocode chain, moves `HOSTED_AT` in the SET's own query, re-probes the dedup
      key on the new door and refreshes the embedding; the pusher hands it its geocoder.
      Tests in `services/shared/tests/test_updates.py`.
- [ ] 4. The writes, owner's hands (the agent's token mint was refused by the permission
      layer, 2026-10-15): the local pusher (:8003, branch code) and a local gateway
      (:8010, `PUSHER_URL=http://127.0.0.1:8003`) were left running in the session; the
      batch is `writes.py` in the session scratchpad, next to `jwt.py`, and goes through the
      gateway as admin so the audit rows land. Then `recheck_venue.py` from
      `services/search` for "Dieci10 Grassobbio", "Cinema Teatro Nuovo", "Like it",
      "Fondaco del Sale". What it writes: 21 cancels (10 twins, 8 wrong dates, 3 town
      copies), 2 venue addresses, 21 relinks (16 found, 5 Ink Club).
      - [x] `writes.py cancels`: 21 of 21 updated, no warnings (owner, 2026-10-15). The
            census read back 56 placeless nights, down from 78.
      - [x] `writes.py relinks` (owner, 2026-10-15): 18 of 21 updated. The first three
            calls (Le Petit Duc, Cathédrale Saint-Sauveur, La Mareschale for Anne
            Sylvestre) got a 500: the pusher's idle Aura connection had been reset and
            the DNS flap (`dev-box.md`) hit its reconnect; the fourth call onward went
            through. Ink Club now holds its five nights with a `venue` pin at via
            Carducci; ChorusLife Arena has eleven and its address; Beata Vergine del
            Giglio is pinned at the Immacolata address, as foreseen.
      - [x] `writes.py addresses`: 0 of 2, the same DNS flap.
      - [x] `recheck_venue.py` on the four: Dieci10 Grassobbio is re-pinned (`venue`,
            six nights) and so is Auditorium Civico Predore, which the bounded backfill
            picked up on the way; PIME stays on the centroid (its address is in the
            retry below). The run died on the flap before Cinema Teatro Nuovo, "Like it"
            and Fondaco del Sale: their stamps are cleared and not re-set, and an
            unstamped pin is a trusted one to the retriever, so those five nights are
            back on the town's point until the backfill reaches them. The "club" venue
            node is left with no nights.
      - [x] `writes.py retry` (owner, 2026-10-15, 22:15): five 401s. The admin token
            lives an hour and had been minted at 21:10; mint one right before each run.
            The second `recheck_venue.py` did not reach the three venues either (their
            stamps are still empty): the sweep's selection is bounded to twice the
            names cleared, ordered misplaced-first and otherwise arbitrarily, and the
            backlog is 20 eligible venues, so clearing a stamp does not get a venue to
            the front of the queue. Noted in `dev-box.md`'s recheck line.
      - [x] `jwt.py`, `writes.py retry`, `writes.py backfill 25` (owner, 2026-10-15,
            22:23). The retry: 1 of 5 (Anne Sylvestre at La Mareschale); the other four
            hit the DNS flap again on the pusher's first calls after a pause. The
            backfill: "Like it" and Fondaco del Sale are stamped `city_centroid` and off
            the map; three Marseille venues (Auditorium de la Cité de la Musique,
            L'Estaminet, Le Cabaret Aléatoire) got real pins; the backlog is 11. Cinema
            Teatro Nuovo could not be geocoded (the flap, most likely) and the sweep
            left its stamp NULL, which the retriever trusts as a real door: a hole in
            the repair sweep, closed in this PR (the "could not geocode" stamp names a
            pin on the city's own point `city_centroid`; test in search's
            `test_api.py`). The census is 27, from 78.
      - [x] `writes.py retry` (owner, 2026-10-15, 22:36): 5 of 5. Auditorium Civico
            Predore and PIME have their addresses, Magic Malik Orchestra is at Le Petit
            Duc and the Wuppertaler Kurrende at the Cathédrale Saint-Sauveur. The
            in-process retry on a DNS 5xx held.
      - [x] Cinema Teatro Nuovo's re-worded address (added to the batch after that
            run): sent with the venue-pins plan's address pass; OSM has no door for it,
            and the repaired sweep stamped its pin `city_centroid`.
- [x] 5. Census at the end (2026-10-15, 23:16): 24 placeless nights, down from 78. Four
      are at the town's name, the ones no page could place (Chilly Gonzales, the Fauré
      Requiem, GMG trio, the four-hands recital); twenty are at a named venue the
      geocoder could not pin, hidden from the map with a directions link to the venue's
      name; none is unstamped. Every write of step 4 landed.

## Decisions
- The retriever drops the coordinates rather than the frontend hiding them: every reader
  of `events.result` gets the same answer, and the card still carries its precision so it
  can say "exact address" was not stated. The map filters `city_centroid` as well, so a
  card from another path never lands on the centroid either.
- "Venue is the city" is decided by `norm(venue) == norm(city)`, the same test the card's
  `placeOf` already used to avoid printing "Bergamo, Bergamo".
- The hollow ring for a city-centre point (map-mode plan) goes: it was the thing that
  read as a venue with twenty gigs.
- Every card now has a read-more: the way there, or the note that there is none, lives in
  it (the third look put the directions there; a card with no description had one already
  when it had coordinates).
- Language twins (Seicento Stravagante / Extravagant 17th Century, La morte del cor
  penitente / The Death of the Penitent Heart, Notte della Cultura / Culture Night on Lake
  Iseo, the two Concerto Organistico) are the dedup plan's, not this one's.
