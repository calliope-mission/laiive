"""Merge one city's deep-search rows with the week's sweep rows and the graph.

    cd services/search
    uv run --no-sync python -m agent.scripts.deep_search.merge data/deep/2026-12-24 barcelona

Reads `<work>/graph.json` and `<work>/reports.json` (written by `snapshot`), the
optional `<work>/sweep_review.json` and every part file the search agents wrote
in `<work>/<city>/parts/`. Writes `<work>/<city>/merged.json`. It touches no
live system.

A deep row that is the twin of a sweep row or of a night the graph already
holds is dropped; the sweep row keeps what the twin knew (hour, address,
price) under `also`. A deep row with no twin is kept and flagged by rule.
"""

import argparse
import json
import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from datetime import date, timedelta
from difflib import SequenceMatcher
from pathlib import Path

RULES = Path(__file__).parent / "rules"
# The window a weekly search looks ahead (docs/plans/deeper-searches.md).
WEEKS_AHEAD = 9
# A row dated up to this many days past the window is kept and flagged: a hall
# that publishes far ahead is worth its rows.
DAYS_PAST_WINDOW = 120
# Which part's spelling wins when two parts hold the same night: the parts that
# read a hall's own calendar come before the listing sites.
ORDER = ["rock", "jazz", "classical", "clubs", "city", "province", "listings"]
# What a reader may say of a night (.claude/agents/deep-search-reader.md). It leaves
# out what the page does not say.
ROW_KEYS = (
    "name",
    "artists",
    "date",
    "time",
    "venue",
    "address",
    "town",
    "price_min",
    "price_max",
    "ticket_url",
    "source_url",
    "genre",
    "kind",
    "note",
)
TOWN_ALIASES = {
    "lisbon": "Lisboa",
    "milan": "Milano",
    "oporto": "Porto",
    "hospitalet de llobregat": "L'Hospitalet de Llobregat",
    "l hospitalet": "L'Hospitalet de Llobregat",
    "l hospitalet de llobregat": "L'Hospitalet de Llobregat",
    "hospitalet": "L'Hospitalet de Llobregat",
    "sf": "San Francisco",
    "city of london": "London",
    "greater london": "London",
}
# Words that do not tell one hall from another.
NOISE = set(
    "sala club teatro teatre the el la il lo le les los las els de del di da do dos das "
    "e y i and cafe bar music live auditorium auditorio auditori theatre theater hall old "
    "location circolo arci milano milan madrid barcelona bcn lisboa lisbon porto bergamo london "
    "san francisco sf venue room".split()
)
NOT_MUSIC = re.compile(
    r"\b(comedy|stand ?up|monolog\w*|comic[oi]?|humor|teatro infantil|famil[iy] show|kids|bambini"
    r"|infantil|ballet|balletto|dance show|(?:el|the|un|il|le|o|a) musical|musical (?:familiar|show)"
    r"|spectacle musical|magic show|circo|cirque|talk|charla|conferenc\w*|lecture|workshop|taller"
    r"|pelicula|visita guiada|guided|quiz|bingo|tombola\w*|drag brunch|podcast|poetry|yoga|mercat"
    r"|mercado|market|exhibition|exposic\w*|cenone|dinner show|cena spettacolo)\b",
    re.I,
)
WHOLE = re.compile(
    r"\b(festival|fest|ciclo|cicle|rassegna|stagione|season|temporada|programa|programme)\b.*\b(20\d\d)\b"
    r"|^(festival|ciclo|cicle|rassegna)\b",
    re.I,
)
UNSURE = re.compile(
    r"unclear|unsure|not confirmed|unconfirmed|tbc|approx|guess|assum|inferred|likely|probabl",
    re.I,
)
# What a dropped twin hands to the row that stays.
TWIN_KNOWS = (
    "origin",
    "n",
    "name",
    "time",
    "venue",
    "address",
    "price_min",
    "price_max",
    "ticket_url",
    "source_url",
    "artists",
)
HOUR = re.compile(r"[0-2]\d:[0-5]\d")
# From here up, two names are one act and two spellings are one hall.
SAME_NAME, SAME_HALL = 0.85, 0.6
# What the judge of docs/plans/sweep-judge.md answers, in this module's words.
JUDGE_WORDS = {"publish": "keep", "doubt": "doubt", "reject": "out"}


