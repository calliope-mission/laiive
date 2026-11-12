"""The run registry and the budget guard, in one place.

Every provider call happens inside a `Run`: one `discovery_runs` row per run,
opened before the first call and closed with what it cost and what it found.
The guard is the same object: `charge()` refuses a call that would take a
provider over its run cap or its month cap, and the run ends `budget_stop`.

Month usage is the larger of what this table has recorded this month and what
the provider's own counter says, because the two disagree (Phase 1: Apify
charged $0.18 while the run's events read $0), and the provider's is the one
the invoice follows. The counter is read once at the start of the run; the
local sum covers the calls between two reads.
"""

from __future__ import annotations

from datetime import UTC, datetime
from types import TracebackType
from typing import Any

from loguru import logger

from agent.pipeline import store
from config import settings

TABLE = "discovery_runs"

# Per provider, per run and per month. Units are what the provider bills in:
# searches (SerpApi), credits (Tavily), dollars (Apify, Anthropic, OpenAI,
# recorded as usd as well). SEARCH_BUDGETS in the env overrides any key.
BUDGETS: dict[str, dict[str, Any]] = {
    "serpapi": {"run": 60, "month": 200},
    # Owner, 2026-11-12: the account had spent 737 of its 2,200 credits; the
    # pipeline's share rose from 600 so the last 22 bars could be profiled.
    "tavily": {"run": 60, "month": 1000},
    # Owner, 2026-11-10 (plan review): the month caps follow the registry at 152
    # Instagram sources (~2,270 posts a month); the Apify month cap is set in the
    # owner's .env (SEARCH_BUDGETS), the run cap here is a collect of ~4 days.
    "apify": {"run": 2.0, "month": 4.5},
    # Owner, 2026-11-12: every collect reads every caption and every flyer it
    # needs (flyers still only when `needed`); the month caps are the limit.
    # The first full collect needed 250 flyers and ~600 captions.
    "anthropic": {"run": 250, "month": 15.0, "unit": "images", "money": "usd"},
    "openai": {"run": 1000, "month": 2.0, "unit": "calls", "money": "usd"},
}


def budget(provider: str) -> dict[str, Any]:
    merged = dict(BUDGETS.get(provider, {}))
    merged.update(settings.budgets.get(provider, {}))
    return merged


class BudgetStop(RuntimeError):
    """The next call would cross a cap; the run stops here."""


def month_start(now: datetime | None = None) -> str:
    now = now or datetime.now(UTC)
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0).isoformat()


def month_usage(provider: str) -> tuple[float, float]:
    """(units, usd) this table recorded for a provider since the 1st."""
    rows = store.get(
        TABLE,
        {
            "provider": f"eq.{provider}",
            "started_at": f"gte.{month_start()}",
            "select": "units,usd",
            "limit": "2000",
        },
    )
    return (
        sum(float(r.get("units") or 0) for r in rows),
        sum(float(r.get("usd") or 0) for r in rows),
    )


