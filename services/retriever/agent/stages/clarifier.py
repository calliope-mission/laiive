"""Clarifier — one small model call for the names code could not settle.

The resolver reads every name in the ask against the graph in code (the
2026-10-14 rule, `resolver.py`). This runs only when that leaves a doubt: a
name the graph holds as both an act and a venue, a name it holds under
neither, a town it does not know and Nominatim does not either. It sees the
conversation, the search as read so far and the nearest names the graph
holds, and answers with the one field to set and a line for the reply
(owner, 2026-10-18, docs/plans/done/name-clarifier.md). A turn code already resolved
never pays for it.
"""

import json
from typing import Literal, Optional

from loguru import logger
from pydantic import BaseModel

from config import settings

from .classifier import Classification, Constraints
from .resolver import same_name
from ..utils.llm_utils import get_openai_client, sampling

CLARIFIER_PROMPT_VERSION = "v1"

CLARIFIER_SYSTEM_PROMPT = """You settle one name from a live music search that code could not place against the events database.

You get the conversation, the search as read so far, the name in doubt and the nearest names the database holds, each with its kind and its town. Decide what the user meant and return ONE JSON object:

{"kind": "venue" | "artist" | "city" | "free_text" | "unknown", "name": string, "note": string}

Rules:
- The field the name was filed under is a guess by a classifier that did not know the name. Read the sentence: a name after at / al / all' / au / chez / in / a is a place; a name before or after plays / play next / live / gigs / by / suonano / toca / joue / concert de is an act. "when does Forge play next?" is the act Forge even when a venue has that name too.
- Pick a database name only when it is clearly the same name: a typo, a missing or different article, a shorter or longer form of it. Different words are a different name, however close they look: "Velluto Nero" is not "Vetro Nero".
- "venue", "artist", "city": `name` is the database spelling, copied exactly.
- "free_text": the name is a festival or an event series ("Club to Club", "C2C", "Primavera Sound") rather than a venue, an act or a town; `name` is the name as the user wrote it.
- "unknown": the database holds nothing like it; `name` is the name as the user wrote it. Never guess.
- `note`: one short line for the reply, in English, saying how the name was read ("read 'Molotov club' as Le Molotov"); empty for "unknown".
JSON only. No prose."""

# One model call per doubt, and a message can hold any number of odd names
# (docs/plans/done/chat-and-voice-limits.md, step 5). Past it a name stays as typed,
# with the resolver's note. In production a turn has needed one at most.
MAX_CALLS = 3

KINDS = ("venue", "artist", "city", "free_text")


class Decision(BaseModel):
    kind: Literal["venue", "artist", "city", "free_text", "unknown"]
    name: Optional[str] = None
    note: Optional[str] = None


class Clarifier:
    def __init__(self, client=None):
        self.client = client or get_openai_client(settings.classifier_model)

    def clarify(
        self,
        user_message: str,
        history: list[dict] | None,
        c: Classification,
        notes: list[str],
    ) -> list[str]:
        """Settle every doubt the resolver left, in place; return the notes as
        they stand after: a settled doubt's "no venue called X" note goes and
        the line saying how the name was read takes its place."""
        notes = list(notes)
        calls = 0
        for q in c.sub_queries:
            for doubt in q.doubts:
                if calls == MAX_CALLS:
                    logger.warning(f"Clarifier cap: {doubt['asked']!r} stays as typed")
                    continue
                calls += 1
                try:
                    decision = self._ask(user_message, history, q, doubt)
                except Exception as e:  # noqa: BLE001 - a doubt never fails the turn
                    logger.warning(f"Clarifier skipped {doubt['asked']!r}: {e}")
                    continue
                note = apply(q, doubt, decision)
                if note:
                    if doubt.get("note") in notes:
                        notes.remove(doubt["note"])
                    notes.append(note)
            q.doubts = []
        return notes

    def _ask(
        self, user_message: str, history: list[dict] | None, q: Constraints, doubt: dict
    ) -> Decision:
        search = q.model_dump(
            mode="json",
            exclude_none=True,
            exclude_defaults=True,
            exclude={"query_text", "doubts"},
        )
        context = (
            f"The search as read so far: {json.dumps(search, ensure_ascii=False)}\n"
            f"The name in doubt: {doubt['asked']!r}, filed as the {doubt['field']}.\n"
            "Nearest names in the database: "
            f"{json.dumps(doubt['candidates'], ensure_ascii=False) if doubt['candidates'] else 'none'}"
        )
        messages = [{"role": "system", "content": CLARIFIER_SYSTEM_PROMPT}]
        messages.extend(history or [])
        messages.append({"role": "user", "content": user_message})
        messages.append({"role": "system", "content": context})
        response = self.client.chat.completions.create(
            model=settings.classifier_model,
            messages=messages,
            **sampling(
                settings.classifier_reasoning, settings.llm_temperature_classifier
            ),
            response_format={"type": "json_object"},
        )
        return Decision.model_validate_json(response.choices[0].message.content)


def apply(q: Constraints, doubt: dict, decision: Decision) -> str | None:
    """Set the field the decision names; the note for the reply, or None when
    the doubt stays one. A database name the model did not copy from the
    candidates is an invention, and one that is a different name from the
    typed one (resolver.same_name) a guess: both count as unknown."""
    name = (decision.name or "").strip()
    if decision.kind == "unknown" or not name:
        return None
    if decision.kind != "free_text" and (
        name
        not in {c["name"] for c in doubt["candidates"] if c["kind"] == decision.kind}
        or not same_name(doubt["asked"], name)
    ):
        return None
    filed = doubt["field"]
    if decision.kind == filed and name == getattr(q, filed):
        return None
    if filed in KINDS and filed != decision.kind:
        setattr(q, filed, None)
    setattr(q, decision.kind, name)
    q.free_text_is_name = q.free_text_is_name or decision.kind == "free_text"
    read = (decision.note or "").strip().rstrip(".")
    if not read:
        read = f"read {doubt['asked']!r} as the {decision.kind} {name!r}"
    return f"{read}; confirm it in passing"
