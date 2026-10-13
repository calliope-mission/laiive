"""Genre tree: tie the graph's Genre nodes to Wikidata, and score close genres.

  build  read the graph's genre slugs (read only), fetch the Wikidata music
         genres, match each slug to one or more of them, score how close every
         pair of slugs is, and write genre_tree.json beside this file.
  write  apply genre_tree.json to the graph: labels in en/es/it/ca and the
         Wikidata ids on each Genre, plus (:Genre)-[:NEAR {score}]->(:Genre).

Wikidata is public domain (CC0). Its tree is wide and flat: rock, jazz and
hip-hop are all one step under "popular music", so a pure tree distance calls
them equally close. Closeness here is a direct parent/child link or a shared
narrow parent, blended with how alike the English names are by embedding.

The JSON is committed so a review sees every match and every score, and
`write` runs offline from it.

Run: cd services/retriever && uv run --no-sync python -m agent.scripts.genre_tree build|write
"""

import json
import math
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from laiive_shared.neo4j_writer import write_genre_tree
from laiive_shared.normalize import norm
from neo4j import READ_ACCESS, GraphDatabase

from config import settings

OUT = Path(__file__).with_name("genre_tree.json")
LANGS = ("en", "es", "it", "ca")

# Slugs whose label match is wrong. An empty list means "not a genre": event
# formats (owner, 2026-10-13: workshop, party, festival, brunch belong to the
# event's description, not its genre), instruments, and filler words.
OVERRIDES = {
    "dj": ["Q851213"],  # electronic dance music; "deejay" is a job, not a style
    "house-progressive-electro": ["Q20502", "Q9778"],  # house, electronic
    "electro-percusion": ["Q9778"],
    "rnb": ["Q850412"],  # contemporary R&B, not 1950s rhythm and blues
    "r-b-pop-new-wave": ["Q850412", "Q37073", "Q187760"],
    "italian-pop": ["Q37073", "Q3679098"],  # pop, music of Italy
    "comedy": [],
    "tribute": [],
    "workshop": [],
    "party": [],
    "percusion": [],
    "various": [],
}
# Pairs neither signal finds: Wikidata hangs jazz, blues and funk straight off
# "popular music", and a bare name embeds poorly ("techno" sits nearer "jazz"
# than "house"). Scored as close as a shared narrow parent and a fair name.
CLOSE_PAIRS = {
    frozenset(p)
    for p in [
        ("Q8341", "Q9759"),  # jazz, blues
        ("Q8341", "Q164444"),  # jazz, funk
        ("Q164444", "Q850412"),  # funk, contemporary R&B
        ("Q170611", "Q20502"),  # techno, house
        ("Q11399", "Q9759"),  # rock, blues
        ("Q11399", "Q3071"),  # rock, punk rock (filed under "punk music" only)
    ]
}
# A parent with more children than this is a bucket ("popular music"), and
# sharing it says little.
NARROW_PARENT = 25
# The cap counts close genres only: a slug sharing a Wikidata id (electronica,
# electronic) is the same genre and would crowd them out.
NEAR_PER_GENRE = 5
# Calibrated by eye on the 2026-10-13 build: jazz-blues and techno-house land
# above it; rock-classical, techno-jazz and "world" next to anything, below.
NEAR_MIN = 0.5
TREE_WEIGHT = 0.5


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", norm(text)).strip("-")


def sparql(query: str) -> list[dict]:
    url = "https://query.wikidata.org/sparql?" + urllib.parse.urlencode(
        {"query": query, "format": "json"}
    )
    req = urllib.request.Request(
        url, headers={"User-Agent": "laiive-genre-tree/0.1 (https://laiive.com)"}
    )
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                return json.load(resp)["results"]["bindings"]
        except Exception as e:  # noqa: BLE001 - the endpoint 429s and 504s
            print(f"wikidata attempt {attempt + 1} failed: {e}")
            time.sleep(20)
    raise SystemExit("Wikidata unreachable")


def fetch_wikidata() -> dict[str, dict]:
    """Every item that is a music genre: sitelinks, parents, labels, aliases.

    Four light queries: one grouped query times out on the public endpoint.
    """
    lang = "FILTER(LANG(?v) IN (" + ",".join(f'"{x}"' for x in LANGS) + "))"
    queries = {
        "links": "SELECT ?g ?v WHERE { ?g wdt:P31 wd:Q188451 ; wikibase:sitelinks ?v }",
        "parents": "SELECT ?g ?v WHERE { ?g wdt:P31 wd:Q188451 ; wdt:P279 ?v }",
        "labels": f"SELECT ?g ?v WHERE {{ ?g wdt:P31 wd:Q188451 ; rdfs:label ?v {lang} }}",
        "aliases": f"SELECT ?g ?v WHERE {{ ?g wdt:P31 wd:Q188451 ; skos:altLabel ?v {lang} }}",
    }
    out: dict[str, dict] = {}
    for key, query in queries.items():
        for b in sparql(query):
            g = out.setdefault(
                b["g"]["value"].rsplit("/", 1)[1],
                {"links": 0, "parents": [], "labels": {}, "aliases": []},
            )
            v = b["v"]
            if key == "links":
                g["links"] = int(v["value"])
            elif key == "parents":
                g["parents"].append(v["value"].rsplit("/", 1)[1])
            elif key == "labels":
                g["labels"][v["xml:lang"]] = v["value"]
            else:
                g["aliases"].append(v["value"])
        time.sleep(3)
    return out


