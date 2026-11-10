"""Stage 1: find a city's sources on Google Maps, inside the fence.

1a `intense`, the first time: every term of the venue_discovery taxonomy on
the capital and the everywhere-terms on each comune of the sweep. 1b
`review`, every two months: the term-comune pairs that found most before,
capped. Each place is checked against the province in code
(CityProfile.in_province: the Maps `ll` is a bias, not a fence), then added
to the registry as a candidate unless a row with its name and town, or its
key, is already there. Stage 2 picks the channels. Every search is charged
through the run, which stops the stage at the cap.
"""

from loguru import logger

from agent.pipeline import profile as profiles
from agent.pipeline import providers, registry
from agent.pipeline.profile import CityProfile, Term, handle_of
from agent.pipeline.runs import Run, recent

KIND = "venue_discovery"
REVIEW_CAP = 20


def plan(
    profile: CityProfile, mode: str, cap: int | None = None
) -> list[tuple[Term, str]]:
    """The (term, comune) pairs a run searches, in the order they are spent.

    The capital comes first with every term, then each comune of the sweep
    with the terms not marked capital_only, so a cap cuts the long tail of
    phrasings in the small towns and never the capital.
    """
    taxonomy = profile.taxonomy_for(KIND)
    if taxonomy is None:
        raise ValueError(f"{profile.id} has no {KIND} taxonomy")
    capital = profile.comuni[0]
    pairs = [(term, capital) for term in taxonomy.terms]
    for comune in taxonomy.comuni or []:
        if comune == capital:
            continue
        pairs.extend((term, comune) for term in taxonomy.terms if not term.capital_only)
    if mode == "review":
        pairs = _best(profile, pairs, cap or REVIEW_CAP)
    return pairs[:cap] if cap else pairs


def _best(
    profile: CityProfile, pairs: list[tuple[Term, str]], cap: int
) -> list[tuple[Term, str]]:
    """The pairs that found most new sources over past runs; the intense
    plan's head when nothing has run yet."""
    score: dict[tuple[str, str], float] = {}
    for row in recent(profile.id, 50):
        if row.get("kind") != KIND:
            continue
        for pair in (row.get("result") or {}).get("pairs") or []:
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
    return {
        "run_id": run.id,
        "status": run.status,
        "mode": mode,
        "planned": len(pairs),
        "searched": len(per_pair),
        "results": run.counts["results"],
        "outside_province": result["outside_province"],
        "new_sources": run.counts["new_sources"],
        "new_names": [name for pair in per_pair for name in pair["names"]],
        "seeded": seeded,
        "budget": run.line(),
    }