def load_rules(city: str) -> dict:
    """The standing review rules of one city, `rules/<city>.json`."""
    return json.loads((RULES / f"{city}.json").read_text(encoding="utf-8"))


def read_json(path: Path, default=None):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def plain(text: str | None) -> str:
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9 ]+", " ", text).strip()


def vkey(venue: str | None) -> str:
    """A hall's name without the words every hall has."""
    words = [w for w in plain(venue).split() if w not in NOISE]
    return " ".join(words) or plain(venue)


def _names(row: dict) -> list[str]:
    if "_names" not in row:
        artists = [a for a in (row.get("artists") or [])[:6] if isinstance(a, str)]
        found = [plain(row.get("name") or "")] + [plain(a) for a in artists]
        row["_names"] = [n for n in found if n]
        row["_tok"] = {w for n in row["_names"] for w in n.split() if len(w) >= 3}
    return row["_names"]


def name_match(a: dict, b: dict) -> float:
    best = 0.0
    _names(a)
    _names(b)
    if not (a["_tok"] & b["_tok"]):
        # No shared word: only very short or oddly spelled names could still match.
        x = a["_names"][0] if a["_names"] else ""
        y = b["_names"][0] if b["_names"] else ""
        if x and y and abs(len(x) - len(y)) <= 3 and x[:2] == y[:2]:
            return SequenceMatcher(None, x, y).ratio()
        return 0.0
    for x in a["_names"]:
        for y in b["_names"]:
            if x == y:
                return 1.0
            if len(x) >= 5 and len(y) >= 5 and (x in y or y in x):
                best = max(best, 0.9)
            else:
                best = max(best, SequenceMatcher(None, x, y).ratio())
    return best


def hall_match(a: dict, b: dict) -> float:
    x, y = a["_vk"], b["_vk"]
    if not x or not y:
        return 0.0
    if x == y or ((x in y or y in x) and min(len(x), len(y)) >= 4):
        return 1.0
    return SequenceMatcher(None, x, y).ratio()


def day_of(row: dict) -> date | None:
    try:
        return date.fromisoformat((row.get("date") or "")[:10])
    except ValueError:
        return None


def twin(a: dict, b: dict) -> str | None:
    """Why two rows are the same night, or None. Both need `_vk` and a date."""
    day_a, day_b = day_of(a), day_of(b)
    gap = abs((day_a - day_b).days)
    names, halls = name_match(a, b), hall_match(a, b)
    if gap == 0 and names >= SAME_NAME and halls >= SAME_HALL:
        return "same day, name and hall"
    if gap == 0 and names >= 0.93 and _names(a) and len(_names(a)[0]) >= 6:
        return "same day and name, hall worded differently"
    if gap == 1 and names >= 0.9 and halls >= SAME_HALL:
        first, second = (a, b) if day_a < day_b else (b, a)
        early, late = first.get("time") or "", second.get("time") or ""
        if "00:00" < late <= "06:30" or (late == "00:00" and early >= "22:00"):
            return "one day apart around midnight"
    return None


def flat_rows(entries: list) -> Iterator[dict]:
    """One row a night. A reader writes what a hall's nights share once, beside `nights`."""
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        hall = {key: value for key, value in entry.items() if key != "nights"}
        for night in entry.get("nights", [{}]):
            yield {**dict.fromkeys(ROW_KEYS), **hall, **night}


def load_parts(folder: Path) -> list[dict]:
    """Every row the search agents wrote, each marked with its part and number.

    A reader writes a file per hall, `<part>-<hall>.json`. The number names the
    hall too, so a file that comes late moves no other row's key: the owner's
    answers in `decisions.json` go by key.
    """

    def rank(path: Path) -> tuple[int, str]:
        part = path.stem.partition("-")[0]
        return ORDER.index(part) if part in ORDER else len(ORDER), path.stem

    rows = []
    for path in sorted(folder.glob("*.json"), key=rank):
        part, _, hall = path.stem.partition("-")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except ValueError as error:
            print("!! cannot read", path.stem, error)
            continue
        for n, row in enumerate(flat_rows(data)):
            row.update(origin=part, n=f"{hall}-{n}" if hall else n)
            artists = row["artists"]
            if not isinstance(artists, list):
                artists = [artists] if artists else []
            row["artists"] = [a for a in artists if isinstance(a, str) and a.strip()]
            rows.append(row)
    return rows


