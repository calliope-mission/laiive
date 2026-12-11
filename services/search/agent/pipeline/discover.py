"""Stage 1: find a city's sources, inside the fence.

Places, on Google Maps. 1a `intense`, the first time: every term of the
venue_discovery taxonomy on the capital and the everywhere-terms on each
comune of the sweep and each wider area (a valley, the lake, the province).
1b `review`, every two months: the term-place pairs that found most before,
capped. `extend`: only the pairs no run has searched yet, after the profile
gained comuni, areas or terms.

Events, on the web (owner, 2026-11-11: "the presearch should look for venues
or events, then find the sources"). With `intense` and `extend`, the
event_search queries run over the areas; each page is read by the sweep's
page extractor, every night's venue inside the province becomes a candidate,
and the night itself goes to the review queue like a web agenda's.

Each place is checked against the province in code (CityProfile.in_province:
the Maps `ll` is a bias, not a fence), then added to the registry as a
candidate unless a row with its name and town, or its key, is already there.
Stage 2 picks the channels. Every search is charged through its run, which
stops at the cap.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from laiive_shared import EventDraft
from laiive_shared.normalize import norm, source_domain
from loguru import logger

from agent import page_reader, tavily
from agent.pipeline import agendas, extract, providers, registry, store
from agent.pipeline import city_profile as profiles
from agent.pipeline.city_profile import CityProfile, Term, handle_of
from agent.pipeline.runs import TABLE, Run

KIND = "venue_discovery"
EVENT_KIND = "event_search"
REVIEW_CAP = 20
# Tavily bills the query, not the rows; five pages a query keeps the reading
# (one gpt-4o-mini call a dated page) near the search's own cost.
EVENT_RESULTS = 5
MONTHS = (
    "gennaio",
    "febbraio",
    "marzo",
    "aprile",
    "maggio",
    "giugno",
    "luglio",
    "agosto",
    "settembre",
    "ottobre",
    "novembre",
    "dicembre",
)
# A night "in Piazza Garibaldi" names a square, not a source.
STREET_WORDS = frozenset(
    {"piazza", "piazzale", "via", "viale", "largo", "corso", "parco", "lungolago"}
)
_POSTCODE = re.compile(r"\b\d{5}\b")


def history(city_id: str, kind: str) -> list[dict]:
    """Every (query, place) pair past runs of this kind searched, with its yield."""
    rows = store.get(
        TABLE,
        {
            "city_profile": f"eq.{city_id}",
            "kind": f"eq.{kind}",
            "select": "result",
            "limit": "500",
        },
    )
    return [
        pair
        for row in rows
        for pair in (row.get("result") or {}).get("pairs") or []
        if isinstance(pair, dict)
    ]


def _searched(city_id: str, kind: str) -> set[tuple[str, str]]:
    return {(p.get("q") or "", p.get("comune") or "") for p in history(city_id, kind)}


def plan(
    profile: CityProfile, mode: str, cap: int | None = None
) -> list[tuple[Term, str]]:
    """The (term, place) pairs a Maps run searches, in the order they are spent.

    The capital comes first with every term, then each comune of the sweep
    and each area with the terms not marked capital_only, so a cap cuts the
    long tail of phrasings in the small places and never the capital.
    """
    taxonomy = profile.taxonomy_for(KIND)
    if taxonomy is None:
        raise ValueError(f"{profile.id} has no {KIND} taxonomy")
    capital = profile.comuni[0]
    everywhere = [term for term in taxonomy.terms if not term.capital_only]
    pairs = [(term, capital) for term in taxonomy.terms]
    for place in [*taxonomy.comuni, *taxonomy.areas]:
        if place != capital:
            pairs.extend((term, place) for term in everywhere)
    if mode == "review":
        pairs = _best(profile, pairs, cap or REVIEW_CAP)
    elif mode == "extend":
        done = _searched(profile.id, KIND)
        pairs = [p for p in pairs if (p[0].q, p[1]) not in done]
    return pairs[:cap] if cap else pairs


def _best(
    profile: CityProfile, pairs: list[tuple[Term, str]], cap: int
) -> list[tuple[Term, str]]:
    """The pairs that found most new sources over past runs; the intense
    plan's head when nothing has run yet."""
    score: dict[tuple[str, str], float] = {}
    for pair in history(profile.id, KIND):
        key = (pair.get("q") or "", pair.get("comune") or "")
        # New sources are the point; places inside the fence break ties,
        # because a term that keeps finding real places may find new ones.
        score[key] = (
            score.get(key, 0.0)
            + int(pair.get("new") or 0)
            + int(pair.get("inside") or 0) / 100
        )
    if not score:
        return pairs[:cap]
    ranked = sorted(pairs, key=lambda p: -score.get((p[0].q, p[1]), 0.0))
    return ranked[:cap]


