"""What discovery has learned about where to look and how to ask (Phase D).

Two things are learned from one signal — whether a page yielded real, future,
not-already-known events — and both steer the next sweep:

  * `search_sources`  which domains to hand Tavily as include/exclude, and
                      per-site instructions for the extraction prompt.
  * `search_queries`  which phrasings are worth a credit, and which trial
                      phrasing to spend the reserved slot on.

There is no human label in any of it. The default approve path selects every
`dedup_status == "new"` candidate, so an approval-derived signal would measure
the extractor and the dedup probe rather than anyone's judgement.

Counters decay instead of accumulating: each update is
`(previous * DECAY) + observed`. A three-week festival otherwise earns a
permanent promotion on one month's evidence, and a site that has gone quiet
keeps its rank forever. Plain PostgREST over httpx, same shape as reports.py.
Tests patch `_http` (see tests/conftest.py).
"""

from datetime import date, datetime, timedelta, timezone

import httpx
from loguru import logger

from config import settings

_http = httpx.Client(timeout=15.0)

# Per-sweep decay. At 0.85 a single burst is down to a tenth of its weight
# after about fourteen sweeps, so a summer festival fades by autumn while a
# venue that lists every week holds its place.
DECAY = 0.85


def _url(table: str) -> str:
    return f"{settings.supabase_url.rstrip('/')}/rest/v1/{table}"


def _headers(**extra: str) -> dict[str, str]:
    key = settings.supabase_service_role_key
    return {"apikey": key, "Authorization": f"Bearer {key}", **extra}


class LearningStoreError(RuntimeError):
    """Supabase refused or failed."""


def _get(table: str, params: dict) -> list[dict]:
    response = _http.get(_url(table), headers=_headers(), params=params)
    if response.status_code != 200:
        raise LearningStoreError(f"Could not read {table} ({response.status_code})")
    return response.json()


def _upsert(table: str, rows: list[dict]) -> None:
    """Insert or replace whole rows. The caller has already merged the decay."""
    if not rows:
        return
    response = _http.post(
        _url(table),
        headers=_headers(
            **{
                "Content-Type": "application/json",
                "Prefer": "resolution=merge-duplicates,return=minimal",
            }
        ),
        json=rows,
    )
    if response.status_code not in (200, 201, 204):
        raise LearningStoreError(f"Could not write {table} ({response.status_code})")


def _merged(previous: dict | None, observed: dict, keys: tuple[str, ...]) -> dict:
    """previous * DECAY + observed, per counter."""
    out = {}
    for key in keys:
        old = float((previous or {}).get(key) or 0.0)
        out[key] = round(old * DECAY + float(observed.get(key) or 0.0), 4)
    return out


# ── Sources ──────────────────────────────────────────────────────────────────

SOURCE_COUNTERS = ("pages", "pages_with_events", "candidates_new")

# A domain has to have been seen enough times before its rate means anything;
# one lucky page is not evidence. Both thresholds are deliberately arithmetic
# rather than a model — see the plan's D4.
TRUST_MIN_PAGES = 4.0
TRUST_MIN_YIELD = 0.4
BLOCK_MIN_PAGES = 6.0
BLOCK_MAX_YIELD = 0.05


