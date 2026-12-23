"""Stage 2: find and choose a source's channels.

A registry row says what a source is; this says where it speaks. For every
source with no checked channel: one Tavily search for its Instagram handle
(and its own site, when a result's domain carries its name), SerpApi's web
search only when Tavily finds nothing; then one Apify run of a few posts for
every handle found, to read when it last posted and how often; and one
Tavily extract for every own website, to see whether it is a dated agenda.
Code chooses: Instagram when it posts, the site when it is an agenda, both
when both. A source whose channels have gone quiet is `silent`; one with
nothing found stays `candidate` with the note saying so.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import UTC, date, datetime
from urllib.parse import urljoin, urlparse

from laiive_shared.normalize import norm
from loguru import logger

from agent import learning, page_reader, tavily
from agent.pipeline import city_profile as profiles
from agent.pipeline import providers, registry
from agent.pipeline.city_profile import Channel, CityProfile, own_domain
from agent.pipeline.runs import Run

KIND = "source_probe"
# Sources per run: Tavily one credit each plus the extracts, Apify a few posts
# each; both inside their run caps at this size.
PROBE_CAP = 40
CHECK_POSTS = 6
# Posts a month from which Instagram is worth collecting, and the silence
# after which a source is `silent` rather than active.
ACTIVE_POSTS_PER_MONTH = 0.5
SILENT_AFTER_DAYS = 180
# A source the search found nothing for is searched again after this.
RETRY_AFTER_DAYS = 60
_PROBED = re.compile(r"\bprobe (\d{4}-\d{2}-\d{2}):")

_IG_RESERVED = frozenset(
    {
        "p",
        "reel",
        "reels",
        "explore",
        "stories",
        "accounts",
        "tv",
        "about",
        "legal",
        "directory",
        # instagram.com/instagram is Instagram's own account; a result that
        # links it is about the platform, not the venue (first Stage 2 run).
        "instagram",
        "developer",
        "web",
    }
)
# Six posts in one busy day read as 150 a month; the rate says a source posts,
# it is not a measurement worth more than this.
MAX_POSTS_PER_MONTH = 60.0
_FB_RESERVED = frozenset(
    {"p", "pages", "events", "groups", "profile.php", "share", "watch"}
)
_IG_URL = re.compile(r"instagram\.com/([A-Za-z0-9_.]{2,40})")
_FB_URL = re.compile(r"facebook\.com/([A-Za-z0-9_.-]{3,80})")

# A site's home page is rarely its agenda (22 of 33 dated sites gave the
# first Stage 3b run nothing; Druso's nights are on /event-list). The agenda
# is found by the words its path carries, read off the home page's own links.
AGENDA_STRONG = (
    "eventi",
    "events",
    "agenda",
    "calendario",
    "calendar",
    "programma",
    "programmazione",
    "concerti",
    "event-list",
    "eventlist",
    "cartellone",
    "whats-on",
    "whatson",
)
AGENDA_WEAK = (
    "live",
    "date",
    "serate",
    "gigs",
    "spettacoli",
    "stagione",
    "lineup",
    "line-up",
    "shows",
    "evento",
    "event",
)
AGENDA_NEVER = ("archiv", "passat", "/past", "gallery", "galleria", "foto", "news")
SUBPAGES_PER_SITE = 2
_HREF = re.compile(r"""href\s*=\s*["']([^"'#\s]+)""", re.IGNORECASE)
_ASSET = re.compile(r"\.(css|js|png|jpe?g|gif|svg|webp|ico|pdf|xml|json|woff2?|mp4)$")
_TRACKING = re.compile(r"(utm_[a-z]+|fbclid|gclid)=[^&]*&?")


def clean_url(url: str) -> str:
    """No fragment, no tracking parameters, no dangling '?' or '&'."""
    base, _, query = url.split("#")[0].partition("?")
    query = _TRACKING.sub("", query).strip("&")
    return f"{base}?{query}" if query else base


def agenda_links(html: str, base: str) -> list[str]:
    """The same site's links whose path says agenda, best first."""
    domain = own_domain(base)
    scored: dict[str, int] = {}
    for href in _HREF.findall(html):
        url = clean_url(urljoin(base, href.strip()))
        if (
            not url.startswith("http")
            or own_domain(url) != domain
            or _same_page(url, base)
        ):
            continue
        path = urlparse(url).path.lower()
        segments = [s for s in path.split("/") if s]
        # A file, a theme asset, an archive of past nights: not an agenda
        # (Ninfea's "agenda" was a calendar plugin's CSS, Maite's its archive).
        if (
            _ASSET.search(path)
            or "/wp-" in path
            or any(w in path for w in AGENDA_NEVER)
        ):
            continue
        score = sum(2 for w in AGENDA_STRONG if w in path) + sum(
            1 for w in AGENDA_WEAK if w in path
        )
        if score:
            # The listing over one night on it: /eventi/ beats
            # /eventi/2026/11/a-night, whatever words the deep path carries;
            # and /event/brigade-loco-live, where the agenda word is not in
            # the last segment, is one night, not the list.
            depth = len(segments) - 1
            last = segments[-1] if segments else ""
            others = [
                w
                for w in re.split(r"[-_.]+", last)
                if w
                and not w.isdigit()
                and not any(a in w for a in AGENDA_STRONG + AGENDA_WEAK)
            ]
            one_night = depth >= 1 and len(others) >= 2
            weight = score * 10 - depth * 8 - (15 if one_night else 0)
            if weight > 0:
                scored[url] = max(scored.get(url, 0), weight)
    return [u for u, _ in sorted(scored.items(), key=lambda kv: -kv[1])][
        :SUBPAGES_PER_SITE
    ]


def agenda_candidates(url: str) -> list[str]:
    """The pages to test for one site, best first: the hand list's agenda for
    a domain it knows (learning.SEED_SOURCES), the home page's own agenda
    links, then the page itself."""
    url = clean_url(url)
    known = learning.SEED_SOURCES.get(own_domain(url), {}).get("agenda")
    pages = [clean_url(u) for u in known] if isinstance(known, list) else []
    if not pages:
        pages = agenda_links(providers.fetch_text(url), url)
    pages.append(url)
    out: list[str] = []
    for page in pages:
        if not any(_same_page(page, seen) for seen in out):
            out.append(page)
    return out


def handles_in(text: str) -> list[str]:
    """Instagram handles named by URL in a text, in order, reserved paths skipped."""
    out: list[str] = []
    for match in _IG_URL.finditer(text or ""):
        handle = match.group(1).lower().rstrip(".")
        if handle not in _IG_RESERVED and handle not in out:
            out.append(handle)
    return out


def needs_probe(row: dict, now: datetime | None = None) -> bool:
    """No channel checked yet, and no probe in the last RETRY_AFTER_DAYS: a
    search that found nothing was repeated by every run (2026-11-12)."""
    if any(c.checked_at for c in registry.channels_of(row)):
        return False
    probed = _PROBED.findall(row.get("notes") or "")
    now = now or datetime.now(UTC)
    return not probed or (now.date() - date.fromisoformat(max(probed))).days >= (
        RETRY_AFTER_DAYS
    )


def category_of(row: dict) -> str:
    """The Maps category a discovered row carries at the head of its note."""
    note = (row.get("notes") or "").split(" | ")[0]
    return note.split(" · ")[0].strip() if row.get("added_by") == "discovery" else ""


def priority(row: dict, profile: CityProfile) -> tuple[int, int, str]:
    """Active rows first, then the city's category tiers (music before plain
    bars, dropped categories last); stable by name."""
    tier = (
        profile.category_tier(category_of(row), row.get("name") or "")
        if row.get("added_by") == "discovery"
        else 0
    )
    return (
        0 if row.get("registry_status") == "active" else 1,
        2 if tier is None else tier,
        row.get("name") or "",
    )


def _name_tokens(name: str, profile: CityProfile) -> list[str]:
    """The words of a name that could be its domain: not a comune (Divina
    Bergamo's "site" came out as bergamonews.it), not a generic word (a bare
    "Circolo Arci" found the national ARCI portal)."""
    skip = (
        {profiles.slug(c) for c in profile.comuni}
        | set(registry._GENERIC)
        | {"bergamo"}
    )
    return [
        t
        for t in re.split(r"[^a-z0-9]+", profiles.slug(name))
        if len(t) >= 4 and t not in skip
    ]


def handle_matches(handle: str, name: str, profile: CityProfile) -> bool:
    """Whether an Instagram handle a search surfaced is this source's own.

    The first handle in the results was taken as it came, and a wedding
    photographer, a bar in Taormina and the town hall of Ponte San Pietro
    became venues' channels (backlog 4, 2026-11-10). A handle is the
    source's when its letters hold the whole name, or the name holds the
    handle, or one of the name's two longest own words (not a comune, not a
    generic word, four letters or more) is in it: "hogislandbeer" carries
    "beer", "michelevilletti" carries neither "bellagente" nor "musicista".
    """
    lowered = handle.lower()
    letters = re.sub(r"[^a-z0-9]", "", lowered)
    compact = re.sub(r"[^a-z0-9]", "", profiles.slug(name))
    if not letters or not compact:
        return False
    if _carries(lowered, compact) or (len(letters) >= 4 and letters in compact):
        return True
    comune_parts = {
        part for c in profile.comuni for part in profiles.slug(c).split("-")
    }
    words = [t for t in _name_tokens(name, profile) if t not in comune_parts]
    longest = sorted(words, key=len, reverse=True)[:2]
    return any(_carries(lowered, w) for w in longest)


def _carries(handle: str, word: str) -> bool:
    """The word ends where a handle's own word ends: at a separator, a digit,
    the end, or a two-letter tail ("drusobg"); "thedreaminghome" does not
    carry "dream", the letters run on."""
    return (
        re.search(re.escape(word) + r"(?:[._\-\d]|$|[a-z]{1,2}(?:[._\-\d]|$))", handle)
        is not None
    )


def _ts(value: str) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def find_channels(
    row: dict, profile: CityProfile, tavily_run: Run, serpapi_run: Run | None
) -> tuple[list[Channel], list[str]]:
    """The source's channels, with its handle and site found by search when
    the row has neither. Tavily first (one credit), SerpApi's web search only
    when Tavily names no handle (owner, GATE 1)."""
    channels = registry.channels_of(row)
    notes: list[str] = []
    have_ig = any(c.type == "instagram" and c.handle for c in channels)
    have_site = any(c.type == "website" and c.url for c in channels)
    if have_ig and have_site:
        return channels, notes
    taxonomy = profile.taxonomy_for(KIND)
    template = (
        taxonomy.templates
        if taxonomy and taxonomy.templates
        else ["{name} {town} instagram"]
    )[0]
    query = template.format(name=row["name"], town=row.get("town") or profile.name)

    hits: list[tuple[str, str]] = []
    if tavily_run.try_charge(1):
        hits = [
            (hit.url, hit.content)
            for hit in tavily.search(query, 10, country=profile.tavily_country)
        ]
    found_ig = any(handles_in(url) or handles_in(text) for url, text in hits)
    if (
        not have_ig
        and not found_ig
        and serpapi_run is not None
        and serpapi_run.try_charge(1)
    ):
        try:
            hits.extend((web.url, web.snippet) for web in providers.web_search(query))
        except providers.ProviderError as e:
            logger.warning(f"web search failed for {row['name']!r}: {e}")

    tokens = _name_tokens(row["name"], profile)
    passed_over: list[str] = []
    for url, text in hits:
        if not have_ig:
            for handle in handles_in(url) or handles_in(text):
                if not handle_matches(handle, row["name"], profile):
                    passed_over.append(handle)
                    continue
                channels.append(
                    Channel(
                        type="instagram", handle=handle, method="apify_ig", info="both"
                    )
                )
                notes.append(f"instagram @{handle} found by search")
                have_ig = True
                break
        domain = own_domain(url)
        if (
            not have_site
            and domain
            and any(t in domain.replace("-", "") for t in tokens)
        ):
            channels.append(
                Channel(type="website", url=f"https://{domain}/", info="text")
            )
            notes.append(f"site {domain} found by search")
            have_site = True
        facebook = _FB_URL.search(url)
        if (
            facebook
            and facebook.group(1).lower() not in _FB_RESERVED
            and not any(c.type == "facebook" for c in channels)
        ):
            channels.append(
                Channel(
                    type="facebook", url=url.split("?")[0], method="none", info="both"
                )
            )
    if not have_ig and passed_over:
        notes.append(
            "no handle carries the name (passed over: "
            + ", ".join(f"@{h}" for h in dict.fromkeys(passed_over[:3]))
            + ")"
        )
    if not have_ig and not have_site:
        notes.append("no handle or site found by search")
    return channels, notes


def check_instagram(
    handles: list[str], apify_run: Run, now: datetime | None = None
) -> dict[str, dict]:
    """One actor run for every handle: when each last posted, how often."""
    if not handles:
        return {}
    now = now or datetime.now(UTC)
    estimate = round(
        len(handles) * CHECK_POSTS * providers.APIFY_USD_PER_POST + 0.01, 4
    )
    if not apify_run.try_charge(units=0, usd=estimate):
        return {}
    posts, accounting = providers.instagram_posts(handles, limit=CHECK_POSTS)
    # The run's own price replaces the estimate the guard was charged with.
    apify_run.spend(units=len(posts), usd=accounting["usd"] - estimate)
    apify_run.found(results=len(posts))
    by_handle: dict[str, list[datetime]] = {h: [] for h in handles}
    # What the posts say about where they are, for `posts_are_here`.
    places: dict[str, list[str]] = {h: [] for h in handles}
    captions: dict[str, list[str]] = {h: [] for h in handles}
    for post in posts:
        stamp = _ts(post.timestamp)
        if stamp and post.source_handle in by_handle:
            by_handle[post.source_handle].append(stamp)
            places[post.source_handle].append(post.location_name)
            captions[post.source_handle].append(post.caption[:500])
    out: dict[str, dict] = {}
    for handle, stamps in by_handle.items():
        stamps.sort()
        if not stamps:
            out[handle] = {"last_post_at": None, "posts_per_month": 0.0, "posts": 0}
            continue
        if len(stamps) > 1:
            span_days = max((stamps[-1] - stamps[0]).days, 1)
            rate = (len(stamps) - 1) / span_days * 30.4
        else:
            rate = 30.4 / max((now - stamps[0]).days, 30)
        out[handle] = {
            "last_post_at": stamps[-1].isoformat(),
            "posts_per_month": round(min(rate, MAX_POSTS_PER_MONTH), 2),
            "posts": len(stamps),
            "places": [p for p in places[handle] if p],
            "captions": captions[handle],
        }
    return out


def posts_are_here(stats: dict, town: str, profile: CityProfile) -> bool:
    """Whether an account's posts come from the source's own area: a geotag
    inside the province, or a caption naming its town or the city.

    A plain bar's name is everyone's name: "Bar sole" in the province took
    @bar.sole.livorno and "BCCafé" @bccafe.fabriano (2026-11-12), because the
    handle carries the whole name. The posts say where the bar is.
    """
    if any(profile.in_province(p) for p in stats.get("places", [])):
        return True
    text = norm(" ".join(stats.get("captions", [])))
    return any(norm(w) in text for w in (town, profile.name) if w)


def _same_page(a: str, b: str) -> bool:
    strip = lambda u: u.lower().split("#")[0].rstrip("/").replace("://www.", "://")  # noqa: E731
    return strip(a) == strip(b)


def check_websites(urls: list[str], tavily_run: Run) -> dict[str, str | None]:
    """For each site, the page that is a dated listing (page_reader._dated,
    the gate every swept page passes), the agenda sub-page before the home
    page; None when none is. Tavily extract, basic, twenty pages a call."""
    if not urls:
        return {}
    candidates = {url: agenda_candidates(url) for url in urls}
    pages: list[str] = []
    for found in candidates.values():
        pages.extend(p for p in found if not any(_same_page(p, s) for s in pages))
    dated: list[str] = []
    for at in range(0, len(pages), tavily.EXTRACT_MAX_URLS):
        batch = pages[at : at + tavily.EXTRACT_MAX_URLS]
        credits = tavily.extract_credits(len(batch))
        if not tavily_run.try_charge(credits):
            break
        hits = tavily.extract(batch)
        # Only successes are billed: give back what the failures did not cost.
        tavily_run.spend(units=tavily.extract_credits(len(hits)) - credits)
        dated.extend(h.url for h in hits if page_reader._dated(h.raw_content))
    return {
        url: next(
            (page for page in found if any(_same_page(page, d) for d in dated)), None
        )
        for url, found in candidates.items()
    }


def choose(
    channels: list[Channel],
    ig_stats: dict[str, dict],
    site_dated: dict[str, str | None],
    now: datetime,
    here: Callable[[dict], bool] | None = None,
) -> tuple[list[Channel], str, str]:
    """Mark what was checked and pick the channels to collect from.

    Instagram is chosen when it posts at least ACTIVE_POSTS_PER_MONTH and
    posted within SILENT_AFTER_DAYS, and `here` (when given) finds its posts
    in the source's area; a site when it is a dated agenda. The registry
    status follows: active with a chosen channel, silent when the only
    Instagram has gone quiet, candidate otherwise.
    """
    stamp = now.isoformat()
    chosen_any = False
    silent = False
    reasons: list[str] = []
    for channel in channels:
        if channel.type == "instagram" and channel.handle in ig_stats:
            stats = ig_stats[channel.handle]
            channel.checked_at = stamp
            channel.method = "apify_ig"
            channel.info = channel.info or "both"
            channel.last_post_at = stats["last_post_at"]
            channel.posts_per_month = stats["posts_per_month"]
            last = _ts(stats["last_post_at"] or "")
            days_since = (now - last).days if last else None
            channel.chosen = bool(
                last
                and days_since is not None
                and days_since <= SILENT_AFTER_DAYS
                and stats["posts_per_month"] >= ACTIVE_POSTS_PER_MONTH
            )
            if last is None:
                reasons.append(f"@{channel.handle}: no posts read (private or empty)")
            elif days_since is not None and days_since > SILENT_AFTER_DAYS:
                silent = True
                reasons.append(f"@{channel.handle}: last post {days_since} days ago")
            else:
                reasons.append(
                    f"@{channel.handle}: {stats['posts_per_month']:g} posts/month"
                )
            if channel.chosen and here and not here(stats):
                channel.chosen = False
                reasons.append(
                    f"@{channel.handle}: no post is from its town or the province"
                )
        elif channel.type == "website" and channel.url in site_dated:
            dated_page = site_dated[channel.url]
            channel.checked_at = stamp
            channel.method = "tavily_extract" if dated_page else "none"
            channel.info = "text"
            channel.chosen = bool(dated_page)
            where = own_domain(channel.url) or channel.url
            if dated_page and not _same_page(dated_page, channel.url):
                # The agenda lives on a sub-page: that is the page to read.
                channel.url = dated_page
                reasons.append(f"{where}: dated agenda at {urlparse(dated_page).path}")
            else:
                reasons.append(
                    f"{where}: {'dated agenda' if dated_page else 'no dated listing'}"
                )
        chosen_any = chosen_any or channel.chosen
    if chosen_any:
        status = "active"
    elif silent:
        status = "silent"
    else:
        status = "candidate"
    return channels, status, "; ".join(reasons)


def _with_note(row: dict, parts: list[str], now: datetime) -> str:
    """The owner's notes kept, the probe's line appended, bounded."""
    line = f"probe {now.date().isoformat()}: " + "; ".join(p for p in parts if p)
    previous = (row.get("notes") or "").strip()
    return (f"{previous} | {line}" if previous else line)[:600]


def profile_sources(
    city_id: str,
    *,
    cap: int | None = None,
    only: list[str] | None = None,
    websites: bool = False,
    job_id: str | None = None,
    now: datetime | None = None,
) -> dict:
    """Run Stage 2 for one city; the summary the job row keeps.

    `websites` re-checks the known websites only (the agenda sub-page, after
    2026-11-10): no search, no Instagram, every candidate or active source
    with a website channel, Tavily extract alone.
    """
    profile = profiles.load(city_id)
    now = now or datetime.now(UTC)
    rows = registry.rows(profile.id)
    if websites:
        todo = [
            r
            for r in rows
            if r.get("registry_status") in ("candidate", "active")
            and any(c.type == "website" and c.url for c in registry.channels_of(r))
        ]
    else:
        todo = [
            r
            for r in rows
            if r.get("registry_status") in ("candidate", "active")
            and (needs_probe(r, now) or (only and r["domain"] in only))
        ]
    if only:
        todo = [r for r in todo if r["domain"] in only]
    todo.sort(key=lambda r: priority(r, profile))
    todo = todo[: cap or PROBE_CAP]
    request = {
        "planned": len(todo),
        "job_id": job_id,
        "only": only or [],
        "websites": websites,
    }

    sources: list[dict] = []
    statuses: dict[str, int] = {}
    with (
        Run(profile.id, "profile", KIND, "tavily", request) as tavily_run,
        Run(
            profile.id,
            "profile",
            KIND,
            "serpapi",
            request,
            counter=providers.serpapi_used_this_month(),
        ) as serpapi_run,
        Run(
            profile.id,
            "profile",
            "instagram_check",
            "apify",
            request,
            counter_usd=providers.apify_usd_this_month(),
        ) as apify_run,
    ):
        found: dict[str, tuple[list[Channel], list[str]]] = {}
        for row in todo:
            found[row["domain"]] = (
                (registry.channels_of(row), [])
                if websites
                else find_channels(row, profile, tavily_run, serpapi_run)
            )
        handles: list[str] = []
        sites: list[str] = []
        for channels, _ in found.values():
            for channel in channels:
                if channel.type == "instagram" and channel.handle and not websites:
                    handles.append(channel.handle)
                elif (
                    channel.type == "website"
                    and channel.url
                    and own_domain(channel.url)
                ):
                    sites.append(channel.url)
        ig_stats = check_instagram(sorted(set(handles)), apify_run, now)
        site_dated = check_websites(sorted(set(sites)), tavily_run)
        for row in todo:
            channels, notes = found[row["domain"]]
            # A plain bar's handle needs its posts to be from here; a music
            # name is distinctive enough on its own.
            town = row.get("town") or ""
            here = (
                (lambda s, t=town: posts_are_here(s, t, profile))
                if priority(row, profile)[1] == 1
                else None
            )
            channels, status, reason = choose(channels, ig_stats, site_dated, now, here)
            registry.update(
                row["domain"],
                {
                    "channels": [c.model_dump() for c in channels],
                    "registry_status": status,
                    "notes": _with_note(row, [*notes, reason], now),
                },
            )
            statuses[status] = statuses.get(status, 0) + 1
            sources.append(
                {
                    "domain": row["domain"],
                    "name": row["name"],
                    "status": status,
                    "chosen": [
                        c.handle or own_domain(c.url) or c.url
                        for c in channels
                        if c.chosen
                    ],
                    "reason": "; ".join([*notes, reason]),
                }
            )
            tavily_run.found(results=1)
        tavily_run.result = serpapi_run.result = apify_run.result = {
            "probed": len(sources),
            "statuses": statuses,
        }
    return {
        "probed": len(sources),
        "planned": len(todo),
        "statuses": statuses,
        "sources": sources,
        "budget": [tavily_run.line(), serpapi_run.line(), apify_run.line()],
        "run_ids": [tavily_run.id, serpapi_run.id, apify_run.id],
    }
