"""Conversation + converters unit tests (all OpenAI calls mocked)."""

import json
from datetime import date, timedelta

import pytest

from agent.conversation import (
    MAX_EVENTS_PER_TURN,
    WalkInput,
    clarification_rounds,
    process_turn,
)
from agent.converters import (
    TooMuchToRead,
    audio_to_text,
    document_to_text,
    extract_drafts_from_text,
    image_to_text,
    refine_draft,
)
from laiive_shared import EventDraft


def set_extraction(mock_openai, payload: dict | list | str):
    content = payload if isinstance(payload, str) else json.dumps(payload)
    mock_openai.chat.completions.create.return_value.choices[
        0
    ].message.content = content


# Relative, not a literal: a hard-coded date rots into the past and the
# correction layer then reads every draft built from it as "did you mean a
# later date?" — the check working and the suite lying.
SOON = (date.today() + timedelta(days=90)).isoformat()

COMPLETE = {
    "artists": ["Test Artist"],
    "start_at": f"{SOON}T21:00:00",
    "venue": "Test Venue",
    "address": "Kantstrasse 12a",
    "city": "Berlin",
    "price_min": 15,
}


def first_draft(text: str):
    """The one-event view of an extraction that always returns a list."""
    drafts = extract_drafts_from_text(text)
    return drafts[0] if drafts else EventDraft()


class TestExtraction:
    def test_extracts_complete_draft(self, mock_openai):
        draft = first_draft("Test Artist, April 1st, Test Venue, Berlin, 15€")
        assert draft.artists == ["Test Artist"]
        assert draft.venue == "Test Venue"
        assert draft.price_min == 15.0

    def test_invalid_json_gives_empty_draft(self, mock_openai):
        set_extraction(mock_openai, "not json")
        draft = first_draft("gibberish")
        assert draft.model_dump(exclude_none=True, exclude_defaults=True) == {}

    def test_markdown_fences_stripped(self, mock_openai):
        set_extraction(mock_openai, "```json\n" + json.dumps(COMPLETE) + "\n```")
        assert first_draft("whatever").venue == "Test Venue"

    def test_string_artist_becomes_list(self, mock_openai):
        set_extraction(mock_openai, {**COMPLETE, "artists": "Solo Act"})
        assert first_draft("x").artists == ["Solo Act"]

    def test_free_price_is_zero_not_missing(self, mock_openai):
        set_extraction(mock_openai, {**COMPLETE, "price_min": "free"})
        assert first_draft("free show").price_min == 0.0

    def test_unknown_fields_ignored(self, mock_openai):
        set_extraction(mock_openai, {**COMPLETE, "hacker_field": "boom"})
        assert first_draft("x").venue == "Test Venue"


class TestMultiEventExtraction:
    """A spreadsheet or a line-up is the same extraction, longer."""

    def test_events_wrapper_keeps_order(self, mock_openai):
        set_extraction(
            mock_openai,
            {"events": [COMPLETE, {**COMPLETE, "venue": "Second Venue"}]},
        )
        drafts = extract_drafts_from_text("two gigs")
        assert [d.venue for d in drafts] == ["Test Venue", "Second Venue"]

    def test_bare_object_is_a_list_of_one(self, mock_openai):
        # conftest's canned response is a single unwrapped event
        assert len(extract_drafts_from_text("one gig")) == 1

    def test_bare_list_accepted(self, mock_openai):
        set_extraction(mock_openai, [COMPLETE, COMPLETE])
        assert len(extract_drafts_from_text("x")) == 2

    def test_unusable_entry_dropped_not_fatal(self, mock_openai):
        set_extraction(mock_openai, {"events": [{"artists": {"bad": 1}}, COMPLETE]})
        drafts = extract_drafts_from_text("x")
        assert [d.venue for d in drafts] == ["Test Venue"]

    def test_unparseable_response_gives_no_drafts(self, mock_openai):
        set_extraction(mock_openai, "not json")
        assert extract_drafts_from_text("gibberish") == []


class TestAnAnswerCutAtItsLimit:
    def _cut(self, mock_openai, whole: int):
        answer = json.dumps({"events": [COMPLETE] * (whole + 1)})
        set_extraction(mock_openai, answer[:-20])
        choice = mock_openai.chat.completions.create.return_value.choices[0]
        choice.finish_reason = "length"

    def test_the_events_written_to_their_end_are_kept(self, mock_openai):
        self._cut(mock_openai, whole=3)
        turn = process_turn([{"role": "user", "content": "a season"}])
        assert len(turn.drafts) == 3
        told = " ".join(_system_prompts(mock_openai))
        assert "only take the first 3" in told

    def test_one_event_without_an_end_is_refused(self, mock_openai):
        for whole in (0, 1):
            self._cut(mock_openai, whole)
            with pytest.raises(TooMuchToRead):
                process_turn([{"role": "user", "content": "endless"}])