# Sources the owner vouches for, from knowing the place rather than from any
# measurement. They bootstrap the ranking, which otherwise has to discover a
# good site by accident before it can prefer it — and they are exempt from
# being auto-blocked: if one of these stops yielding, that is an extraction
# problem to look at, not a verdict on the source.
#
# `agenda` is fetched with Tavily's extract endpoint rather than found by
# search, because search will not read these pages. Restricted to those three
# domains it answered with 106-156 characters each; extract returns 17,965 for
# Eppen's agenda and 102,313 for Daste's events page.
#
# `cities` is what keeps that affordable. These are province-wide sources, so
# extracting them once while sweeping Bergamo is enough — doing it for all ten
# towns in the province would be the same pages fetched ten times.
#
# Bergamo. Druso in Ranica is the province's main live club; Daste is the
# cultural centre in the old Daste e Spalenga power station; Eppen is L'Eco di
# Bergamo's events agenda, which is the paper's own domain rather than a
# separate one — it covers the whole province, so it is the broadest of them.
# Dieci10 is a live-music restaurant with a second room in Grassobbio. The
# clubs are here because Eppen does not carry them: none of them appeared
# among its 85 music events on 2026-09-19.
#
# `depth` is the extract depth, 'basic' unless a source needs otherwise. It is
# per source because neither setting is safe for all of them: advanced failed
# outright on Druso where basic worked, and basic strips Eppen's listing down
# to titles (see its entry). `tail_chars` is for a page that keeps its
# programme at the end, behind an archive (see Daste's). `date_first` says
# the page's entries open with their date, which is what lets a long one be
# read in chunks of whole entries (page_reader._entry_chunks); it is said
# here and never guessed, because on a page that puts the title first a cut
# at a date line parts every title from its date.
#
# `weekday_calendar` is for a page that prints a month heading and then only
# "GIO 2", "VEN 3"..., running on into the next month with no new heading and
# never a year. The model cannot date that (see Ink Club's entry), so the
# dates are resolved in code before it reads the page: agent/preparse.py.
#
# An `agenda` may also be a function of the city, for a site whose URL carries
# a date: it is called when the sweep runs, so the weekly sweep reads the week
# ahead rather than the week the URL was written for. It takes the city because
# one aggregator serves several (Songkick), and the dict is keyed by domain.
FRENCH_WEEKDAYS = (
    "lundi",
    "mardi",
    "mercredi",
    "jeudi",
    "vendredi",
    "samedi",
    "dimanche",
)
FRENCH_MONTHS = (
    "janvier",
    "février",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "août",
    "septembre",
    "octobre",
    "novembre",
    "décembre",
)
# Spelled out rather than calendar.month_name, which answers in the process
# locale (see discovery's note on strftime).
ENGLISH_MONTHS = (
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
)
# One page per day costs an advanced extraction each; seven days is the week
# between two sweeps.
JDS_DAYS = 7
JDS_CITIES = {"Marseille": "marseille"}
# Turin (30383-italy-turin) was tried on 2026-10-15: its November page read
# at advanced, but the model named "E-man" on 23 of its 28 rows, because the
# page lists titles and halls apart. Out until it is read some other way.
SONGKICK_METROS = {
    "Marseille": "156979-france-marseille",
}
# The metro pages read for their schema.org events instead (depth "schema").
SONGKICK_SCHEMA_METROS = {
    "Barcelona": "28714-spain-barcelona",
    "Bergamo": "30282-italy-bergamo",
    "Girona": "56332-spain-girona",
    "Lisboa": "31802-portugal-lisbon",
    "London": "24426-uk-london",
    "Madrid": "28755-spain-madrid",
    "Milano": "30338-italy-milan",
    "Porto": "31805-portugal-porto",
    "San Francisco": "26330-us-sf-bay-area",
}
# A big metro's first page is two or three days of shows, so these read more
# pages, of the whole listing and of its electronic one, where the DJ nights
# are (2026-11-05: London's page 1 ends on the 10th, page 2 opens there).
# Madrid's page holds about two weeks (2026-12-23: fifty shows, to 8 January),
# so two pages are the month a weekly sweep looks ahead. Barcelona and Milano
# the same (2026-12-24: two pages end on 23 January and on 5 February). Lisboa
# and Porto hold two months on their first page and read that one alone.
SONGKICK_SCHEMA_PAGES = {
    "Barcelona": 2,
    "London": 3,
    "Madrid": 2,
    "Milano": 2,
    "San Francisco": 2,
}


def jds_days(city: str, today: date | None = None) -> list[str]:
    """JDS's agenda for the week from today, one page per day, and its electro
    listing. The URL spells the day three ways and the first of a month "1er"
    (checked 2026-10-15: dimanche-1-novembre redirects to
    dimanche-1er-novembre-2026-1-11-2026); a day too far ahead redirects to
    today's page."""
    slug = JDS_CITIES.get(city)
    if not slug:
        return []
    today = today or date.today()
    urls = []
    for n in range(JDS_DAYS):
        day = today + timedelta(days=n)
        number = "1er" if day.day == 1 else str(day.day)
        urls.append(
            f"https://www.jds.fr/{slug}/agenda/agenda-du-jour/"
            f"{FRENCH_WEEKDAYS[day.weekday()]}-{number}-{FRENCH_MONTHS[day.month - 1]}"
            f"-{day.year}-{day.day}-{day.month:02d}-{day.year}_JPJ"
        )
    return urls + [f"https://www.jds.fr/{slug}/agenda/electro-335_B"]


def songkick_months(city: str, today: date | None = None) -> list[str]:
    """Songkick's listing for this month and the next, and its electronic page.
    Two month pages cost what one did (two credits for up to five advanced
    pages), and the second is what carries the far end of the fortnight once
    the month turns."""
    metro = SONGKICK_METROS.get(city)
    if not metro:
        return []
    today = today or date.today()
    base = f"https://www.songkick.com/metro-areas/{metro}"
    following = today.replace(day=1) + timedelta(days=32)
    return [
        f"{base}/{ENGLISH_MONTHS[month.month - 1]}-{month.year}"
        for month in (today, following)
    ] + [f"{base}/genre/electronic"]


def songkick_metro(city: str) -> list[str]:
    """Songkick's page for the city's metro area, every upcoming show on it."""
    metro = SONGKICK_SCHEMA_METROS.get(city)
    if not metro:
        return []
    base = f"https://www.songkick.com/metro-areas/{metro}"
    pages = SONGKICK_SCHEMA_PAGES.get(city)
    if not pages:
        return [base]
    listings = [base, f"{base}/genre/electronic"]
    return [
        listing if n == 1 else f"{listing}?page={n}"
        for listing in listings
        for n in range(1, pages + 1)
    ]


