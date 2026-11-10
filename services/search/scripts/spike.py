"""Phase 1 spike of docs/plans/city-discovery-pipeline.md. Hand-run, never scheduled.

One subcommand per provider. Every call is counted against a hard cap in
data/spike/ledger.json and every raw response is saved under
tests/fixtures/spike/ with the key values scrubbed. Keys come from the root
.env and are never printed. Run from services/search:

  uv run --no-sync python scripts/spike.py apify <actor> <handle>... [--limit 10]
  uv run --no-sync python scripts/spike.py serpapi <engine> "<query>"
  uv run --no-sync python scripts/spike.py tavily extract <url>... [--depth basic]
  uv run --no-sync python scripts/spike.py tavily search "<query>"
  uv run --no-sync --with anthropic python scripts/spike.py flyers [--max 10]
  uv run --no-sync python scripts/spike.py ledger

The flyer images go to data/flyers/ (gitignored) with a manifest line each:
the first rows of the flyer dataset the owner asked for (plan, Decisions).
"""

import argparse
import base64
import hashlib
import json
import os
import re
import socket
import sys
import time
import unicodedata
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx
from dotenv import load_dotenv

HERE = Path(__file__).resolve().parent
SERVICE = HERE.parent
ROOT = SERVICE.parents[1]
FIXTURES = SERVICE / "tests" / "fixtures" / "spike"
DATA = SERVICE / "data"
LEDGER = DATA / "spike" / "ledger.json"
# The Apify answers as they came, signed image URLs included, for the flyer
# step; gitignored. The fixtures carry the same posts with the URLs unsigned.
RAW = DATA / "spike" / "raw"
FLYERS = DATA / "flyers"
MANIFEST = FLYERS / "manifest.jsonl"

load_dotenv(ROOT / ".env", override=True)  # an empty shell var must not shadow the file

KEYS = {
    name: os.environ.get(name, "")
    for name in (
        "APIFY_TOKEN",
        "SERPAPI_API_KEY",
        "TAVILY_API_KEY",
        "ANTHROPIC_API_KEY",
        "OPENAI_API_KEY",
    )
}

# Hard caps from the owner's brief (2026-11-10).
CALL_CAPS = {"serpapi": 15, "tavily": 20, "flyers": 10}
APIFY_USD_CAP = 2.0

# The actors' Free-plan price per result (apify.com, read 2026-11-10); the run
# object says what was really charged and wins when it does.
APIFY_USD_PER_RESULT = 0.0027
# Claude Sonnet 5.5, per token (claude-api skill, 2026-11-10).
SONNET_IN, SONNET_OUT = 2.0 / 1e6, 10.0 / 1e6
FLYER_MODEL = "claude-sonnet-5-5"


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60]


# ── dns: this box's resolver flaps (docs/dev-box.md) ─────────────────────────

DOH = "https://1.1.1.1/dns-query"
_pinned: dict[str, str] = {}
_real_getaddrinfo = socket.getaddrinfo


def _patched_getaddrinfo(host, port, *args, **kwargs):
    if host in _pinned:
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (_pinned[host], port))]
    return _real_getaddrinfo(host, port, *args, **kwargs)


def ensure_resolvable(host: str) -> None:
    """Retry the lookup, then pin the address from DNS-over-HTTPS; the pin is
    an address for this host only, so TLS still sees the host name."""
    if host in _pinned:
        return
    for _ in range(5):
        try:
            socket.gethostbyname(host)
            return
        except socket.gaierror:
            time.sleep(0.5)
    answer = httpx.get(
        DOH,
        params={"name": host, "type": "A"},
        headers={"accept": "application/dns-json"},
        timeout=15,
    ).json()
    ip = next((a["data"] for a in answer.get("Answer", []) if a.get("type") == 1), None)
    if not ip:
        sys.exit(f"{host}: no DNS answer, even over DoH")
    _pinned[host] = ip
    socket.getaddrinfo = _patched_getaddrinfo
    print(f"dns: {host} pinned to {ip} via DoH")


