"""The vector leg, on frozen vectors.

Same frozen graph as `test_retrieval_cases.py`, and still no OpenAI key: both
the event vectors and each case's question vector were computed once by
`agent/scripts/evals/freeze_embeddings.py` and checked in. That is what makes a recall number
here reproducible — embedding live would make the same case score differently
on different days, and a moving number is not a measurement.

Scored as recall@k, not as an exact set: the leg ranks by cosine similarity,
so "the right event is in the top five" is the question, except for the case
where the right answer is *nothing* and the similarity threshold is what has to
deliver it.

A case with a `crowd` also adds 25 events nearer to the question than anything
in the fixture, all of them out of the ask (over, or in another city). Thirty
events cannot show what thousands do: the live graph lost the right answer
behind such a crowd (docs/plans/done/retrieval-accuracy.md).
"""

import json

import pytest

from agent.stages.classifier import Constraints
from agent.stages.executor import Executor
from agent.stages.router import ExecutionPlan, PlanKind
from config import settings
from tests.support.graph_fixture import (
    DATASET,
    TEST_DATABASE,
    _FrozenGeocoder,
    frozen_embeddings,
    text_key,
)

CASES = json.loads((DATASET / "vector_cases.json").read_text(encoding="utf-8"))[
    "test_cases"
]

pytestmark = pytest.mark.graph


@pytest.fixture(scope="module")
def vector_executor(frozen_graph):
    client, _ = frozen_graph
    embed = frozen_embeddings()
    if embed is None:
        pytest.skip(
            "no frozen embeddings — run `python -m agent.scripts.evals.freeze_embeddings`"
        )

    def embed_one(text: str) -> list[float]:
        return embed([text])[0]

    return Executor(client, embed_fn=embed_one, geocoder=_FrozenGeocoder())


def test_the_vector_key_ignores_the_date():
    """The bug this guards, found the day after the fixture was written: the
    composite text carries the event's date, fixture dates move with `now`, so
    a key over the raw text expired overnight and took the whole tier down."""
    assert text_key("A gig at Druso. 2026-01-02. Rock.") == text_key(
        "A gig at Druso. 2027-11-30. Rock."
    )


def test_every_question_has_a_frozen_vector():
    """Deterministic, and the failure worth catching early: a case whose text
    was edited without re-running the freeze script would otherwise fail deep
    inside the executor with a KeyError."""
    vectors = json.loads((DATASET / "embeddings.json").read_text(encoding="utf-8"))
    for case in CASES:
        assert text_key(case["free_text"]) in vectors["vectors"], case["id"]
    assert vectors["model"] == settings.embeddings_model


CROWD = 25


@pytest.fixture
def crowd(request, frozen_graph):
    """The case's crowd, removed again: the graph is shared by the session."""
    case = request.getfixturevalue("case")
    if "crowd" not in case:
        yield
        return
    client, _ = frozen_graph
    uids = [f"crowd-{i}" for i in range(CROWD)]
    with client._driver.session(database=TEST_DATABASE) as session:
        try:
            made = session.run(
                "MATCH (v:Venue)-[:LOCATED_IN]->(:City {name: $city})\n"
                "WITH v LIMIT 1 UNWIND $uids AS uid\n"
                "CREATE (e:Event {uid: uid, name: uid, name_norm: uid,\n"
                "  status: 'scheduled', source: 'seed', embedding: $embedding,\n"
                "  start_at: datetime() + duration({days: $in_days})})\n"
                "CREATE (e)-[:HOSTED_AT]->(v) RETURN count(e) AS n",
                uids=uids,
                embedding=frozen_embeddings()([case["free_text"]])[0],
                **case["crowd"],
            ).single()["n"]
            assert made == CROWD
            session.run("CALL db.awaitIndexes(30)").consume()
            yield
        finally:
            session.run(
                "MATCH (e:Event) WHERE e.uid IN $uids DETACH DELETE e", uids=uids
            ).consume()


