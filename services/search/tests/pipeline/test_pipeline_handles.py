"""Backlog 4 (2026-11-10): a handle the search surfaces is the source's only
when it carries the source's name. The first Stage 2 runs took the first
handle as it came: a wedding photographer, a bar in Taormina, the town hall."""

import pytest

from agent.pipeline import city_profile, profiling


@pytest.fixture
def bergamo():
    return city_profile.load("bergamo")


class TestHandleMatches:
    @pytest.mark.parametrize(
        ("handle", "name"),
        [
            ("bolgia.official", "Bolgia"),
            ("circoloalbafo", "Circolo al Bafo"),
            ("kendasoundsystem", "Kendà Sound System"),
            ("inkclub_bergamo", "Ink Club"),
            ("zeroclub.bg", "Zero Club"),
            ("drusobg", "Druso"),
            ("hogislandbeer", "Hog Beer Ristopub"),
            ("maite_bergamo_social_club", "Maite Bergamo Social Club"),
            ("dieci10_livemusic.bg", "Dieci10"),
            ("sabbiemobili_official", "Sabbie Mobili"),
            ("thefloorislava_fl", "THE FLOOR IS LAVA"),
            # Not: @qbsrl for "Qb #Quantobasta Bar" is real and fails; a miss
            # the note shows the owner is the price of the misses above.
        ],
    )
    def test_the_sources_own_handles_pass(self, bergamo, handle, name):
        assert profiling.handle_matches(handle, name, bergamo)

    @pytest.mark.parametrize(
        ("handle", "name"),
        [
            ("viuphotography", "Your Vintage Wedding"),
            ("bambar_taormina", "BAR SPRITZ DALMINE"),
            ("comunepontesanpietro", "La Passerella - Caffetteria Ponte san Pietro"),
            ("comunepontesanpietro", "Il Binario"),
            ("popular", "JClub"),
            ("zen.lounge.bar", "Caffè Loto"),
            ("michelevilletti", "Michele Bellagente Musicista"),
            ("the_dreaming_home_dolomiti", "The Dream"),
            ("instagram", "Anything"),
        ],
    )
    def test_someone_elses_handle_does_not(self, bergamo, handle, name):
        assert not profiling.handle_matches(handle, name, bergamo)


class TestInFindChannels:
    def test_a_handle_that_is_not_the_source_is_passed_over(
        self, bergamo, mock_tavily, mock_store_http, monkeypatch
    ):
        from agent.pipeline import runs
        from agent.tavily import SearchHit

        monkeypatch.setattr(
            profiling.tavily,
            "search",
            lambda *a, **k: [
                SearchHit(
                    url="https://www.instagram.com/comunepontesanpietro/",
                    content="Comune",
                ),
                SearchHit(
                    url="https://www.instagram.com/ilbinario_psp/", content="Il Binario"
                ),
            ],
        )
        row = {
            "domain": "il-binario-ponte-san-pietro",
            "name": "Il Binario",
            "town": "Ponte San Pietro",
            "channels": [],
        }
        with runs.Run("bergamo", "profile", "source_probe", "tavily") as tavily_run:
            channels, notes = profiling.find_channels(row, bergamo, tavily_run, None)
        assert [c.handle for c in channels if c.type == "instagram"] == [
            "ilbinario_psp"
        ]
        assert any("ilbinario_psp" in n for n in notes)
