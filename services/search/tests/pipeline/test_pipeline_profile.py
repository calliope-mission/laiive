"""City profiles are data: the Bergamo file has to be clean, and the fence and
the key rule have to hold, because every provider result goes through them."""

import pytest

from agent.pipeline import city_profile


@pytest.fixture(scope="module")
def bergamo() -> city_profile.CityProfile:
    return city_profile.load("bergamo")


class TestBergamoFile:
    def test_loads_and_is_listed(self, bergamo):
        assert bergamo.id == "bergamo"
        assert "bergamo" in city_profile.available()

    def test_comuni_are_clean(self, bergamo):
        assert bergamo.comuni[0] == "Bergamo"
        assert len(set(bergamo.comuni)) == len(bergamo.comuni), "a duplicate comune"
        assert all(c == c.strip() and c for c in bergamo.comuni)

    def test_every_kind_of_search_has_a_provider(self, bergamo):
        kinds = {t.kind for t in bergamo.taxonomy}
        assert {"venue_discovery", "source_probe", "event_search"} <= kinds
        assert all(t.provider for t in bergamo.taxonomy)
        maps = bergamo.taxonomy_for("venue_discovery")
        assert maps is not None and maps.terms and maps.comuni
        # The Maps sweep's comuni are comuni of the fence, or the fence lies.
        assert set(maps.comuni) <= set(bergamo.comuni)

    def test_seed_keys_are_unique(self, bergamo):
        keys = [
            city_profile.source_key(
                s.name,
                s.town,
                website=s.domain,
                instagram=next(
                    (c.handle for c in s.channels if c.type == "instagram"), ""
                ),
                facebook=next((c.url for c in s.channels if c.type == "facebook"), ""),
            )
            for s in bergamo.seeds
        ]
        assert len(set(keys)) == len(keys), "two seeds would share one registry row"

    def test_seed_towns_are_in_the_fence(self, bergamo):
        for seed in bergamo.seeds:
            assert seed.town in bergamo.comuni, seed.name

    def test_unknown_city_names_the_known_ones(self):
        with pytest.raises(ValueError, match="bergamo"):
            city_profile.load("atlantis")


class TestFence:
    @pytest.mark.parametrize(
        "address",
        [
            "Via Vaccarezza, 8, 24040 Osio Sopra BG, Italy",
            "Via G. Carducci 4B, Bergamo",
            "Seriate",
            "Piazzale degli Alpini, 24122 Bergamo",
        ],
    )
    def test_inside(self, bergamo, address):
        assert bergamo.in_province(address)

    @pytest.mark.parametrize(
        "address",
        [
            "Via Roma 1, 20121 Milano MI, Italy",
            "Piazza Garibaldi, Lecco",
            "Circolo Arci, 25121 Brescia BS",
            "",
            # A street named after a comune of the province: the postcode decides.
            "Via Caravaggio 3, 20144 Milano MI",
        ],
    )
    def test_outside(self, bergamo, address):
        assert not bergamo.in_province(address)

    def test_the_valleys_have_their_comuni(self, bergamo):
        # ISTAT's 243 comuni of the province, so a venue in Gandino or
        # Castione della Presolana keeps its town (owner, 2026-11-11).
        assert len(bergamo.comuni) >= 243
        assert bergamo.comune_of("Via Roma 1, 24024 Gandino BG") == "Gandino"
        assert (
            bergamo.comune_of("Castione della Presolana") == "Castione della Presolana"
        )

    def test_comune_of_prefers_the_longest_name(self, bergamo):
        assert bergamo.comune_of("Via X, 24040 Osio Sopra BG") == "Osio Sopra"
        assert bergamo.comune_of("Via Y, Alzano Lombardo") == "Alzano Lombardo"
        assert bergamo.comune_of("Milano") is None

    def test_comune_of_takes_the_town_not_the_street(self, bergamo):
        """ "Via Sarnico" in Predore made a second Scaccomatto row in Sarnico."""
        assert bergamo.comune_of("Via Sarnico, 57, 24060 Predore BG") == "Predore"
        assert bergamo.comune_of("Via Bergamo 12, 24068 Seriate BG") == "Seriate"
        assert bergamo.comune_of("Osio Sopra - BG") == "Osio Sopra"

    def test_ll_is_the_province_centre(self, bergamo):
        assert bergamo.ll() == "@45.6983,9.6773,11z"