def pick_report(reports: list[dict], city: str) -> dict | None:
    """The city's newest sweep report still waiting for a decision."""
    waiting = [r for r in reports if r["city"] == city and r["status"] == "dry_run"]
    return max(waiting, key=lambda r: r["created_at"]) if waiting else None


def sweep_rows(report: dict | None, review: dict) -> list[dict]:
    """The report's new rows, each with a verdict.

    `review` maps "<first 8 of the report id>-<row number>" to the judge's
    answer. A row nobody judged counts as a doubt: a deep row that confirms it
    keeps it, otherwise the owner sees it.
    """
    rows = []
    for index, candidate in enumerate((report or {}).get("candidates") or []):
        if candidate.get("dedup_status") != "new":
            continue
        draft = candidate["draft"]
        row_id = f"{report['id'][:8]}-{index}"
        answer = review.get(row_id) or {
            "verdict": "doubt",
            "code": "unjudged",
            "reason": "",
        }
        if not (draft.get("name") and draft.get("venue")):
            # `merge_city` drops such a deep row too, and `review` needs a hall.
            answer = {"verdict": "out", "code": "no_real_hall", "reason": "no hall"}
        start = draft.get("start_at") or ""
        rows.append(
            {
                "origin": "sweep",
                "id": row_id,
                "index": index,
                "name": draft.get("name"),
                "artists": draft.get("artists") or [],
                "date": start[:10],
                "time": start[11:16] or None,
                "venue": draft.get("venue"),
                "town": draft.get("city") or report["city"],
                "sweep_verdict": JUDGE_WORDS.get(answer["verdict"], answer["verdict"]),
                "sweep_reason": answer.get("reason") or "",
                "sweep_code": answer.get("code") or "",
                "source_url": candidate.get("source_url"),
            }
        )
    return rows


def flags_of(row: dict, last_day: date) -> list[str]:
    flags = []
    text = f"{row.get('name') or ''} {row.get('genre') or ''} {row.get('note') or ''}"
    not_music = NOT_MUSIC.search(text)
    if not_music:
        flags.append(f"not music? ({not_music.group(0).lower()})")
    whole = row.get("kind") == "festival" or WHOLE.search(row.get("name") or "")
    if not row["artists"] and whole:
        flags.append("whole festival or cycle?")
    if plain(row["name"]) == plain(row["venue"]) or vkey(row["name"]) == vkey(
        row["venue"]
    ):
        flags.append("named after the hall")
    if not row.get("source_url"):
        flags.append("no source page")
    if row.get("note") and UNSURE.search(row["note"]):
        flags.append("searcher unsure")
    if day_of(row) > last_day:
        flags.append("after the window")
    if row.get("time") and not HOUR.fullmatch(row["time"]):
        flags.append("odd time")
        row["time"] = None
    if not row.get("town"):
        flags.append("no town")
    return flags


