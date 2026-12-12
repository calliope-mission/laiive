"""Follow-ups: "other ones?" leaves out what was shown, and a thin answer
counts its ways out before the reply suggests one. Everything mocked."""

from unittest.mock import Mock, patch

from laiive_shared import EventCard, SearchContext

from agent.stages.classifier import Classification, Constraints
from agent.stages.executor import Outcome
from agent.pipeline import Pipeline, TurnResult, alternatives_note, shown_uids
from agent.tools.safety_guard import SafetyGuardTool


def _pipeline(classification, outcome, alternatives=()) -> Pipeline:
    with patch("agent.pipeline.get_openai_client", return_value=Mock()):
        pipeline = Pipeline(Mock())
    pipeline.safety = Mock(spec=SafetyGuardTool)
    pipeline.safety.detect_injection.return_value = False
    pipeline.safety.moderate.return_value = False
    pipeline.resolver = Mock()
    pipeline.resolver.resolve.return_value = []
    pipeline.classifier = Mock()
    pipeline.classifier.classify.return_value = classification
    pipeline.executor = Mock()
    pipeline.executor.execute.return_value = outcome
    pipeline.executor.alternatives.return_value = list(alternatives)
    pipeline.composer = Mock()
    pipeline.composer.compose_stream.return_value = iter(["Here."])
    return pipeline


def card(uid: str) -> EventCard:
    return EventCard(uid=uid, name=uid, artists=[], source="seed")


def search(moment="first_query", **fields) -> Classification:
    return Classification(
        query_type="event_search", moment=moment, sub_queries=[Constraints(**fields)]
    )


def test_other_ones_leave_out_what_was_shown_and_say_so():
    pipeline = _pipeline(
        search("refinement", city="Bergamo", others=True), Outcome([card("e3")])
    )
    result = TurnResult()
    frames = list(
        pipeline.run_turn(
            "other ones?",
            history=[{"role": "user", "content": "jazz in Bergamo"}],
            result=result,
            shown=["e1", "e2"],
        )
    )
    plan = pipeline.executor.execute.call_args[0][0]
    assert plan.constraints.exclude_uids == ["e1", "e2"]
    assert any("other than the 2 already shown" in n for n in result.notes)
    # This answer's own uids go back out, for the next "other ones?".
    context = next(f for f in frames if isinstance(f, SearchContext))
    assert context.shown == ["e3"]
    assert "exclude_uids" not in context.searches[0]


def test_nothing_shown_means_nothing_to_leave_out():
    pipeline = _pipeline(search("refinement", city="Bergamo", others=True), Outcome())
    result = TurnResult()
    list(pipeline.run_turn("other ones?", result=result, shown=[]))
    assert pipeline.executor.execute.call_args[0][0].constraints.exclude_uids == []
    assert not any("already shown" in n for n in result.notes)


def test_a_thin_answer_counts_its_ways_out():
    pipeline = _pipeline(
        search(city="Torino", genre="rock", date_to="2026-10-19T06:00:00"),
        Outcome(),
        alternatives=["0 after 2026-10-19", "4 any genre"],
    )
    result = TurnResult()
    list(pipeline.run_turn("rock in Torino this week", result=result))
    pipeline.executor.alternatives.assert_called_once()
    assert alternatives_note(0, ["0 after 2026-10-19", "4 any genre"]) in result.notes


PROFILE = {
    "home_place": "Bergamo",
    "usual_places": ["Torino", "Girona"],
    "interests": ["techno"],
}
HOME = {"latitude": 45.69, "longitude": 9.67, "city": "Bergamo", "home": True}


def test_the_home_place_stands_in_for_a_location_nobody_shared():
    """docs/plans/done/user-places.md: "what's on tonight?" runs from home, not "where?"."""
    pipeline = _pipeline(search(near_me=True), Outcome([card("e1")]))
    pipeline.executor.home_location.return_value = HOME
    result = TurnResult()
    frames = list(
        pipeline.run_turn("what's on tonight?", result=result, profile=PROFILE)
    )
    pipeline.executor.home_location.assert_called_once_with("Bergamo")
    assert pipeline.classifier.classify.call_args.kwargs["has_location"] is True
    assert pipeline.executor.execute.call_args[0][1] == HOME
    assert not any(getattr(f, "state", "") == "needs_location" for f in frames)
    assert "their home place, Bergamo, stands in" in result.notes[-1]
    assert "they like techno" in result.notes[-1]
    # The profile reaches the classifier, the resolver and the counts.
    profile = pipeline.classifier.classify.call_args.kwargs["profile"]
    assert profile.usual_places == ["Torino", "Girona"]
    assert pipeline.resolver.resolve.call_args[0][1] is profile
    assert pipeline.executor.alternatives.call_args[0][3] is profile


def test_a_shared_location_wins_over_the_home_place():
    pipeline = _pipeline(search(near_me=True), Outcome([card("e1")]))
    here = {"latitude": 45.07, "longitude": 7.69}
    list(
        pipeline.run_turn(
            "tonight", location=here, result=TurnResult(), profile=PROFILE
        )
    )
    pipeline.executor.home_location.assert_not_called()
    assert pipeline.executor.execute.call_args[0][1] == here


def test_an_empty_or_hostile_profile_is_no_profile():
    pipeline = _pipeline(
        search(city="Torino"), Outcome([card(f"e{i}") for i in range(5)])
    )
    list(
        pipeline.run_turn(
            "torino",
            result=TurnResult(),
            profile={"home_place": 7, "usual_places": "x", "interests": None},
        )
    )
    pipeline.executor.home_location.assert_not_called()
    assert pipeline.classifier.classify.call_args.kwargs["profile"] is None


def test_a_full_answer_never_probes():
    pipeline = _pipeline(
        search(city="Bergamo"), Outcome([card(f"e{i}") for i in range(5)])
    )
    list(pipeline.run_turn("bergamo", result=TurnResult()))
    pipeline.executor.alternatives.assert_not_called()


def test_the_note_names_the_count_it_had():
    assert alternatives_note(0, ["4 any genre"]).startswith("nothing matched")
    assert alternatives_note(2, ["4 any genre"]).startswith("only 2 matched")
    assert "never one with none" in alternatives_note(0, ["4 any genre"])


def test_shown_is_client_input():
    assert shown_uids(["a", 1, None, "b" * 100]) == ["a", "b" * 64]
    assert len(shown_uids([f"e{i}" for i in range(80)])) == 50
    assert shown_uids(None) == []
