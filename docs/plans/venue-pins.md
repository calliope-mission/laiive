---
status: active
step: supply
next: owner OKs the backfill run that re-pins Bergamo and Padova and re-asks the five far venues
---
# Venue pins must be right

Owner, 2026-10-15: Dieci10 in Bergamo (via G. Quarenghi) was drawn at Laxolo, a
hamlet 16 km up the Brembana valley. Very bad for a reader. A venue may have no pin;
it may not have a wrong one.

## What was wrong (read 2026-10-15)
- Nominatim answers "Via G. Quarenghi 42, Bergamo" with a street of that name in
  Laxolo (Val Brembilla). Every query form agreed, the answer was 13.5 km from the
  City's point, inside the 25 km guard, and the venue was stamped `venue` and never
  looked at again: the repair sweep only re-asks a `venue` pin beyond 25 km.
- The City of Bergamo itself sat on the province's point, a road above Nembro, 9.5 km
  from town: the plain lookup for "Bergamo" ranks the province above the city. Every
  centroid fallback, every plausibility reference and the "near Bergamo" circle used it.
  Padova is the same case (7.1 km). The other 50 City nodes are right.
- Five pinned venues sit further than 12.5 km from their city's real point: oratorio
  Castro (32.7 km, the town is Castro, not Bergamo), Cec les Heures Claires in Istres
  (21.3 km), Piazzale degli Alpini in Bergamo (20 km, it is by the station), Dieci10
  Bergamo (14 km), Sonnenraum in Berlin (13.1 km, may be right).

## Steps
- [x] 1. Geocoder (`laiive_shared/geocode.py`): `geocode_city` takes the first city,
      town or village among the top answers, never the province, with its own cache
      key; every answer carries the town it is in (`localities`, from Nominatim's
      address block); `geocode_venue` refuses an answer that is not in the town it was
      asked for, and keeps the distance guard alone for cache entries from before.
      The writer's three city lookups and the backfill's use `geocode_city`. Tests in
      `test_geocode_town.py`.
- [x] 2. Repair sweep (`search/agent/graph.py`): a city pass first, moving a City more
      than 2 km from the settlement lookup's point (Bergamo and Padova; the hand-placed
      seed points of Berlin and Barcelona are under a kilometre and stay); venues beyond
      12.5 km from their city are re-selected and re-asked under the town rule, and one
      that cannot be re-found is stamped `suspect`, which the retriever does not draw.
      `cities_repinned` in the stats. Tests in search's `test_api.py`.
- [ ] 3. Owner runs the backfill (`writes.py backfill 25` in the session scratchpad,
      after `jwt.py`): Bergamo and Padova move, the five far venues are re-asked. Then
      the read-only `pins_audit.py` again.
- [ ] 4. Dieci10 Bergamo: if the town rule finds no answer in Bergamo for via Quarenghi
      (OSM may lack the house number), the pin goes `suspect` and the 18 nights are off
      the map with a directions link to the venue's name. The venue edit with the full
      street name ("Via Giacomo Quarenghi 42") is the fix then.
- [ ] 5. `status: done`, move to `done/`.

## Decisions
- The town rule is strict: a venue in Grassobbio that a listing filed under Bergamo is
  refused and falls to the centroid, hidden with a name link, rather than pinned right
  under the wrong city. No pin beats a wrong pin; the listing's city is the thing to fix.
- The retriever's own lookups stay on the plain `geocode`: an asked neighbourhood
  ("Kreuzberg") is not a settlement, and an asked city is answered from the City node,
  which the city pass puts right.
- A duplicate City "ponteranica, BG" exists beside "Ponteranica" (same point). The dedup
  plan's.