SEED_SOURCES: dict[str, dict] = {
    "drusobg.com": {
        "cities": ["Bergamo"],
        # Moved here from drusobg.it, which stopped resolving (NXDOMAIN on
        # 2026-09-19) and had been failing every sweep in silence since.
        # /event-list is the whole upcoming programme as "name, sab 19 set,
        # Druso": 17 of its 18 nights came back, rightly dated, and the one
        # left out was a flea market. The home page is its first three.
        # Read in the browser since 2026-11-05: Tavily's copy was September's
        # programme, so 2 of the 17 upcoming nights came back; the browser read 17.
        "depth": "browser",
        "agenda": ["https://www.drusobg.com/event-list"],
    },
    "dastebergamo.com": {
        "cities": ["Bergamo"],
        # /spazio-eventi/ is the venue-hire pitch, not a listing. This page is
        # every event since 2021, oldest first, and what is coming up is the
        # LAST 1,800 of its 104,000 characters — so the head cut that every
        # page used to get read a vouched source and found nothing, each
        # sweep. Only the end is read, and not for the cost: the 2021 entries
        # give a day and no year ("Il 16 novembre"), and read whole the model
        # turned three of them into next November's gigs. The recent past that
        # 4,000 characters still reaches carries its year, and is dropped; it
        # is one call's worth, so the upcoming nights are never skimmed over.
        "tail_chars": 4000,
        "agenda": ["https://www.dastebergamo.com/eventi/"],
    },
    "ecodibergamo.it": {
        "cities": ["Bergamo"],
        # The music listing rather than /eventi/eppen/, which mixes every
        # category. Advanced, at twice the price, because basic keeps each
        # event's title and blurb and DROPS its date, hour, venue and town:
        # the model then dated every one of them "tomorrow". Measured on this
        # URL, 2026-09-19: basic has "Settembre" 0 times, advanced 44.
        # ponytail: two pages is the whole listing today ("Pagina 1 di 2", 85
        # events) and a third is not followed. Read the page count off the
        # first page when the listing outgrows this.
        "depth": "advanced",
        # "19 Sab Settembre h.11:00 / 13:00", then the venue, then the title.
        "date_first": True,
        "agenda": [
            "https://www.ecodibergamo.it/eventi/eppen/ricerca/?q=&start_date=&end_date=&category=musica&city=",
            "https://www.ecodibergamo.it/eventi/eppen/ricerca/?q=&page=2&start_date=&end_date=&category=musica&city=",
        ],
    },
    "livemusicdieci10.it": {
        "cities": ["Bergamo"],
        # One page for both rooms; the programme is its #tour-eventi section,
        # dated DD.MM.YY, and every live is free entry.
        "agenda": ["https://livemusicdieci10.it/"],
    },
    "bopoponteranica.it": {
        "cities": ["Bergamo"],
        # BoPo, the café and stage in Ponteranica, next to Bergamo (owner,
        # 2026-11-06). One page, the month's programme: a heading "GIOVEDI 5 |
        # 21.00" with no month, the date in full only in the blurb ("giovedì
        # 5 novembre"). Mostly talks, dinners and workshops; a few lives.
        # 16,000 characters, past the 12,000 one call reads: the choir show of
        # the 25th fell off the end. Every entry opens on its heading line.
        "date_first": True,
        "hint": (
            "Every entry is at BoPo, via Concordia 6/A, in the town of "
            "Ponteranica, next to Bergamo: its venue is 'BoPo' and its city is "
            "'Ponteranica', never Bergamo. Each heading is 'WEEKDAY day | hour' "
            "with no month; the month is in the entry's own text. A choir's "
            "show (a 'coro' singing, even with readings) is a concert."
        ),
        "agenda": ["https://bopoponteranica.it/eventi"],
    },
    "inkclub.bergamo.it": {
        "cities": ["Bergamo"],
        # The ARCI circle in via Carducci, and its other rooms (Crotta, Ninfea).
        # Shown this calendar as it is — on 2026-09-19 still July's programme,
        # "Luglio" running on into August unannounced — gpt-4o-mini and gpt-4o,
        # with and without a hint, moved the nights to September and October,
        # "2026-09-31" among them. With the dates resolved first: 25 of 25
        # right, and nothing shown as upcoming from the stale page.
        "weekday_calendar": True,
        # After resolving, each entry opens with its ISO date.
        "date_first": True,
        # Basic kept the day lines on the live page and dropped them on both
        # archived versions, which would leave nothing to resolve.
        "depth": "advanced",
        "agenda": ["https://www.inkclub.bergamo.it/calendario"],
    },
    "clubdelticket.com": {
        "cities": ["Bergamo"],
        # A Spanish ticket site, here for La Piazzetta (via per Grumello),
        # which sells its Latin nights there: Los Palmeras on 31 October 2026,
        # nowhere in Eppen. The page is drawn by JavaScript and its visible
        # text has no links, so it is read for its schema.org events, the
        # Bergamo ones only (browser.schema_events): exact dates, the hall and
        # the ticket page. ponytail: the home page carries the next twenty
        # nights of every city, about a week, and its city filter lives only
        # in the page's search box; read that if a week ahead falls short.
        "depth": "schema",
        # The site gives no street for La Piazzetta; Songkick does. It is the
        # card's address, not the pin: geocode_venue asks by name first and
        # found a restaurant called La Piazzetta in the centre (2026-10-30).
        "hint": "LA PIAZZETTA in Bergamo is at Via per Grumello, 24127 Bergamo.",
        "agenda": ["https://clubdelticket.com/"],
    },
    # Songkick's Bergamo page (owner, 2026-10-30). Keyed "www." because
    # songkick.com is Marseille's entry, read another way: here Tavily's text
    # keeps every name and hall and no date at all, and the November page
    # still passed page_reader._dated on its two stray ones. The page states
    # every show as schema.org data, server-side: 43 on 2026-10-30, the next
    # season, La Piazzetta's among them. The swept-city filter keeps the 34 in
    # Bergamo; Druso (Ranica) has its own source, Live Club (Trezzo) is out.
    # Read so, 34 of 34 with the right day, hall and name, twice. The ticket
    # link is Songkick's own page for the show. Girona's page (owner,
    # 2026-10-30) holds 12 shows, 7 in Girona by its count, 7 of 7 read right.
    # Two of those are La Mirona, which is in Salt: a note saying so lost to
    # the row's own city in three runs of three. lamirona.cat carries every
    # night of the hall's, so Songkick's La Mirona rows are left out at review
    # (Girona is swept by hand); written, a new one would open a twin hall in
    # Girona.
    "www.songkick.com": {
        "cities": [
            "Barcelona",
            "Bergamo",
            "Girona",
            "Lisboa",
            "London",
            "Madrid",
            "Milano",
            "Porto",
            "San Francisco",
        ],
        "depth": "schema",
        "agenda": songkick_metro,
    },
    # The Bay Area's electronic listing (2026-11-05), for San Francisco's DJ
    # nights: about 78,000 characters, a month or so, every row "Thu: Nov 5 |
    # (8pm-2am) Title @ Venue (Town) tags price". Read in the browser, the
    # whole table. Rows of Oakland, San Jose or Sacramento are left at review.
    "19hz.info": {
        "cities": ["San Francisco"],
        "depth": "browser",
        "date_first": True,
        "hint": (
            "Each row is 'weekday: month day | (hours) title @ venue (town) tags "
            "price'. The town in brackets is the row's city. The DJs named in "
            "the title are its artists."
        ),
        "agenda": ["https://19hz.info/eventlisting_BayArea.php"],
    },
    # Marseille, a one-off feed for 19-25 October 2026 (docs/plans/done/marseille-sweep.md).
    # Read through WebFetch on 2026-10-13, which summarises: the date formats
    # quoted here were seen, the rest is to be checked against the dry run.
    # Advanced, as for Eppen: at basic, Fest and La Friche came back without
    # their dates and were dated today or tomorrow; JDS and the Dome listing
    # were dropped as dateless (dry run, 2026-10-13). Le Molotov kept them.
    # Not here: ra.co (403), shotgun.live (429), lemakeda.com and Le Chapiteau
    # (JavaScript, no dates in the text). Fest and JDS carry Makeda's nights.
    # Girona and Banyoles (2026-10-25), Catalan: the Fires de Sant Narcís run
    # 23 Oct - 1 Nov, the Festa Major de Sant Martirià 22-26 Oct.
    "web2.girona.cat": {
        "cities": ["Girona"],
        "depth": "advanced",
        # The council's whole Fires programme, every day on one page, 19,000
        # characters as a table: a day heading "| Dissabte 17 d'octubre |", then
        # rows "| 18 h | Orquestra Maravella Concert Envelat |". Read as one
        # head cut it stopped at the first weekend (2026-10-25); date_first
        # cuts it at the day headings so every day is read. Concerts sit
        # beside parades and talks, which the extractor sorts.
        # Shown a day's rows under their heading, the model dated them all
        # today (2026-10-25, twice): the heading's date is stamped onto each
        # row in code first (preparse.stamp_day_headings), and date_first
        # then cuts the page at rows, every one of them dated.
        "day_headings": True,
        "date_first": True,
        "hint": (
            "Catalan programme of the Fires de Sant Narcís in Girona. Each row "
            "opens with its ISO date, then hour, name, kind, venue. Only rows "
            "whose kind is Concert; 'La Copa' is the Barraques stage at the Parc "
            "de la Devesa."
        ),
        "agenda": ["https://web2.girona.cat/fires/cat/programa.php"],
    },
    "lamirona.cat": {
        "cities": ["Girona"],
        # The live hall in Salt, next to Girona: "Divendres 06 novembre", artist,
        # no year. Told "Sala La Mirona, Salt (Girona)", the model wrote Girona
        # as the city on all 31 nights (2026-10-30), the graph holds them in
        # Salt as "La Mirona", and the dedup probe, which keys on the hall or
        # the town, called 20 of them new.
        "hint": (
            "Every entry is at La Mirona, a concert hall in the town of Salt, "
            "next to Girona: its venue is 'La Mirona' and its city is 'Salt', "
            "never Girona."
        ),
        "agenda": ["https://lamirona.cat/concerts/"],
    },
    "surtdecasa.cat": {
        "cities": ["Girona"],
        # The Girona edition's music agenda: "Dijous 29 d'octubre, 21h", name,
        # town only. Short, and the one place the province's small towns appear.
        # Without the note, three nights in Olot and Blanes came back in Girona
        # at halls the model made up ("Mazoni", the artist's name; 2026-10-30).
        # With no hall, a row is shown to the reviewer and never written.
        "hint": (
            "Each entry is a photo credit, then its town on a line of its own, "
            "then '### <title> <date>'. That town is the entry's city. No entry "
            "names its venue: leave venue out, never guess one."
        ),
        "agenda": ["https://surtdecasa.cat/girona/musica"],
    },
    # festesbanyoles.cat (the Festa Major's own programme) is not here: Tavily's
    # text of it keeps the hours but loses the day headings (16 dates in
    # 50,000 characters, 2026-10-25), so it is refused as dateless.
    "cultura.banyoles.cat": {
        "cities": ["Banyoles"],
        # The council's culture agenda, "Propers esdeveniments" on its home page:
        # "dv. 30.10.26 | 20:00 h", then the hall (Teatre Municipal, Auditori de
        # l'Ateneu). Talks, cinema and exhibitions too, which the prompt leaves
        # out. It was the Festa Major's own page until the festival ended.
        "agenda": ["https://cultura.banyoles.cat/"],
    },
    "songkick.com": {
        "cities": ["Marseille"],
        "depth": "advanced",
        # "Monday 19 October 2026" as a day heading over its gigs. The month
        # is in the URL, so the pages are built when the sweep runs
        # (songkick_months, which also says why Turin is not here).
        "agenda": songkick_months,
    },
    "dome-marseille.com": {
        "cities": ["Marseille"],
        # Not Le Dôme's own site: an aggregator of 280 concerts, "19/10/2026"
        # before each title and the hall after it. Tavily's text lost every
        # date at either depth (2026-10-13 and 2026-10-15); a browser keeps
        # them, for the first sixty or so entries the page draws.
        "depth": "browser",
        "date_first": True,
        "agenda": ["https://www.dome-marseille.com/marseille/concerts.html"],
    },
    "jds.fr": {
        "cities": ["Marseille"],
        "depth": "advanced",
        # "Le 22/10/2026" before each title. One page per day reaches what the
        # music category's first twenty (big halls only) leave out; it also
        # carries Aix and non-music, which the extractor sorts. The day is in
        # the URL, so the pages are built when the sweep runs (jds_days).
        "date_first": True,
        "agenda": jds_days,
    },
    "fest.fr": {
        "cities": ["Marseille"],
        "depth": "advanced",
        # Club and DJ nights, "Samedi 17 octobre 2026 à 23h00" after the title.
        "agenda": [
            "https://www.fest.fr/agenda/bouches-du-rhone/marseille/clubbing-et-soirees-dj"
        ],
    },
    "lafriche.org": {
        "cities": ["Marseille"],
        "depth": "advanced",
        # Cabaret Aléatoire and Petit Cab live here; day and month, year unsure.
        "agenda": ["https://www.lafriche.org/agenda/"],
    },
    "lemolotov.com": {
        "cities": ["Marseille"],
        # Le Molotov and Le Dodu; "21 Oct" under month headings.
        "agenda": ["https://lemolotov.com/agenda/"],
    },
    # depth "browser": read in headless Chromium (agent/browser.py), not by
    # Tavily, which got nothing usable from any of these (2026-10-13).
    "shotgun.live": {
        "cities": ["Marseille"],
        "depth": "browser",
        # 43,000 characters of consent banner and menus come first; the
        # programme is the block between these two headings.
        "between": ["Upcoming events", "Past events"],
        "agenda": [
            f"https://shotgun.live/en/venues/{venue}"
            for venue in (
                "baby-club",
                "danceteria",
                "le-chapiteau-marseille",
                "unite-22",
                "trolleybus",
            )
        ],
    },
    "lacaravelle-marseille.com": {
        "cities": ["Marseille"],
        "depth": "browser",
        # The jazz bar on the Vieux-Port: two nights a week, the season ahead.
        "agenda": ["https://www.lacaravelle-marseille.com/calendrier-des-concerts/"],
    },
    "opera-odeon.marseille.fr": {
        "cities": ["Marseille"],
        "depth": "browser",
        "agenda": ["https://opera-odeon.marseille.fr/programmation"],
    },
    "espace-julien.com": {
        "cities": ["Marseille"],
        "depth": "advanced",
        # Espace Julien and Le Makeda; "Jeu. 15/ octobre", no year.
        "agenda": ["https://espace-julien.com/agenda"],
    },
    # Torino, which had no vouched source until 2026-10-15 (11 events in the
    # next fortnight against Bergamo's 31). Found by a search for the city's
    # agendas and live venues, then each page read through Tavily extract
    # (docs/plans/done/sweep-sources.md): these keep their dates at basic depth. Left
    # out: torinotoday.it and zero.eu (the listing never reaches the text,
    # not even in a browser), magazzinosulpo.com (a shop-style listing that
    # shows last month first and whose next pages come back empty),
    # cap10100.com (last summer's nights first, no year), folkclub.it (still
    # the 2025/26 season), torinogiovani.it (no dates in the text), the
    # city's own calendar at eventi.comune.torino.it (dated, but no venue in
    # the listing, so the writer refused all twelve of its rows).
    #
    # `hint` is a note for the extraction prompt about how this site writes
    # its listings, the "Notes on this site" paragraph (page_reader.EXTRACTION_PROMPT).
    "hiroshimamonamour.org": {
        "cities": ["Torino"],
        # The season to next spring, about 85 nights on one page, each as
        # "Nerissima Serpe / Gio 15/10 2026 Ore 20:00 / ### Nerissima Serpe".
        # One call reads about a dozen of them (2026-10-15); the rest come
        # back through the city agendas.
        "agenda": ["https://hiroshimamonamour.org/eventi/"],
    },
    "guidatorino.com": {
        "cities": ["Torino"],
        # One line per concert with the date at its end ("10 Ottobre 2026
        # Orario: 21:00"): the big halls and the free series. Read without
        # the note, every event was named after its headline ("Mr Rain a
        # Torino nel 2026: data e biglietti del concerto al Teatro Colosseo").
        "hint": (
            "Every entry is a news headline, such as 'Mr Rain a Torino nel "
            "2026: data e biglietti del concerto al Teatro Colosseo'. Name the "
            "event after the artist or show it announces ('Mr Rain'), never "
            "after the headline."
        ),
        "agenda": ["https://www.guidatorino.com/eventi/torino/concerti/"],
    },
    "blahblahtorino.com": {
        "cities": ["Torino"],
        # The live category under a month heading ("Ottobre 2026"), then
        # "FANGS ON FUR + CATAPHILES 15 ottobre". Its second page would not fetch.
        "agenda": ["https://www.blahblahtorino.com/eventi/categoria/live/elenco/"],
    },
    "spazio211.com": {
        "cities": ["Torino"],
        # "T!LT: THE LEMONHEADS / 24/10/26", each three times (image, title, link).
        "agenda": ["https://www.spazio211.com/eventi/"],
    },
    "variantebunker.com": {
        "cities": ["Torino"],
        # Mostly courses and workshops, which the prompt leaves out; the
        # parties read "Bunker 13 Ottobre,2026 martedì, 20:00 to 22:00".
        "agenda": ["https://variantebunker.com/eventi-in-programma/"],
    },
    "cpgtorino.it": {
        "cities": ["Torino"],
        # "16/10 SEED – OTAKU NIGHT", no year; theatre mixed in.
        "agenda": ["http://www.cpgtorino.it/calendario/"],
    },
    "ziggyclub.it": {
        "cities": ["Torino"],
        # "23 Ott / electrohead": the next two or three nights only.
        "agenda": ["https://www.ziggyclub.it/ziggy-live/"],
    },
    "ogrtorino.it": {
        "cities": ["Torino"],
        # Basic answers with the menus alone; advanced reaches the few
        # "OGR Jazz Night / Jazzonia 6et / 20 ott 26" entries.
        "depth": "advanced",
        "agenda": ["https://ogrtorino.it/events?category=music"],
    },
    "mentelocale.it": {
        "cities": ["Torino"],
        # The next fifteen days, every category (the concerti filter does not
        # reach the text), "17/10/2026" after each title. Advanced: basic
        # keeps two dates of twenty-two.
        "depth": "advanced",
        "agenda": ["https://www.mentelocale.it/torino/eventi/concerti/"],
    },
    "teatrodellaconcordia.it": {
        "cities": ["Venaria Reale"],
        # The whole season, 130 nights, concerts between prose and comedy:
        # "sabato 17/10/2026 — Ore 21:00" then the title. Basic drops every
        # date. The archive under the programme carries its years, so the
        # past is skipped rather than invented. Without the note, half the
        # rows had "Teatro Musica" or "Teatro Commedia" for a venue.
        "hint": (
            "Every event is at the Teatro della Concordia in Venaria Reale. "
            "'Teatro Musica', 'Teatro Commedia', 'Teatro Comico' and 'Teatro' "
            "are the season's category labels, not venues."
        ),
        "depth": "advanced",
        "date_first": True,
        "agenda": ["https://www.teatrodellaconcordia.it/programma-prossimi-eventi/"],
    },
    "offtopictorino.it": {
        "cities": ["Torino"],
        # Drawn by JavaScript: Tavily gets the menus. In a browser, "15 ottobre
        # 2026 / · 21:00 / VAEVA – LIVE" between the two headings.
        "depth": "browser",
        "between": ["PROSSIMI EVENTI", "EVENTI PASSATI"],
        "agenda": ["https://offtopictorino.it/eventi/"],
    },
}