class TestAnHourNobodyStated:
    """The model writes T00:00 for "midnight" and for no hour alike."""

    @pytest.mark.parametrize(
        "text",
        [
            "Friday 22 January at midnight",
            "viernes 22 a medianoche",
            "venerdì 22 a mezzanotte",
            "divendres 22 a mitjanit",
            "vendredi 22 à minuit",
            "22/01 00:00",
            "ore 00.00",
            "viernes 22, 24h",
            "vendredi 22, 0h",
            "vendredi 22 janvier à 00h00",
            "ça commence à 0h00",
            "samedi, 24h00",
            "venerdì 22, h 00",
            "friday 12.00 am",
            "friday 12 am",
            "friday 12:00 a.m.",
            "a las 12 de la noche",
            "a les dotze",
            "alle 24",
        ],
    )
    def test_a_stated_midnight_stays(self, mock_openai, text):
        set_extraction(mock_openai, {**COMPLETE, "start_at": f"{SOON}T00:00:00"})
        assert first_draft(text).start_at == f"{SOON}T00:00:00"

    @pytest.mark.parametrize(
        "text",
        [
            "Friday 22 January, 15 euros",
            "22/01/2027 00:00:00;Ana Beck;Madrid",  # a date out of a spreadsheet
            "starts 21:00:00 on the other days",
            '{"start": "2027-01-22T00:00"}',
            "doors open, 10.00 EUR, or 24.00 at the door",
            "abierto 24 horas",
            "DJ set until midnight",
            "cocina abierta hasta medianoche",
            "cocina hasta las 00:00",
            "bar aperto fino a mezzanotte",
            "barra oberta fins a mitjanit",
            "bar ouvert jusqu'à minuit",
            "bar ouvert jusqu'à 00h00",
            "bar ouvert jusqu'à 00:00",
            "bar aperto fino alle 00:00",
            "barra oberta fins a les 00:00",
            "les autres soirs à 21h00, ou 21 h 00",
            "a las 12:30 cierra la taquilla",
            "Calle 12, 2400 Madrid",
        ],
    )
    def test_no_hour_leaves_the_day_alone(self, mock_openai, text):
        set_extraction(mock_openai, {**COMPLETE, "start_at": f"{SOON}T00:00:00"})
        assert first_draft(text).start_at == SOON

    def test_the_chat_asks_for_the_hour_and_not_for_the_date(self, mock_openai):
        set_extraction(mock_openai, {**COMPLETE, "start_at": f"{SOON}T00:00:00"})
        turn = process_turn([{"role": "user", "content": "Ana Beck, Friday 22"}])
        assert turn.missing == [["start_at"]]
        assert turn.show_form is False
        told = " ".join(_system_prompts(mock_openai))
        assert "Missing: the hour it starts (the date is known)." in told

    @pytest.mark.parametrize(
        "form, said, text, after",
        [
            # A day without an hour keeps the one on the form...
            ("T21:00", "T00:00:00", "it moved to the 23rd", "T21:00"),
            ("T00:00", "T00:00:00", "it moved to the 23rd", "T00:00"),
            # ...which may still be none.
            ("", "T00:00:00", "it moved to the 23rd", ""),
            ("T21:00", "T00:00:00", "at midnight, not at nine", "T00:00:00"),
            ("", "T21:00:00", "at nine", "T21:00:00"),
        ],
    )
    def test_a_message_beside_the_form(self, mock_openai, form, said, text, after):
        set_extraction(mock_openai, {"changes": {"start_at": f"{SOON}{said}"}})
        draft = EventDraft(**{**COMPLETE, "start_at": f"2099-01-01{form}"})
        refined = refine_draft([draft], 0, text)
        assert refined.drafts[0].start_at == f"{SOON}{after}"


