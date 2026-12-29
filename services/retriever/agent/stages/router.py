"""Router — maps each atomic sub-query to an execution strategy (02-arch §3).

Pure code, no LLM call: the classifier already produced the resolved
constraint state; routing is a deterministic decision over it.
"""

from dataclasses import dataclass
from enum import StrEnum

from .classifier import Classification, Constraints


class PlanKind(StrEnum):
    TEMPLATE = "template"  # parameterized Cypher for the common shapes
    NEARBY = "nearby"  # point.distance with progressive radius
    VECTOR = "vector"  # only the events whose text is close to the words


@dataclass(frozen=True)
class ExecutionPlan:
    kind: PlanKind
    constraints: Constraints


def route(classification: Classification, has_location: bool) -> list[ExecutionPlan]:
    """One plan per sub-query. Empty for smalltalk/out_of_scope/ambiguous."""
    if classification.query_type in ("smalltalk", "out_of_scope"):
        return []
    if classification.moment == "ambiguous" and not classification.sub_queries:
        return []

    plans: list[ExecutionPlan] = []
    for c in classification.sub_queries:
        if c.near_me:
            # Without a location this sub-query cannot run — the classifier
            # marks such turns ambiguous and asks for a place instead.
            if has_location:
                plans.append(ExecutionPlan(PlanKind.NEARBY, c))
        elif c.free_text and (c.free_text_is_name or _only_a_vibe(c, has_location)):
            plans.append(ExecutionPlan(PlanKind.VECTOR, c))
        elif _implicitly_nearby(c, has_location):
            plans.append(ExecutionPlan(PlanKind.NEARBY, c))
        elif not c.is_empty():
            plans.append(ExecutionPlan(PlanKind.TEMPLATE, c))
    return plans


def _only_a_vibe(c: Constraints, has_location: bool) -> bool:
    """Nothing but a vibe to search by, and no position to search around.

    Beside anything else a vibe only sorts what the other words find
    (Executor.execute): as a search of its own it found nothing for 12 of 16
    asks that had 6 to 50 events (docs/plans/done/retrieval-accuracy.md, step 4a).
    """
    if has_location:
        return False
    return c.model_copy(update={"free_text": None}).is_empty()


def _implicitly_nearby(c: Constraints, has_location: bool) -> bool:
    """A shared location is a filter when nothing else says where.

    "techno on friday" with a location and no place named used to fall to
    TEMPLATE, which has no city predicate — the answer mixed in every city in
    the graph. It is not a filter when the ask names *what* rather than where:
    "when does Klangfeld play?" must not be silently cut to a 25 km circle.
    """
    if not has_location:
        return False
    if c.city or c.country_code or c.artist or c.venue or c.group:
        return False
    return not c.is_empty()