# ── ledger: what was spent, against the caps ─────────────────────────────────


def ledger() -> dict:
    return json.loads(LEDGER.read_text()) if LEDGER.exists() else {}


def spend(
    provider: str, calls: int = 1, units: int = 0, usd: float = 0.0, note: str = ""
):
    book = ledger()
    row = book.setdefault(provider, {"calls": 0, "units": 0, "usd": 0.0, "log": []})
    row["calls"] += calls
    row["units"] += units
    row["usd"] = round(row["usd"] + usd, 4)
    row["log"].append(
        {
            "at": now(),
            "calls": calls,
            "units": units,
            "usd": round(usd, 4),
            "note": note,
        }
    )
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    LEDGER.write_text(json.dumps(book, indent=2))


def guard(
    provider: str,
    calls_cap: int | None = None,
    usd_cap: float | None = None,
    next_usd: float = 0.0,
    next_calls: int = 1,
) -> None:
    row = ledger().get(provider, {"calls": 0, "usd": 0.0})
    if calls_cap is not None and row["calls"] + next_calls > calls_cap:
        sys.exit(f"cap: {provider} is at {row['calls']}/{calls_cap} calls, refusing")
    if usd_cap is not None and row["usd"] + next_usd > usd_cap:
        sys.exit(
            f"cap: {provider} at ${row['usd']:.2f} + ${next_usd:.2f} > ${usd_cap:.2f}"
        )


def save(name: str, payload) -> Path:
    """A fixture: keys scrubbed, a trailing newline for the end-of-file hook."""
    text = json.dumps(payload, indent=2, ensure_ascii=False)
    for secret in KEYS.values():
        if secret:
            text = text.replace(secret, "<redacted>")
    FIXTURES.mkdir(parents=True, exist_ok=True)
    path = FIXTURES / f"{name}.json"
    path.write_text(text + "\n", encoding="utf-8")
    print(f"saved {path.relative_to(SERVICE)} ({len(text):,} chars)")
    return path


# ── what a fixture must not carry ────────────────────────────────────────────
# Public posts are data; the people who commented on them are not. Signed CDN
# URLs and Google's ids and tokens expire or identify nothing we need, and the
# secret detector reads every one of them as a leaked key.

PEOPLE_FIELDS = ("latestComments", "firstComment", "taggedUsers", "coauthorProducers")
# Of an Apify run: what it cost and how it went, none of its ids.
RUN_KEEP = (
    "status",
    "startedAt",
    "finishedAt",
    "exitCode",
    "buildNumber",
    "stats",
    "options",
    "usage",
    "usageUsd",
    "usageTotalUsd",
    "pricingInfo",
    "chargedEventCounts",
)
SERP_DROP = {
    "event_token",
    "data_id",
    "data_cid",
    "place_id",
    "thumbnail",
    "event_location_map",
    "reviews_link",
    "photos_link",
    "pagination",
}


def unsigned(url):
    """A CDN URL without its signature."""
    return url.split("?", 1)[0] if isinstance(url, str) else url


def scrub_item(it: dict) -> dict:
    out = {k: v for k, v in it.items() if k not in PEOPLE_FIELDS}
    for key in ("displayUrl", "videoUrl", "audioUrl"):
        if key in out:
            out[key] = unsigned(out[key])
    if isinstance(out.get("images"), list):
        out["images"] = [unsigned(u) for u in out["images"]]
    if isinstance(out.get("childPosts"), list):
        out["childPosts"] = [
            scrub_item(c) for c in out["childPosts"] if isinstance(c, dict)
        ]
    out.pop("musicInfo", None)
    return out


