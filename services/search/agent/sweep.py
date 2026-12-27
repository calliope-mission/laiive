"""The city sweep: search → extract → dedup → dry-run candidates.

Writes nothing. Each candidate carries its source URL and a dedup verdict so
the reviewer sees exactly what an approve would add; the writer's own probe
still guards the actual write.
"""

import re
from datetime import datetime
from itertools import zip_longest
from urllib.parse import urlsplit, urlunsplit

from laiive_shared import EventDraft, missing_required
from laiive_shared.neo4j_writer import parse_start_at
from laiive_shared.normalize import norm, source_domain
from loguru import logger
from pydantic import BaseModel

from agent import browser, graph, learning, page_reader, preparse, tavily
from agent.pages import SweptPage
from config import settings

# One phrasing reaches one kind of site, and the language of the phrasing picks
# the language of the sites. Measured on Torino, ten results per query, counting
# Italian domains:
#
#   "live music concerts Torino August 2026"        3/9
#   "live music concerts Turin August 2026"         2/9
#   "concerti Torino agosto 2026"                   7/9
#   "agenda culturale Torino musica dal vivo"       6/9
#   "cosa fare a Torino spettacoli musicali eventi" 5/9
#
# The English queries return eventbrite.com, songkick, bandsintown, operabase
# and an English tourism site. The Italian ones return torinotoday.it,
# guidatorino.com, torinogiovani.it and eventi.comune.torino.it — the city
# council's own listing, which no English query surfaced at all.
#
# Note it is the keywords, not the toponym: Torino vs Turin moved 3/9 to 2/9,
# English vs Italian moved 3/9 to 7/9. So there is no English template here.
# The international aggregators are reachable in Italian anyway (ticketone.it
# and eventbrite.it appear in every Italian query above), so an English one
# would buy only the layer written for visitors.
#
# This couples the list to the swept provinces being Italian. Adding a province
# elsewhere means writing its own phrasings, which is the honest cost of
# reaching a scene instead of a search engine's idea of one.
#
# Recall is the goal here, not precision. A wrong candidate costs a human one
# glance at a dry-run report, and anything that survives to a card carries the
# "!" mark saying nobody at the door confirmed it.
QUERY_TEMPLATES = [
    # Cultural agendas and what's-on listings.
    "{city} agenda culturale musica dal vivo {month_year}",
    # Clubs and the live circuit.
    "{city} concerti live club locali serate musica dal vivo",
    # The independent circuit, which is where the small gigs actually are.
    "{city} circolo arci centro culturale live band concerti",
    # Venue programming and ticketing.
    "concerti {city} {month_year} biglietti programmazione stagione",
]


# Phrasings on probation. One is tried per sweep, in the slot the standing set
# gives up, so the vocabulary keeps growing instead of ossifying around
# whatever was written into this file first. A trial that earns its keep is
# promoted in search_queries and starts appearing on its own; one that does not
# is retired and stops costing credits.
#
# Seeded with the words a person in the scene would use — genre, register, and
# the region rather than the town — because those are exactly the ones a
# generic "concerti" query does not reach. Add to it freely: a new phrasing
# costs nothing until the trial slot reaches it.
# Credits per city per run, one of them the trial slot: raising it buys
# standing phrasings, not exploration. Boosting a locale in Tavily's ranking
# (general topic only) is the other half of the same decision - both swept
# provinces are Italian. Constants rather than settings: neither has ever been
# set anywhere, and each has exactly one reader.
QUERY_SLOTS = 5
SWEEP_COUNTRY = "italy"

TRIAL_TEMPLATES = [
    # How a person actually asks, which reaches the municipal and city-guide
    # listings the standing phrasings miss. First in line, so a fresh store
    # tries it before the others; if it earns its keep it stands on its own.
    "cosa fare a {city} {month_year} spettacoli musicali eventi",
    "{city} musica indipendente concerti emergenti",
    "{city} festival musicale rassegna {month_year}",
    "{city} locali musicali dal vivo jazz blues",
    "{city} concerti rock indie punk {month_year}",
    "{city} jazz club rassegna concerti {month_year}",
    "{city} Piemonte Lombardia eventi musicali {month_year}",
    "{city} cartellone concerti stagione musicale",
]