def merge_city(
    city: str,
    deep: list[dict],
    sweep: list[dict],
    graph: dict,
    first_day: date,
    last_day: date,
    hall_towns: Iterable[str] = (),
) -> dict:
    """Drop the twins and flag what is left. `city` is the name the sweep and the graph use.

    `hall_towns` are the towns the rules file puts a hall in. The graph holds
    that hall's nights there, whatever town the searchers wrote.
    """
    here = {plain(row.get("town") or "") for row in deep} | {plain(city)}
    here |= {plain(town) for town in hall_towns}
    base = [
        {
            "origin": "graph",
            "name": event["name"],
            "artists": [],
            "date": event["start_at"][:10],
            "time": event["start_at"][11:16],
            "venue": event["venue"],
            "town": event["city"],
        }
        for event in graph["events"]
        if plain(event["city"]) in here
    ]
    for row in sweep:
        # The newest waiting report may be weeks old, when this week's sweep failed.
        if not day_of(row) or day_of(row) < first_day:
            row.update(sweep_verdict="out", sweep_code="date", sweep_reason="past")
    base += [row for row in sweep if row["sweep_verdict"] != "out"]
    by_day = defaultdict(list)
    for row in base:
        row["_vk"] = vkey(row.get("venue"))
        if day_of(row):
            by_day[row["date"][:10]].append(row)
    kept, dropped = [], []
    for row in deep:
        row["_vk"] = vkey(row.get("venue"))
        day = day_of(row)
        if not day or not (
            first_day <= day <= last_day + timedelta(days=DAYS_PAST_WINDOW)
        ):
            dropped.append(dict(row, why="no date or outside the window"))
            continue
        if not (row.get("name") or "").strip() or not (row.get("venue") or "").strip():
            dropped.append(dict(row, why="no name or no hall"))
            continue
        hit = None
        for near in (day, day - timedelta(days=1), day + timedelta(days=1)):
            for other in by_day.get(near.isoformat(), []):
                why = twin(row, other)
                if why:
                    hit = (other, why)
                    break
            if hit:
                break
        if not hit:
            kept.append(row)
            by_day[row["date"][:10]].append(row)
            continue
        other, why = hit
        other.setdefault("also", []).append({k: row.get(k) for k in TWIN_KNOWS})
        dropped.append(
            dict(
                row, why=f"twin: {why} ({other['origin']})", twin_origin=other["origin"]
            )
        )
    for row in kept:
        row["flags"] = flags_of(row, last_day)
    for row in sweep + kept + dropped + base:
        for key in ("_vk", "_names", "_tok"):
            row.pop(key, None)
    return {"city": city, "sweep": sweep, "kept": kept, "dropped": dropped}


def summary(merged: dict, deep: list[dict]) -> str:
    kept, dropped, sweep = merged["kept"], merged["dropped"], merged["sweep"]
    parts = list(dict.fromkeys(row["origin"] for row in deep))
    per_part = {
        p: f"{sum(1 for r in kept if r['origin'] == p)}/{sum(1 for r in deep if r['origin'] == p)}"
        for p in parts
    }
    why = Counter(
        re.sub(r" \(.*", "", r["why"])
        + (
            f" vs {r['twin_origin']}"
            if r.get("twin_origin") in ("graph", "sweep")
            else ""
        )
        for r in dropped
    )
    return "\n".join(
        [
            f"== {merged['city']}: deep rows {len(deep)} | kept {len(kept)} | dropped {len(dropped)}",
            f"  by part (kept/all): {per_part}",
            f"  dropped: {why.most_common(8)}",
            f"  sweep rows: {dict(Counter(r['sweep_verdict'] for r in sweep))}"
            f" | confirmed by a deep row: {sum(1 for r in sweep if r.get('also'))}",
            f"  flags: {Counter(f.split(' (')[0] for r in kept for f in r['flags']).most_common()}",
            f"  towns: {Counter(r.get('town') for r in kept).most_common(12)}",
            f"  halls: {len({vkey(r['venue']) for r in kept})}"
            f" | months: {sorted(Counter(r['date'][:7] for r in kept).items())}",
        ]
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "work", type=Path, help="the week's work folder, e.g. data/deep/2026-12-24"
    )
    parser.add_argument(
        "city", help="a rules file's name without .json, e.g. barcelona"
    )
    parser.add_argument(
        "--from", dest="first", type=date.fromisoformat, default=date.today()
    )
    parser.add_argument("--to", dest="last", type=date.fromisoformat)
    args = parser.parse_args()
    last = args.last or args.first + timedelta(weeks=WEEKS_AHEAD)
    rules = load_rules(args.city)
    city = rules["city"]
    report = pick_report(read_json(args.work / "reports.json", []), city)
    sweep = sweep_rows(report, read_json(args.work / "sweep_review.json", {}))
    deep = load_parts(args.work / args.city / "parts")
    merged = merge_city(
        city,
        deep,
        sweep,
        read_json(args.work / "graph.json"),
        args.first,
        last,
        rules.get("hall_town", {}).values(),
    )
    merged["report_id"] = report["id"] if report else None
    out = args.work / args.city / "merged.json"
    # A town the agents do not search has the sweep's rows only, and no folder yet.
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(merged, ensure_ascii=False), encoding="utf-8")
    print("sweep report:", report["created_at"][:10] if report else "none waits")
    print(summary(merged, deep))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