def programme_of(domain: str, text: str) -> str:
    """The part of a vouched page that is its programme: all of it, unless the
    source says its programme is at the end (`tail_chars`) or between two
    headings (`between`). A heading that is missing cuts nothing."""
    seed = SEED_SOURCES.get(domain, {})
    if between := seed.get("between"):
        # Case-blind: a browser's visible text carries the page's CSS casing,
        # and Shotgun prints "UPCOMING EVENTS".
        start, end = (h.casefold() for h in between)
        if (at := text.casefold().find(start)) >= 0:
            text = text[at + len(start) :]
        if (at := text.casefold().find(end)) >= 0:
            text = text[:at]
    tail = seed.get("tail_chars")
    return text[-tail:] if tail else text


def date_first(domain: str) -> bool:
    """Whether this vouched source says its entries open with their date."""
    return bool(SEED_SOURCES.get(domain, {}).get("date_first"))


def hint(domain: str) -> str:
    """What the extraction prompt should know about this vouched source's layout."""
    return SEED_SOURCES.get(domain, {}).get("hint", "")


def weekday_calendar(domain: str) -> bool:
    """Whether this vouched source's dates must be resolved in code first."""
    return bool(SEED_SOURCES.get(domain, {}).get("weekday_calendar"))


def day_headings(domain: str) -> bool:
    """Whether this vouched source dates its rows by a Catalan day heading above them."""
    return bool(SEED_SOURCES.get(domain, {}).get("day_headings"))