def match(slugs: list[str], wd: dict[str, dict]) -> dict[str, list[str]]:
    """Each slug to its Wikidata ids: the whole slug, else its parts, longest first.

    A name shared by several items goes to the one with the most Wikipedia
    articles, the usual sense of the word.
    """
    index: dict[str, set[str]] = {}
    for qid, g in wd.items():
        for name in [*g["labels"].values(), *g["aliases"]]:
            s = slug(name)
            for key in {s, re.sub(r"^(musica|musique)-|-(music|musica)$", "", s)}:
                index.setdefault(key, set()).add(qid)

    def best(key: str) -> str | None:
        found = index.get(key)
        return max(found, key=lambda q: wd[q]["links"]) if found else None

    unknown = {q for qs in OVERRIDES.values() for q in qs} - set(wd)
    if unknown:
        raise SystemExit(f"OVERRIDES name ids that are not music genres: {unknown}")
    out = {}
    for s in slugs:
        if s in OVERRIDES:
            out[s] = OVERRIDES[s]
            continue
        if q := best(s):
            out[s] = [q]
            continue
        parts, found, i = s.split("-"), [], 0
        while i < len(parts):
            for j in range(len(parts), i, -1):
                if q := best("-".join(parts[i:j])):
                    found.append(q)
                    i = j
                    break
            else:
                i += 1
        out[s] = list(dict.fromkeys(found))
    return out


def tree_score(a: str, b: str, wd: dict[str, dict], children: dict) -> float:
    if a == b:
        return 1.0
    pa, pb = set(wd[a]["parents"]), set(wd[b]["parents"])
    if a in pb or b in pa:
        return 1.0
    shared = pa & pb
    if frozenset((a, b)) in CLOSE_PAIRS or any(
        len(children.get(p, ())) <= NARROW_PARENT for p in shared
    ):
        return 0.7
    return 0.3 if shared else 0.0


def cosine(u: list[float], v: list[float]) -> float:
    dot = sum(x * y for x, y in zip(u, v))
    return dot / (math.sqrt(sum(x * x for x in u)) * math.sqrt(sum(y * y for y in v)))


def embed(texts: list[str]) -> list[list[float]]:
    from openai import OpenAI

    client = OpenAI(api_key=settings.openai_api_key)
    resp = client.embeddings.create(model=settings.embeddings_model, input=texts)
    return [d.embedding for d in resp.data]


def driver():
    d = GraphDatabase.driver(
        settings.neo4j_uri,
        auth=(settings.neo4j_user, settings.neo4j_password),
        connection_timeout=15,
    )
    # This machine's DNS flaps (docs/dev-box.md): retry the first contact.
    for attempt in range(1, 6):
        try:
            d.verify_connectivity()
            return d
        except Exception as e:  # noqa: BLE001 - report and retry any failure
            print(f"connect attempt {attempt} failed: {e}")
            time.sleep(4)
    raise SystemExit("graph unreachable (Aura paused?)")


def build() -> None:
    d = driver()
    with d.session(
        database=settings.neo4j_database, default_access_mode=READ_ACCESS
    ) as s:
        slugs = [r["slug"] for r in s.run("MATCH (g:Genre) RETURN g.slug AS slug")]
    d.close()

    wd = fetch_wikidata()
    matched = match(sorted(slugs), wd)
    children: dict[str, set[str]] = {}
    for qid, g in wd.items():
        for p in g["parents"]:
            children.setdefault(p, set()).add(qid)

    genres = {s: qs for s, qs in matched.items() if qs}

    def name(q: str) -> str:  # punk rock (Q3071) has no English label
        return next((wd[q]["labels"][x] for x in LANGS if x in wd[q]["labels"]), q)

    # A bare genre name embeds as a word; the suffix makes it embed as a style.
    qids = sorted({q for qs in genres.values() for q in qs})
    vectors = dict(zip(qids, embed([f"{name(q)} (music genre)" for q in qids])))

    def pair(a: str, b: str) -> float:
        t = tree_score(a, b, wd, children)
        return TREE_WEIGHT * t + (1 - TREE_WEIGHT) * cosine(vectors[a], vectors[b])

    near = {}
    for a, qa in genres.items():
        scored = [
            (b, round(max(pair(x, y) for x in qa for y in qb), 3))
            for b, qb in genres.items()
            if b != a
        ]
        top = sorted((x for x in scored if x[1] >= NEAR_MIN), key=lambda x: -x[1])
        same = [x for x in top if x[1] >= 1.0]
        near[a] = same + [x for x in top if x[1] < 1.0][:NEAR_PER_GENRE]

    tree: dict = {
        "source": "Wikidata (CC0), music genres (P31 Q188451), parents P279",
        "fetched": time.strftime("%Y-%m-%d"),
        "genres": {
            s: {
                "wikidata": qs,
                "labels": {
                    lang: " / ".join(wd[q]["labels"].get(lang) or name(q) for q in qs)
                    for lang in LANGS
                },
                "near": near.get(s, []),
            }
            for s, qs in matched.items()
        },
    }
    OUT.write_text(json.dumps(tree, ensure_ascii=False, indent=1), encoding="utf-8")
    for s, g in tree["genres"].items():
        close = ", ".join(f"{b} {sc}" for b, sc in g["near"])
        print(f"{s:30} {g['labels']['en'] or '(not a genre)':40} {close}")


def write() -> None:
    tree = json.loads(OUT.read_text(encoding="utf-8"))
    d = driver()
    with d.session(database=settings.neo4j_database) as s:
        print(write_genre_tree(s, tree["genres"]))
    d.close()


if __name__ == "__main__":
    {"build": build, "write": write}[sys.argv[1]]()
