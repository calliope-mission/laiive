"""A city is its settlement, not its province; a venue is in the town it was
asked for (owner, 2026-10-15: Dieci10 Bergamo, via G. Quarenghi 42, was pinned
on a street of that name in Laxolo, 16 km out, and the City of Bergamo sat on
the province's point above Nembro)."""

import httpx
import pytest
from laiive_shared.geocode import GeocodeResult, NominatimGeocoder
from laiive_shared.normalize import norm

PROVINCE = {
    "lat": "45.7566557",
    "lon": "9.7542192",
    "addresstype": "county",
    "display_name": "Bergamo, Lombardia, Italia",
    "address": {"county": "Bergamo", "country_code": "it"},
}
CITY = {
    "lat": "45.6944947",
    "lon": "9.6698727",
    "addresstype": "city",
    "display_name": "Bergamo, Lombardia, 24121-24129, Italia",
    "address": {"city": "Bergamo", "county": "Bergamo", "country_code": "it"},
}
LAXOLO_STREET = {
    "lat": "45.8100834",
    "lon": "9.5993488",
    "addresstype": "road",
    "display_name": "Via G. Quarenghi, La torre, Laxolo, Val Brembilla, Bergamo, Lombardia, Italia",
    "address": {
        "road": "Via G. Quarenghi",
        "hamlet": "La torre",
        "village": "Laxolo",
        "city": "Val Brembilla",
        "county": "Bergamo",
        "country_code": "it",
    },
}
BERGAMO_STREET = {
    "lat": "45.6925",
    "lon": "9.6685",
    "addresstype": "road",
    "display_name": "Via Giacomo Quarenghi, Bergamo, Lombardia, 24122, Italia",
    "address": {
        "road": "Via Giacomo Quarenghi",
        "city": "Bergamo",
        "country_code": "it",
    },
}
BERGAMO = GeocodeResult(
    lat=45.6944947, lng=9.6698727, country_code="IT", display_name="Bergamo"
)


@pytest.fixture
def geocoder(tmp_path):
    return NominatimGeocoder(cache_path=tmp_path / "cache.json", min_interval_s=0)


def _answer(monkeypatch, payload, seen=None):
    def handler(*args, **kwargs):
        if seen is not None:
            seen.append(kwargs.get("params", {}))
        return httpx.Response(
            200, json=payload, request=httpx.Request("GET", "http://x")
        )

    monkeypatch.setattr(httpx, "get", handler)


def test_a_city_lookup_takes_the_settlement_not_the_province(geocoder, monkeypatch):
    seen: list = []
    _answer(monkeypatch, [PROVINCE, CITY], seen)
    point = geocoder.geocode_city("Bergamo")
    assert (point.lat, point.lng) == (45.6944947, 9.6698727)
    assert point.localities == ("bergamo",)
    assert seen[0]["limit"] > 1
    # The plain lookup keeps its own answer and its own cache entry.
    assert geocoder.geocode("Bergamo").lat == 45.7566557


def test_a_city_with_no_settlement_answer_is_none(geocoder, monkeypatch):
    _answer(monkeypatch, [PROVINCE])
    assert geocoder.geocode_city("Bergamo") is None


def test_a_venue_answer_in_another_town_is_refused_even_inside_the_guard(
    geocoder, monkeypatch
):
    _answer(monkeypatch, [LAXOLO_STREET])  # every form answers the Laxolo street
    assert (
        geocoder.geocode_venue(
            "Dieci10 Bergamo", "Via G. Quarenghi 42", "Bergamo", near=BERGAMO
        )
        is None
    )


def test_the_arrondissement_is_not_the_town(geocoder, monkeypatch):
    """Nominatim's `municipality` is the arrondissement in France: Istres'
    covers Vitrolles, and a venue asked for in Istres landed there, 21 km out."""
    vitrolles = {
        "lat": "43.4148575",
        "lon": "5.2139122",
        "addresstype": "amenity",
        "display_name": "Espace 233, Vitrolles, Istres, Bouches-du-Rhône, France",
        "address": {
            "town": "Vitrolles",
            "municipality": "Istres",
            "county": "Bouches-du-Rhône",
            "country_code": "fr",
        },
    }
    istres = GeocodeResult(
        lat=43.5139051, lng=4.9884323, country_code="FR", display_name="Istres"
    )
    _answer(monkeypatch, [vitrolles])
    assert geocoder.geocode_venue("Espace 233", None, "Istres", near=istres) is None


