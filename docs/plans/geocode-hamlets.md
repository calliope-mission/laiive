---
status: active
step: supply
next: the pusher gets the rule with the next deploy (PR #367 merged 2026-12-25)
---
# Halls in a hamlet are refused as "not in town"

Found 2026-12-25 on Ninfea (Via Guglielmo Marconi 65, Sorisole). The map service finds the
street, the geocoder refuses it, and the hall is pinned on the centre of the town.

## Cause

- `GeocodeResult.in_town` compares the asked town with the address fields `city`, `town`,
  `village` and `hamlet`.
- In a hamlet Nominatim fills those with the hamlet: `village: Petosino`, `hamlet: Brughiera`.
  The comune, Sorisole, is in no field at all. It is only in the display name:
  "Via Guglielmo Marconi, Brughiera, Petosino, Sorisole, Bergamo, Lombardia, 24010, Italia".
- Reading the whole display name is wrong: it holds the province too. "Laxolo, Val Brembilla,
  Bergamo, Lombardia" would pass for Bergamo, the mistake of 2026-10-15.

## Rule

For an answer in Italy, the town also counts when it is a part of the display name, after the
country, the postcode, the region and the province are cut from its end and the place's own
name from its start. It reads what the cache already holds, so no cache key changes.

If a display name carries no province, the cut takes the comune off and the answer stays
refused, as before. The rule can miss a hall; it does not take the province for the town.

## Measured (2026-12-25, read only, on the cached answers)

101 halls have an address and only the town's centre as a pin.

- 5 are accepted by the rule, all in the right comune: Ninfea and Centro Pensionati (Sorisole),
  Chiesa Parrocchiale (Oltre il Colle), Chiesa Parrocchiale (Serina), Quei Bravi Ragazzi
  (Brembate).
- Still refused, rightly: Cisano Bergamasco, Casnigo and Cividate al Piano asked as Bergamo,
  Sesto San Giovanni asked as Milano.
- 62 have no answer from the map service at all. This plan does not touch them.
- Portugal has the same shape with no region to cut: Barreiro and Maia would be accepted,
  Póvoa de Varzim asked as Porto would not. Not built.
- Spain is out: the province of Barcelona carries the city's name, with a comarca between.

## Steps

- [x] 1. The rule in `in_town`, with tests.
- [x] 2. Suites of shared, pusher and search, then `make check` and a PR to `develop` (#367).
- [x] 3. The local search container rebuilt, then one backfill run of 100 halls (owner's OK,
      2026-12-25). The 5 halls are on their streets; Ninfea moved 2.4 km. 8 other halls, with
      no address in the graph, got a real pin in the same run. 85 of the 185 halls due wait for the
      next runs.
- [ ] 4. The pusher deployed with the rule, at the next release.

A pin is on the street, not at the door, when the map does not know the house number: that is
so for Ninfea.

## Decisions

- 2026-12-25, owner: the step is `supply`; the rule, for Italy only.
- 2026-12-25, owner: the geocoder's client name is `hola@laiive.com`, not a personal address.
