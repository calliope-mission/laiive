"""SerpApi and Apify, as thin as the Tavily client (agent/tavily.py).

What Phase 1 measured is encoded here: Google Maps answers twenty places a
search and its `ll` is a bias, so the fence is the caller's; `google_events`
is not used; the official `apify/instagram-scraper` reads a public profile's
posts for about $2 a thousand, keyed on `inputUrl` because a collab post
arrives under its co-author; every charged event is priced by the actor's
own `pricingInfo`. Keys come from settings and are never logged.
Tests patch `_http` (tests/conftest.py).
"""

from __future__ import annotations

import time
import zlib
from typing import Any

import httpx
from loguru import logger
from pydantic import BaseModel

from config import settings

_http = httpx.Client(timeout=60.0)

SERPAPI_URL = "https://serpapi.com/search.json"
SERPAPI_ACCOUNT_URL = "https://serpapi.com/account.json"
APIFY_URL = "https://api.apify.com/v2"
INSTAGRAM_ACTOR = "apify~instagram-scraper"
# Phase 1: $0.059 for 30 posts on the Free plan; the run's own pricing wins
# when the API returns it, this is the estimate for the guard before the run.
APIFY_USD_PER_POST = 0.0022
# A profile's details, for the guard before a bio-link run; a guess on the high
# side until a run's own pricing says (2026-11-13).
APIFY_USD_PER_PROFILE = 0.005
IMAGE_USER_AGENT = "laiive-collector/0.1"
DOWNLOAD_ATTEMPTS = 3
DOWNLOAD_RETRY_SECONDS = 2.0
MAX_PAGE_BYTES = 8 * 1024 * 1024
MAX_REDIRECTS = 10


def _read(url: str, max_bytes: int, timeout: float) -> tuple[bytes, httpx.Response]:
    """What any site answers, never more than `max_bytes` of it in memory.

    httpx unpacks a body before anyone can count it: a gzip page of 300 KB took
    900 MB (2026-12-27). So only gzip is asked for and it is unpacked here, up to
    the cap. Redirects are followed here too, because httpx reads their bodies.
    """
    headers = {"User-Agent": IMAGE_USER_AGENT, "Accept-Encoding": "gzip"}
    for _ in range(MAX_REDIRECTS + 1):
        with _http.stream(
            "GET", url, headers=headers, follow_redirects=False, timeout=timeout
        ) as response:
            if response.next_request is not None:
                url = str(response.next_request.url)
                continue
            response.raise_for_status()
            encoding = response.headers.get("content-encoding", "").strip().lower()
            if encoding not in ("", "identity", "gzip"):
                raise ProviderError(f"{url}: packed as {encoding}, not as gzip")
            gunzip = zlib.decompressobj(wbits=31) if encoding == "gzip" else None
            body = bytearray()
            for chunk in response.iter_raw():
                room = max_bytes + 1 - len(body)
                body += gunzip.decompress(chunk, room) if gunzip else chunk[:room]
                if len(body) > max_bytes:
                    raise ProviderError(f"{url}: over the {max_bytes} byte cap")
            return bytes(body), response
    raise ProviderError(f"{url}: more than {MAX_REDIRECTS} redirects")


def fetch_text(url: str) -> str:
    """A page's own HTML, for its links; "" when it will not be had. A site
    that refuses is a site without an agenda sub-page, nothing more."""
    try:
        body, response = _read(url, MAX_PAGE_BYTES, timeout=20.0)
        return body.decode(response.encoding or "utf-8", errors="replace")
    except Exception as e:  # noqa: BLE001 - the home page is a hint, not a need
        logger.info(f"{url}: not fetched for its links: {e}")
        return ""


class ProviderError(RuntimeError):
    """The provider refused, failed, or has no key."""


# ── SerpApi ──────────────────────────────────────────────────────────────────


class Place(BaseModel):
    name: str
    address: str = ""
    category: str = ""
    website: str = ""
    rating: float | None = None
    reviews: int | None = None
    lat: float | None = None
    lng: float | None = None


def _serpapi(params: dict[str, Any]) -> dict:
    if not settings.serpapi_api_key:
        raise ProviderError("SERPAPI_API_KEY is not set")
    response = _http.get(
        SERPAPI_URL, params={**params, "api_key": settings.serpapi_api_key}
    )
    if response.status_code != 200:
        raise ProviderError(f"SerpApi answered {response.status_code}")
    payload = response.json()
    if payload.get("error"):
        raise ProviderError(f"SerpApi: {payload['error']}")
    return payload


