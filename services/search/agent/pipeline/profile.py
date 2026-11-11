"""City profiles: what a city brings as data, never as code.

One JSON file per city under agent/cities/: the province (the fence every
provider result is checked against), the comuni, the query taxonomy (each
entry one "kind of search" with the provider that answers it) and the seeds.
A new city is a new file. The source key rule lives here too, because it is
what makes a seed and a discovered place the same row.
"""

import re
import unicodedata
from pathlib import Path
from urllib.parse import urlparse

from laiive_shared.normalize import norm, source_domain
from pydantic import BaseModel

CITIES = Path(__file__).resolve().parents[1] / "cities"
_NON_WORD = re.compile(r"[^\w]+")


class Term(BaseModel):
    q: str
    tag: str = ""
    # Runs on the capital only, not on every comune of the sweep: the long
    # tail of phrasings costs a search per comune each.
    capital_only: bool = False


class Taxonomy(BaseModel):
    kind: str  # venue_discovery | source_probe | event_search
    provider: str
    fallback: str = ""
    terms: list[Term] = []
    templates: list[str] = []
    comuni: list[str] = []
    # Places wider than a town ("Valle Seriana", "provincia di Bergamo"): the
    # valleys and the lake had no searched comune (owner, 2026-11-11).
    areas: list[str] = []


class Channel(BaseModel):
    type: str  # website | instagram | facebook | agenda_page
    url: str = ""
    handle: str = ""
    method: str = ""  # tavily_extract | apify_ig | browser | none
    info: str = ""  # text | flyer | both
    chosen: bool = False
    last_post_at: str | None = None
    posts_per_month: float | None = None
    checked_at: str | None = None


class Seed(BaseModel):
    name: str
    kind: str = "venue"
    town: str = ""
    domain: str = ""
    channels: list[Channel] = []
    notes: str = ""
    status: str = "candidate"  # the registry status the seed starts in


class Province(BaseModel):
    code: str
    postcode_prefix: str
    center: tuple[float, float]
    zoom: str = "11z"


class CityProfile(BaseModel):
    id: str
    name: str
    country: str
    # Tavily's `country` boost takes a name, not a code ("italy").
    tavily_country: str = ""
    languages: list[str] = []
    timezone: str = "UTC"
    province: Province
    comuni: list[str] = []
    # Maps categories (substrings, case-blind) that are never a music source
    # (town halls, clinics, cooperatives: the first Bergamo run brought 150 of
    # them) and those that are rarely one (plain bars), probed last.
    drop_categories: list[str] = []
    quiet_categories: list[str] = []
    # Words in a place's own name that say the same when Maps gave it no
    # category ("Associazione Anziani e Pensionati" came in uncategorised).
    drop_names: list[str] = []
    # Words of this city's languages that say an event is not live music (a
    # course, a screening, a talk) and words that say it is (a DJ set, "in
    # concerto"); extract.music_verdict adds them to its own English core.
    not_music_words: list[str] = []
    music_words: list[str] = []
    taxonomy: list[Taxonomy] = []
    seeds: list[Seed] = []

    def taxonomy_for(self, kind: str) -> Taxonomy | None:
        return next((t for t in self.taxonomy if t.kind == kind), None)

    def dropped_name(self, name: str) -> bool:
        """Whole words only: "caf" must not take "Café La Òla" with it, which
        the first prune did to seven cafés. A name that is only a comune is no
        source: an event page's "Strozza" or "Antegnate" was the town read as
        the venue (2026-11-11)."""
        folded = f" {_NON_WORD.sub(' ', norm(name or '')).strip()} "
        # "Berbenno (BG)" is the town too.
        bare = folded.replace(f" {norm(self.province.code)} ", " ")
        if any(bare == f" {_NON_WORD.sub(' ', norm(c)).strip()} " for c in self.comuni):
            return True
        return any(
            f" {_NON_WORD.sub(' ', norm(word)).strip()} " in folded
            for word in self.drop_names
            if word.strip()
        )

    def category_tier(self, category: str, name: str = "") -> int | None:
        """0 for a category that sounds like music, 1 for a quiet one, None
        for one the city says to drop, by category or by the place's name.
        An empty category is tier 1."""
        if name and self.dropped_name(name):
            return None
        folded = norm(category or "")
        if not folded:
            return 1
        # "Bar con musica dal vivo" is music, whatever "bar" says. A bare "club"
        # is not: the valleys' Maps answers were "Club di calcio", "Club
        # sportivo", "Club dei ciclisti" (2026-11-11); a night club still reads
        # as music below, since no drop word names it.
        if any(
            word in folded for word in ("musica", "music", "concert", "disco", "jazz")
        ):
            return 0
        if any(norm(word) in folded for word in self.drop_categories):
            return None
        if any(norm(word) in folded for word in self.quiet_categories):
            return 1
        return 0

    def in_province(self, address: str) -> bool:
        """Whether an address as a provider prints it falls inside the fence.

        A Maps `ll` is a bias, not a fence (Phase 1: "circolo arci" answered 18
        of 20 in Milan and Lecco), so every place is checked here: the
        province's postcode prefix, its two-letter code after the town, or a
        comune's name. Code decides the radius, never the provider. A postcode,
        when there is one, decides alone: "Via Caravaggio 3, 20144 Milano"
        names a comune of the province and is not in it.
        """
        text = address or ""
        postcode = re.search(r"\b\d{5}\b", text)
        if postcode:
            return postcode.group().startswith(self.province.postcode_prefix)
        if re.search(rf"\b{re.escape(self.province.code)}\b", text):
            return True
        return self.comune_of(text) is not None

    def comune_of(self, text: str) -> str | None:
        """The comune an address names; None when it names none.

        The last match in the text wins, because an Italian address puts the
        town after the street and "Via Sarnico, 57, 24060 Predore BG" names
        two comuni (that one made a second Scaccomatto row). Among matches at
        the same place the longer name wins, so "Osio Sopra" beats "Osio".
        """
        folded = norm(text)
        best: tuple[int, int, str] | None = None
        for comune in self.comuni:
            for match in re.finditer(
                rf"(?<!\w){re.escape(norm(comune))}(?!\w)", folded
            ):
                key = (match.start(), len(comune), comune)
                if best is None or key[:2] > best[:2]:
                    best = key
        return best[2] if best else None

    def ll(self) -> str:
        lat, lng = self.province.center
        return f"@{lat},{lng},{self.province.zoom}"