# A city outside Italy is swept with its own phrasings, per the note above
# QUERY_TEMPLATES. These run as written, every one of them: the learning store
# ranks phrasings with no language attached, so a French one promoted there
# would start running in Bergamo. Nothing is recorded for them either.
# ponytail: foreign sets never touch the learning store, so search_queries
# needs no language column until one of them should learn.
FRENCH_TEMPLATES = [
    "{city} agenda concerts musique live {month_year}",
    "{city} soirées club techno house DJ programmation {month_year}",
    "{city} salle de concert bar concert programmation live",
    "concerts {city} {month_year} billetterie programmation",
    "que faire à {city} ce week-end concerts soirées {month_year}",
    "{city} jazz club concerts {month_year}",
    "{city} scène indé rock rap concerts {month_year}",
    "{city} collectif soirée fête électronique {month_year}",
]

# Girona and Banyoles (2026-10-25): a hand-run feed for the Fires de Sant
# Narcís and the Festa Major de Sant Martirià. Catalan reaches the councils'
# own programmes (girona.cat, banyoles.cat, surtdecasa.cat); the one Spanish
# phrasing buys the ticketing layer. Same bypass of the learning store as the
# French set, so the store still needs no language column.
CATALAN_TEMPLATES = [
    "{city} agenda concerts música en directe {month_year}",
    "{city} barraques festa major concerts {month_year}",
    "{city} sales de concerts programació {month_year} entrades",
    "què fer a {city} aquest cap de setmana concerts festes {month_year}",
    "{city} jazz club concerts {month_year}",
    "{city} festival música {month_year}",
    "conciertos {city} {month_year} entradas agenda",
]

CATALAN_MONTHS = (
    "gener",
    "febrer",
    "març",
    "abril",
    "maig",
    "juny",
    "juliol",
    "agost",
    "setembre",
    "octubre",
    "novembre",
    "desembre",
)

# Madrid (owner, 2026-12-23): back on the weekly calendar, and in Spanish for
# the first time; a city not in FOREIGN_CITIES is swept in Italian, inside
# Italy. Same bypass of the learning store as the French set.
SPANISH_TEMPLATES = [
    "{city} agenda conciertos música en directo {month_year}",
    "{city} salas de conciertos programación {month_year} entradas",
    "qué hacer en {city} este fin de semana conciertos fiestas {month_year}",
    "{city} sesiones club techno house DJ {month_year}",
    "{city} jazz club conciertos {month_year}",
    "{city} conciertos indie rock punk {month_year}",
    "{city} festival música ciclo de conciertos {month_year}",
    "conciertos {city} {month_year} entradas agenda",
]

SPANISH_MONTHS = (
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)

# Barcelona (owner, 2026-12-24: "Add catalan to barcelona search") is asked in
# both its languages: the Spanish set reaches the halls' ticketing, and four
# Catalan phrasings the council's and the neighbourhoods' own programmes, as
# they do for Girona. Those four spell their month in Catalan, through a
# placeholder of their own: "diciembre" inside a Catalan phrasing is the
# mistake the note on strftime below is about.
BARCELONA_TEMPLATES = SPANISH_TEMPLATES + [
    "{city} agenda concerts música en directe {catalan_month_year}",
    "{city} sales de concerts programació {catalan_month_year} entrades",
    "què fer a {city} aquest cap de setmana concerts festes {catalan_month_year}",
    "{city} festival música cicle de concerts {catalan_month_year}",
]

# Lisboa and Porto (owner, 2026-12-24), the first Portuguese cities. Same
# bypass of the learning store as the French set.
PORTUGUESE_TEMPLATES = [
    "{city} agenda concertos música ao vivo {month_year}",
    "{city} salas de concertos programação {month_year} bilhetes",
    "o que fazer em {city} este fim de semana concertos festas {month_year}",
    "{city} noite club techno house DJ {month_year}",
    "{city} jazz clube concertos {month_year}",
    "{city} concertos indie rock punk {month_year}",
    "{city} festival música ciclo de concertos {month_year}",
    "concertos {city} {month_year} bilhetes agenda",
]

PORTUGUESE_MONTHS = (
    "janeiro",
    "fevereiro",
    "março",
    "abril",
    "maio",
    "junho",
    "julho",
    "agosto",
    "setembro",
    "outubro",
    "novembro",
    "dezembro",
)