def scrub_serpapi(node):
    if isinstance(node, dict):
        out = {}
        for k, v in node.items():
            if k.startswith("serpapi_") or k in SERP_DROP:
                continue
            if k == "search_metadata" and isinstance(v, dict):
                out[k] = {
                    x: v.get(x) for x in ("status", "created_at", "total_time_taken")
                }
                continue
            out[k] = scrub_serpapi(v)
        return out
    if isinstance(node, list):
        return [scrub_serpapi(x) for x in node]
    return node


# ── apify ────────────────────────────────────────────────────────────────────

APIFY = "https://api.apify.com/v2"


def apify_get(path: str, **params):
    r = httpx.get(
        f"{APIFY}{path}", params={"token": KEYS["APIFY_TOKEN"], **params}, timeout=60
    )
    r.raise_for_status()
    return r.json()


def apify_charged(run: dict, n_items: int) -> tuple[float, str]:
    """What the run cost: the per-event charges when the run states them,
    else the Free-plan list price times the items."""
    counts = run.get("chargedEventCounts") or {}
    prices = ((run.get("pricingInfo") or {}).get("pricingPerEvent") or {}).get(
        "actorChargeEvents"
    ) or {}
    if counts and prices:
        total = sum(
            n * float((prices.get(event) or {}).get("eventPriceUsd") or 0)
            for event, n in counts.items()
        )
        return total, "charged events"
    return n_items * APIFY_USD_PER_RESULT, "list price x items"


def cmd_apify(args) -> None:
    ensure_resolvable("api.apify.com")
    actor = args.actor.replace("/", "~")
    est = len(args.handles) * args.limit * APIFY_USD_PER_RESULT
    guard("apify", usd_cap=APIFY_USD_CAP, next_usd=est)

    info = apify_get(f"/acts/{actor}")["data"]
    save(
        f"apify_actor_{actor.split('~')[-1]}",
        {
            k: info.get(k)
            for k in (
                "name",
                "username",
                "title",
                "pricingInfos",
                "stats",
                "modifiedAt",
            )
        },
    )
    if actor.endswith("instagram-post-scraper"):
        run_input: dict = {
            "username": args.handles,
            "resultsLimit": args.limit,
            "skipPinnedPosts": False,
        }
    else:
        run_input = {
            "directUrls": [f"https://www.instagram.com/{h}/" for h in args.handles],
            "resultsType": "posts",
            "resultsLimit": args.limit,
            "addParentData": False,
        }
    if args.newer_than:
        run_input["onlyPostsNewerThan"] = args.newer_than

    started = time.monotonic()
    r = httpx.post(
        f"{APIFY}/acts/{actor}/runs",
        params={"token": KEYS["APIFY_TOKEN"], "waitForFinish": 60},
        json=run_input,
        timeout=90,
    )
    r.raise_for_status()
    run = r.json()["data"]
    while run["status"] in ("READY", "RUNNING") and time.monotonic() - started < 600:
        time.sleep(5)
        run = apify_get(f"/actor-runs/{run['id']}")["data"]
    items = (
        apify_get(
            f"/datasets/{run['defaultDatasetId']}/items", clean="true", format="json"
        )
        if run.get("defaultDatasetId")
        else []
    )
    usd, how = apify_charged(run, len(items))
    spend(
        "apify",
        calls=1,
        units=len(items),
        usd=usd,
        note=f"{actor} {','.join(args.handles)}",
    )
    stem = f"apify_{actor.split('~')[-1]}_{slug('_'.join(args.handles))}"
    RAW.mkdir(parents=True, exist_ok=True)
    (RAW / f"{stem}.json").write_text(
        json.dumps(
            {"actor": actor, "input": run_input, "items": items}, ensure_ascii=False
        ),
        encoding="utf-8",
    )
    save(
        stem,
        {
            "actor": actor,
            "input": run_input,
            "run": {k: v for k, v in run.items() if k in RUN_KEEP},
            "items": [scrub_item(it) for it in items],
        },
    )

    print(
        f"{actor}: {run['status']} in {time.monotonic() - started:.0f}s, {len(items)} items, "
        f"${usd:.4f} ({how}); platform usageTotalUsd={run.get('usageTotalUsd')}"
    )
    # The profile asked for, not the poster: a collab post shows on a profile
    # under its co-author's name.
    by_asked: dict[str, list] = {}
    for it in items:
        by_asked.setdefault(it.get("inputUrl") or "?", []).append(it)
    for asked, posts in by_asked.items():
        stamps = sorted(p.get("timestamp") or "" for p in posts)
        images = sum(1 for p in posts if p.get("displayUrl"))
        videos = sum(1 for p in posts if p.get("type") == "Video" or p.get("videoUrl"))
        others = sum(1 for p in posts if (p.get("ownerUsername") or "") not in asked)
        located = sum(1 for p in posts if p.get("locationName"))
        print(
            f"  {asked}: {len(posts)} posts, {images} with image, {videos} video, "
            f"{others} by a co-author, {located} with a tagged place, "
            f"{stamps[0][:10]}..{stamps[-1][:10]}"
        )
    if items:
        print("  fields:", ", ".join(sorted(items[0].keys())))
    errors = [it for it in items if it.get("error")]
    if errors:
        print(f"  {len(errors)} error item(s): {errors[0].get('error')}")


