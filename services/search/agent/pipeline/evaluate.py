"""Stage 5: the evaluation, from the owner's own decisions.

Everything here is read off review_items and discovery_runs in a window:
no model, no new label. Precision is what the owner approved of what they
decided; recall is what the pipeline found of what the owner says was on
(the approved items plus the missed ones they added); field accuracy is how
often a read field was kept as read; the duplicate rate is what the dedup
rings caught; the cost is every provider dollar in the window over the
accepted events. The weekly mode adds the worst source, the worst field,
the reject reasons and plain-rule suggestions: the improvement summary.
One discovery_runs row (stage eval) keeps each evaluation's numbers.
"""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime, timedelta
from typing import Any

from agent.pipeline import runs, store

FIELDS = (
    "name",
    "artists",
    "start_at",
    "venue",
    "address",
    "city",
    "price_min",
    "genre",
)
# Decided items a source needs before its precision is worth a verdict.
MIN_DECIDED = 3
# The owner's targets (plan, GATE 2): recall 0.8 in month one, 0.9 from month three.
RECALL_TARGET = 0.8


def _rate(part: int, whole: int) -> float | None:
    return round(part / whole, 3) if whole else None


def _items(city: str, since: datetime, until: datetime) -> list[dict]:
    return store.get(
        "review_items",
        {
            "city_profile": f"eq.{city}",
            "created_at": f"gte.{since.isoformat()}",
            "select": "id,source_id,status,draft,decisions,reject_reason,confidence,created_at,dedup",
            "order": "created_at.desc",
            "limit": "5000",
        },
    )


def _runs(city: str, since: datetime, until: datetime) -> list[dict]:
    return store.get(
        "discovery_runs",
        {
            "city_profile": f"eq.{city}",
            "started_at": f"gte.{since.isoformat()}",
            "select": "provider,kind,stage,status,units,usd,results,candidates,duplicates,started_at",
            "order": "started_at.desc",
            "limit": "5000",
        },
    )


def field_accuracy(items: list[dict]) -> dict[str, dict[str, Any]]:
    """Per field, over the approved items: kept as read / (kept + changed)."""
    out: dict[str, dict[str, Any]] = {}
    for field in FIELDS:
        kept = changed = 0
        for item in items:
            if item.get("status") != "approved":
                continue
            draft = item.get("draft") or {}
            decision = (item.get("decisions") or {}).get(field) or {}
            if field not in draft and decision.get("verdict") != "changed":
                continue
            if decision.get("verdict") == "changed":
                changed += 1
            else:
                kept += 1
        out[field] = {
            "kept": kept,
            "changed": changed,
            "accuracy": _rate(kept, kept + changed),
        }
    return out