# San Francisco (owner, 2026-11-05): the first city outside Europe, swept
# weekly and behind a "this weekend" chip. Same bypass of the learning store.
# London (owner, 2026-11-05) shares them; both asked deeper for DJ sets, clubs,
# venues' own calendars and local agendas, hence the second half.
ENGLISH_TEMPLATES = [
    "{city} concerts live music calendar {month_year}",
    "{city} live music venues shows this week {month_year}",
    "things to do in {city} this weekend concerts {month_year}",
    "{city} club nights DJ techno house {month_year}",
    "{city} jazz club shows {month_year}",
    "{city} indie rock punk shows tickets {month_year}",
    "{city} gigs listings this week {month_year}",
    "{city} DJ sets tonight club lineup {month_year}",
    "{city} venue events calendar upcoming shows {month_year}",
    "{city} local events listings music nightlife {month_year}",
    "{city} underground rave warehouse party {month_year}",
    "{city} disco drum and bass garage night {month_year}",
]

# City -> (country for Tavily, language of its listings, templates, months).
# A city not here is Italian, as every sweep before this one.
FOREIGN_CITIES = {
    "San Francisco": (
        "united states",
        "en",
        ENGLISH_TEMPLATES,
        learning.ENGLISH_MONTHS,
    ),
    "London": ("united kingdom", "en", ENGLISH_TEMPLATES, learning.ENGLISH_MONTHS),
    "Marseille": ("france", "fr", FRENCH_TEMPLATES, learning.FRENCH_MONTHS),
    "Girona": ("spain", "ca", CATALAN_TEMPLATES, CATALAN_MONTHS),
    "Banyoles": ("spain", "ca", CATALAN_TEMPLATES, CATALAN_MONTHS),
    "Madrid": ("spain", "es", SPANISH_TEMPLATES, SPANISH_MONTHS),
    # Barcelona (owner, 2026-12-24): Spanish and Catalan phrasings. "es" is
    # the language a translated page is traded for (local_page).
    "Barcelona": ("spain", "es", BARCELONA_TEMPLATES, SPANISH_MONTHS),
    # The cities under the names the graph holds them by: the writer renames
    # a city to what Nominatim calls it, so "Lisbon" would be swept under one
    # name and stored under the other.
    "Lisboa": ("portugal", "pt", PORTUGUESE_TEMPLATES, PORTUGUESE_MONTHS),
    "Porto": ("portugal", "pt", PORTUGUESE_TEMPLATES, PORTUGUESE_MONTHS),
}


_LANGUAGE_SEGMENT = re.compile(r"^/(?:en|it|es|ca|fr|de|pt)(?=/|$)", re.IGNORECASE)


def page_identity(url: str) -> str:
    """A page's URL with any leading language segment dropped.

    visitbergamo.net serves the same agenda at /eventi and /en/eventi, and the
    model translates as it reads, so both copies came out "new" with different
    names ("…Quartetti" and "…Quartets") and no name-based dedup can join them.
    One page per identity is read; the other is never extracted.
    """
    parts = urlsplit(url)
    path = _LANGUAGE_SEGMENT.sub("", parts.path) or "/"
    return (
        f"{parts.netloc.lower().removeprefix('www.')}{path.rstrip('/')}?{parts.query}"
    )


# The swept provinces are Italian (see SWEEP_COUNTRY), so Italian is the
# language a listing's own names are in.
SWEEP_LANGUAGE = "it"


def local_page(url: str, language: str = SWEEP_LANGUAGE) -> str | None:
    """The same page in the sweep's language, when `url` is a translation.

    One sweep can find only visitbergamo.net/en/eventi. Read in English, its
    events get English names ("Extravagant 17th Century") that the graph's
    Italian copies ("Seicento Stravagante") do not match, so they were written
    again. The version without the language segment is the site's own.
    None when the URL has no foreign language segment.
    """
    parts = urlsplit(url)
    segment = _LANGUAGE_SEGMENT.match(parts.path)
    if segment is None or segment.group(0)[1:].lower() == language:
        return None
    return urlunsplit(parts._replace(path=parts.path[segment.end() :] or "/"))


def _is_past(start_at: datetime) -> bool:
    """Whether an extracted start time has already gone by.

    The extraction prompt asks for naive ISO, but a prompt is an instruction
    and not a guard: pages state offsets and the LLM repeats them, and
    comparing an aware value against naive now() raised TypeError out of the
    whole sweep — one offset-bearing draft lost every page's candidates.
    """
    if start_at.tzinfo is not None:
        return start_at < datetime.now().astimezone()
    return start_at < datetime.now()