class Run:
    """One registry row, and the guard for the calls made under it.

        with Run("bergamo", "discover", "venue_discovery", "serpapi", request) as run:
            run.charge(1)          # before each call; raises BudgetStop at the cap
            run.found(results=20)  # counters land on the row at exit

    `counter` is the provider's own month-to-date reading at the start, in the
    same units as the budget, or None when the provider has no such endpoint.
    """

    def __init__(
        self,
        city_profile: str,
        stage: str,
        kind: str,
        provider: str,
        request: dict | None = None,
        *,
        counter: float | None = None,
        counter_usd: float | None = None,
    ) -> None:
        self.city_profile = city_profile
        self.stage = stage
        self.kind = kind
        self.provider = provider
        self.request = request or {}
        self.counter = counter
        self.counter_usd = counter_usd
        self.id: str | None = None
        self.units = 0.0
        self.usd = 0.0
        self.counts: dict[str, int] = {
            "results": 0,
            "new_sources": 0,
            "candidates": 0,
            "duplicates": 0,
        }
        self.result: dict[str, Any] = {}
        self.status = "running"
        self.error: str | None = None
        self._month_units = 0.0
        self._month_usd = 0.0

    # ── lifecycle ────────────────────────────────────────────────────────────

    def __enter__(self) -> Run:
        local_units, local_usd = month_usage(self.provider)
        self._month_units = max(local_units, self.counter or 0.0)
        self._month_usd = max(local_usd, self.counter_usd or 0.0)
        row = store.insert(
            TABLE,
            {
                "city_profile": self.city_profile,
                "stage": self.stage,
                "kind": self.kind,
                "provider": self.provider,
                "request": self.request,
                "status": "running",
            },
        )
        self.id = row["id"]
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> bool:
        if exc is None:
            if self.status == "running":  # a noted stop keeps its status
                self.status = "done"
        elif isinstance(exc, BudgetStop):
            self.status = "budget_stop"
            self.error = str(exc)
        else:
            self.status = "failed"
            self.error = str(exc)[:2000]
        self.close()
        # A budget stop is the run's normal end, not an error to propagate.
        return isinstance(exc, BudgetStop)

    def close(self) -> None:
        if self.id is None:
            return
        patch = {
            "status": self.status,
            "units": self.units,
            "usd": self.usd,
            "month_units_after": self._month_units + self.units,
            "month_usd_after": self._month_usd + self.usd,
            "result": self.result,
            "error": self.error,
            "finished_at": datetime.now(UTC).isoformat(),
            **self.counts,
        }
        try:
            store.patch(TABLE, {"id": f"eq.{self.id}"}, patch)
        except store.StoreError as e:
            logger.error(f"run {self.id} finished but could not be recorded: {e}")
        logger.info(self.line())

    # ── the guard ────────────────────────────────────────────────────────────

    def charge(self, units: float = 1.0, usd: float = 0.0) -> None:
        """Account for a call about to be made; raise BudgetStop at a cap.

        The amount is checked against both caps before it is spent, so the
        call that would cross the line is the one that is not made. Money
        providers (Apify, Anthropic) are capped on usd, the others on units.
        """
        caps = budget(self.provider)
        money = caps.get("money") == "usd" or self.provider == "apify"
        run_after = (
            (self.usd + usd) if self.provider == "apify" else (self.units + units)
        )
        month_after = (
            self._month_usd + self.usd + usd
            if money
            else self._month_units + self.units + units
        )
        run_cap = caps.get("run")
        month_cap = caps.get("month")
        if run_cap is not None and run_after > run_cap:
            raise BudgetStop(
                f"{self.provider}: this run would reach {run_after:g} of its cap {run_cap:g}"
            )
        if month_cap is not None and month_after > month_cap:
            raise BudgetStop(
                f"{self.provider}: the month would reach {month_after:g} of its cap {month_cap:g}"
            )
        self.units += units
        self.usd += usd

    def try_charge(self, units: float = 1.0, usd: float = 0.0) -> bool:
        """charge() for a stage that uses several providers at once: False at
        the cap, with the stop noted on the run, instead of an exception that
        would end the other providers' work too."""
        try:
            self.charge(units, usd)
        except BudgetStop as e:
            self.note_stop(e)
            return False
        return True

    def note_stop(self, exc: BudgetStop) -> None:
        if self.status == "running":
            self.status = "budget_stop"
            self.error = str(exc)
            logger.warning(f"budget stop: {exc}")

    @property
    def stopped(self) -> bool:
        return self.status == "budget_stop"

    def spend(self, units: float = 0.0, usd: float = 0.0) -> None:
        """Record what a call turned out to cost after the fact (a model's
        tokens, an actor's charged events), with no cap check."""
        self.units += units
        self.usd += usd

    def found(self, **counts: int) -> None:
        for key, value in counts.items():
            self.counts[key] = self.counts.get(key, 0) + int(value)

    def left(self) -> dict[str, float | None]:
        caps = budget(self.provider)
        money = caps.get("money") == "usd" or self.provider == "apify"
        used_month = (
            self._month_usd + self.usd if money else self._month_units + self.units
        )
        month_cap = caps.get("month")
        return {
            "run_units": self.units,
            "run_usd": self.usd,
            "month_used": used_month,
            "month_cap": month_cap,
            "month_left": (month_cap - used_month) if month_cap is not None else None,
        }

    def line(self) -> str:
        """The one line every run prints: used this run, this month, left."""
        left = self.left()
        unit = budget(self.provider).get(
            "unit", "usd" if self.provider == "apify" else "units"
        )
        month_left = left["month_left"]
        cap = f"{left['month_cap']:g}" if left["month_cap"] is not None else "no cap"
        remaining = f"{month_left:g}" if month_left is not None else "no cap"
        return (
            f"{self.provider} [{self.kind}] {self.status}: this run {self.units:g} {unit} "
            f"${self.usd:.3f}; this month {left['month_used']:g} of {cap}, "
            f"left {remaining}"
        )