class TestTheCorrectionLayerInATurn:
    """The layer is wired in two places and both can silently do nothing."""

    def test_a_weekday_that_is_not_that_date_holds_the_form_back(self, mock_openai):
        # 2099-11-14 is a Saturday. The flyer says Wednesday. Neither reading
        # can be trusted over the other, so the turn asks instead of publishing.
        set_extraction(
            mock_openai,
            dict(
                COMPLETE,
                start_at="2099-11-14T21:00:00",
                start_at_claim="Wednesday 14 November",
            ),
        )
        turn = process_turn([{"role": "user", "content": "wed 14 nov"}])
        assert turn.show_form is False
        assert [d.field for d in turn.doubts[0]] == ["start_at"]
        # Nothing was missing — the doubt alone held it back.
        assert turn.missing == [[]]

    def test_a_weekday_that_agrees_goes_straight_through(self, mock_openai):
        set_extraction(
            mock_openai,
            dict(
                COMPLETE,
                start_at="2099-11-14T21:00:00",
                start_at_claim="Saturday 14 November",
            ),
        )
        turn = process_turn([{"role": "user", "content": "sat 14 nov"}])
        assert turn.show_form is True
        assert turn.doubts == [[]]

    def test_an_unsettled_doubt_stops_asking_and_shows_the_form(self, mock_openai):
        # A promoter who cannot settle it must still reach the form; being held
        # in a loop is worse than publishing a date they can see and edit.
        set_extraction(
            mock_openai,
            dict(
                COMPLETE,
                start_at="2099-11-14T21:00:00",
                start_at_claim="Wednesday 14 November",
            ),
        )
        history = [
            {"role": "user", "content": "wed 14 nov"},
            {"role": "assistant", "content": "which is right?"},
            {"role": "user", "content": "wed 14 nov"},
            {"role": "assistant", "content": "still unsure — which is right?"},
            {"role": "user", "content": "wed 14 nov"},
        ]
        turn = process_turn(history)
        assert turn.show_form is True
        # …and the doubt still rides along, so the form can flag the field.
        assert [d.field for d in turn.doubts[0]] == ["start_at"]

    def test_corrections_are_applied_to_the_draft_the_form_renders(self, mock_openai):
        set_extraction(mock_openai, dict(COMPLETE, venue="sala apolo"))
        turn = process_turn([{"role": "user", "content": "at sala apolo"}])
        assert turn.drafts[0].venue == "Sala Apolo"
        assert [c.field for c in turn.corrections[0]] == ["venue"]

    def test_no_geocoder_means_no_city_check(self, mock_openai):
        # The default. A turn that cannot reach Nominatim still works.
        set_extraction(mock_openai, dict(COMPLETE, city="Lanpetozia"))
        turn = process_turn([{"role": "user", "content": "in Lanpetozia"}])
        assert not [d for d in turn.doubts[0] if d.field == "city"]

    def test_an_unknown_city_is_asked_about_when_a_geocoder_is_given(self, mock_openai):
        class NoSuchPlace:
            def geocode(self, query):
                return None

        set_extraction(mock_openai, dict(COMPLETE, city="Lanpetozia"))
        turn = process_turn(
            [{"role": "user", "content": "in Lanpetozia"}], None, NoSuchPlace()
        )
        assert [d.field for d in turn.doubts[0]] == ["city"]
        assert turn.show_form is False


class TestProcessTurn:
    def test_complete_first_message_goes_straight_to_form(self, mock_openai):
        turn = process_turn([{"role": "user", "content": "full event info"}])
        assert turn.show_form is True
        assert turn.missing == [[]]
        assert turn.drafts[0].price_currency == "EUR"  # defaulted from Berlin

    def test_incomplete_first_message_asks_once(self, mock_openai):
        set_extraction(mock_openai, {"artists": ["X"], "city": "Berlin"})
        turn = process_turn([{"role": "user", "content": "gig by X in Berlin"}])
        assert turn.show_form is False
        assert set(turn.missing[0]) == {"start_at", "venue", "address", "price_min"}

    def test_second_round_always_shows_form_even_if_incomplete(self, mock_openai):
        set_extraction(mock_openai, {"artists": ["X"], "city": "Berlin"})
        turn = process_turn(
            [
                {"role": "user", "content": "gig by X in Berlin"},
                {"role": "assistant", "content": "when and where exactly?"},
                {"role": "user", "content": "not sure yet"},
            ]
        )
        assert turn.show_form is True  # ONE clarification round, then the form
        assert any(turn.missing)  # still-missing fields travel with it

    def test_clarification_rounds_counted_from_history(self):
        assert clarification_rounds(None) == 0
        assert clarification_rounds([{"role": "user", "content": "x"}]) == 0
        assert (
            clarification_rounds(
                [
                    {"role": "user", "content": "x"},
                    {"role": "assistant", "content": "when?"},
                ]
            )
            == 1
        )

    def test_reply_language_is_the_last_thing_the_model_reads(self, mock_openai):
        # A pasted flyer is what used to decide the language; the instruction
        # goes after the whole conversation for exactly that reason.
        process_turn([{"role": "user", "content": "full event info"}])
        reply_call = mock_openai.chat.completions.create.call_args.kwargs
        last = reply_call["messages"][-1]
        assert last["role"] == "system"
        assert "Write your reply in" in last["content"]

    def test_language_is_detected_from_the_promoters_own_last_words(self, mock_openai):
        from agent.conversation import latest_user_text

        assert (
            latest_user_text(
                [
                    {"role": "user", "content": "un concierto"},
                    {"role": "assistant", "content": "when?"},
                    {"role": "user", "content": "next friday"},
                ]
            )
            == "next friday"
        )
        assert latest_user_text([{"role": "assistant", "content": "hi"}]) == ""

    def test_no_confirmed_marker_anywhere(self, mock_openai):
        """The 'type yes'/**CONFIRMED** write path is gone."""
        import agent.api as api
        import agent.conversation as conversation

        for module in (conversation, api):
            source = open(module.__file__, encoding="utf-8").read()
            assert "CONFIRMED" not in source


