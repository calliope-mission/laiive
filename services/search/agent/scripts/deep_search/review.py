"""Verdicts, one name per hall, and a draft for every row of one city.

    cd services/search
    uv run --no-sync python -m agent.scripts.deep_search.review data/deep/2026-12-24 barcelona
    uv run --no-sync python -m agent.scripts.deep_search.review data/deep/2026-12-24 barcelona --halls

Reads `<work>/<city>/merged.json`, the city's standing rules (`rules/<city>.json`)
and, when they exist, `<work>/<city>/decisions.json` (this week's answers on
single rows) and `<work>/<city>/addresses.json` (street addresses looked up by
hand or by an agent). Writes `final.json` and `halls_no_address.json` beside
them. It touches no live system.

`--halls` writes nothing: it prints the hall names that look like one hall
under two spellings, among the rows and against the graph's halls. Each pair
that is one hall goes into the rules file's `halls`.

Every row ends as keep, doubt or out. A doubt carries its `group`, the kind of
doubt, so the owner answers a whole group at once.
"""

import argparse
import json
import re
from collections import Counter, defaultdict
from datetime import date
from difflib import SequenceMatcher
from pathlib import Path

from agent.scripts.deep_search.merge import (
    HOUR,
    SAME_HALL,
    SAME_NAME,
    TOWN_ALIASES,
    TWIN_KNOWS,
    hall_match,
    load_rules,
    name_match,
    plain,
    read_json,
    vkey,
)

# Sites that list other people's nights. A kept row that rests on one of them
# alone is counted in the summary.
LISTING_SITES = re.compile(
    r"bandsintown|songkick|technoairlines|technobeatscloud|xceed|allevents|19hz|oazis"
    r"|jamsessions\.pt|musica\.com\.pt|conciertos\.club|mentelocale|eventbrite|skiddle|ents24"
    r"|dice\.fm|foopee|jambase"
)
# A searcher's note that says the dates were worked out, not read.
RULE_BUILT = re.compile(
    r"weekly|every (mon|tue|wed|thu|fri|sat|sun|day|night|week)|daily|nightly|rule|pattern|recurr"
    r"|generated|rebuilt|expanded|inferred from the weekday|auto-",
    re.I,
)
NO_HALL = re.compile(
    r"(tba|tbc|secret .*|localiza..o secreta|various|varias salas|multiple venues.*|to be announced)"
)
# The kinds the brief lets a search agent write. Each is a format the graph knows.
KINDS = {
    "concert",
    "dj-set",
    "festival",
    "party",
    "tribute",
    "jam-session",
    "open-mic",
    "other",
}
# A deep row confirms a sweep row the judge doubted for one of these reasons.
CONFIRMABLE = ("date", "weak_source", "other", "not_music", "unjudged")
# The hall's own pages outweigh a listing site's spelling of its name.
OWN_PAGE_WEIGHT = 3


class City:
    """One city's rules, read once."""

    def __init__(self, rules: dict, decisions: dict | None = None):
        decisions = decisions or {}
        self.name = rules["city"]
        self.currency = rules.get("currency", "EUR")
        towns = {**TOWN_ALIASES, **rules.get("towns", {})}
        self.towns = {plain(k): v for k, v in towns.items()}
        # raw spelling -> hall name, or [hall name, stage]
        self.aliases = {plain(k): v for k, v in rules.get("halls", {}).items()}
        self.out_towns = {plain(t) for t in rules.get("out_towns", [])}
        self.doubt_towns = {plain(t) for t in rules.get("doubt_towns", [])}
        self.out_halls = {plain(t) for t in rules.get("out_halls", [])}
        self.groups = rules.get("groups", [])
        self.hall_per_town = bool(rules.get("hall_per_town"))
        self.hall_town = rules.get("hall_town", {})
        self.keys = decisions.get("keys", {})
        self.patch = decisions.get("patch", {})

    def town_of(self, town: str | None) -> str:
        town = (town or "").strip() or self.name
        return self.towns.get(plain(town), town)

    def split(self, raw: str) -> tuple[str, str | None]:
        alias = self.aliases.get(plain(raw))
        if not alias:
            return raw.strip(), None
        return (alias, None) if isinstance(alias, str) else (alias[0], alias[1])

    def hall_key(self, row: dict):
        return (row["_hall"], row["_town"]) if self.hall_per_town else row["_hall"]