class TestCategoryTier:
    @pytest.mark.parametrize(
        "category",
        [
            "Discoteca",
            "Musica dal vivo",
            "Bar con musica dal vivo",
            "Jazz club",
            "Pub",
            "Auditorium",
            "",
        ],
    )
    def test_music_and_unknown_are_probed_first(self, bergamo, category):
        assert bergamo.category_tier(category) in (0, 1)
        if category and category != "Pub":
            assert bergamo.category_tier(category) == 0 or category == ""

    @pytest.mark.parametrize(
        "category",
        ["Bar", "Bar caffè", "Locale specializzato in cocktail", "Ristorante"],
    )
    def test_plain_bars_are_quiet(self, bergamo, category):
        assert bergamo.category_tier(category) == 1

    @pytest.mark.parametrize(
        "category",
        [
            "Municipio",
            "Organizzazione di servizi sociali",
            "Cooperativa sociale",
            "Palestra",
            "Ospedale",
            "Bar tabaccheria",
            "Centro per l'impiego",
            "Associazione / Organizzazione",
            "Studio medico",
        ],
    )
    def test_the_first_run_noise_is_dropped(self, bergamo, category):
        assert bergamo.category_tier(category) is None

    @pytest.mark.parametrize(
        "name",
        [
            "Associazione Anziani e Pensionati - Alzano Lombardo",
            "Ambito Territoriale di Dalmine",
            "Comune di Osio Sopra",
            "Sogno Cooperativa Sociale ONLUS",
            "Nucleo Sommozzatori Volontari Treviglio",
        ],
    )
    def test_an_uncategorised_place_is_judged_by_its_name(self, bergamo, name):
        assert bergamo.category_tier("", name) is None

    @pytest.mark.parametrize(
        "name",
        [
            "Café La Òla",
            "Caffè Loto",
            "Mistral Cafè",
            "AMÒKÉ | Bar caffetteria | Sala per eventi",
        ],
    )
    def test_a_cafe_is_quiet_not_dropped(self, bergamo, name):
        """ "caf" is a drop word for the tax office; it must match whole words."""
        assert bergamo.category_tier("", name) == 1
        assert bergamo.category_tier("Bar caffè", name) == 1

    def test_a_music_name_is_not_dropped_by_a_stray_word(self, bergamo):
        assert bergamo.category_tier("", "Circolo al Bafo") == 1
        # "studio medico" drops, "Studio 54" with a music category does not.
        assert bergamo.category_tier("Discoteca", "Studio 54") == 0
        assert bergamo.category_tier("Musica dal vivo", "Druso") == 0

    @pytest.mark.parametrize(
        "name",
        ["Strozza", "Almenno San Bartolomeo", "ANTEGNATE", "Biblioteca di Vilminore"],
    )
    def test_a_town_or_a_library_read_as_the_venue_is_dropped(self, bergamo, name):
        assert bergamo.category_tier("live music (event page)", name) is None

    @pytest.mark.parametrize(
        "category, name",
        [
            ("Club di calcio", "ASD Zognese"),
            ("Club sportivo", "Rugby Zogno Valbrembana"),
            ("Circolo di scacchi", "ASD Scacchistica Bassa Bergamasca"),
            ("Fermata dell'autobus", "Clusone - Via Manzoni (Discoteca)"),
            ("Negozio di formaggi", "Latteria di Branzi"),
            ("live music (event page)", "Berbenno (BG)"),
            ("Centro culturale", "C.A.I. Bergamo - Sottosezione Alta Valle Seriana"),
        ],
    )
    def test_the_valleys_noise_is_dropped(self, bergamo, category, name):
        assert bergamo.category_tier(category, name) is None

    def test_a_night_club_and_an_event_space_stay_music(self, bergamo):
        assert bergamo.category_tier("Night club", "Cocò") == 0
        assert bergamo.category_tier("Spazio per eventi", "Spazio Polaresco") == 0

    def test_a_venue_named_after_its_town_is_kept(self, bergamo):
        assert bergamo.category_tier("Discoteca", "Divina Bergamo") == 0
        assert (
            bergamo.category_tier("live music (event page)", "Teatro Nuovo Treviglio")
            == 0
        )


class TestSourceKey:
    def test_own_website_is_the_key(self):
        assert city_profile.source_key(
            "Bobadilla", "Dalmine", website="https://www.bobadilla.it/"
        ) == ("bobadilla.it")
        assert city_profile.source_key(
            "Daste", "Bergamo", website="dastebergamo.com"
        ) == ("dastebergamo.com")

    def test_a_platform_page_is_never_the_key(self):
        key = city_profile.source_key(
            "Zero Club",
            "Bergamo",
            website="https://site.fourvenues.com/en/zero-club",
            instagram="zeroclub.bg",
        )
        assert key == "instagram.com/zeroclub.bg"

    def test_facebook_then_slug(self):
        assert (
            city_profile.source_key(
                "Punto di Fuga Motociclette",
                "Bergamo",
                facebook="https://www.facebook.com/PDFMOTOCICLETTE",
            )
            == "facebook.com/pdfmotociclette"
        )
        assert city_profile.source_key("Discoteca Scaccomatto", "Predore") == (
            "discoteca-scaccomatto-predore"
        )
        assert city_profile.source_key("Kendà Sound System", "Bergamo") == (
            "kenda-sound-system-bergamo"
        )

    def test_own_domain_drops_platforms_and_www(self):
        assert (
            city_profile.own_domain("https://www.bobadilla.it/discoteca")
            == "bobadilla.it"
        )
        assert city_profile.own_domain("https://linktr.ee/bolgia") == ""
        assert (
            city_profile.own_domain("https://www.instagram.com/bolgia.official/") == ""
        )
        assert city_profile.own_domain("") == ""

    def test_handle_of(self):
        assert city_profile.handle_of("https://www.instagram.com/Bolgia.Official/") == (
            "bolgia.official"
        )
        assert city_profile.handle_of("@kendasoundsystem") == "kendasoundsystem"
