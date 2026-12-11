"""The source registry on search_sources: seeds in once, candidates deduped
by name and town, the owner's edits never overwritten."""

from agent.pipeline import city_profile, registry
from conftest import http_response


def posted(mock_http):
    rows = []
    for call in mock_http.post.call_args_list:
        if call.args and "search_sources" in call.args[0]:
            rows.extend(call.kwargs["json"])
    return rows


class TestSameSource:
    def test_generic_words_do_not_count(self):
        assert registry.same_source(
            "Bolgia", "Osio Sopra", "Discoteca Bolgia", "Osio Sopra"
        )
        assert registry.same_source("Al Bafo", "Seriate", "Circolo al Bafo", "Seriate")

    def test_a_different_town_is_a_different_place(self):
        assert not registry.same_source("Dieci10", "Bergamo", "Dieci10", "Grassobbio")

    def test_a_missing_town_does_not_block_a_match(self):
        assert registry.same_source("Ink Club", "", "INK CLUB", "Bergamo")

    def test_sharing_a_generic_word_is_not_a_match(self):
        assert not registry.same_source("Zero Club", "Bergamo", "Vibe Club", "Bergamo")
        assert not registry.same_source(
            "Queen Club", "Cassinone", "Life Club", "Cassinone"
        )


class TestSeed:
    def test_seeds_land_with_their_keys(self, mock_store_http):
        bergamo = city_profile.load("bergamo")
        result = registry.seed(bergamo)
        rows = posted(mock_store_http)
        assert result == {"added": len(bergamo.seeds), "kept": 0}
        by_key = {r["domain"]: r for r in rows}
        assert by_key["dastebergamo.com"]["added_by"] == "seed"
        assert by_key["instagram.com/zeroclub.bg"]["registry_status"] == "active"
        assert by_key["facebook.com/pdfmotociclette"]["kind"] == "collective"
        assert by_key["vibe-club-treviolo"]["registry_status"] == "candidate"
        # The sweep's own columns are not in the payload: the registry writes
        # only what is its to write.
        assert "status" not in by_key["dastebergamo.com"]
        assert "pages" not in by_key["dastebergamo.com"]

    def test_an_existing_row_is_kept(self, mock_store_http):
        bergamo = city_profile.load("bergamo")
        mock_store_http.get.return_value = http_response(
            200,
            [{"domain": "instagram.com/bolgia.official", "registry_status": "dropped"}],
        )
        result = registry.seed(bergamo)
        assert result["kept"] == 1
        assert "instagram.com/bolgia.official" not in {
            r["domain"] for r in posted(mock_store_http)
        }

    def test_a_sweep_row_without_registry_columns_is_filled(self, mock_store_http):
        """dastebergamo.com exists from the Tavily sweeps with registry_status
        null: the seed fills the registry columns of that very row."""
        bergamo = city_profile.load("bergamo")
        mock_store_http.get.return_value = http_response(
            200, [{"domain": "dastebergamo.com", "registry_status": None}]
        )
        registry.seed(bergamo)
        assert "dastebergamo.com" in {r["domain"] for r in posted(mock_store_http)}


class TestAddCandidates:
    def test_known_places_are_skipped_and_new_ones_keyed(self, mock_store_http):
        bergamo = city_profile.load("bergamo")
        mock_store_http.get.return_value = http_response(
            200,
            [
                {
                    "domain": "instagram.com/bolgia.official",
                    "name": "Bolgia",
                    "town": "Osio Sopra",
                },
            ],
        )
        found = [
            {
                "name": "Discoteca Bolgia",
                "address": "Via Vaccarezza 8, 24040 Osio Sopra BG",
            },
            {
                "name": "Druso",
                "address": "Via Marconi 1, 24020 Ranica BG",
                "website": "https://www.drusobg.it/",
                "category": "Live music venue",
            },
            {"name": "Druso Circolo", "address": "Ranica"},
            {"name": "Nuovo Posto", "address": "Via Z, 24122 Bergamo"},
        ]
        result = registry.add_candidates(bergamo, found, run_id="run-1")
        assert result["new"] == 2
        assert result["known"] == 2
        rows = {r["domain"]: r for r in posted(mock_store_http)}
        druso = rows["drusobg.it"]
        assert druso["town"] == "Ranica"
        assert druso["found_by_run"] == "run-1"
        assert druso["added_by"] == "discovery"
        assert druso["channels"][0]["type"] == "website"
        assert "Live music venue" in druso["notes"]
        assert rows["nuovo-posto-bergamo"]["registry_status"] == "candidate"

    def test_nothing_found_writes_nothing(self, mock_store_http):
        bergamo = city_profile.load("bergamo")
        assert registry.add_candidates(bergamo, [], None)["new"] == 0
        assert posted(mock_store_http) == []

    def test_dropped_categories_never_become_rows(self, mock_store_http):
        bergamo = city_profile.load("bergamo")
        found = [
            {
                "name": "Comune di Dalmine",
                "address": "Dalmine",
                "category": "Municipio",
            },
            {
                "name": "Sogno Cooperativa",
                "address": "Dalmine",
                "category": "Cooperativa sociale",
            },
            {"name": "Monangi Brew Pub", "address": "Seriate", "category": "Pub"},
        ]
        result = registry.add_candidates(bergamo, found, None)
        assert result["new"] == 1 and result["dropped"] == 2
        assert [r["name"] for r in posted(mock_store_http)] == ["Monangi Brew Pub"]


class TestPrune:
    def test_only_untouched_discovered_candidates_in_dropped_categories(
        self, mock_store_http
    ):
        bergamo = city_profile.load("bergamo")
        mock_store_http.get.return_value = http_response(
            200,
            [
                {
                    "domain": "comune-di-dalmine-dalmine",
                    "added_by": "discovery",
                    "registry_status": "candidate",
                    "notes": "Municipio · Via X",
                    "channels": [],
                },
                {
                    "domain": "monangi-seriate",
                    "added_by": "discovery",
                    "registry_status": "candidate",
                    "notes": "Pub · Via Y",
                    "channels": [],
                },
                {
                    "domain": "pensionati-alzano",
                    "name": "Associazione Anziani e Pensionati",
                    "added_by": "discovery",
                    "registry_status": "active",
                    "notes": "Via Z",
                    "channels": [{"type": "instagram", "checked_at": "2026-11-10"}],
                },
                {
                    "domain": "reviewed-x",
                    "name": "Comune di X",
                    "added_by": "discovery",
                    "registry_status": "active",
                    "last_reviewed_at": "2026-11-10",
                    "notes": "Municipio",
                    "channels": [],
                },
                {
                    "domain": "instagram.com/bolgia.official",
                    "added_by": "seed",
                    "notes": "Palestra?",
                    "channels": [],
                },
            ],
        )
        result = registry.prune(bergamo)
        # The town hall by category, the pensioners by name even though a probe
        # activated it; the reviewed row and the seed are the owner's.
        assert result["pruned"] == 2
        assert set(result["domains"]) == {
            "comune-di-dalmine-dalmine",
            "pensionati-alzano",
        }
        patches = {
            c.kwargs["params"]["domain"]: c.kwargs["json"]
            for c in mock_store_http.patch.call_args_list
        }
        assert patches["eq.comune-di-dalmine-dalmine"]["registry_status"] == "dropped"
        assert (
            patches["eq.comune-di-dalmine-dalmine"]["notes"]
            == "Municipio · Via X | pruned: category 'Municipio'"
        )