def load_rows(merged: dict, report: dict | None) -> list[dict]:
    """The sweep rows the judge did not throw out, then the deep rows, each with its key."""
    rows = []
    for row in merged["sweep"]:
        if row["sweep_verdict"] == "out":
            continue
        candidate = report["candidates"][row["index"]]
        draft = candidate["draft"]
        rows.append(
            dict(
                row,
                key=f"sweep-{row['index']}",
                address=draft.get("address"),
                price_min=draft.get("price_min"),
                price_max=draft.get("price_max"),
                ticket_url=draft.get("ticket_url"),
                genre=draft.get("genre"),
                kind=draft.get("format"),
                note=None,
                flags=[],
                source_url=candidate.get("source_url"),
                _draft=draft,
            )
        )
    rows += [dict(row, key=f"{row['origin']}-{row['n']}") for row in merged["kept"]]
    return rows


def spellings(rows: list[dict], city: City) -> dict[str, Counter]:
    """Every spelling of each hall, weighted by who wrote it. Sets each row's town."""
    spell: dict[str, Counter] = defaultdict(Counter)
    for row in rows:
        hall, _ = city.split(row["venue"])
        row["_town"] = city.town_of(row.get("town"))
        own_page = row["origin"] not in ("listings", "sweep")
        spell[vkey(hall)][hall] += OWN_PAGE_WEIGHT if own_page else 1
    return spell


def graph_halls(graph: dict) -> dict[str, dict[str, str]]:
    """The graph's halls by town and key. Of two under one key, the one with more coming nights."""
    nights = Counter((event["city"], event["venue"]) for event in graph["events"])
    halls: dict[str, dict[str, str]] = defaultdict(dict)
    for hall in sorted(graph["halls"], key=lambda h: nights[h["city"], h["venue"]]):
        halls[plain(hall["city"])][vkey(hall["venue"])] = hall["venue"]
    return halls


def graph_nights(graph: dict) -> dict[tuple[str, str], list[dict]]:
    """The graph's coming nights by town and day."""
    nights = defaultdict(list)
    for event in graph["events"]:
        night = {"name": event["name"], "artists": event.get("artists")}
        night["_vk"] = vkey(event["venue"])
        nights[plain(event["city"]), event["start_at"][:10]].append(night)
    return nights


def holds(nights: dict[tuple[str, str], list[dict]], draft: dict) -> bool:
    """Whether the graph has this act in this hall that day, under any wording."""
    row = {k: draft.get(k) for k in ("name", "artists")} | {"_vk": vkey(draft["venue"])}
    return any(
        name_match(row, night) >= SAME_NAME and hall_match(row, night) >= SAME_HALL
        for night in nights.get((plain(draft["city"]), draft["start_at"][:10]), [])
    )


def name_halls(rows: list[dict], city: City, graph: dict) -> None:
    """One name per hall: the rules file's, else the graph's, else the commonest spelling."""
    spell = spellings(rows, city)
    in_graph = graph_halls(graph)
    for row in rows:
        hall, stage = city.split(row["venue"])
        if plain(row["venue"]) not in city.aliases:  # a name set by hand is final
            key = vkey(hall)
            hall = (
                in_graph.get(plain(row["_town"]), {}).get(key)
                or spell[key].most_common(1)[0][0]
            )
        row["_hall"], row["_stage"] = hall, stage
        if hall in city.hall_town:
            row["_town"] = city.hall_town[hall]


def alike(a: str, b: str) -> bool:
    if SequenceMatcher(None, a, b).ratio() >= 0.78:
        return True
    return len(a) >= 5 and len(b) >= 5 and (a in b or b in a)