# ── serpapi ──────────────────────────────────────────────────────────────────

SERPAPI_DEFAULTS: dict[str, dict[str, str | int]] = {
    "google_maps": {
        "ll": "@45.6983,9.6773,11z",
        "type": "search",
        "hl": "it",
        "gl": "it",
    },
    "google_events": {"location": "Bergamo, Lombardy, Italy", "hl": "it", "gl": "it"},
    "google": {
        "location": "Bergamo, Lombardy, Italy",
        "hl": "it",
        "gl": "it",
        "num": 10,
    },
}


def cmd_serpapi(args) -> None:
    ensure_resolvable("serpapi.com")
    guard("serpapi", calls_cap=CALL_CAPS["serpapi"])
    params: dict[str, str | int] = {
        "engine": args.engine,
        "q": args.query,
        "api_key": KEYS["SERPAPI_API_KEY"],
        **SERPAPI_DEFAULTS.get(args.engine, {}),
    }
    r = httpx.get("https://serpapi.com/search.json", params=params, timeout=60)
    payload = r.json()
    spend("serpapi", calls=1, units=1, note=f"{args.engine} {args.query}")
    save(f"serpapi_{args.engine}_{slug(args.query)}", scrub_serpapi(payload))
    if r.status_code != 200:
        print("error:", payload.get("error"))
        return
    if args.engine == "google_maps":
        rows = payload.get("local_results") or []
        print(f"{len(rows)} local_results")
        for x in rows:
            print(
                f"  {x.get('title')} | {x.get('type')} | {x.get('address')} | "
                f"site={'yes' if x.get('website') else 'no'} | rating {x.get('rating')} "
                f"({x.get('reviews')})"
            )
    elif args.engine == "google_events":
        rows = payload.get("events_results") or []
        print(f"{len(rows)} events_results")
        for x in rows:
            print(
                f"  {x.get('title')} | {(x.get('date') or {}).get('when')} | "
                f"{(x.get('venue') or {}).get('name')} | {'; '.join(x.get('address') or [])} | "
                f"tickets={len(x.get('ticket_info') or [])}"
            )
    else:
        rows = payload.get("organic_results") or []
        print(f"{len(rows)} organic_results")
        for x in rows:
            print(f"  {x.get('title')} | {x.get('link')}")
    meta = payload.get("search_metadata") or {}
    print(
        f"search_metadata: status={meta.get('status')} took={meta.get('total_time_taken')}s"
    )


# ── tavily ───────────────────────────────────────────────────────────────────