class TestWalk:
    """Several events = a walk: one form per turn, client-carried cursor."""

    TWO = {"events": [COMPLETE, {"artists": ["Y"], "city": "Berlin"}]}

    def test_many_events_enter_the_walk_immediately(self, mock_openai):
        set_extraction(mock_openai, self.TWO)
        turn = process_turn([{"role": "user", "content": "two gigs"}])
        assert turn.walk is True
        assert turn.cursor == 0
        assert turn.show_form is True  # no set-wide round: the intro is the ask
        assert len(turn.drafts) == 2
        assert turn.missing[0] == []
        assert set(turn.missing[1]) == {"start_at", "venue", "address", "price_min"}

    def test_a_single_event_never_walks(self, mock_openai):
        turn = process_turn([{"role": "user", "content": "full event info"}])
        assert turn.walk is False

    def test_walk_turn_refines_only_the_cursor(self, mock_openai):
        set_extraction(mock_openai, {"changes": {"venue": "Refined Venue"}})
        untouched = EventDraft(artists=["A"], venue="First Venue")
        turn = process_turn(
            [{"role": "user", "content": "it's at Refined Venue"}],
            walk=WalkInput(drafts=[untouched, EventDraft(artists=["Y"])], cursor=1),
        )
        assert turn.walk is True
        assert turn.cursor == 1
        assert turn.drafts[0] is untouched  # neighbour not even copied
        assert turn.drafts[1].venue == "Refined Venue"
        # only refine + language + reply ran — no full re-extraction prompt
        prompts = [
            call.kwargs["messages"][0]["content"]
            for call in mock_openai.chat.completions.create.call_args_list
        ]
        assert not any("Extract live music events" in p for p in prompts)

    def test_walk_cursor_is_clamped(self, mock_openai):
        turn = process_turn(
            [{"role": "user", "content": "next"}],
            walk=WalkInput(drafts=[EventDraft(artists=["A"])], cursor=7),
        )
        assert turn.cursor == 0

    def test_empty_walk_falls_back_to_extraction(self, mock_openai):
        turn = process_turn(
            [{"role": "user", "content": "full event info"}],
            walk=WalkInput(drafts=[], cursor=0),
        )
        assert turn.walk is False
        assert turn.drafts[0].venue == "Test Venue"

    def test_walk_turn_defaults_currency_on_the_cursor(self, mock_openai):
        """A draft that named no currency gets the default, not nothing — the
        card would otherwise print a bare number."""
        set_extraction(mock_openai, {"changes": {"city": "Madrid"}})
        turn = process_turn(
            [{"role": "user", "content": "it's in Madrid"}],
            walk=WalkInput(drafts=[EventDraft(artists=["A"])], cursor=0),
        )
        assert turn.drafts[0].price_currency == "EUR"

    def test_beyond_the_cap_is_truncated_and_flagged(self, mock_openai):
        set_extraction(mock_openai, {"events": [COMPLETE] * (MAX_EVENTS_PER_TURN + 3)})
        turn = process_turn([{"role": "user", "content": "a whole season"}])
        assert len(turn.drafts) == MAX_EVENTS_PER_TURN
        # the reply is the flag: it asks the promoter for the rest
        assert any("send the rest" in p for p in _system_prompts(mock_openai))
        assert turn.walk is True

    def test_nothing_extracted_still_makes_one_draft(self, mock_openai):
        set_extraction(mock_openai, "not json")
        turn = process_turn([{"role": "user", "content": "hello?"}])
        assert len(turn.drafts) == 1
        assert turn.show_form is False  # unchanged behavior: ask, don't dump a form