def print_hall_twins(rows: list[dict], city: City, graph: dict) -> None:
    spell = spellings(rows, city)
    keys = sorted(spell)
    for i, a in enumerate(keys):
        for b in keys[i + 1 :]:
            if alike(a, b):
                left = f"{sum(spell[a].values()):>4} {list(spell[a])[:3]}"
                print(f"{left}  ~  {sum(spell[b].values()):>4} {list(spell[b])[:3]}")
    print("\nagainst the graph's halls:")
    in_graph = graph_halls(graph)
    for town in {plain(row["_town"]) for row in rows}:
        for graph_key, graph_name in in_graph.get(town, {}).items():
            for a in keys:
                if a != graph_key and alike(a, graph_key):
                    mine = f"{list(spell[a])[:2]} ({sum(spell[a].values())})"
                    print(f"   mine {mine}  ~  graph [{graph_name}] in {town}")
    several = {k: v for k, v in spell.items() if len(v) > 1}
    print("\nsame key, several spellings:", len(several))
    for _, names in sorted(several.items(), key=lambda kv: -sum(kv[1].values()))[:60]:
        print("  ", dict(names))


def sources_of(row: dict) -> list[str]:
    pages = [row.get("source_url")] + [t.get("source_url") for t in row.get("also", [])]
    return [p for p in pages if p]


def verdict(row: dict, city: City) -> tuple[str, str]:
    """keep, doubt or out, and the group of a doubt. The first rule that fits wins."""
    answer = city.keys.get(row["key"])
    if answer:
        word, _, group = answer.partition(":")
        return word, group
    if row.get("_twin"):
        return "out", "twin after hall names were merged"
    text = {
        "venue": row.get("venue") or "",
        "name": row.get("name") or "",
        "note": row.get("note") or "",
        "source": row.get("source_url") or "",
        "town": row["_town"],
        "genre": row.get("genre") or "",
    }
    for group in city.groups:
        if group.get("origin") and group["origin"] != row["origin"]:
            continue
        if group.get("unconfirmed") and row.get("also"):
            continue
        if all(re.search(group[f], text[f], re.I) for f in text if f in group):
            return group["verdict"], group["group"]
    flags = row["flags"]
    judge_doubts = row["origin"] == "sweep" and row.get("sweep_verdict") == "doubt"
    if plain(row["_town"]) in city.out_towns:
        return "out", "town outside the area"
    if plain(city.split(row["venue"])[0]) in city.out_halls:
        return "out", "not a hall"
    if NO_HALL.fullmatch(plain(row["venue"] or "")):
        return "out", "no hall named"
    if "whole festival or cycle?" in flags:
        return "out", "a festival or cycle as one row"
    if plain(row["_town"]) in city.doubt_towns:
        return "doubt", f"town farther out: {row['_town']}"
    if any(flag.startswith("not music") for flag in flags):
        return "doubt", "maybe not music"
    if judge_doubts and not (row.get("also") and row.get("sweep_code") in CONFIRMABLE):
        return "doubt", "sweep row the judge doubted: " + (
            row.get("sweep_reason") or ""
        )[:60]
    if "named after the hall" in flags:
        return "out", "named after the hall"
    if RULE_BUILT.search(text["note"]):
        return "out", "dates built from a weekly or daily rule, not read off a calendar"
    if "searcher unsure" in flags:
        return "doubt", "the searcher was unsure"
    return "keep", ""


def join_twins(rows: list[dict], city: City) -> None:
    """Compare the rows again, now that every hall has one name.

    `merge` compares the halls as the readers wrote them. On 2026-12-24 it took 27
    concerts for two each: "L'Auditori de Barcelona" and "L'Auditori, Sala 1 Pau
    Casals". One row stays, a sure one before a doubt, and learns what its twin knew.
    """
    judged = [(verdict(row, city)[0], row) for row in rows]
    nights: dict[tuple, list[dict]] = defaultdict(list)
    for row in [r for word in ("keep", "doubt") for said, r in judged if said == word]:
        night = nights[city.hall_key(row), row["date"][:10]]
        first = next((r for r in night if name_match(r, row) >= SAME_NAME), None)
        if first is None:
            night.append(row)
            continue
        row["_twin"] = True
        knew = {key: row.get(key) for key in TWIN_KNOWS}
        first["also"] = [*first.get("also", []), knew, *row.get("also", [])]