def per_source(items: list[dict]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for item in items:
        source = item.get("source_id") or "manual"
        row = out.setdefault(
            source,
            {
                "items": 0,
                "approved": 0,
                "rejected": 0,
                "duplicate": 0,
                "pending": 0,
                "missed": 0,
                "changed_fields": 0,
            },
        )
        row["items"] += 1
        status = item.get("status") or "pending"
        if status in row:
            row[status] += 1
        if status == "approved":
            row["changed_fields"] += sum(
                1
                for d in (item.get("decisions") or {}).values()
                if isinstance(d, dict) and d.get("verdict") == "changed"
            )
    for row in out.values():
        row["precision"] = _rate(row["approved"], row["approved"] + row["rejected"])
    return out


def metrics(items: list[dict], run_rows: list[dict]) -> dict[str, Any]:
    by_status = Counter(i.get("status") or "pending" for i in items)
    approved = by_status.get("approved", 0)
    rejected = by_status.get("rejected", 0)
    duplicate = by_status.get("duplicate", 0)
    missed = by_status.get("missed", 0)
    pending = by_status.get("pending", 0)
    found = approved + rejected + duplicate + pending
    usd_by_provider: dict[str, float] = {}
    units_by_provider: dict[str, float] = {}
    for run in run_rows:
        if run.get("provider") == "code":
            continue
        usd_by_provider[run["provider"]] = round(
            usd_by_provider.get(run["provider"], 0.0) + float(run.get("usd") or 0), 4
        )
        units_by_provider[run["provider"]] = round(
            units_by_provider.get(run["provider"], 0.0) + float(run.get("units") or 0),
            2,
        )
    usd = round(sum(usd_by_provider.values()), 4)
    return {
        "items": {
            "found": found,
            "approved": approved,
            "rejected": rejected,
            "duplicate": duplicate,
            "pending": pending,
            "missed": missed,
        },
        "precision": _rate(approved, approved + rejected),
        "recall": _rate(approved, approved + missed),
        "recall_target": RECALL_TARGET,
        "duplicate_rate": _rate(duplicate, found),
        "fields": field_accuracy(items),
        "sources": per_source(items),
        "cost": {
            "usd": usd,
            "usd_by_provider": usd_by_provider,
            "units_by_provider": units_by_provider,
            "per_accepted_event": round(usd / approved, 4) if approved else None,
            "runs": len([r for r in run_rows if r.get("provider") != "code"]),
            "budget_stops": len(
                [r for r in run_rows if r.get("status") == "budget_stop"]
            ),
        },
        "reject_reasons": dict(
            Counter(
                i.get("reject_reason") for i in items if i.get("status") == "rejected"
            )
        ),
    }


def suggestions(m: dict[str, Any]) -> list[str]:
    """Plain rules over the numbers: where the next fix belongs."""
    out: list[str] = []
    worst_source = min(
        (
            (s, row)
            for s, row in m["sources"].items()
            if row["precision"] is not None
            and row["approved"] + row["rejected"] >= MIN_DECIDED
        ),
        key=lambda pair: pair[1]["precision"],
        default=None,
    )
    if worst_source and worst_source[1]["precision"] < 0.5:
        out.append(
            f"source {worst_source[0]}: {worst_source[1]['approved']} approved of "
            f"{worst_source[1]['approved'] + worst_source[1]['rejected']} decided; "
            "set it silent or dropped in Sources, or narrow its channel"
        )
    worst_field = min(
        (
            (f, row)
            for f, row in m["fields"].items()
            if row["accuracy"] is not None
            and row["kept"] + row["changed"] >= MIN_DECIDED
        ),
        key=lambda pair: pair[1]["accuracy"],
        default=None,
    )
    if worst_field and worst_field[1]["accuracy"] < 0.8:
        where = {
            "start_at": "agent/pipeline/extract.py (caption prompt, the date merge)",
            "venue": "agent/pipeline/extract.py (the venue merge, the location tag)",
            "city": "agent/cities (the comuni list) and extract.py",
            "artists": "laiive_shared/flyer.py (the lineup read) and the caption prompt",
        }.get(worst_field[0], "agent/pipeline/extract.py")
        out.append(
            f"field {worst_field[0]}: changed on {worst_field[1]['changed']} of "
            f"{worst_field[1]['kept'] + worst_field[1]['changed']} approved items; look at {where}"
        )
    if m["duplicate_rate"] is not None and m["duplicate_rate"] > 0.3:
        out.append(
            f"duplicates: {m['items']['duplicate']} of {m['items']['found']} items were already in the "
            "graph; the sources overlap with the weekly sweep, or the same night is posted by venue and act"
        )
    if m["recall"] is not None and m["recall"] < m["recall_target"]:
        out.append(
            f"recall {m['recall']:.0%} is under the {m['recall_target']:.0%} target: "
            f"{m['items']['missed']} missed; run make discover MODE=review, or add the missed events' sources"
        )
    reasons = m["reject_reasons"]
    if reasons:
        reason, count = max(reasons.items(), key=lambda pair: pair[1])
        if count >= MIN_DECIDED:
            out.append(
                f"top reject reason {reason} ({count}): a rule in extract.py could catch it before review"
            )
    if m["cost"]["budget_stops"]:
        out.append(
            f"{m['cost']['budget_stops']} run(s) ended on a budget stop: raise SEARCH_BUDGETS or run less"
        )
    if m["items"]["pending"] > 50:
        out.append(
            f"{m['items']['pending']} items wait for review: the queue is the bottleneck, not the pipeline"
        )
    return out


def render(
    m: dict[str, Any], *, city: str, since: datetime, until: datetime, week: bool
) -> list[str]:
    """The table the make target prints."""
    pct = lambda v: "—" if v is None else f"{v:.0%}"  # noqa: E731
    lines = [
        f"# {city}: {since.date().isoformat()} to {until.date().isoformat()}",
        "",
        f"items found {m['items']['found']}: approved {m['items']['approved']}, rejected "
        f"{m['items']['rejected']}, duplicate {m['items']['duplicate']}, pending {m['items']['pending']}; "
        f"missed {m['items']['missed']}",
        f"precision {pct(m['precision'])} · recall {pct(m['recall'])} (target {pct(m['recall_target'])}) · "
        f"duplicate rate {pct(m['duplicate_rate'])}",
        f"cost ${m['cost']['usd']:.2f} over {m['cost']['runs']} runs; per accepted event "
        + (
            "—"
            if m["cost"]["per_accepted_event"] is None
            else f"${m['cost']['per_accepted_event']:.3f}"
        ),
        "",
        "| field | kept | changed | accuracy |",
        "| --- | --- | --- | --- |",
    ]
    for field, row in m["fields"].items():
        lines.append(
            f"| {field} | {row['kept']} | {row['changed']} | {pct(row['accuracy'])} |"
        )
    lines += [
        "",
        "| source | items | approved | rejected | duplicate | pending | precision |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for source, row in sorted(m["sources"].items(), key=lambda pair: -pair[1]["items"]):
        lines.append(
            f"| {source} | {row['items']} | {row['approved']} | {row['rejected']} | {row['duplicate']} | "
            f"{row['pending']} | {pct(row['precision'])} |"
        )
    lines += ["", "| provider | units | usd |", "| --- | --- | --- |"]
    for provider, usd in sorted(m["cost"]["usd_by_provider"].items()):
        lines.append(
            f"| {provider} | {m['cost']['units_by_provider'].get(provider, 0):g} | ${usd:.3f} |"
        )
    if week:
        lines += ["", "## This week"]
        if m["reject_reasons"]:
            lines.append(
                "reject reasons: "
                + ", ".join(f"{k} {v}" for k, v in m["reject_reasons"].items())
            )
        lines += [f"- {s}" for s in m["suggestions"]] or ["- nothing stands out"]
    return lines


def evaluate(
    city: str,
    *,
    days: int = 7,
    since: datetime | None = None,
    until: datetime | None = None,
    week: bool = False,
    record: bool = True,
) -> dict[str, Any]:
    """The metrics for one city over a window, recorded as an eval run."""
    until = until or datetime.now(UTC)
    since = since or (until - timedelta(days=days))
    m = metrics(_items(city, since, until), _runs(city, since, until))
    m["suggestions"] = suggestions(m)
    m["month"] = runs.month_summary(city)
    m["window"] = {"since": since.isoformat(), "until": until.isoformat(), "week": week}
    m["lines"] = render(m, city=city, since=since, until=until, week=week)
    if record:
        row = store.insert(
            "discovery_runs",
            {
                "city_profile": city,
                "stage": "eval",
                "kind": "eval",
                "provider": "code",
                "request": m["window"],
                "result": {k: v for k, v in m.items() if k not in ("lines", "month")},
                "status": "done",
                "results": m["items"]["found"],
                "candidates": m["items"]["approved"],
                "duplicates": m["items"]["duplicate"],
                "finished_at": datetime.now(UTC).isoformat(),
            },
        )
        m["run_id"] = row.get("id")
    return m