class TestAnOpenForm:
    """The form is the draft: the page sends it with every message, and one open
    form is a set of one (docs/plans/promoter-form-keeps-edits.md)."""

    EDITED = EventDraft(
        artists=["the ferrymen"],
        start_at=f"{SOON}T22:00",
        venue="la casa di alex",
        address="Via Moncalieri 5",
        city="Milano",
        price_currency="EUR",
    )

    def turn(self, *contents: str, drafts=None, geocoder=None):
        roles = ("user", "assistant")
        messages = [
            {"role": roles[i % 2], "content": text} for i, text in enumerate(contents)
        ]
        open_form = WalkInput(drafts=drafts or [self.EDITED.model_copy(deep=True)])
        return process_turn(messages, open_form, geocoder)

    def test_one_open_form_gives_one_form_and_no_walk(self, mock_openai):
        set_extraction(mock_openai, {"changes": {"price_min": 12}})
        turn = self.turn("gig", "how much is it?", "12")
        assert (turn.walk, turn.show_form, turn.cursor) == (False, True, 0)
        assert turn.drafts == [self.EDITED.model_copy(update={"price_min": 12.0})]
        prompts = _system_prompts(mock_openai)
        assert not any("event 1 of 1" in p for p in prompts)
        assert any("publish when ready" in p for p in prompts)

    def test_a_hand_set_hall_is_not_corrected_back(self, mock_openai):
        set_extraction(mock_openai, {"changes": {"price_min": 12}})
        turn = self.turn("gig", "how much is it?", "12")
        assert turn.drafts[0].venue == "la casa di alex"
        assert turn.corrections == [[]]

    def test_a_hall_the_message_names_is_corrected(self, mock_openai):
        set_extraction(mock_openai, {"changes": {"venue": "sala apolo"}})
        turn = self.turn("gig", "ok", "it moved to sala apolo")
        assert turn.drafts[0].venue == "Sala Apolo"
        assert [c.field for c in turn.corrections[0]] == ["venue"]

    def test_a_mismatch_is_asked_before_anything_else(self, mock_openai):
        set_extraction(
            mock_openai,
            {
                "changes": {
                    "start_at": "2099-11-14T21:00:00",  # a Saturday
                    "start_at_claim": "Wednesday 14 November",
                }
            },
        )
        turn = self.turn("gig", "ok", "it is on wednesday 14 november")
        assert [d.field for d in turn.doubts[0]] == ["start_at"]
        assert turn.show_form is True
        prompts = _system_prompts(mock_openai)
        assert any(
            "asking about the mismatch before anything else" in p for p in prompts
        )
        assert not any("publish when ready" in p for p in prompts)

    def test_another_event_waits_behind_the_open_form(self, mock_openai):
        other = {"artists": ["Clara Roca"], "city": "Girona", "venue": "sala dos"}
        set_extraction(mock_openai, {"changes": {}, "other_events": [other]})
        turn = self.turn("gig", "ok", "we also have Clara Roca in Girona")
        assert (turn.walk, turn.cursor, len(turn.drafts)) == (True, 0, 2)
        assert turn.drafts[0] == self.EDITED  # as the promoter left it
        # A new event is checked whole, as on the turn that starts a walk.
        assert turn.drafts[1].venue == "Sala Dos"
        assert turn.drafts[1].price_currency == "EUR"
        assert [len(turn.missing), len(turn.corrections), len(turn.doubts)] == [2, 2, 2]
        prompts = _system_prompts(mock_openai)
        assert any("brought 1 more event(s)" in p for p in prompts)
        assert not any("send the rest" in p for p in prompts)

    def test_a_night_behind_the_form_takes_its_change(self, mock_openai):
        waiting = EventDraft(artists=["Clara Roca"], start_at=f"{SOON}T21:00:00")
        said = {"start_at": f"{SOON}T20:00:00", "city": "Madrid", "venue": "Sala Dos"}
        entry = {"which": "listed", "number": 2, "changes": said}
        set_extraction(mock_openai, {"changes": {}, "other_events": [entry]})
        drafts = [self.EDITED.model_copy(deep=True), waiting]
        turn = self.turn("two gigs", "ok", "Clara's is at eight", drafts=drafts)
        currency = {"price_currency": "EUR"}
        assert turn.drafts == [
            self.EDITED,
            waiting.model_copy(update={**said, **currency}),
        ]
        assert turn.cursor == 0
        assert turn.missing[1] == ["address", "price_min"]
        prompts = _system_prompts(mock_openai)
        assert any("event 2, Clara Roca at Sala Dos" in p for p in prompts)
        assert not any("NOT changed" in p for p in prompts)

    @pytest.mark.parametrize(
        "cursor, entry, told",
        [
            (1, {"which": "listed", "number": 1}, "already published"),
            (0, {"which": "unclear", "numbers": [2, 3]}, "the ticket price: 15"),
            (0, {"which": "listed", "number": 2, "changes": {}}, None),  # mentioned
        ],
    )
    def test_a_change_that_was_not_made_is_not_promised(
        self, mock_openai, cursor, entry, told
    ):
        entry = {"changes": {"price_min": 15}, **entry}
        set_extraction(mock_openai, {"changes": {}, "other_events": [entry]})
        drafts = [EventDraft(artists=["Clara Roca"], price_min=9) for _ in range(3)]
        messages = [{"role": "user", "content": "Clara's is 15"}]
        turn = process_turn(messages, WalkInput(drafts=drafts, cursor=cursor))
        assert [d.price_min for d in turn.drafts] == [9, 9, 9]
        prompts = _system_prompts(mock_openai)
        assert any("NOT" in p and told in p for p in prompts if told) is bool(told)
        assert not any("that is done" in p for p in prompts)

    def test_the_question_says_the_hour_alone_when_only_it_moves(self, mock_openai):
        nights = [f"2099-11-{day}T21:00:00" for day in (13, 20, 27)]
        drafts = [
            EventDraft(artists=["Clara Roca"], start_at=night) for night in nights
        ]
        said = {"start_at": "2099-11-20T20:00:00"}
        entry = {"which": "unclear", "numbers": [2, 3], "changes": said}
        set_extraction(mock_openai, {"changes": {}, "other_events": [entry]})
        self.turn("gigs", "ok", "Clara's is at eight", drafts=drafts)
        assert any("(the hour: 20:00)" in p for p in _system_prompts(mock_openai))

    def test_the_chat_is_told_what_its_message_did(self, mock_openai):
        set_extraction(mock_openai, {"changes": {"price_min": 12}})
        self.turn("a gig", "ok", "12 euros")
        assert "event 1: the ticket price" in _system_prompts(mock_openai)[0]
        mock_openai.reset_mock()
        set_extraction(mock_openai, {"changes": {}})
        self.turn("a gig", "ok", "thanks")
        assert "changed nothing" in _system_prompts(mock_openai)[0]

    def test_a_set_never_grows_past_the_cap(self, mock_openai):
        others = [{"artists": [f"Band {i}"]} for i in range(5)]
        set_extraction(mock_openai, {"changes": {}, "other_events": others})
        full = [EventDraft(artists=[f"A{i}"]) for i in range(MAX_EVENTS_PER_TURN - 2)]
        turn = self.turn("sheet", "ok", "and five more", drafts=full)
        assert len(turn.drafts) == MAX_EVENTS_PER_TURN
        prompts = _system_prompts(mock_openai)
        assert any("brought 2 more event(s)" in p for p in prompts)
        assert any("send the rest" in p for p in prompts)

    def test_what_a_failed_turn_left_unread_is_read_with_the_next(self, mock_openai):
        # The form is the only memory: a message whose turn died is nowhere else.
        set_extraction(mock_openai, {"changes": {}})
        process_turn(
            [
                {"role": "user", "content": "an older line"},
                {"role": "assistant", "content": "How much is the ticket?"},
                {"role": "user", "content": "12 euros"},
                {"role": "user", "content": "hello?"},
            ],
            WalkInput(drafts=[self.EDITED.model_copy(deep=True)]),
        )
        prompt = mock_openai.chat.completions.create.call_args_list[0].kwargs[
            "messages"
        ][0]["content"]
        assert "12 euros\nhello?" in prompt
        assert "How much is the ticket?" in prompt  # what "12" would answer
        assert "an older line" not in prompt