def good_hour(text: str | None) -> bool:
    return bool(text) and text != "00:00" and bool(HOUR.fullmatch(text))


def draft_of(
    row: dict, city: City, addresses: dict, towns: dict, found: dict
) -> tuple[dict, bool]:
    """The row as the graph writer takes it, and whether it starts after midnight."""
    twins = row.get("also", [])
    hour = row.get("time") if good_hour(row.get("time")) else None
    if hour is None:
        hour = next((t["time"] for t in twins if good_hour(t.get("time"))), None)
    late = bool(hour) and "00:00" < hour < "06:30"
    if row["origin"] == "sweep":
        draft = {k: v for k, v in row["_draft"].items() if k != "start_at_claim"}
    else:
        low, high = row.get("price_min"), row.get("price_max")
        draft = {
            "name": row["name"].strip(),
            "artists": row["artists"][:12],
            "genre": row.get("genre"),
            "format": row.get("kind") if row.get("kind") in KINDS else None,
            "ticket_url": row.get("ticket_url"),
            "price_min": low if isinstance(low, (int, float)) else None,
            "price_max": high if isinstance(high, (int, float)) else None,
        }
    for field in ("price_min", "price_max", "ticket_url"):
        if draft.get(field) is None:
            usable = (
                t[field]
                for t in twins
                if t.get(field) is not None
                and (field == "ticket_url" or isinstance(t[field], (int, float)))
            )
            draft[field] = next(usable, None)
    if draft.get("price_min") is not None and not draft.get("price_currency"):
        draft["price_currency"] = city.currency
    draft["venue"] = row["_hall"]
    if row["_stage"] and not draft.get("stage"):
        draft["stage"] = row["_stage"]
    key = city.hall_key(row)
    looked_up = found.get(key)
    if addresses[key]:
        draft["address"] = addresses[key].most_common(1)[0][0]
    elif looked_up:
        draft["address"] = looked_up["address"]
    else:
        draft["address"] = draft.get("address")
    draft["city"] = towns[key].most_common(1)[0][0]
    if (
        looked_up
        and not addresses[key]
        and looked_up.get("town")
        and not city.hall_per_town
    ):
        draft["city"] = city.town_of(looked_up["town"])
    day = date.fromisoformat(row["date"][:10]).isoformat()
    if late:
        # The pages list such a night under its evening (seen 2026-12-24: Thursday
        # to Saturday, never Sunday), so the date stays and the hour goes in words.
        draft["description"] = f"Starts after midnight, at {hour}."
        hour = "23:59"
    draft["start_at"] = f"{day}T{hour}:00" if hour else day
    return draft, late


def review_city(
    merged: dict,
    rules: dict,
    graph: dict,
    report: dict | None = None,
    decisions: dict | None = None,
    looked_up: list[dict] | None = None,
) -> list[dict]:
    city = City(rules, decisions)
    rows = load_rows(merged, report)
    name_halls(rows, city, graph)
    addresses: dict = defaultdict(Counter)
    towns: dict = defaultdict(Counter)
    for row in rows:
        key = city.hall_key(row)
        for address in [row.get("address")] + [
            t.get("address") for t in row.get("also", [])
        ]:
            if address and isinstance(address, str):
                addresses[key][address.strip()] += 1
        towns[key][row["_town"]] += 1
    found = {}
    for entry in looked_up or []:
        if isinstance(entry, dict) and entry.get("address"):
            hall = (
                (entry["hall"], entry.get("town"))
                if city.hall_per_town
                else entry["hall"]
            )
            found[hall] = entry
    join_twins(rows, city)
    final = []
    for row in rows:
        word, group = verdict(row, city)
        draft, late = draft_of(row, city, addresses, towns, found)
        source = row.get("source_url") or ""
        if source and not source.startswith("http"):
            source = "https://" + source
        final.append(
            {
                "key": row["key"],
                "verdict": word,
                "group": group,
                "late": late,
                "origin": row["origin"],
                "confirmed_by": len(row.get("also", [])),
                "sources": sources_of(row),
                "note": row.get("note"),
                "draft": draft,
                "source_url": source,
            }
        )
    # `merge` compares the deep rows with the graph. The sweep's rows had only the sweep's
    # own check, which misses a night the graph words differently.
    held = graph_nights(graph)
    for item in final:
        open_row = item["verdict"] != "out" and item["key"] not in city.keys
        if open_row and holds(held, item["draft"]):
            item["verdict"], item["group"] = "out", "the graph already holds this night"
    for item in final:
        item["draft"].update(city.patch.get(item["key"], {}))
    return final