def maps_search(
    query: str, ll: str, *, language: str = "it", country: str = "it"
) -> list[Place]:
    """One Google Maps search, twenty places at most. `ll` biases, the caller fences."""
    payload = _serpapi(
        {
            "engine": "google_maps",
            "type": "search",
            "q": query,
            "ll": ll,
            "hl": language,
            "gl": country,
        }
    )
    places = []
    for item in payload.get("local_results") or []:
        if not isinstance(item, dict) or not item.get("title"):
            continue
        gps = item.get("gps_coordinates") or {}
        places.append(
            Place(
                name=item["title"],
                address=item.get("address") or "",
                category=item.get("type") or "",
                website=item.get("website") or "",
                rating=item.get("rating"),
                reviews=item.get("reviews"),
                lat=gps.get("latitude"),
                lng=gps.get("longitude"),
            )
        )
    return places


class WebHit(BaseModel):
    url: str
    title: str = ""
    snippet: str = ""


def web_search(
    query: str, *, language: str = "it", country: str = "it", num: int = 10
) -> list[WebHit]:
    """One Google web search, for probing a source when Tavily finds nothing."""
    payload = _serpapi(
        {"engine": "google", "q": query, "hl": language, "gl": country, "num": num}
    )
    return [
        WebHit(
            url=item["link"],
            title=item.get("title") or "",
            snippet=item.get("snippet") or "",
        )
        for item in payload.get("organic_results") or []
        if isinstance(item, dict) and item.get("link")
    ]


def serpapi_used_this_month() -> int | None:
    """Searches used this month on the account, or None when it cannot be read."""
    if not settings.serpapi_api_key:
        return None
    try:
        response = _http.get(
            SERPAPI_ACCOUNT_URL, params={"api_key": settings.serpapi_api_key}
        )
        response.raise_for_status()
        return int(response.json().get("this_month_usage") or 0)
    except Exception as e:  # noqa: BLE001 - the counter is a guard input, not a reason to stop
        logger.warning(f"SerpApi account unreadable: {e}")
        return None


# ── Apify ────────────────────────────────────────────────────────────────────


class Post(BaseModel):
    """One Instagram post as the collector needs it; nothing about people."""

    source_handle: str  # the profile asked for (inputUrl), not the author
    owner: str = ""
    shortcode: str
    url: str = ""
    type: str = ""  # Image | Sidecar | Video
    caption: str = ""
    timestamp: str = ""
    location_name: str = ""
    display_url: str = ""
    images: list[str] = []


def _apify_headers() -> dict[str, str]:
    if not settings.apify_token:
        raise ProviderError("APIFY_TOKEN is not set")
    return {"Authorization": f"Bearer {settings.apify_token}"}


def _handle_of(input_url: str) -> str:
    return input_url.rstrip("/").rsplit("/", 1)[-1].lower() if input_url else ""


def _post(item: dict) -> Post | None:
    code = item.get("shortCode") or item.get("shortcode")
    if not code:
        return None
    images = [u for u in (item.get("images") or []) if isinstance(u, str)]
    for child in item.get("childPosts") or []:
        if isinstance(child, dict) and child.get("displayUrl"):
            images.append(child["displayUrl"])
    display = item.get("displayUrl") or (images[0] if images else "")
    return Post(
        source_handle=_handle_of(item.get("inputUrl") or "")
        or (item.get("ownerUsername") or "").lower(),
        owner=(item.get("ownerUsername") or "").lower(),
        shortcode=code,
        url=item.get("url") or f"https://www.instagram.com/p/{code}/",
        type=item.get("type") or "",
        caption=item.get("caption") or "",
        timestamp=item.get("timestamp") or "",
        location_name=item.get("locationName") or "",
        display_url=display,
        images=list(dict.fromkeys([display, *images])) if display else images,
    )


def instagram_posts(
    handles: list[str],
    *,
    limit: int = 20,
    newer_than: str | None = None,
    wait_seconds: int = 240,
) -> tuple[list[Post], dict]:
    """The latest posts of public profiles, through the official actor.

    One run for every handle (the actor takes a list), keyed on the profile
    asked for. `newer_than` is an ISO date or a relative span ("3 days"); with
    it the run pays only for new posts. Returns the posts and the run's
    accounting: {run_id, status, usd, charged_events, posts}.
    """
    if not handles:
        return [], {"usd": 0.0, "posts": 0}
    body: dict[str, Any] = {
        "directUrls": [
            f"https://www.instagram.com/{h.strip().lstrip('@')}/" for h in handles
        ],
        "resultsType": "posts",
        "resultsLimit": limit,
        "addParentData": False,
    }
    if newer_than:
        body["onlyPostsNewerThan"] = newer_than
    items, run = _actor_items(body, wait_seconds)
    posts = [p for item in items if (p := _post(item)) is not None]
    return posts, {
        "run_id": run.get("id"),
        "status": run.get("status"),
        "usd": run_usd(run, len(posts)),
        "charged_events": run.get("chargedEventCounts") or {},
        "posts": len(posts),
    }