class Candidate(BaseModel):
    draft: EventDraft
    source_url: str
    missing: list[str] = []
    dedup_status: str = "new"  # new | exists | similar
    matched_uid: str | None = None
    matched_name: str | None = None
    similarity: float | None = None


class SweepResult(BaseModel):
    city: str
    candidates: list[Candidate] = []
    stats: dict = {}
    # What each page said, for agent/pages.py; never part of the report itself.
    pages: list[SweptPage] = []


def plan_queries() -> list[str]:
    """The templates this sweep will spend its credits on.

    Most slots go to the phrasings that have earned them and the last is
    reserved for a trial, which is the whole reason the vocabulary can
    improve. Before anything has been learned the file's list is the answer,
    so a fresh database sweeps exactly as it did before this existed.

    The trial used to be returned beside the list so the stats could name it.
    Nothing rendered that stat, so the pair is gone; the trial is still the
    last element when there is one, and `learning.select_trial` is where the
    concept lives.
    """
    standing = learning.standing_templates(QUERY_TEMPLATES, QUERY_SLOTS - 1)
    trial = learning.select_trial(TRIAL_TEMPLATES)
    # select_trial refuses standing phrasings, but its store-read can fail and
    # fall back — never run the identical query twice in one sweep.
    if trial and trial in standing:
        trial = None
    return [*standing, trial] if trial else standing[:QUERY_SLOTS]