def test_a_venue_answer_in_the_town_is_taken(geocoder, monkeypatch):
    _answer(monkeypatch, [BERGAMO_STREET])
    hit = geocoder.geocode_venue(
        "Dieci10 Bergamo", "Via G. Quarenghi 42", "Bergamo", near=BERGAMO
    )
    assert hit is not None and hit.in_town("Bergamo") is True


def test_an_entry_from_before_the_town_field_keeps_the_distance_guard_only(
    geocoder, monkeypatch
):
    """The cache outlives the code: an entry written before `localities`
    cannot say its town, and is judged on distance alone, as it always was."""
    old = {
        "lat": 45.8100834,
        "lng": 9.5993488,
        "country_code": "IT",
        "display_name": "Via G. Quarenghi, Laxolo",
    }
    geocoder._store.set(norm("Via G. Quarenghi 42, Bergamo"), old)
    _answer(monkeypatch, [])  # every other form misses
    hit = geocoder.geocode_venue(
        "Dieci10 Bergamo", "Via G. Quarenghi 42", "Bergamo", near=BERGAMO
    )
    assert hit is not None and hit.lat == 45.8100834
    assert hit.in_town("Bergamo") is None


def test_a_london_street_is_in_london_though_its_town_is_a_borough():
    """Nominatim fills a London address's town fields with its borough; only
    the display name says Greater London (22 of 87 venues fell to the
    centroid, 2026-11-06). Another city keeps the strict check."""
    soho = GeocodeResult(
        lat=51.5175,
        lng=-0.1405,
        country_code="GB",
        display_name=(
            "The Social, 5, Little Portland Street, East Marylebone, Mayfair, "
            "City of Westminster, Greater London, England, W1W 7JD, United Kingdom"
        ),
        localities=("city of westminster",),
    )
    assert soho.in_town("London") is True
    assert soho.in_town("Bergamo") is False


@pytest.mark.parametrize(
    ("display_name", "localities", "city", "expected"),
    [
        # The comune is in no address field, only in the display name.
        (
            "Via Guglielmo Marconi, Brughiera, Petosino, Sorisole, Bergamo, Lombardia, 24010, Italia",
            ("petosino", "brughiera"),
            "Sorisole",
            True,
        ),
        # The same answer is not in the city its province is named after.
        (
            "Via Guglielmo Marconi, Brughiera, Petosino, Sorisole, Bergamo, Lombardia, 24010, Italia",
            ("petosino", "brughiera"),
            "Bergamo",
            False,
        ),
        # No postcode in the name.
        (
            "Via G. Quarenghi, La torre, Laxolo, Val Brembilla, Bergamo, Lombardia, Italia",
            ("laxolo", "la torre"),
            "Bergamo",
            False,
        ),
        (
            "26, Via Eugenio Villoresi, Vittoria, Sesto San Giovanni, Zona Omogenea Milano Nord, Milano, Lombardia, 20099, Italia",
            ("sesto san giovanni",),
            "Milano",
            False,
        ),
        # No province in the name: the comune is cut in its place.
        (
            "Via Roma, Frazione, Comune, Lombardia, 24010, Italia",
            ("frazione",),
            "Comune",
            False,
        ),
        # A place that carries the town's name is not in the town for that.
        (
            "Serina, Via Roma, Frazione, Zogno, Bergamo, Lombardia, 24019, Italia",
            ("frazione",),
            "Serina",
            False,
        ),
    ],
)
def test_an_italian_hamlet_is_in_its_comune_never_in_its_province(
    display_name, localities, city, expected
):
    answer = GeocodeResult(
        lat=45.73,
        lng=9.63,
        country_code="IT",
        display_name=display_name,
        localities=localities,
    )
    assert answer.in_town(city) is expected


def test_only_an_italian_answer_is_read_by_its_display_name():
    """Istres is Vitrolles' arrondissement, and it is in the display name."""
    answer = GeocodeResult(
        lat=43.41,
        lng=5.21,
        country_code="FR",
        display_name="Espace 233, Vitrolles, Istres, Bouches-du-Rhône, Provence, France",
        localities=("vitrolles",),
    )
    assert answer.in_town("Istres") is False