def _dated(text: str) -> bool:
    """The sweep's own gate when it imports, a loose count otherwise."""
    try:
        sys.path.insert(0, str(SERVICE))
        from agent.extraction import _dated as gate

        return gate(text)
    except Exception:  # noqa: BLE001 - a spike prints what it can
        found = re.findall(
            r"\b\d{1,2}[./]\d{1,2}\b|\b\d{1,2}\s+[a-z]{3,}", text.lower()
        )
        return len(found) * 2000 >= len(text)


def cmd_tavily(args) -> None:
    ensure_resolvable("api.tavily.com")
    guard("tavily", calls_cap=CALL_CAPS["tavily"])
    headers = {"Authorization": f"Bearer {KEYS['TAVILY_API_KEY']}"}
    if args.mode == "extract":
        body = {"urls": args.targets, "extract_depth": args.depth, "format": "text"}
        r = httpx.post(
            "https://api.tavily.com/extract", headers=headers, json=body, timeout=120
        )
        payload = r.json()
        ok = payload.get("results") or []
        credits = -(-len(ok) // 5) * (2 if args.depth == "advanced" else 1)
        spend(
            "tavily",
            calls=1,
            units=credits,
            note=f"extract {args.depth} {len(args.targets)} urls",
        )
        save(
            f"tavily_extract_{args.depth}_{slug(args.targets[0])}",
            {k: v for k, v in payload.items() if k != "request_id"},
        )
        for res in ok:
            text = res.get("raw_content") or ""
            print(f"  {res['url']}: {len(text):,} chars, dated={_dated(text)}")
            print("    " + " ".join(text[:700].split()))
        for failed in payload.get("failed_results") or []:
            print("  failed:", failed)
        print(f"credits: {credits} (1 per 5 pages basic, 2 advanced; failures free)")
    else:
        body = {"query": " ".join(args.targets), "max_results": 10, "country": "italy"}
        r = httpx.post(
            "https://api.tavily.com/search", headers=headers, json=body, timeout=60
        )
        payload = r.json()
        spend("tavily", calls=1, units=1, note=f"search {body['query']}")
        save(
            f"tavily_search_{slug(body['query'])}",
            {k: v for k, v in payload.items() if k != "request_id"},
        )
        for res in payload.get("results") or []:
            print(f"  {res.get('url')} | {res.get('title')}")


# ── flyers: Claude Sonnet 5.5 reads what is printed ──────────────────────────

FLYER_PROMPT = """You read a poster or flyer for a concert, a club night or a festival.
Return ONLY what is printed on the image, in the language it is printed in. Never
guess, never complete a name from your own knowledge, never translate. A field you
cannot read stays null (or an empty list) with confidence 0. Confidence is 0 to 1
and says how clearly the words are printed, not how likely they are.
Dates: copy them as printed and split day, month and year as digits only when the
poster prints them; a missing year stays null. Times: the hour as printed, with a
label when the poster says what it is (doors, start, end). A festival with a lineup
per day: fill lineup_by_day. The caption is NOT given to you on purpose."""

FIELD = {
    "type": "object",
    "properties": {
        "value": {"type": ["string", "null"]},
        "confidence": {"type": "number"},
    },
    "required": ["value", "confidence"],
    "additionalProperties": False,
}
FLYER_SCHEMA = {
    "type": "object",
    "properties": {
        "is_event_poster": {"type": "boolean"},
        "event_name": FIELD,
        "artists": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "value": {"type": "string"},
                    "confidence": {"type": "number"},
                },
                "required": ["value", "confidence"],
                "additionalProperties": False,
            },
        },
        "venue": FIELD,
        "address": FIELD,
        "city": FIELD,
        "dates": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "printed": {"type": "string"},
                    "day": {"type": ["integer", "null"]},
                    "month": {"type": ["integer", "null"]},
                    "year": {"type": ["integer", "null"]},
                    "confidence": {"type": "number"},
                },
                "required": ["printed", "day", "month", "year", "confidence"],
                "additionalProperties": False,
            },
        },
        "times": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "printed": {"type": "string"},
                    "hour": {"type": ["integer", "null"]},
                    "minute": {"type": ["integer", "null"]},
                    "label": {"type": ["string", "null"]},
                    "confidence": {"type": "number"},
                },
                "required": ["printed", "hour", "minute", "label", "confidence"],
                "additionalProperties": False,
            },
        },
        "price": {
            "type": "object",
            "properties": {
                "printed": {"type": ["string", "null"]},
                "min": {"type": ["number", "null"]},
                "max": {"type": ["number", "null"]},
                "currency": {"type": ["string", "null"]},
                "confidence": {"type": "number"},
            },
            "required": ["printed", "min", "max", "currency", "confidence"],
            "additionalProperties": False,
        },
        "ticket_url": FIELD,
        "organizer": FIELD,
        "lineup_by_day": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "date_printed": {"type": "string"},
                    "artists": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["date_printed", "artists"],
                "additionalProperties": False,
            },
        },
        "genre_words": {"type": "array", "items": {"type": "string"}},
        "other_text": {"type": "string"},
    },
    "required": [
        "is_event_poster",
        "event_name",
        "artists",
        "venue",
        "address",
        "city",
        "dates",
        "times",
        "price",
        "ticket_url",
        "organizer",
        "lineup_by_day",
        "genre_words",
        "other_text",
    ],
    "additionalProperties": False,
}