class TestTheDoubtsOfWaitingEvents:
    def test_they_are_there_on_every_turn(self, mock_openai):
        """The page opens the next form before the chat speaks of it, so each
        turn says which waiting nights have a date that does not add up."""
        wrong = {
            **COMPLETE,
            "venue": "sala apolo",
            "start_at": "2099-11-14T21:00:00",  # a Saturday
            "start_at_claim": "Wednesday 14 November",
        }
        set_extraction(mock_openai, {"changes": {"price_min": 12}})
        walk = WalkInput(drafts=[COMPLETE, COMPLETE, wrong], cursor=0)
        turn = process_turn([{"role": "user", "content": "12 euros"}], walk)
        assert [[d.field for d in doubts] for doubts in turn.doubts] == [
            [],
            [],
            ["start_at"],
        ]
        # Asked about, and nothing else done to it.
        assert turn.drafts[2].venue == "sala apolo"
        assert turn.corrections[2] == []


class TestRefineDraft:
    DRAFT = EventDraft(
        artists=["Test Artist"],
        start_at="2099-11-14T21:00:00",
        start_at_claim="Saturday 14 November",
        venue="Sala X",
        price_min=15,
        ticket_url="https://tickets.example.com/x",
    )

    def after(self, mock_openai, changes: dict) -> EventDraft:
        set_extraction(mock_openai, {"changes": changes})
        return refine_draft([self.DRAFT], 0, "a message").drafts[0]

    def test_only_the_named_field_changes(self, mock_openai):
        set_extraction(mock_openai, {"changes": {"price_min": 20, "venue": "Sala X"}})
        refined = refine_draft([self.DRAFT], 0, "20 euros at Sala X")
        assert refined.drafts == [self.DRAFT.model_copy(update={"price_min": 20.0})]
        assert refined.changed == {0: {"price_min"}}  # named again is not changed

    @pytest.mark.parametrize(
        "reply", ["sure, done!", {}, [], {"changes": "none"}, {"price_min": 20}]
    )
    def test_an_empty_or_unreadable_reply_changes_nothing(self, mock_openai, reply):
        set_extraction(mock_openai, reply)
        refined = refine_draft([self.DRAFT], 0, "thanks")
        assert refined.drafts[0] is self.DRAFT
        assert (refined.changed, refined.others) == ({}, [])

    def test_null_empties_a_field(self, mock_openai):
        changes = {"ticket_url": None, "price_min": None, "artists": None}
        after = self.after(mock_openai, changes)
        assert (after.ticket_url, after.price_min, after.artists) == (None, None, [])
        assert after.venue == "Sala X"

    def test_free_is_a_price_and_not_an_empty_one(self, mock_openai):
        assert self.after(mock_openai, {"price_min": 0}).price_min == 0.0

    @pytest.mark.parametrize(
        "changes",
        [
            {"price_min": "ask at the door"},
            {"start_at": "next Saturday"},
            {"ticket_url": "Buy here"},
            {"artists": 7},
            {"venue": ""},
            {"made_up": "x"},
        ],
    )
    def test_a_value_that_cannot_be_read_leaves_the_field(self, mock_openai, changes):
        assert self.after(mock_openai, changes) == self.DRAFT

    def test_another_day_drops_the_old_wording_of_the_date(self, mock_openai):
        after = self.after(mock_openai, {"start_at": "2099-11-20T21:00:00"})
        assert after.start_at_claim is None

    def test_another_hour_keeps_it(self, mock_openai):
        # The weekday still describes that day, and may still contradict it.
        after = self.after(mock_openai, {"start_at": "2099-11-14T22:30:00"})
        assert after.start_at_claim == "Saturday 14 November"

    def test_a_wording_that_agrees_with_its_date_stays(self, mock_openai):
        for claim in (None, "14/11/2099"):  # the same day, as a sheet writes it
            assert self.after(mock_openai, {"start_at_claim": claim}) == self.DRAFT
        # One that does not agree is the doubt the chat asks about.
        said = self.after(mock_openai, {"start_at_claim": "Sunday 14 November"})
        assert said.start_at_claim == "Sunday 14 November"
        set_extraction(mock_openai, {"changes": {"start_at_claim": None}})
        settled = refine_draft([said], 0, "the 14th is right").drafts[0]
        assert settled.start_at_claim is None

    def test_an_event_we_already_have_is_not_added_again(self, mock_openai):
        known = EventDraft(artists=["Clara Roca"], start_at="2099-11-21T21:00")
        others = [
            self.DRAFT.model_dump(exclude_none=True),
            {"artists": ["CLARA ROCA"], "start_at": "2099-11-21T21:00:00"},
            {"artists": ["Clara Roca"], "start_at": "2099-11-22T21:00:00"},
            {"artists": ["Clara Roca"], "start_at": "2099-11-23", "which": "listed"},
            {},
        ]
        set_extraction(mock_openai, {"changes": {}, "other_events": others})
        refined = refine_draft([self.DRAFT, known], 0, "the same list again")
        assert [d.start_at for d in refined.others] == ["2099-11-22T21:00:00"]
        prompt = mock_openai.chat.completions.create.call_args.kwargs["messages"][0]
        assert "Clara Roca" in prompt["content"]

    # A published night, the form, and two that wait.
    SET = [
        EventDraft(artists=[who], start_at=f"2099-11-{day}T21:00:00", price_min=9)
        for who, day in (("Mira", 13), ("Test", 14), ("Mira", 20), ("Mira", 27))
    ]

    @pytest.mark.parametrize(
        "entry, moved, published, unclear",
        [
            ({"which": "listed", "number": 3}, {2}, False, []),
            ({"which": "listed", "number": 1}, set(), True, []),
            ({"which": "listed", "number": 2}, {1}, False, []),  # the form itself
            ({"which": "listed", "number": 9}, set(), False, []),
            ({"which": "listed", "number": "3"}, set(), False, []),
            ({"which": "listed"}, set(), False, []),
            ({"which": "unclear", "numbers": [3, 4]}, set(), False, [2, 3]),
            # Only one of them still waits, so that is the one.
            ({"which": "unclear", "numbers": [1, 3]}, {2}, False, []),
            ({"which": "unclear", "numbers": "3, 4"}, set(), False, []),
        ],
    )
    def test_a_message_reaches_the_night_it_names(
        self, mock_openai, entry, moved, published, unclear
    ):
        entry = {**entry, "changes": {"price_min": 15}}
        set_extraction(mock_openai, {"changes": {}, "other_events": [entry]})
        refined = refine_draft(self.SET, 1, "Mira's is 15")
        assert {i for i, d in enumerate(refined.drafts) if d.price_min == 15} == moved
        assert refined.changed == {i: {"price_min"} for i in moved}
        assert (refined.published, refined.unclear) == (published, unclear)
        assert refined.others == []
        assert all(d.price_min == 9 for d in self.SET)  # the caller's own

    def test_the_prompt_numbers_the_set_and_says_what_is_published(self, mock_openai):
        set_extraction(mock_openai, {"changes": {}})
        refine_draft(self.SET, 1, "hello")
        prompt = mock_openai.chat.completions.create.call_args.kwargs["messages"][0][
            "content"
        ]
        assert "The form is event 2 of a set of 4" in prompt
        lines = [line for line in prompt.splitlines() if line[:2] in ("1.", "3.", "4.")]
        assert ["published" in line for line in lines] == [True, False, False]
        assert "Events [3, 4] are the same artist" in prompt  # not 1, it is out

    @pytest.mark.parametrize("mark", [{"which": "form"}, {"which": "new"}, {}])
    def test_the_forms_own_line_in_a_sheet_fills_the_form(self, mock_openai, mark):
        # Marked by the model, or seen by its artists and start when it forgets.
        own = {
            "artists": ["Test Artist"],
            "start_at": "2099-11-14T21:00:00",
            "address": "Calle Luna 12",
            "price_min": 9,
            "ticket_url": None,
            "name": "TEST ARTIST",
            **mark,
        }
        set_extraction(
            mock_openai,
            {"changes": {"price_min": 20}, "other_events": [own, {"artists": ["B"]}]},
        )
        refined = refine_draft([self.DRAFT], 0, "the sheet; ours is 20 now")
        after = refined.drafts[0]
        assert after.address == "Calle Luna 12"
        assert after.name is None  # the artist again is not a title
        assert after.price_min == 20.0  # said outright, over the sheet
        assert after.ticket_url == self.DRAFT.ticket_url  # an empty cell
        assert [d.artists for d in refined.others] == [["B"]]

    def test_current_draft_travels_in_the_prompt(self, mock_openai):
        refine_draft([EventDraft(artists=["A"], venue="Sala X")], 0, "18 euros")
        prompt = mock_openai.chat.completions.create.call_args.kwargs["messages"][0][
            "content"
        ]
        assert "Sala X" in prompt
        assert "18 euros" in prompt