def instagram_bio_links(
    handles: list[str], *, wait_seconds: int = 180
) -> tuple[dict[str, str], dict]:
    """Each profile's bio link, where a caption's "link in bio" sends (owner,
    2026-11-13): the same actor's `details` results, one per profile. Returns
    {handle: url} for the profiles that have one, and the run's accounting."""
    if not handles:
        return {}, {"usd": 0.0, "profiles": 0}
    body = {
        "directUrls": [
            f"https://www.instagram.com/{h.strip().lstrip('@')}/" for h in handles
        ],
        "resultsType": "details",
        "resultsLimit": 1,
    }
    items, run = _actor_items(body, wait_seconds)
    links: dict[str, str] = {}
    for item in items:
        handle = (item.get("username") or "").lower()
        urls = [item.get("externalUrl")] + [
            u.get("url") for u in item.get("externalUrls") or [] if isinstance(u, dict)
        ]
        url = next(
            (u for u in urls if isinstance(u, str) and u.startswith("http")), None
        )
        if handle and url:
            links[handle] = url
    return links, {
        "run_id": run.get("id"),
        "status": run.get("status"),
        "usd": run_usd(run, len(items)),
        "profiles": len(items),
    }


def _actor_items(body: dict[str, Any], wait_seconds: int) -> tuple[list[dict], dict]:
    """One run of the Instagram actor, waited for; its dataset items and the run."""
    response = _http.post(
        f"{APIFY_URL}/acts/{INSTAGRAM_ACTOR}/runs",
        params={"waitForFinish": str(min(wait_seconds, 60))},
        headers=_apify_headers(),
        json=body,
    )
    if response.status_code not in (200, 201):
        raise ProviderError(f"Apify run refused ({response.status_code})")
    run = response.json().get("data") or {}
    run_id = run.get("id")
    deadline = time.monotonic() + wait_seconds
    while run.get("status") in ("READY", "RUNNING") and time.monotonic() < deadline:
        time.sleep(5)
        poll = _http.get(f"{APIFY_URL}/actor-runs/{run_id}", headers=_apify_headers())
        poll.raise_for_status()
        run = poll.json().get("data") or {}
    if run.get("status") != "SUCCEEDED":
        raise ProviderError(f"Apify run {run_id} ended {run.get('status')}")
    items_response = _http.get(
        f"{APIFY_URL}/datasets/{run['defaultDatasetId']}/items",
        params={"clean": "true", "format": "json"},
        headers=_apify_headers(),
    )
    items_response.raise_for_status()
    return items_response.json(), run


def run_usd(run: dict, posts: int) -> float:
    """What a run cost: the charged events priced by the actor's own table,
    or the per-post estimate when the run carries no pricing yet."""
    events = run.get("chargedEventCounts") or {}
    prices = {}
    for name, info in (
        ((run.get("pricingInfo") or {}).get("pricingPerEvent") or {}).get(
            "actorChargeEvents"
        )
        or {}
    ).items():
        if isinstance(info, dict) and info.get("eventPriceUsd") is not None:
            prices[name] = float(info["eventPriceUsd"])
    if events and prices:
        return round(
            sum(float(n) * prices.get(name, 0.0) for name, n in events.items()), 4
        )
    return round(posts * APIFY_USD_PER_POST, 4)


def apify_usd_this_month() -> float | None:
    """The account's month-to-date spend in dollars, or None when unreadable."""
    if not settings.apify_token:
        return None
    try:
        response = _http.get(f"{APIFY_URL}/users/me/limits", headers=_apify_headers())
        response.raise_for_status()
        data = response.json().get("data") or {}
        return float((data.get("current") or {}).get("monthlyUsageUsd") or 0.0)
    except Exception as e:  # noqa: BLE001 - same as the SerpApi counter
        logger.warning(f"Apify limits unreadable: {e}")
        return None


# ── Images ───────────────────────────────────────────────────────────────────


def download(url: str, *, max_bytes: int = 4 * 1024 * 1024) -> tuple[bytes, str]:
    """An image as the CDN serves it, with its media type; the signed URLs the
    actor returns expire in hours, so this happens at collection time.

    A wire error is retried a few times: the first collect lost an image to
    one DNS blip inside the container, and a lost image is a flyer the
    dataset never gets.
    """
    for attempt in range(DOWNLOAD_ATTEMPTS):
        try:
            data, response = _read(url, max_bytes, timeout=30.0)
            break
        except httpx.TransportError:
            if attempt == DOWNLOAD_ATTEMPTS - 1:
                raise
            time.sleep(DOWNLOAD_RETRY_SECONDS)
    media = response.headers.get("content-type", "").split(";")[
        0
    ].strip() or media_type(data)
    return data, media


def media_type(data: bytes) -> str:
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return "application/octet-stream"