IT_MONTHS = (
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


def media_type(image: bytes) -> str:
    if image[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if image[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if image[:4] == b"RIFF" and image[8:12] == b"WEBP":
        return "image/webp"
    if image[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    return "application/octet-stream"


def norm(text: str) -> str:
    text = unicodedata.normalize("NFD", (text or "").lower())
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


def agree(out: dict, caption: str) -> dict:
    """Per field: agree (the value is in the caption), absent_in_caption (printed
    on the poster only, nobody here can check it), or empty (nothing read)."""
    cap = norm(caption)

    def check(value: str | None) -> str:
        if not value:
            return "empty"
        return "agree" if norm(value) in cap else "absent_in_caption"

    verdict = {
        "event_name": check(out["event_name"]["value"]),
        "venue": check(out["venue"]["value"]),
        "city": check(out["city"]["value"]),
        "artists": [check(a["value"]) for a in out["artists"]] or ["empty"],
    }
    dates = []
    for d in out["dates"]:
        if d["day"] is None:
            dates.append("empty")
            continue
        day_in = re.search(rf"\b0?{d['day']}\b", cap) is not None
        month_in = d["month"] is not None and (
            IT_MONTHS[d["month"] - 1][:3] in cap
            or re.search(rf"\b0?{d['month']}\b", cap)
        )
        dates.append("agree" if day_in and month_in else "absent_in_caption")
    verdict["dates"] = dates or ["empty"]
    if not dates and re.search(r"\b\d{1,2}[./]\d{1,2}\b|\b\d{1,2}\s+[a-z]{3,}", cap):
        verdict["dates"] = ["missed: caption has a date, poster read none"]
    return verdict


def read_flyer(client, image: bytes, media: str) -> tuple[dict, Any]:
    response = client.messages.create(
        model=FLYER_MODEL,
        max_tokens=4000,
        output_config={
            "effort": "low",
            "format": {"type": "json_schema", "schema": FLYER_SCHEMA},
        },
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": media,
                            "data": base64.standard_b64encode(image).decode(),
                        },
                    },
                    {"type": "text", "text": FLYER_PROMPT},
                ],
            }
        ],
    )
    if response.stop_reason == "refusal":
        return {"refusal": str(response.stop_details)}, response.usage
    text = next(b.text for b in response.content if b.type == "text")
    return json.loads(text), response.usage