def recent(city_profile: str | None, limit: int = 50) -> list[dict]:
    params = {"select": "*", "order": "started_at.desc", "limit": str(limit)}
    if city_profile:
        params["city_profile"] = f"eq.{city_profile}"
    return store.get(TABLE, params)


def get(run_id: str) -> dict | None:
    rows = store.get(TABLE, {"id": f"eq.{run_id}", "limit": "1"})
    return rows[0] if rows else None


# A stage as the API runs it is a job: one row the caller polls, kind "job",
# provider "code", with the stage's summary as its result when it ends. The
# provider calls under it are their own rows (their request names the job).
JOB_KIND = "job"
TERMINAL = ("done", "failed", "budget_stop")


def open_job(city_profile: str, stage: str, request: dict) -> str:
    row = store.insert(
        TABLE,
        {
            "city_profile": city_profile,
            "stage": stage,
            "kind": JOB_KIND,
            "provider": "code",
            "request": request,
            "status": "running",
        },
    )
    return str(row["id"])


def close_job(job_id: str, result: dict, error: str | None = None) -> None:
    patch: dict[str, Any] = {
        "status": "failed" if error else "done",
        "result": result,
        "error": error,
        "finished_at": datetime.now(UTC).isoformat(),
    }
    for key in ("results", "new_sources", "candidates", "duplicates"):
        if isinstance(result.get(key), int):
            patch[key] = result[key]
    try:
        store.patch(TABLE, {"id": f"eq.{job_id}"}, patch)
    except store.StoreError as e:
        logger.error(f"job {job_id} ended but could not be recorded: {e}")


def month_summary(city_profile: str | None = None) -> list[dict]:
    """Per provider this month: units, usd, the cap and what is left."""
    params = {
        "started_at": f"gte.{month_start()}",
        "select": "provider,units,usd,month_units_after,month_usd_after,started_at",
        "order": "started_at.desc",
        "limit": "2000",
    }
    if city_profile:
        params["city_profile"] = f"eq.{city_profile}"
    rows = store.get(TABLE, params)
    out = []
    for provider in sorted({r["provider"] for r in rows} | set(BUDGETS)):
        mine = [r for r in rows if r["provider"] == provider]
        caps = budget(provider)
        money = caps.get("money") == "usd" or provider == "apify"
        units = sum(float(r.get("units") or 0) for r in mine)
        usd = sum(float(r.get("usd") or 0) for r in mine)
        latest = mine[0] if mine else {}
        after = latest.get("month_usd_after" if money else "month_units_after")
        used = max(usd if money else units, float(after or 0))
        cap = caps.get("month")
        out.append(
            {
                "provider": provider,
                "runs": len(mine),
                "units": units,
                "usd": usd,
                "month_used": used,
                "month_cap": cap,
                "month_left": (cap - used) if cap is not None else None,
                "unit": caps.get("unit", "usd" if money else "units"),
            }
        )
    return out