def agenda_urls(city: str, depth: str = "basic") -> list[str]:
    """Pages to fetch outright while sweeping this city, at one extract depth."""
    urls = []
    for seed in SEED_SOURCES.values():
        if city in seed.get("cities", []) and seed.get("depth", "basic") == depth:
            agenda = seed.get("agenda", [])
            urls.extend(agenda(city) if callable(agenda) else agenda)
    return urls


def _source_status(row: dict) -> str:
    """trusted / blocked / candidate, from the decayed counters alone."""
    pages = float(row.get("pages") or 0.0)
    yield_rate = float(row.get("pages_with_events") or 0.0) / pages if pages else 0.0
    if pages >= TRUST_MIN_PAGES and yield_rate >= TRUST_MIN_YIELD:
        return "trusted"
    if pages >= BLOCK_MIN_PAGES and yield_rate <= BLOCK_MAX_YIELD:
        return "blocked"
    return "candidate"


def _seeded(domain: str) -> bool:
    """A vouched source, or a subdomain of one."""
    return any(domain == seed or domain.endswith("." + seed) for seed in SEED_SOURCES)


def record_sources(by_domain: dict[str, dict]) -> None:
    """Fold one sweep's per-domain observations into the store."""
    if not by_domain:
        return
    domains = sorted(by_domain)
    previous = {
        row["domain"]: row
        for row in _get(
            "search_sources",
            {"domain": f"in.({','.join(domains)})", "select": "*"},
        )
    }
    rows = []
    for domain in domains:
        before = previous.get(domain)
        row = {"domain": domain, **_merged(before, by_domain[domain], SOURCE_COUNTERS)}
        row["last_seen_at"] = datetime.now(timezone.utc).isoformat()
        # Blocked is sticky against the owner's hand: a domain the owner sets
        # to blocked is not un-blocked by a good week. Only the store decides
        # 'trusted' and 'candidate'.
        if before and before.get("status") == "blocked":
            row["status"] = "blocked"
        elif _seeded(domain):
            # Vouched for by hand, so it starts trusted and never falls out of
            # the focused slot on a quiet fortnight.
            row["status"] = "trusted"
        else:
            row["status"] = _source_status(row)
        row["events_written"] = float((before or {}).get("events_written") or 0.0)
        if before and before["status"] != row["status"]:
            logger.info(
                f"source {domain}: {before['status']} -> {row['status']} "
                f"(pages={row['pages']:.1f}, with_events={row['pages_with_events']:.1f})"
            )
        rows.append(row)
    _upsert("search_sources", rows)