def cmd_flyers(args) -> None:
    import anthropic

    # The raw answers keep the signed image URLs the fixtures do not.
    sources = sorted(RAW.glob("apify_*.json")) or [
        p
        for p in FIXTURES.glob("apify_*.json")
        if not p.name.startswith("apify_actor_")
    ]
    posts = []
    for path in sources:
        data = json.loads(path.read_text(encoding="utf-8"))
        for it in data.get("items", []):
            if (
                it.get("displayUrl")
                and it.get("shortCode")
                and it.get("type") in ("Image", "Sidecar")
            ):
                posts.append({**it, "_actor": data.get("actor")})
    seen: set[str] = set()
    by_owner: dict[str, list] = {}
    for it in sorted(posts, key=lambda p: p.get("timestamp") or "", reverse=True):
        if it["shortCode"] in seen:
            continue
        seen.add(it["shortCode"])
        by_owner.setdefault(it.get("inputUrl") or "unknown", []).append(it)
    picked: list[dict] = []
    while len(picked) < args.max and any(by_owner.values()):
        for owner in list(by_owner):
            if by_owner[owner] and len(picked) < args.max:
                picked.append(by_owner[owner].pop(0))
    used = ledger().get("flyers", {"calls": 0})["calls"]
    picked = picked[: max(0, CALL_CAPS["flyers"] - used)]
    if not picked:
        sys.exit(
            f"nothing to read: {used}/{CALL_CAPS['flyers']} flyers used, {len(posts)} image posts found"
        )
    print(f"{len(posts)} image posts in the fixtures; reading {len(picked)}")

    ensure_resolvable("api.anthropic.com")
    # An explicit key when the .env has one; else the SDK's own resolution
    # (ANTHROPIC_API_KEY in the shell, or an `ant auth login` profile).
    client = anthropic.Anthropic(
        **({"api_key": KEYS["ANTHROPIC_API_KEY"]} if KEYS["ANTHROPIC_API_KEY"] else {}),
        max_retries=2,
    )
    results = []
    for it in picked:
        ensure_resolvable(urlsplit(it["displayUrl"]).hostname or "")
        r = httpx.get(
            it["displayUrl"],
            timeout=60,
            follow_redirects=True,
            headers={"User-Agent": "laiive-spike/0.1"},
        )
        r.raise_for_status()
        image = r.content
        media = media_type(image)
        ext = media.split("/")[-1].replace("jpeg", "jpg")
        owner = it.get("ownerUsername") or "unknown"
        asked = (it.get("inputUrl") or "").rstrip("/").rsplit("/", 1)[-1] or owner
        file = FLYERS / asked / f"{it['shortCode']}.{ext}"
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(image)
        entry = {
            "sha256": hashlib.sha256(image).hexdigest(),
            "file": str(file.relative_to(SERVICE)).replace("\\", "/"),
            "bytes": len(image),
            "media_type": media,
            "width": it.get("dimensionsWidth"),
            "height": it.get("dimensionsHeight"),
            "profile": asked,
            "owner": owner,
            "shortcode": it["shortCode"],
            "post_url": it.get("url"),
            "taken_at": it.get("timestamp"),
            "post_type": it.get("type"),
            "location_name": it.get("locationName"),
            "caption": it.get("caption") or "",
            "image_url": unsigned(it["displayUrl"]),
            "collected_by": it.get("_actor"),
            "saved_at": now(),
            "city_profile": "bergamo",
        }
        out, usage = read_flyer(client, image, media)
        usd = usage.input_tokens * SONNET_IN + usage.output_tokens * SONNET_OUT
        spend("flyers", calls=1, units=1, usd=usd, note=f"{asked}/{it['shortCode']}")
        entry.update(
            {
                "reader": {"model": FLYER_MODEL, "effort": "low", "prompt": "spike-v1"},
                "extraction": out,
                "usage": {
                    "input_tokens": usage.input_tokens,
                    "output_tokens": usage.output_tokens,
                },
                "usd": round(usd, 5),
                "agreement": agree(out, entry["caption"])
                if "refusal" not in out
                else {},
            }
        )
        FLYERS.mkdir(parents=True, exist_ok=True)
        with MANIFEST.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
        results.append(entry)
        if "refusal" in out:
            print(f"  {asked}/{it['shortCode']}: REFUSED {out['refusal']}")
            continue
        print(
            f"  {asked}/{it['shortCode']}: poster={out['is_event_poster']} "
            f"name={out['event_name']['value']!r} venue={out['venue']['value']!r} "
            f"city={out['city']['value']!r} dates={[d['printed'] for d in out['dates']]} "
            f"artists={len(out['artists'])} ${usd:.4f} "
            f"({usage.input_tokens}+{usage.output_tokens} tok) -> {entry['agreement']}"
        )
    save("flyers_claude", results)


