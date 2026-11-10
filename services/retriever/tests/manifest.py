"""What a `make evals` run measured, written down by code: the manifest of its
row in Supabase `experiment_runs` (X2 of docs/plans/evals-and-monitoring.md).

Same `setup_hash`, same arm: the same commit, prompts, models, datasets and
retrieval settings. A prompt or a dataset carries a version and a hash both:
the version says a reviewed change happened, the hash catches an edit nobody
bumped. Code has no hand version; the git sha is its version. Never the whole
`settings`: it holds keys.

`build` takes plain values, so the backfill (X3) can feed it what
`git show <sha>:<path>` gives.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

RETRIEVER = Path(__file__).resolve().parents[1]
DATASETS = RETRIEVER / "evals" / "datasets"
# What a suite reads off a case file: its cases, and the cards the composer
# cases answer from. Notes, descriptions and dates are prose, left out.
LABELS = ("test_cases", "cards")
# The settings that move retrieval (owner, 2026-11-10).
RETRIEVAL = (
    "fetch_results_limit",
    "location_min_events",
    "vector_k",
    "vector_score_threshold",
    "location_radius_steps",
)


def digest(value) -> str:
    """sha256 of a JSON value, keys sorted: parsed data, so a CRLF checkout and
    `git show` hash alike."""
    text = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def dataset(data: dict) -> dict:
    """A case file is hashed on its labels; the fixture graph and its vectors on
    everything but their notes."""
    if "test_cases" in data:
        body = {key: data[key] for key in LABELS if key in data}
    else:
        body = {key: value for key, value in data.items() if key != "notes"}
    return {"version": data.get("version"), "sha256": digest(body)}


def build(
    *,
    git_sha: str | None,
    dirty: bool | None,
    roles: dict[str, dict],
    embeddings_model: str,
    datasets: dict[str, dict],
    retrieval: dict,
) -> dict:
    """`roles`: role -> {prompt_version, prompt, model, reasoning, temperature},
    the prompt as text; `datasets`: file under evals/datasets -> its JSON."""
    return {
        "git_sha": git_sha,
        "dirty": dirty,
        "roles": {
            name: {
                "prompt_version": role["prompt_version"],
                "prompt_sha256": hashlib.sha256(
                    role["prompt"].encode("utf-8")
                ).hexdigest(),
                "model": role["model"],
                "reasoning": role["reasoning"],
                "temperature": role["temperature"],
            }
            for name, role in sorted(roles.items())
        },
        "embeddings_model": embeddings_model,
        "datasets": {name: dataset(data) for name, data in sorted(datasets.items())},
        "retrieval": retrieval,
    }


def setup_hash(manifest: dict) -> str:
    return digest(manifest)


def dirty() -> bool | None:
    """Uncommitted edits to tracked files in the code an eval runs (retriever,
    shared). Untracked files do not count: the run files themselves are some."""
    try:
        out = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=no", "--"]
            + [str(RETRIEVER), str(RETRIEVER.parent / "shared")],
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        ).stdout
    except Exception:
        return None
    return bool(out.strip())


def current() -> dict:
    """The manifest of this tree and these settings, as the run will use them."""
    from laiive_shared import DETECTION_RULE
    from laiive_shared.llm import sampling

    from agent.clarifier import CLARIFIER_PROMPT_VERSION, CLARIFIER_SYSTEM_PROMPT
    from agent.classifier import CLASSIFIER_PROMPT_VERSION, CLASSIFIER_SYSTEM_PROMPT
    from agent.composer import COMPOSER_PROMPT_VERSION, COMPOSER_SYSTEM_PROMPT
    from agent.tools.query_builder import (
        QUERY_BUILDER_PROMPT,
        QUERY_BUILDER_PROMPT_VERSION,
    )
    from config import settings
    from tests.eval_runs import git_sha

    def role(version: str, prompt: str, model: str, effort: str, temperature: float):
        # What the client is sent: a reasoning model takes no temperature.
        sent = sampling(effort, temperature)
        return {
            "prompt_version": version,
            "prompt": prompt,
            "model": model,
            "reasoning": sent.get("reasoning_effort"),
            "temperature": sent.get("temperature"),
        }

    classifier = (settings.classifier_reasoning, settings.llm_temperature_classifier)
    roles = {
        # The classifier's prompt has the shared language rule pasted in.
        "classifier": role(
            CLASSIFIER_PROMPT_VERSION,
            CLASSIFIER_SYSTEM_PROMPT + DETECTION_RULE,
            settings.classifier_model,
            *classifier,
        ),
        "clarifier": role(
            CLARIFIER_PROMPT_VERSION,
            CLARIFIER_SYSTEM_PROMPT,
            settings.classifier_model,
            *classifier,
        ),
        # query_builder.py sends a literal 0.
        "query_builder": role(
            QUERY_BUILDER_PROMPT_VERSION,
            QUERY_BUILDER_PROMPT,
            settings.query_builder_model,
            settings.query_builder_reasoning,
            0.0,
        ),
        "composer": role(
            COMPOSER_PROMPT_VERSION,
            COMPOSER_SYSTEM_PROMPT,
            settings.composer_model,
            settings.composer_reasoning,
            settings.llm_temperature_composer,
        ),
    }
    return build(
        git_sha=git_sha(),
        dirty=dirty(),
        roles=roles,
        embeddings_model=settings.embeddings_model,
        datasets={
            path.relative_to(DATASETS).as_posix(): json.loads(
                path.read_text(encoding="utf-8")
            )
            for path in sorted(DATASETS.glob("*/*.json"))
        },
        retrieval={name: getattr(settings, name) for name in RETRIEVAL},
    )


def experiment(run_id: str, manifest: dict, label: str | None, partial: bool) -> dict:
    """The run's `experiment_runs` row. Its id is the run stamp, the key its
    spans and run file carry; it started at that stamp."""
    started = datetime.strptime(run_id, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    return {
        "id": run_id,
        "started_at": started.isoformat(),
        "kind": "eval",
        "label": label or None,
        "setup_hash": setup_hash(manifest),
        "manifest": manifest,
        "git_sha": manifest["git_sha"],
        "dirty": manifest["dirty"],
        "partial": partial,
        "backfilled": False,
    }