def halls_without_address(final: list[dict]) -> list[dict]:
    """The kept halls an address lookup should find before the write."""
    nights: Counter[tuple[str, str]] = Counter()
    page: dict[tuple[str, str], str] = {}
    for item in final:
        draft = item["draft"]
        if item["verdict"] == "keep" and not draft.get("address"):
            hall = (draft["venue"], draft["city"])
            nights[hall] += 1
            page.setdefault(hall, item["source_url"])
    return [
        {
            "hall": hall,
            "town": town,
            "nights": count,
            "a_source_page": page[(hall, town)],
        }
        for (hall, town), count in nights.most_common()
    ]


def summary(city: str, final: list[dict]) -> str:
    count = Counter(item["verdict"] for item in final)
    live = [item for item in final if item["verdict"] != "out"]
    kept = [item for item in final if item["verdict"] == "keep"]
    doubts = Counter(
        re.sub(r"^(sweep row the judge doubted).*", r"\1", item["group"])
        for item in final
        if item["verdict"] == "doubt"
    )
    lines = [
        f"== {city}: keep {count['keep']} | doubt {count['doubt']} | out {count['out']}"
        f" | halls {len({item['draft']['venue'] for item in live})}"
        f" | halls with no address {len(halls_without_address(final))}",
        "  doubt groups:",
    ]
    lines += [f"    {n:>4}  {group}" for group, n in doubts.most_common()]
    out = Counter(item["group"] for item in final if item["verdict"] == "out")
    alone = sum(
        1
        for item in kept
        if not item["confirmed_by"] and LISTING_SITES.search(item["source_url"])
    )
    lines += [
        f"  out: {out.most_common(8)}",
        f"  kept: towns {Counter(item['draft']['city'] for item in kept).most_common(10)}"
        f" | no hour {sum(1 for item in kept if 'T' not in item['draft']['start_at'])}"
        f" | after midnight {sum(1 for item in kept if item['late'])}"
        f" | one listing site only {alone}",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "work", type=Path, help="the week's work folder, e.g. data/deep/2026-12-24"
    )
    parser.add_argument(
        "city", help="a rules file's name without .json, e.g. barcelona"
    )
    parser.add_argument(
        "--halls", action="store_true", help="print look-alike hall names only"
    )
    args = parser.parse_args()
    folder = args.work / args.city
    rules = load_rules(args.city)
    merged = read_json(folder / "merged.json")
    graph = read_json(args.work / "graph.json")
    reports = read_json(args.work / "reports.json", [])
    report = next((r for r in reports if r["id"] == merged.get("report_id")), None)
    decisions = read_json(folder / "decisions.json", {})
    if args.halls:
        city = City(rules, decisions)
        print_hall_twins(load_rows(merged, report), city, graph)
        return 0
    looked_up = read_json(folder / "addresses.json", [])
    final = review_city(merged, rules, graph, report, decisions, looked_up)
    (folder / "final.json").write_text(
        json.dumps(final, ensure_ascii=False), encoding="utf-8"
    )
    missing = halls_without_address(final)
    (folder / "halls_no_address.json").write_text(
        json.dumps(missing, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(summary(rules["city"], final))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