# ── ledger: local spend and what each provider says is left ─────────────────


def cmd_ledger(_args) -> None:
    book = ledger()
    print("local ledger (this spike):")
    for provider, row in book.items():
        print(
            f"  {provider}: {row['calls']} calls, {row['units']} units, ${row['usd']:.4f}"
        )
    print("caps:", CALL_CAPS, "apify usd", APIFY_USD_CAP)
    try:
        ensure_resolvable("serpapi.com")
        acct = httpx.get(
            "https://serpapi.com/account.json",
            params={"api_key": KEYS["SERPAPI_API_KEY"]},
            timeout=30,
        ).json()
        print(
            f"serpapi: plan={acct.get('plan_name')} used this month={acct.get('this_month_usage')} "
            f"left={acct.get('plan_searches_left')} of {acct.get('searches_per_month')}"
        )
    except Exception as e:  # noqa: BLE001
        print("serpapi account: unreadable", e)
    try:
        ensure_resolvable("api.tavily.com")
        usage = httpx.get(
            "https://api.tavily.com/usage",
            headers={"Authorization": f"Bearer {KEYS['TAVILY_API_KEY']}"},
            timeout=30,
        ).json()
        print(f"tavily: {json.dumps(usage)}")
    except Exception as e:  # noqa: BLE001
        print("tavily usage: unreadable", e)
    try:
        ensure_resolvable("api.apify.com")
        limits = apify_get("/users/me/limits")["data"]
        print(
            f"apify: monthly usage ${limits.get('current', {}).get('monthlyUsageUsd')} "
            f"of ${limits.get('limits', {}).get('maxMonthlyUsageUsd')}"
        )
    except Exception as e:  # noqa: BLE001
        print("apify limits: unreadable", e)


def main() -> None:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("apify")
    a.add_argument("actor")
    a.add_argument("handles", nargs="+")
    a.add_argument("--limit", type=int, default=10)
    a.add_argument("--newer-than", default="")
    a.set_defaults(fn=cmd_apify)
    s = sub.add_parser("serpapi")
    s.add_argument("engine", choices=sorted(SERPAPI_DEFAULTS))
    s.add_argument("query")
    s.set_defaults(fn=cmd_serpapi)
    t = sub.add_parser("tavily")
    t.add_argument("mode", choices=("extract", "search"))
    t.add_argument("targets", nargs="+")
    t.add_argument("--depth", choices=("basic", "advanced"), default="basic")
    t.set_defaults(fn=cmd_tavily)
    f = sub.add_parser("flyers")
    f.add_argument("--max", type=int, default=10)
    f.set_defaults(fn=cmd_flyers)
    sub.add_parser("ledger").set_defaults(fn=cmd_ledger)
    args = p.parse_args()
    missing = [
        k
        for k, v in KEYS.items()
        if not v and k not in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY")
    ]
    if missing:
        print("missing in .env:", ", ".join(missing))
    args.fn(args)


if __name__ == "__main__":
    main()
