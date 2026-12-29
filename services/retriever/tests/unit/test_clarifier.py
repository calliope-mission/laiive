"""The clarifier settles the names code left in doubt — the model is a Mock
here; the live cases are in test_clarifier_cases.py."""

import json
from unittest.mock import Mock

from agent.stages.clarifier import Clarifier, Decision, apply
from agent.stages.classifier import Classification, Constraints

BOTH = {
    "field": "venue",
    "asked": "Forge",
    "candidates": [
        {"kind": "venue", "name": "Forge", "city": "Bergamo"},
        {"kind": "artist", "name": "Forge"},
    ],
    "note": None,
}
NONE = {
    "field": "venue",
    "asked": "Molotov club",
    "candidates": [{"kind": "venue", "name": "Le Molotov", "city": "Marseille"}],
    "note": "no venue called 'Molotov club' is known in Marseille; say so",
}


def client(answer: dict) -> Mock:
    m = Mock()
    m.chat.completions.create.return_value = Mock(
        choices=[Mock(message=Mock(content=json.dumps(answer)))]
    )
    return m


def turn(doubt: dict, **fields) -> Classification:
    return Classification(
        query_type="event_search",
        moment="first_query",
        sub_queries=[Constraints(doubts=[doubt], **fields)],
    )


class TestApply:
    def test_a_candidate_of_another_kind_moves_the_name(self):
        q = Constraints(venue="Forge")
        note = apply(
            q, BOTH, Decision(kind="artist", name="Forge", note="read Forge as the act")
        )
        assert (q.venue, q.artist) == (None, "Forge")
        assert note == "read Forge as the act; confirm it in passing"

    def test_the_same_reading_changes_nothing(self):
        q = Constraints(venue="Forge")
        assert apply(q, BOTH, Decision(kind="venue", name="Forge")) is None
        assert q.venue == "Forge"

    def test_unknown_and_an_invented_name_change_nothing(self):
        q = Constraints(venue="Molotov club")
        assert apply(q, NONE, Decision(kind="unknown", name="Molotov club")) is None
        # Not one of the candidates: the model made it up.
        assert apply(q, NONE, Decision(kind="venue", name="Le Molotof")) is None
        assert q.venue == "Molotov club"

    def test_a_different_name_is_refused_and_a_shorter_form_is_not(self):
        """Live, 2026-10-19: the model took 'Vetro Nero' for 'Velluto Nero',
        the one candidate it was shown, three runs in three."""
        q = Constraints(artist="Velluto Nero")
        doubt = {
            "field": "artist",
            "asked": "Velluto Nero",
            "candidates": [{"kind": "artist", "name": "Vetro Nero"}],
            "note": "no artist called 'Velluto Nero' is known; say so",
        }
        assert apply(q, doubt, Decision(kind="artist", name="Vetro Nero")) is None
        assert q.artist == "Velluto Nero"
        q = Constraints(venue="Hiro Mon Amour")
        doubt = {
            "field": "venue",
            "asked": "Hiro Mon Amour",
            "candidates": [
                {"kind": "venue", "name": "Hiroshima Mon Amour", "city": "Torino"}
            ],
            "note": "no venue called 'Hiro Mon Amour' is known; say so",
        }
        assert apply(q, doubt, Decision(kind="venue", name="Hiroshima Mon Amour"))
        assert q.venue == "Hiroshima Mon Amour"

    def test_a_nearer_spelling_and_a_festival(self):
        q = Constraints(city="Marseille", venue="Molotov club")
        assert (
            apply(q, NONE, Decision(kind="venue", name="Le Molotov"))
            == "read 'Molotov club' as the venue 'Le Molotov'; confirm it in passing"
        )
        assert q.venue == "Le Molotov"
        q = Constraints(venue="Club to Club")
        doubt = {
            "field": "venue",
            "asked": "Club to Club",
            "candidates": [],
            "note": "no venue called 'Club to Club' is known; say so",
        }
        note = apply(
            q,
            doubt,
            Decision(kind="free_text", name="Club to Club", note="a festival."),
        )
        assert (q.venue, q.free_text) == (None, "Club to Club")
        assert q.free_text_is_name
        assert note == "a festival; confirm it in passing"


class TestClarify:
    def test_a_settled_doubt_swaps_the_resolvers_note(self):
        c = turn(NONE, city="Marseille", venue="Molotov club")
        answer = {
            "kind": "venue",
            "name": "Le Molotov",
            "note": "read 'Molotov club' as Le Molotov",
        }
        notes = Clarifier(client(answer)).clarify(
            "concerts at Molotov club in Marseille", None, c, [NONE["note"]]
        )
        assert notes == ["read 'Molotov club' as Le Molotov; confirm it in passing"]
        assert c.sub_queries[0].venue == "Le Molotov" and c.sub_queries[0].doubts == []

    def test_the_model_sees_the_conversation_the_search_and_the_candidates(self):
        m = client({"kind": "unknown", "name": "Molotov club", "note": ""})
        c = turn(NONE, city="Marseille", venue="Molotov club")
        notes = Clarifier(m).clarify(
            "the one near the port",
            [{"role": "user", "content": "concerts at Molotov club in Marseille"}],
            c,
            [NONE["note"]],
        )
        assert notes == [NONE["note"]]  # the doubt stays one, so does its note
        assert (
            c.sub_queries[0].venue == "Molotov club" and c.sub_queries[0].doubts == []
        )
        messages = m.chat.completions.create.call_args.kwargs["messages"]
        assert [x["role"] for x in messages] == ["system", "user", "user", "system"]
        context = messages[-1]["content"]
        assert "Le Molotov" in context and '"city": "Marseille"' in context
        assert "'Molotov club', filed as the venue" in context

    def test_a_failed_call_keeps_the_resolvers_reading(self):
        m = Mock()
        m.chat.completions.create.side_effect = Exception("down")
        c = turn(NONE, city="Marseille", venue="Molotov club")
        assert Clarifier(m).clarify("x", None, c, [NONE["note"]]) == [NONE["note"]]
        assert (
            c.sub_queries[0].venue == "Molotov club" and c.sub_queries[0].doubts == []
        )

    def test_it_stops_at_three_calls_a_turn(self):
        """Over two searches, and a failed call counts: it was paid for."""
        m = client({"kind": "venue", "name": "Le Molotov"})
        answer = m.chat.completions.create.return_value
        m.chat.completions.create.side_effect = [Exception("down"), answer, answer]
        c = Classification(
            query_type="event_search",
            moment="first_query",
            sub_queries=[
                Constraints(venue="Molotov club", doubts=[NONE, NONE]),
                Constraints(venue="Molotov club", doubts=[NONE]),
                Constraints(venue="Molotov club", doubts=[NONE]),
            ],
        )
        notes = Clarifier(m).clarify("x", None, c, [NONE["note"]] * 4)
        assert m.chat.completions.create.call_count == 3
        assert [q.venue for q in c.sub_queries] == [
            "Le Molotov",
            "Le Molotov",
            "Molotov club",
        ]
        assert notes.count(NONE["note"]) == 2
        assert all(q.doubts == [] for q in c.sub_queries)