class TestConverters:
    def test_audio_to_text(self, mock_openai):
        assert "Test Artist" in audio_to_text(b"fake-audio")

    def test_image_to_text(self, mock_openai):
        set_extraction(mock_openai, "Concert poster: Test Artist at Test Venue")
        assert "Test Artist" in image_to_text(b"fake-image")

    def test_document_to_text_txt(self, mock_openai):
        assert document_to_text(b"plain text here", "notes.txt") == "plain text here"


def test_every_prompt_points_edits_at_the_route_not_a_form():
    """The chat must answer "how do I change my event" with the edit UI, not
    by extracting a fresh draft that dedup then refuses or duplicates."""
    from agent.conversation import (
        CLARIFY_PROMPT,
        CONVERSATION_PROMPT_VERSION,
        HANDOFF_PROMPT,
        WALK_PROMPT,
    )

    for prompt in (CLARIFY_PROMPT, HANDOFF_PROMPT, WALK_PROMPT):
        assert "/pro/org" in prompt
        assert "Edit button" in prompt
    assert CONVERSATION_PROMPT_VERSION == "v10"


def _system_prompts(mock_openai) -> list[str]:
    return [
        call.kwargs["messages"][0]["content"]
        for call in mock_openai.chat.completions.create.call_args_list
        if call.kwargs["messages"][0]["role"] == "system"
    ]