def record_writes(domains: list[str]) -> None:
    """Count events that actually reached the graph, per source domain.

    The one signal here that is not about a page being parseable: it survives
    the writer's own duplicate and validity probes, so a site whose listings
    look right but never survive a write stops looking good. Not decayed --
    this is a tally of what exists, not a measure of current relevance.
    """
    if not domains:
        return
    unique = sorted(set(d for d in domains if d))
    if not unique:
        return
    try:
        previous = {
            row["domain"]: row
            for row in _get(
                "search_sources",
                {"domain": f"in.({','.join(unique)})", "select": "*"},
            )
        }
        rows = []
        for domain in unique:
            before = previous.get(domain)
            if not before:
                # A domain the sweep never recorded cannot be scored on a write
                # alone, and inventing a row here would create one with no
                # pages behind it.
                continue
            rows.append(
                {
                    **before,
                    "events_written": float(before.get("events_written") or 0.0)
                    + domains.count(domain),
                }
            )
        _upsert("search_sources", rows)
    except Exception as e:
        logger.warning(f"Could not record writes by source: {e}")


def domain_filters(city: str) -> tuple[list[str], list[str]]:
    """(include, exclude) for the next Tavily call, for this city's sweep.

    Include is deliberately capped and never used alone — the caller keeps
    unrestricted slots, or the list ossifies around whatever it found first.
    """
    try:
        rows = _get(
            "search_sources",
            {
                "status": "in.(trusted,blocked)",
                "select": "domain,status",
                "order": "candidates_new.desc",
                "limit": "50",
            },
        )
    except Exception as e:
        # A ranking that cannot be read is not a reason to skip the sweep, and
        # that holds for a dead socket as much as a refusal.
        logger.warning(f"Could not read source ranking: {e}")
        return [], []
    # .get throughout: these two reads ask for different column sets from the
    # same table, and PostgREST returns exactly what was selected.
    include = [r["domain"] for r in rows if r.get("status") == "trusted"]
    exclude = [r["domain"] for r in rows if r.get("status") == "blocked"]
    # The seeds hold from the first sweep, before anything has been recorded --
    # which is the whole point of vouching for them. Ordered first so a capped
    # include list never drops them. But only THIS city's seeds: every seed is
    # vouched for somewhere, and prepending all of them made the first-slot
    # focus guard fire for every city, so Torino's best-earning query ran
    # restricted to Bergamo-only sites — a guaranteed zero that then counted
    # against the phrasing's yield.
    local_seeds = [
        d for d, seed in SEED_SOURCES.items() if city in seed.get("cities", [])
    ]
    include = local_seeds + [d for d in include if not _seeded(d)]
    exclude = [d for d in exclude if not _seeded(d)]
    return include, exclude