def available() -> list[str]:
    return sorted(p.stem for p in CITIES.glob("*.json"))


def load(city_id: str) -> CityProfile:
    path = CITIES / f"{city_id.lower()}.json"
    if not path.is_file():
        raise ValueError(
            f"No city profile {city_id!r}; known: {', '.join(available())}"
        )
    return CityProfile.model_validate_json(path.read_text(encoding="utf-8"))


# Sites many venues share: a page there is a channel of the venue, never the
# venue's own domain, so it can never be its key.
PLATFORM_DOMAINS = frozenset(
    {
        "fourvenues.com",
        "site.fourvenues.com",
        "linktr.ee",
        "eventbrite.it",
        "eventbrite.com",
        "dice.fm",
        "ra.co",
        "facebook.com",
        "instagram.com",
        "ecodibergamo.it",
        "songkick.com",
        "bandsintown.com",
        "ticketone.it",
        "xceed.me",
        "google.com",
    }
)


def own_domain(url: str) -> str:
    """The domain a source owns, or "" when the URL is a shared platform."""
    domain = source_domain(url)
    if not domain:
        return ""
    for platform in PLATFORM_DOMAINS:
        if domain == platform or domain.endswith("." + platform):
            return ""
    return domain


def slug(*parts: str) -> str:
    text = unicodedata.normalize("NFKD", " ".join(p for p in parts if p))
    ascii_text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")


def source_key(
    name: str,
    town: str = "",
    *,
    website: str = "",
    instagram: str = "",
    facebook: str = "",
) -> str:
    """The registry key of a source (owner, 2026-11-10 GATE 2): its own
    website domain when it has one, so it merges with the sweep's row; else
    `instagram.com/<handle>`; else `facebook.com/<page>`; else a name-town
    slug. Decided once, when the row is made, and never changed after."""
    domain = (
        own_domain(website) if "//" in website else own_domain(f"https://{website}")
    )
    if domain:
        return domain
    if instagram:
        return f"instagram.com/{instagram.strip().lstrip('@').lower()}"
    if facebook:
        return f"facebook.com/{facebook.strip().rstrip('/').rsplit('/', 1)[-1].lower()}"
    return slug(name, town)


def handle_of(url_or_handle: str) -> str:
    """An Instagram handle from a profile URL or a bare `@handle`."""
    value = url_or_handle.strip()
    if "//" in value:
        value = urlparse(value).path.strip("/").split("/", 1)[0]
    return value.lstrip("@").lower()
