"""Browser rendering: a browser that will not start costs its pages, not the sweep."""

from agent import browser

# Bound before conftest's autouse patch replaces the module attribute.
real_render = browser.render


def test_a_browser_that_will_not_start_reads_nothing(monkeypatch):
    def broken():
        raise RuntimeError("Executable doesn't exist")

    monkeypatch.setattr(browser, "sync_playwright", broken)
    assert real_render(["https://shotgun.live/en/venues/baby-club"]) == []


def test_no_urls_never_starts_a_browser(monkeypatch):
    def must_not_run():
        raise AssertionError("browser started for nothing")

    monkeypatch.setattr(browser, "sync_playwright", must_not_run)
    assert real_render([]) == []


def test_schema_events_keeps_the_swept_city_and_its_ticket_page():
    """Club del Ticket's home page, cut down (2026-10-30): nights in every city."""
    import json

    page = {
        "@type": "ItemList",
        "itemListElement": [
            {
                "@type": "ListItem",
                "item": {
                    "@type": "MusicEvent",
                    "name": "Los Palmeras en Bergamo",
                    "url": "https://clubdelticket.com/evento/los-palmeras-en-bergamo",
                    "startDate": "2026-10-31T21:00:00+01:00",
                    "location": {
                        "@type": "Place",
                        "name": "LA PIAZZETTA",
                        "address": {"streetAddress": "", "addressLocality": "BERGAMO"},
                    },
                    "offers": [
                        {
                            "price": 50,
                            "priceCurrency": "EUR",
                            "url": "https://clubdelticket.com/evento/los-palmeras-en-bergamo",
                        },
                        {
                            "price": 22.5,
                            "priceCurrency": "EUR",
                            "url": "https://clubdelticket.com/evento/los-palmeras-en-bergamo",
                        },
                    ],
                    "performer": [{"@type": "MusicGroup", "name": "los palmeras"}],
                },
            },
            {
                "@type": "ListItem",
                "item": {
                    "@type": "Event",
                    "name": "Los Palmeras en Valencia",
                    "startDate": "2026-10-30T21:00:00+01:00",
                    "location": {
                        "name": "Madison",
                        "address": {"addressLocality": "Valencia"},
                    },
                },
            },
        ],
    }
    lines = browser.schema_events([json.dumps(page), "not json"], "Bergamo")
    (line,) = lines.splitlines()
    # The start opens the line, so the extraction can cut a long page there.
    start, row = line.split(" {", 1)
    assert start == "2026-10-31 21:00"
    assert json.loads("{" + row) == {
        "name": "Los Palmeras",
        "venue": "LA PIAZZETTA",
        "city": "BERGAMO",
        "prices": [22.5, 50],
        "price_currency": "EUR",
        "ticket_url": "https://clubdelticket.com/evento/los-palmeras-en-bergamo",
    }
    assert browser.schema_events([json.dumps(page)], "Torino") == ""


def test_the_hall_or_town_a_listing_appends_is_cut_from_the_name():
    assert browser._act("Los Palmeras @ La Piazzetta", "La Piazzetta", "Bergamo") == (
        "Los Palmeras"
    )
    assert browser._act("Los Palmeras en Bergamo", "LA PIAZZETTA", "BERGAMO") == (
        "Los Palmeras"
    )
    # A festival named after its hall keeps its own name.
    assert browser._act("Ink Club 2026", "Associazione Ink Club", "Bergamo") == (
        "Ink Club 2026"
    )
    assert browser._act("Bergamo", None, "Bergamo") == "Bergamo"