def sweep_city(city: str, max_pages: int | None = None) -> SweepResult:
    """Dry-run discovery for one city. Never writes to the graph."""
    max_pages = max_pages or settings.sweep_max_pages
    now = datetime.now()
    foreign = FOREIGN_CITIES.get(city)
    if foreign:
        country, language, templates, months = foreign
    else:
        country, language, months = SWEEP_COUNTRY, SWEEP_LANGUAGE, preparse.MONTHS
        templates = plan_queries()
    # Month names are spelled out, never strftime("%B"): that answers in the
    # process locale, which is C on both this box and the container -- so it was
    # putting "August 2026" inside otherwise-Italian queries, the exact mistake
    # the templates above exist to avoid. Not setlocale either, which is
    # process-global and not thread-safe.
    month_year = f"{months[now.month - 1]} {now.year}"
    catalan_month_year = f"{CATALAN_MONTHS[now.month - 1]} {now.year}"
    include, exclude = learning.domain_filters(city)

    # One credit per call regardless of how many rows come back, so this counts
    # calls, not results. Recorded on the report because a monthly allowance
    # nobody can see is one nobody notices spending.
    tavily_calls = 0

    # Pages someone vouched for, fetched outright rather than searched for.
    # Search finds these sites and cannot read them, which is the whole reason
    # they are here. Fetched before the queries run: when a search also
    # surfaces one of these URLs, it is then the search's copy that is dropped
    # as already seen — that copy is a snippet, and it would be read with the
    # head cut a vouched page is exempt from.
    agenda: list[tavily.SearchHit] = []
    # One call per depth, because depth is the source's and not the sweep's:
    # see learning.SEED_SOURCES. A depth nobody asks for makes no call.
    for depth in ("basic", "advanced"):
        fetched = tavily.extract(learning.agenda_urls(city, depth), depth)
        # Billed per successful extraction, so a page that could not be
        # fetched costs nothing and must not be counted.
        tavily_calls += tavily.extract_credits(len(fetched), depth)
        agenda.extend(fetched)
    # Pages only a real browser reads (agent/browser.py). No credit spent.
    agenda.extend(browser.render(learning.agenda_urls(city, "browser")))
    # Their schema.org events, one line each, every line opening with its start.
    schema = browser.render(learning.agenda_urls(city, "schema"), events_in=city)
    agenda.extend(schema)
    starts_first = {hit.url for hit in schema}
    vouched = {hit.url for hit in agenda}

    per_template: list[list[tavily.SearchHit]] = []
    queries: list[str] = []
    seen_urls: set[str] = set(vouched)
    url_query: dict[str, str] = {}
    for position, template in enumerate(templates):
        query = template.format(
            city=city, month_year=month_year, catalan_month_year=catalan_month_year
        )
        queries.append(template)
        tavily_calls += 1
        # Only the first slot is narrowed to what is already trusted. The rest
        # run open, because a search restricted to the sites it already knows
        # can only ever confirm them — the list would close around whatever it
        # found first and never see a venue that opened last month.
        # The store's trusted domains are Italian, so a foreign city never
        # narrows: its first slot would only search Italian sites.
        narrow = position == 0 and len(include) >= 3 and not foreign
        focus = include if narrow else None
        kept = []
        for hit in tavily.search(
            query,
            settings.sweep_results_per_query,
            country=country,
            include_domains=focus,
            # Applied to every slot: dropping a known-empty domain costs
            # nothing and never narrows the field to the already-known.
            exclude_domains=exclude,
        ):
            if hit.url in seen_urls:
                continue
            seen_urls.add(hit.url)
            url_query[hit.url] = template
            kept.append(hit)
        per_template.append(kept)

    # Round-robin rather than concatenation. max_pages truncates below, and
    # appending template after template spends the whole budget on the first
    # one's results — the later, narrower phrasings are what reach the circuit,
    # so they must not be the ones that fall off the end.
    pages = agenda + [hit for row in zip_longest(*per_template) for hit in row if hit]
    # Language twins of a page already in the list are dropped before they cost
    # an extraction (page_identity). First one wins, so a vouched page beats
    # its searched twin.
    identities: set[str] = set()
    distinct = []
    for hit in pages:
        identity = page_identity(hit.url)
        if identity not in identities:
            identities.add(identity)
            distinct.append(hit)
    # Bounds the LLM extraction below, never the Tavily spend above: the calls
    # have already been made and paid for by the time this runs. Vouched pages
    # sit outside the budget: counted in it, Marseille's twenty-two of them
    # left three of eighty searched pages read (2026-10-15), eight credits
    # spent on three pages.
    searched = [hit for hit in distinct if hit.url not in vouched]
    pages = [hit for hit in distinct if hit.url in vouched] + searched[:max_pages]

    # A translated page is swapped for the site's own (local_page), fetched
    # after the cut so only pages that will be read are paid for. One that
    # cannot be fetched is read as found rather than lost.
    swaps = {
        hit.url: local for hit in pages if (local := local_page(hit.url, language))
    }
    if swaps:
        fetched = tavily.extract(sorted(set(swaps.values())))
        tavily_calls += tavily.extract_credits(len(fetched))
        by_identity = {page_identity(hit.url): hit for hit in fetched}
        swapped = []
        for hit in pages:
            local_hit = (
                by_identity.get(page_identity(hit.url)) if hit.url in swaps else None
            )
            if local_hit is not None and hit.url in url_query:
                url_query[local_hit.url] = url_query[hit.url]
            swapped.append(local_hit or hit)
        pages = swapped

    drafts: list[tuple[EventDraft, str]] = []
    pages_with_events = 0
    read: list[SweptPage] = []
    events_per_query: dict[str, int] = {}
    # Per-page bookkeeping, folded into the store at the end of the sweep.
    observed: dict[str, dict] = {}
    for hit in pages:
        domain = source_domain(hit.url)
        seen = observed.setdefault(
            domain,
            {"pages": 0, "pages_with_events": 0},
        )
        seen["pages"] += 1
        text = hit.raw_content or hit.content
        if not text.strip():
            continue
        is_vouched = hit.url in vouched
        if is_vouched:
            text = learning.programme_of(domain, text)
        if is_vouched and learning.weekday_calendar(domain):
            text, unresolved = preparse.resolve(text, datetime.now().date())
            if unresolved:
                # Left as printed for the model and the reviewer, never forced
                # onto a date; worth a line, since the page is a vouched one.
                logger.warning(f"{hit.url}: no date fits {unresolved}")
        if is_vouched and learning.day_headings(domain):
            text = preparse.stamp_day_headings(text, datetime.now().date())
        read.append(SweptPage(url=hit.url, text=text))
        found = page_reader.extract_events_from_page(
            text,
            url=hit.url,
            city=city,
            # The source's own note on its layout (learning.SEED_SOURCES).
            hint=learning.hint(domain) if is_vouched else "",
            vouched=is_vouched,
            # Lets a long listing be read a chunk of whole entries at a time.
            date_first=is_vouched
            and (learning.date_first(domain) or hit.url in starts_first),
        )
        if found:
            pages_with_events += 1
            seen["pages_with_events"] += 1
            # Credit the template that surfaced the page. Agenda pages have no
            # template and rightly count for none. Display-only: the dashboard
            # renders it; promotion reads candidates_new alone
            # (learning._query_yield).
            if template := url_query.get(hit.url):
                events_per_query[template] = events_per_query.get(template, 0) + 1
        drafts.extend((draft, hit.url) for draft in found)

    for draft, _ in drafts:
        if not draft.city:
            draft.city = city  # the page was found searching this city
    # A draft whose venue is a real place goes before one whose "venue" is only
    # the city or nothing, so when two pages list the same night (the key
    # below) the copy that kept is the one that can be put on a map.
    drafts.sort(key=lambda d: norm(d[0].venue or "") in ("", norm(d[0].city or "")))

    candidates: list[Candidate] = []
    skipped_past = 0
    seen_keys: set[tuple[str, str, str]] = set()
    for draft, url in drafts:
        # One malformed draft is one lost candidate, never a lost sweep: the
        # nearest handler above this loop marks the whole report failed, which
        # once cost every page's candidates to a single odd start_at.
        try:
            start_at = parse_start_at(draft.start_at or "")
        except Exception as e:
            logger.warning(f"Unreadable draft from {url}: {e}")
            continue
        if start_at is not None and _is_past(start_at):
            skipped_past += 1
            continue

        # Intra-sweep dedup: two pages listing the same gig collapse to one.
        # City, not venue: the same night is often "Bergamo" on one page and
        # the hall on another (graph.probe_duplicate, same reasoning).
        # ponytail: two different shows with one generic name ("TRIBUTO") on
        # the same day in one city collapse too; add the start time if it bites.
        key = (
            norm(draft.name or (draft.artists[0] if draft.artists else "")),
            (start_at.date().isoformat() if start_at else ""),
            norm(draft.city or ""),
        )
        if key in seen_keys:
            continue
        seen_keys.add(key)

        candidate = Candidate(
            draft=draft, source_url=url, missing=missing_required(draft, "admin_search")
        )
        try:
            if exact := graph.probe_duplicate(draft):
                candidate.dedup_status = "exists"
                candidate.matched_uid = exact.uid
                candidate.matched_name = exact.name
            elif near := graph.similar_event(draft):
                candidate.dedup_status = "similar"
                candidate.matched_uid = near.uid
                candidate.matched_name = near.name
                candidate.similarity = near.score
        except Exception as e:
            # Dedup is advisory in a dry run; a probe failure must not eat the sweep.
            logger.warning(f"Dedup probe failed for {key}: {e}")
        candidates.append(candidate)

    # ── Fold what this sweep learned into the store ──────────────────────────
    # Attribution runs on the "new" verdict, not on approval: the default
    # approve path takes every new candidate, so approval would measure the
    # dedup probe rather than anyone's judgement.
    new_per_domain: dict[str, int] = {}
    new_per_query: dict[str, int] = {}
    for candidate in candidates:
        if candidate.dedup_status != "new":
            continue
        domain = source_domain(candidate.source_url)
        new_per_domain[domain] = new_per_domain.get(domain, 0) + 1
        template = url_query.get(candidate.source_url)
        if template:
            new_per_query[template] = new_per_query.get(template, 0) + 1

    by_domain = {
        domain: {
            "pages": seen["pages"],
            "pages_with_events": seen["pages_with_events"],
            "candidates_new": new_per_domain.get(domain, 0),
        }
        for domain, seen in observed.items()
    }

    by_query = {
        template: {
            # A hardcoded 0 here left the store's decayed counter zeroing
            # forever while looking maintained — a lie the first ranking rule
            # to read it would have believed.
            "pages_with_events": events_per_query.get(template, 0),
            "candidates_new": new_per_query.get(template, 0),
        }
        for template in queries
    }

    try:
        learning.record_sources(by_domain)
        if not foreign:  # see FOREIGN_CITIES
            learning.record_queries(by_query)
            learning.promote_queries()
    except Exception as e:
        # The store is an optimisation for the next sweep, never a reason to
        # lose this one's candidates.
        logger.warning(f"Could not record what the sweep learned: {e}")

    return SweepResult(
        city=city,
        candidates=candidates,
        pages=read,
        stats={
            "queries": len(queries),
            "tavily_credits": tavily_calls,
            "domains": len(by_domain),
            "pages_searched": len(pages),
            "pages_with_events": pages_with_events,
            "drafts_extracted": len(drafts),
            "skipped_past": skipped_past,
            "candidates": len(candidates),
            "new": sum(1 for c in candidates if c.dedup_status == "new"),
            "exists": sum(1 for c in candidates if c.dedup_status == "exists"),
            "similar": sum(1 for c in candidates if c.dedup_status == "similar"),
            "complete": sum(1 for c in candidates if not c.missing),
        },
    )