def _found(place: providers.Place, profile: CityProfile) -> dict:
    """A Maps place as the registry takes it. A "website" that is an Instagram
    or Facebook page (Zero Club's is) becomes that channel, so the place lands
    on the row its seed already made."""
    website = place.website or ""
    domain = profiles.own_domain(website)
    instagram = facebook = ""
    if not domain and "instagram.com/" in website:
        instagram = handle_of(website)
    elif not domain and "facebook.com/" in website:
        facebook = website
    return {
        "name": place.name,
        "address": place.address,
        "town": profile.comune_of(place.address) or "",
        "website": website if domain else "",
        "instagram": instagram,
        "facebook": facebook,
        "category": place.category,
    }


def event_plan(profile: CityProfile, mode: str, now: datetime) -> list[tuple[str, str]]:
    """The (query, area) pairs of the event search, each template over every
    area before the next template, so a budget stop still covers the province."""
    taxonomy = profile.taxonomy_for(EVENT_KIND)
    if taxonomy is None or mode == "review":
        return []
    month_year = f"{MONTHS[now.month - 1]} {now.year}"
    pairs = [
        (template.format(place=place, month_year=month_year).strip(), place)
        for template in taxonomy.templates
        for place in taxonomy.areas
    ]
    if mode == "extend":
        done = _searched(profile.id, EVENT_KIND)
        pairs = [p for p in pairs if p not in done]
    return pairs


def venue_of(draft: EventDraft, profile: CityProfile) -> dict | None:
    """A night's venue as a candidate place; None for a square or a street,
    or when the night is outside the province or names no comune of it."""
    name = (draft.venue or "").strip()
    if not name or norm(name).split(" ", 1)[0] in STREET_WORDS:
        return None
    address = draft.address or ""
    if _POSTCODE.search(address) and not profile.in_province(address):
        return None
    town = profile.comune_of(draft.city or "") or profile.comune_of(address)
    if not town:
        return None
    return {
        "name": name,
        "town": town,
        "address": address,
        "website": "",
        # Read as music by category_tier: Stage 2 probes these first.
        "category": "live music (event page)",
    }


