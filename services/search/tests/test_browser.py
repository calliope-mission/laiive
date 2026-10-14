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