# ── Queries ──────────────────────────────────────────────────────────────────

QUERY_COUNTERS = ("pages_with_events", "candidates_new")

# A trial phrasing gets this many runs before it is judged, so one quiet week
# in one town cannot retire a good one.
QUERY_MIN_RUNS = 3


def record_queries(by_query: dict[str, dict]) -> None:
    """Fold one sweep's per-query observations into the store."""
    if not by_query:
        return
    templates = sorted(by_query)
    previous = {
        row["template"]: row
        for row in _get("search_queries", {"select": "*", "limit": "500"})
        if row["template"] in templates
    }
    rows = []
    for template in templates:
        before = previous.get(template)
        row = {
            "template": template,
            **_merged(before, by_query[template], QUERY_COUNTERS),
            "runs": int((before or {}).get("runs") or 0) + 1,
            "status": (before or {}).get("status") or "trial",
            "last_used_at": datetime.now(timezone.utc).isoformat(),
        }
        rows.append(row)
    _upsert("search_queries", rows)


def _query_yield(row: dict) -> float:
    """New candidates per credit — one run is one credit, by construction."""
    runs = int(row.get("runs") or 0)
    return float(row.get("candidates_new") or 0.0) / runs if runs else 0.0


def promote_queries() -> None:
    """Standing phrasings earn their slot; a trial that beats them takes one.

    Arithmetic, not a model: a trial with enough runs and a yield at or above
    the standing median becomes standing, and a standing one below a fifth of
    that median retires. Every transition is logged, because a vocabulary that
    reclassifies itself silently is one nobody can debug later.
    """
    try:
        rows = _get("search_queries", {"select": "*", "limit": "500"})
    except Exception as e:
        logger.warning(f"Could not read query ranking: {e}")
        return

    ready = [r for r in rows if int(r.get("runs") or 0) >= QUERY_MIN_RUNS]
    standing = [r for r in ready if r["status"] == "standing"]
    if not standing:
        # Nothing to compare against yet: the first phrasings to reach the
        # minimum become the baseline rather than being judged against zero.
        baseline = 0.0
    else:
        yields = sorted(_query_yield(r) for r in standing)
        baseline = yields[len(yields) // 2]

    changed = []
    for row in ready:
        rate = _query_yield(row)
        status = row["status"]
        if status == "trial" and rate >= baseline:
            new_status = "standing"
        elif status == "standing" and standing and rate < baseline * 0.2:
            new_status = "retired"
        else:
            continue
        logger.info(
            f"query {row['template']!r}: {status} -> {new_status} "
            f"({rate:.2f} new/credit vs baseline {baseline:.2f})"
        )
        changed.append({**row, "status": new_status})
    _upsert("search_queries", changed)


def select_trial(candidates: list[str]) -> str | None:
    """The least-tested phrasing that has not been retired.

    Round-robin rather than a score, because the point of the slot is coverage:
    a phrasing with no runs has no score to rank it by, and the ones already
    winning do not need the exploration.
    """
    if not candidates:
        return None
    try:
        rows = {
            r["template"]: r
            for r in _get("search_queries", {"select": "template,status,runs"})
        }
    except Exception as e:
        logger.warning(f"Could not read query pool: {e}")
        return candidates[0]
    # Not retired — that phrasing lost its probation — and not standing
    # either: a promoted phrasing already earns a standing slot, and keeping
    # it eligible here ran the identical query twice in one sweep (the second
    # call's results all fell to seen_urls, so it was a credit spent on
    # nothing) and double-counted its runs against its yield.
    live = [
        c
        for c in candidates
        if (rows.get(c) or {}).get("status") not in ("retired", "standing")
    ]
    if not live:
        return None
    return min(live, key=lambda c: int((rows.get(c) or {}).get("runs") or 0))


def standing_templates(fallback: list[str], limit: int) -> list[str]:
    """The best-earning phrasings, or the file's list before anything is known."""
    try:
        rows = _get(
            "search_queries",
            {
                "status": "eq.standing",
                "select": "template,candidates_new,runs",
                "order": "candidates_new.desc",
                "limit": str(limit),
            },
        )
    except Exception as e:
        logger.warning(f"Could not read standing queries: {e}")
        return fallback[:limit]
    return [r["template"] for r in rows if r.get("template")] or fallback[:limit]