def discover_events(
    profile: CityProfile,
    mode: str,
    *,
    job_id: str | None = None,
    now: datetime | None = None,
) -> dict:
    """The event search: pages that list nights, their venues as candidates,
    their nights into the review queue. {} when the mode runs none."""
    now = now or datetime.now()
    pairs = event_plan(profile, mode, now)
    if not pairs:
        return {}
    per_pair: list[dict] = []
    counts = {
        "pages": 0,
        "items": 0,
        "pending": 0,
        "duplicates": 0,
        "written": 0,
        "undated": 0,
        "skipped_past": 0,
        "not_music": 0,
    }
    seen = extract.pending_keys(profile.id)
    read_urls: set[str] = set()
    request = {"mode": mode, "planned": len(pairs), "job_id": job_id}
    with (
        Run(profile.id, "discover", EVENT_KIND, "tavily", request) as search_run,
        Run(profile.id, "extract", EVENT_KIND, "openai", request) as read_run,
    ):
        search_run.result = {"mode": mode, "planned": len(pairs), "pairs": per_pair}
        read_run.result = counts
        for q, place in pairs:
            if search_run.stopped or read_run.stopped:
                break
            if not search_run.try_charge(1):
                break
            hits = tavily.search(q, EVENT_RESULTS, country=profile.tavily_country)
            pair: dict[str, Any] = {
                "q": q,
                "comune": place,
                "hits": len(hits),
                "pages": 0,
                "nights": 0,
            }
            found: list[dict] = []
            for hit in hits:
                text = hit.raw_content or hit.content
                # An undated page is no listing, and costs no model call.
                if hit.url in read_urls or not page_reader._dated(text):
                    continue
                read_urls.add(hit.url)
                if not read_run.try_charge(units=1, usd=agendas.PAGE_USD_ESTIMATE):
                    break
                pair["pages"] += 1
                drafts = page_reader.extract_events_from_page(
                    text, url=hit.url, city=f"{place} ({profile.name})"
                )
                for draft in drafts:
                    venue = venue_of(draft, profile)
                    if venue is None:
                        continue
                    pair["nights"] += 1
                    found.append(venue)
                    draft.city = venue["town"]
                    extract.enqueue(
                        profile,
                        draft,
                        agendas.record_of(draft),
                        [],
                        meta={
                            "source_id": source_domain(hit.url),
                            "platform": "web",
                            "post_id": None,
                            "source_url": hit.url,
                            "image_sha256": None,
                            "raw_text": None,
                        },
                        source={},
                        rate=None,
                        seen=seen,
                        counts=counts,
                        job_id=job_id,
                        now=now,
                    )
            added = registry.add_candidates(profile, found, search_run.id)
            pair.update(new=added["new"], names=added["names"])
            per_pair.append(pair)
            counts["pages"] += pair["pages"]
            search_run.found(results=len(hits), new_sources=added["new"])
            logger.info(
                f"events {profile.id}: {q!r}: {len(hits)} hits, {pair['pages']} pages, "
                f"{pair['nights']} nights in the province, {added['new']} new sources"
            )
        read_run.found(
            results=counts["pages"],
            candidates=counts["items"],
            duplicates=counts["duplicates"],
        )
    return {
        "event_searches": len(per_pair),
        "event_pages": counts["pages"],
        "event_nights": sum(p["nights"] for p in per_pair),
        "event_new_sources": sum(p["new"] for p in per_pair),
        "event_items": counts["items"],
        "event_pending": counts["pending"],
        "event_names": [name for p in per_pair for name in p["names"]],
        "budget": [search_run.line(), read_run.line()],
    }


def discover(
    city_id: str,
    mode: str = "intense",
    *,
    cap: int | None = None,
    job_id: str | None = None,
) -> dict:
    """Run Stage 1 for one city; the summary the job row keeps."""
    profile = profiles.load(city_id)
    # The seeds are a floor: in before anything is searched, idempotent.
    seeded = registry.seed(profile)
    pairs = plan(profile, mode, cap)
    per_pair: list[dict] = []
    result: dict = {
        "mode": mode,
        "planned": len(pairs),
        "pairs": per_pair,
        "outside_province": 0,
        "seeded": seeded,
    }
    with Run(
        profile.id,
        "discover",
        KIND,
        "serpapi",
        {"mode": mode, "planned": len(pairs), "job_id": job_id},
        counter=providers.serpapi_used_this_month(),
    ) as run:
        run.result = result
        for term, comune in pairs:
            run.charge(1)
            places = providers.maps_search(f"{term.q} {comune}", profile.ll())
            inside = [p for p in places if profile.in_province(p.address)]
            result["outside_province"] += len(places) - len(inside)
            added = registry.add_candidates(
                profile, [_found(p, profile) for p in inside], run.id
            )
            per_pair.append(
                {
                    "q": term.q,
                    "tag": term.tag,
                    "comune": comune,
                    "places": len(places),
                    "inside": len(inside),
                    "new": added["new"],
                    "dropped": added["dropped"],
                    "names": added["names"],
                }
            )
            run.found(results=len(places), new_sources=added["new"])
            logger.info(
                f"discover {profile.id}: {term.q!r} in {comune}: {len(places)} places, "
                f"{len(inside)} inside, {added['new']} new"
            )
    events = discover_events(profile, mode, job_id=job_id)
    return {
        "run_id": run.id,
        "status": run.status,
        "mode": mode,
        "planned": len(pairs),
        "searched": len(per_pair),
        "results": run.counts["results"],
        "outside_province": result["outside_province"],
        "new_sources": run.counts["new_sources"] + events.get("event_new_sources", 0),
        "new_names": [name for pair in per_pair for name in pair["names"]]
        + events.pop("event_names", []),
        "seeded": seeded,
        **{k: v for k, v in events.items() if k != "budget"},
        "budget": [run.line(), *events.get("budget", [])],
    }