class TestAskingForTheFestival:
    """Owner, 2026-10-20: single night or part of a festival, asked once."""

    def test_the_first_reply_asks(self, mock_openai):
        set_extraction(mock_openai, {"events": [COMPLETE]})
        process_turn([{"role": "user", "content": "gig"}])
        assert any("single night" in p for p in _system_prompts(mock_openai))

    def test_a_later_reply_does_not_ask_again(self, mock_openai):
        set_extraction(mock_openai, {"events": [COMPLETE]})
        process_turn(
            [
                {"role": "user", "content": "gig"},
                {"role": "assistant", "content": "check the form"},
                {"role": "user", "content": "it's a single night"},
            ]
        )
        assert not any("single night" in p for p in _system_prompts(mock_openai))

    def test_a_named_festival_is_not_asked_about_and_reaches_the_draft(
        self, mock_openai
    ):
        event = {**COMPLETE, "group": {"name": "Club to Club", "kind": "festival"}}
        set_extraction(mock_openai, {"events": [event]})
        turn = process_turn([{"role": "user", "content": "C2C night"}])
        assert turn.drafts[0].group.name == "Club to Club"
        assert not any("single night" in p for p in _system_prompts(mock_openai))

    def test_a_walk_asks_once_at_entry(self, mock_openai):
        set_extraction(mock_openai, {"events": [COMPLETE, {**COMPLETE, "venue": "B"}]})
        process_turn([{"role": "user", "content": "two gigs"}])
        assert any("one festival" in p for p in _system_prompts(mock_openai))