@pytest.mark.parametrize(
    "plan, first, count",
    [
        # Beside a city or a position the vibe only sorts: the best fit is on
        # top and every other night that matches is still there.
        ((PlanKind.TEMPLATE, {"city": "Madrid"}), "mad-jazz-1", 8),
        ((PlanKind.NEARBY, {"near_me": True}), "mad-jazz-1", 8),
        ((PlanKind.TEMPLATE, {"city": "Madrid", "genre": "rock"}), None, 2),
    ],
)
def test_a_vibe_sorts_and_drops_nothing(
    vector_executor, frozen_graph, plan, first, count
):
    _, uids = frozen_graph
    kind, asked = plan
    here = {"latitude": 40.4145, "longitude": -3.7003}  # Café Central
    text = "candle-lit jazz piano, quiet enough to talk over"
    plain = vector_executor.execute(ExecutionPlan(kind, Constraints(**asked)), here)
    by_vibe = vector_executor.execute(
        ExecutionPlan(kind, Constraints(free_text=text, **asked)), here
    )
    assert not by_vibe.error, by_vibe.error
    assert {c.uid for c in by_vibe.cards} == {c.uid for c in plain.cards}
    assert len(by_vibe.cards) == count
    if first:
        assert by_vibe.cards[0].uid == uids[first]


@pytest.fixture
def untyped_apolo_2(frozen_graph):
    """Sala Apolo 2 with no kind on file, as three in four live venues are; put
    back after, since the graph is shared by the session."""
    client, _ = frozen_graph
    put = "MATCH (v:Venue {name: 'Sala Apolo 2'}) SET v.venue_type = $kind RETURN v"
    with client._driver.session(database=TEST_DATABASE) as session:
        assert session.run(put, kind=None).single()
        try:
            yield
        finally:
            session.run(put, kind="club").consume()


def test_a_name_that_is_part_of_another_comes_last(frozen_graph):
    """ "ABBA in London" began with Shabba (live, 2026-12-29). Here "al" is a word
    of some titles ("Jazz al Druso") and a part of DJ Spalenga and DJ Calanque."""
    client, _ = frozen_graph
    plan = ExecutionPlan(PlanKind.TEMPLATE, Constraints(artist="al"))
    names = [card.name for card in Executor(client, embed_fn=None).execute(plan).cards]
    said = [" al " in f" {name.lower()} " for name in names]
    assert True in said and False in said, names
    assert said == sorted(said, reverse=True), names


def test_a_venue_with_no_kind_is_in_after_the_known_ones(
    vector_executor, frozen_graph, untyped_apolo_2
):
    _, uids = frozen_graph
    hint_of = {uid: hint for hint, uid in uids.items()}

    def ask(**fields):
        plan = ExecutionPlan(PlanKind.TEMPLATE, Constraints(city="Barcelona", **fields))
        outcome = vector_executor.execute(plan)
        assert not outcome.error, outcome.error
        return [hint_of[c.uid] for c in outcome.cards], outcome.note or ""

    clubs, note = ask(venue_type="club")
    # The known clubs by date, then the club night before the folk one.
    assert clubs[-2:] == ["bcn-techno-1", "bcn-acoustic-1"], clubs
    assert set(clubs) == set(ask()[0])
    assert "at a venue filed as a club and come first" in note
    # An arena is never a guess, and a bar is never a known club.
    assert ask(venue_type="arena")[0] == []
    assert set(ask(venue_type="bar")[0]) == {"bcn-techno-1", "bcn-acoustic-1"}


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_vector_recall_case(case, vector_executor, frozen_graph, crowd):
    _, uids = frozen_graph
    hint_of = {uid: hint for hint, uid in uids.items()}

    outcome = vector_executor.execute(
        ExecutionPlan(
            PlanKind.VECTOR,
            Constraints(free_text=case["free_text"], **case.get("constraints", {})),
        )
    )
    assert not outcome.error, outcome.error

    ranked = [hint_of.get(card.uid, card.uid) for card in outcome.cards]
    top_k = ranked[: case["k"]]
    assert not [hint for hint in ranked if hint.startswith("crowd-")], ranked

    if case["expect"]:
        hits = len(set(case["expect"]) & set(top_k))
        recall = hits / len(case["expect"])
        assert recall >= case["min_recall"], (
            f"{case['id']} ({case['why']}): recall@{case['k']} = {recall:.2f} "
            f"< {case['min_recall']}\n  wanted: {case['expect']}\n  got: {top_k}"
        )
    else:
        assert ranked == [], (
            f"{case['id']} ({case['why']}): expected nothing above the "
            f"{settings.vector_score_threshold} threshold, got {ranked}"
        )

    for hint in case.get("forbidden", []):
        assert hint not in ranked, f"{case['id']}: returned {hint}"
