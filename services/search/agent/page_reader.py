"""Extract EventDrafts from a fetched web page.

Cheap model first, gpt-4o only when mini comes back empty or unparseable on a
page whose search snippet plainly promised events (05-decisions: batch cost).
Tests patch `_client` (see tests/conftest.py).
"""

import json
import re
from datetime import date
from urllib.parse import urljoin

from laiive_shared import EventDraft, EventGroupDraft
from laiive_shared.drafts import entries_from_json, entry_to_draft, strip_fences
from laiive_shared.genres import guess_genres
from laiive_shared.normalize import EVENT_FORMATS, GROUP_KINDS
from loguru import logger
from openai import OpenAI

from config import settings

_client = OpenAI(api_key=settings.openai_api_key)

# v2 spells out what "live music" means. "Skip anything that is not live music"
# alone let every one of Ink Club's ten non-music nights through (tournaments,
# a screen-printing lab, closing-down drinks); with the list below, one or two.
# It keeps 9 to 12 of the page's 12 music nights, varying from run to run: what
# it drops is a night whose title is not the music ("LOCK IN: RESIDENZA
# ARTISTICA", then "a seguire SYNTH CAFE': OPEN JAM"). Placing the list just
# before the page text instead varied the same way. On the other vouched pages
# it dropped four listings and added none: a photo exhibition and a
# science-fair schools day, rightly, and a choir workshop with a live orchestra
# and Druso's "Balera" with no act named, which are arguable. Measured
# 2026-09-19 (evals/inkclub_dates/live_page.py).
EXTRACTION_PROMPT_VERSION = "search-v2"

# How much of a searched page reaches the model. A constant rather than a
# setting: SEARCH_PAGE_MAX_CHARS was never set anywhere, and this is its only
# reader. A vouched agenda is chunked instead — see AGENDA_MAX_CHUNKS.
PAGE_MAX_CHARS = 12000

EXTRACTION_PROMPT = """Extract upcoming live music events from this web page. Today is {today}.
The page was found searching for live music in {city}; its URL is {url}.

The page may be a venue agenda, a listings site, a festival page, or something
irrelevant. Return ONLY real, dated, upcoming live music events. Return JSON of
the form {{"events": [ ... ]}} — an empty list when the page has none — where
each entry carries ONLY the fields you can actually identify:
{{
  "name": string,            // event title if stated (do NOT invent one)
  "artists": [string, ...],  // performing artists/bands/DJs
  "start_at": "YYYY-MM-DDTHH:MM:SS", // resolve relative dates using today's date;
                                     // "YYYY-MM-DD" when no time is stated
  "venue": string,
  "address": string,         // street address if stated
  "city": string,
  "venue_type": "club" | "bar" | "concert_hall" | "arena" | "festival_site" | "open_air" | "other",  // only when the page says so — omit rather than guessing "other"
  "price_min": number,       // OMIT unless a price is stated. 0 means the page
                             // says free/gratis, never "no price found"
  "price_max": number,       // only when a range is stated
  "price_currency": string,  // ISO code (EUR, USD...) only when stated or implied by symbol
  "description": string,     // short description in the page's own words
  "genre": string,           // lowercase-hyphenated slug, e.g. "indie-rock"
  "ticket_url": string       // only a URL actually on the page
}}

Rules:
- Skip past events, undated events, and anything that is not live music.
- Live music means a concert or band night, a DJ set, a jam session, or a singer,
  choir or ensemble performing for an audience. It does NOT include, even at a
  music venue: tournaments and games, workshops, courses, laboratories and artist
  residencies, talks, readings and screenings, markets, swap parties and clothes
  exchanges, drinks or closing nights (for example "ultimo giro"), and parties
  with no music act named. When an entry mixes the two (a swap party with a DJ
  set, a residency followed by an open jam), keep it, and name the music act.
- One entry per event. Omit any field that is not present. NEVER invent data.
- Numbers for prices — no currency symbols.
- A missing price is not a free event. Leave price_min out entirely unless the
  page states an amount or says the entry is free.
- JSON only. No explanation, no markdown fences.
{hint}
Page text:
{text}"""


# How a vouched page is read, and the three ways that were built, measured and
# thrown away first (2026-09-19; Eppen's first music page, ~48 events, truth
# read off the page's own date lines; and evals/inkclub_dates).
#
# The model skims a long list: asked for all of Eppen at once it returned 16.
# It has to be shown less at a time — and everything turns on WHERE the text is
# cut, because the model is only reliable asked one plain question about one
# block of whole entries:
#
# - Overlapping character windows: full recall, wrong dates. An entry's date
#   sits on its own line above its title, a window's edge falls between the
#   two, and shown a title whose date was cut away the model gave it the NEXT
#   entry's date and carried the slip on: 2 wrong of 48 at one cut, 9 of 41 at
#   another. Margins, line-snapped cuts and telling it the text was a slice
#   changed nothing.
# - The whole page in every call, events asked for twelve at a time ("the next
#   twelve after «X»"): right dates, until the page ran out. Asked for more
#   when there was no more, it did not answer "none" — it re-listed March's
#   nights with May dates, and on a stale page invented "HIP HOP NIGHT" and
#   "REGGAE PARTY" outright. Resuming by exclusion instead ("not in this
#   list") stopped at 21 of 48.
#
# So: cut ONLY at a line that opens with a date, which in a date-first listing
# is where an entry begins. Every chunk is whole entries, no overlap, one plain
# question each, and nothing that asks for "more". The size is measured too:
# chunks of 4,000 characters (a dozen entries) brought back 39 of Eppen's 48,
# 2,500 brought 41, and 1,500 — four or five entries — all 48. Every date
# right at every size, nothing invented, and the same answer run after run.
AGENDA_CHUNK_CHARS = 1500
# ponytail: a ceiling on calls per page (~45,000 characters). What falls off is
# the END. A page that long is long because it carries an archive, and an
# archive is worse read than unread: Daste's 2021 entries give a day and no
# year ("Il 16 novembre") and were dated as upcoming. Such a source says where
# its programme is (learning.SEED_SOURCES, `tail_chars`) instead of this
# growing.
AGENDA_MAX_CHUNKS = 30

# A date, in the ways a listing writes one: 2026-09-19, 18.09 or 18/09/2026,
# "19 settembre" / "19 Sab Settembre" / "Sept 19", and "sab 19" or "GIO 2club".
# Deliberately loose: it finds where entries begin and tells a listing from a
# page whose dates were lost on the way here. It never supplies a date.
_IT_MONTHS = "gen|feb|mar|apr|mag|giu|lug|ago|set|ott|nov|dic"
_EN_MONTHS = "jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec"
# Only the French months the Italian and English prefixes miss (Marseille,
# scheduled 2026-10-14): "mars", "sept", "oct" and the rest already match.
_FR_MONTHS = "fév|avr|mai|juin|juil|août|déc"
# And the Spanish and Catalan ones the others miss (enero, abril, desembre):
# since every page is gated on its dates (2026-10-20), a Barcelona or Girona
# listing must not read as dateless.
_ES_CA_MONTHS = "ene|abr|des"
# And the Portuguese ones (Lisboa and Porto, 2026-12-24): fevereiro, outubro,
# dezembro. "out" only as the whole abbreviation, or "5 outdoor stages" would
# be a date.
_PT_MONTHS = "fev|outubro|out(?![a-z])|dez"
# Catalan weekdays (Girona, 2026-10-25): "Dissabte 24 d'octubre" heads a day
# of entries that carry only their hour. "dim" already covers Dimarts and
# Dimecres beside dimanche.
_WEEKDAYS = "lun|mar|mer|gio|ven|sab|dom|jeu|sam|dim|dil|dij|div|dis|diu"
_MONTHS = f"{_IT_MONTHS}|{_EN_MONTHS}|{_FR_MONTHS}|{_ES_CA_MONTHS}|{_PT_MONTHS}"
_DATE = re.compile(
    r"\b\d{4}-\d{2}-\d{2}\b"
    r"|\b(?:0?[1-9]|[12]\d|3[01])[./](?:0?[1-9]|1[0-2])(?![\d:])"
    # "24 de octubre", "24 d'octubre": the Spanish and Catalan "of".
    rf"|\b\d{{1,2}}°?\s+(?:de\s+|d['’])?(?:(?:{_WEEKDAYS})[a-zì]*\s+)?(?:{_MONTHS})[a-z]*\b"
    # "Thu: Nov 5" (19hz.info) opens with its weekday, so it is one alternative.
    rf"|\b(?:(?:mon|tue|wed|thu|fri|sat|sun)[a-z]*[:.,]?\s+)?(?:{_EN_MONTHS})[a-z]*\s+\d{{1,2}}(?!\d)"
    rf"|\b(?:{_WEEKDAYS})[a-zì]*\.?\s+\d{{1,2}}(?!\d)",
    re.IGNORECASE,
)


def _dated(text: str) -> bool:
    """Whether the text carries dates at the rate a listing does.

    One for every 2,000 characters, which every vouched page clears many times
    over (Eppen one per 340, Dieci10 one per 520, Druso one per 70). What does
    not clear it is a page whose dates were stripped before it got here:
    Tavily's advanced extract sometimes answers with its basic text, and
    Eppen's then has 2 date-like tokens in 10,854 characters. Read anyway, the
    model invents a date for every title — Oct 1, Oct 2, Oct 3, down the list.

    Measured on the words only: an inline image is thousands of base64
    characters and no date, and it made Vinile Torino's dated home page read
    as dateless (2026-10-20).
    """
    words = _DATA_URI.sub("", text)
    return len(_DATE.findall(words)) * 2000 >= len(words)


_DATA_URI = re.compile(r"data:[\w/+.-]+;base64,[A-Za-z0-9+/=]+")


def _entry_chunks(text: str) -> list[str]:
    """The text in chunks of whole entries: cut only where a line opens with a date."""
    chunks: list[str] = []
    current = ""
    for line in text.splitlines(keepends=True):
        # A table row or list item opens with its markup, not its date:
        # Tavily renders the Girona programme as "| Dissabte 24 d'octubre |".
        opens_entry = _DATE.match(line.lstrip(" |-*#>")) is not None
        if opens_entry and current and len(current) + len(line) > AGENDA_CHUNK_CHARS:
            chunks.append(current)
            current = ""
        current += line
    chunks.append(current)
    return chunks[:AGENDA_MAX_CHUNKS]


def _extract_with_fallback(
    text: str, *, url: str, city: str, hint: str
) -> list[EventDraft]:
    drafts = _extract(settings.extraction_model, text, url=url, city=city, hint=hint)
    if drafts is None:  # unparseable reply — the one "low confidence" signal we trust
        logger.info(f"Falling back to {settings.extraction_fallback_model} for {url}")
        drafts = _extract(
            settings.extraction_fallback_model, text, url=url, city=city, hint=hint
        )
    return drafts or []


def extract_events_from_page(
    text: str,
    *,
    url: str,
    city: str,
    hint: str = "",
    vouched: bool = False,
    date_first: bool = False,
) -> list[EventDraft]:
    """LLM extraction over one page's text; [] when the page has no events.

    `hint` is whatever search_sources holds for this page's domain — a note
    about how that particular site lays its listings out. Empty for a domain
    nobody has written one for, which is all of them until somebody does.

    `vouched` is a page somebody vouched for. It is refused when its text has
    lost its dates (see _dated), because then every date would be invented.
    `date_first` is the source saying its entries OPEN with their date, which
    is what lets a long listing be read in chunks of whole entries (see
    AGENDA_CHUNK_CHARS). It is the source's to say, and not guessed: on a page
    that puts the title first, a cut at a date line parts every title from its
    date. Anything else is one call over the first page_max_chars.
    """
    if not _dated(text):
        # Every page, not only a vouched one (owner, 2026-10-20): Temporada
        # Alta's programme carries no date at all, and read anyway it came
        # back as four nights on consecutive days from tomorrow, which a sweep
        # then writes on its own. Loud for a vouched page, because read in
        # silence as "nothing on" is how Daste and Druso went unnoticed for
        # weeks; a search hit without dates is just not a listing.
        (logger.warning if vouched else logger.info)(
            f"{url}: its text carries almost no dates, so it was not read - "
            "any date taken from it would be invented."
        )
        return []
    if not (vouched and date_first):
        drafts = _extract_with_fallback(
            text[:PAGE_MAX_CHARS], url=url, city=city, hint=hint
        )
    else:
        drafts = []
        for chunk in _entry_chunks(text):
            drafts.extend(_extract_with_fallback(chunk, url=url, city=city, hint=hint))
    drafts = add_genres(add_formats(drafts), url)
    return add_groups(drafts, text[:GROUP_PAGE_HEAD_CHARS], url)


def add_genres(drafts: list[EventDraft], url: str) -> list[EventDraft]:
    """A genre for each draft whose page named none, when the model is sure.

    Its own call, like the formats, so it cannot lose an event. gpt-4o, not
    mini: on 60 genre-less events of the graph (2026-11-06) mini was sure of
    21, two of them "christmas"; gpt-4o of 37, 36 of them right
    (plans/genres.md, step 7).
    """
    bare = [d for d in drafts if not d.genre]
    events = [
        {
            k: v
            for k, v in {
                "name": d.name,
                "artists": d.artists,
                "venue": d.venue,
                "description": (d.description or "")[:300],
                "url": url,
            }.items()
            if v
        }
        for d in bare
    ]
    for i, genre in guess_genres(
        _client, settings.extraction_fallback_model, events
    ).items():
        bare[i].genre = genre
    return drafts


# Its own call, after extraction, not two more fields in EXTRACTION_PROMPT:
# asked there, the model kept 10 of Ink Club's 12 music nights in four runs,
# against 11 and 12 without (2026-10-13, evals/inkclub_dates/live_page.py). Here
# it only labels events already found, so it cannot lose one.
FORMAT_PROMPT = """For each live music event below, say what kind of night it is,
from its name and description only.

Kinds: {formats}.

Return JSON {{"formats": [{{"i": number, "format": kind, "words": string}}, ...]}}
where "words" are the one to three words that name the kind of night, copied
exactly ("DJ set", "jamsession", "tributo", "musical brunch"). The kind is never
the style of music: "Tributo a Vasco Rossi" is "tribute", and "world music" is
no kind. Use "other" for a kind not in the list, still with its words. Leave an
event out when no word names its kind; an event's own name is not that word.
JSON only.

Events:
{events}"""


def add_formats(drafts: list[EventDraft]) -> list[EventDraft]:
    """Fill format and format_words on drafts whose name or description says it.

    Best effort: a failed call leaves the drafts as they were, because an
    event without a format is still an event.
    """
    if not drafts:
        return drafts
    events = "\n".join(
        json.dumps(
            {
                "i": i,
                "name": d.name or ", ".join(d.artists),
                "description": (d.description or "")[:300],
            },
            ensure_ascii=False,
        )
        for i, d in enumerate(drafts)
    )
    try:
        response = _client.chat.completions.create(
            model=settings.extraction_model,
            messages=[
                {
                    "role": "user",
                    "content": FORMAT_PROMPT.format(
                        formats=", ".join(EVENT_FORMATS), events=events
                    ),
                }
            ],
            temperature=0.0,
            response_format={"type": "json_object"},
        )
        rows = json.loads(response.choices[0].message.content)["formats"]
    except Exception as e:  # noqa: BLE001 - formats are optional
        logger.warning(f"Format labelling failed: {e}")
        return drafts
    for row in rows:
        try:
            draft = drafts[int(row["i"])]
        except (KeyError, IndexError, TypeError, ValueError):
            continue
        draft.format = row.get("format") or None
        draft.format_words = row.get("words") or None
    return drafts


# The festival a page's nights belong to, and the stage each is on
# (docs/plans/done/event-groups-and-scenarios.md, step 3b). Its own call after the
# extraction, like the formats and for the same reason: it labels nights
# already found, so it cannot lose one.
GROUP_PROMPT_VERSION = "groups-v1"
# Where a festival names itself: the page's title and its first lines.
GROUP_PAGE_HEAD_CHARS = 1500

GROUP_PROMPT = """These live music events were read off one web page. Say which of
them are part of a named festival, town celebration, convention or series, and
which stage each one is on.

Page URL: {url}
The start of the page:
{head}

Kinds: {kinds}.

Return JSON {{"groups": [{{"name": string, "kind": kind, "aliases": [string, ...], "members": [number, ...]}}, ...], "stages": [{{"i": number, "stage": string}}, ...]}}

Rules:
- A group only when the page names one: the page is the festival's or the
  series' own page, an event is said to be part of it, or the event's own name
  carries it ("Club to Club 2026 - Opening Night"). A venue's agenda, season or
  monthly programme is NOT a group unless the page gives it a name of its own
  ("Temporada Alta", "Oltre le Barre Fest").
- The name without its year or edition: "Club to Club 2026" is "Club to Club",
  "XXV Festival de Jazz de Barcelona" is "Festival de Jazz de Barcelona".
- aliases: only other names the page itself writes for the same festival
  ("C2C"). Never make one up.
- members: the numbers of the events that are part of it. Leave out an event
  the page does not tie to it.
- A stage only when the page writes a stage or room name for that event ("Sala
  Gialla", "Main Stage", "Sala 2"). Never the venue's own name.
- Nothing like that on the page: {{"groups": [], "stages": []}}.
JSON only.

Events:
{events}"""


def add_groups(drafts: list[EventDraft], head: str, url: str) -> list[EventDraft]:
    """Fill group and stage on drafts whose page names them.

    Best effort, like add_formats: a failed call leaves the drafts as they
    were, because a night with no festival is still a night.
    """
    if not drafts:
        return drafts
    events = "\n".join(
        json.dumps(
            {
                "i": i,
                "name": d.name or ", ".join(d.artists),
                "venue": d.venue,
                "start_at": (d.start_at or "")[:10],
                "description": (d.description or "")[:200],
            },
            ensure_ascii=False,
        )
        for i, d in enumerate(drafts)
    )
    try:
        response = _client.chat.completions.create(
            model=settings.extraction_model,
            messages=[
                {
                    "role": "user",
                    "content": GROUP_PROMPT.format(
                        url=url, head=head, kinds=", ".join(GROUP_KINDS), events=events
                    ),
                }
            ],
            temperature=0.0,
            response_format={"type": "json_object"},
        )
        data = json.loads(response.choices[0].message.content)
        groups, stages = data.get("groups") or [], data.get("stages") or []
    except Exception as e:  # noqa: BLE001 - groups are optional
        logger.warning(f"Group labelling failed: {e}")
        return drafts
    for row in groups:
        try:
            group = EventGroupDraft(
                name=row["name"],
                kind=row.get("kind"),
                aliases=[a for a in row.get("aliases") or [] if isinstance(a, str)],
            )
        except (KeyError, TypeError, ValueError):
            continue
        # A number off the list is the model's slip, not a reason to drop the
        # nights it did number right.
        members = [
            drafts[i]
            for i in row.get("members") or []
            if isinstance(i, int) and 0 <= i < len(drafts)
        ]
        if not group.name.strip():
            continue
        for draft in members:
            draft.group = draft.group or group
    for row in stages:
        i = row.get("i") if isinstance(row, dict) else None
        if not (isinstance(i, int) and 0 <= i < len(drafts)) or not row.get("stage"):
            continue
        draft, stage = drafts[i], str(row["stage"]).strip()
        # A stage named like its venue is the venue, not a room inside it.
        if stage and stage.lower() != (draft.venue or "").lower():
            draft.stage = stage
    return drafts


def _extract(
    model: str, text: str, *, url: str, city: str, hint: str = ""
) -> list[EventDraft] | None:
    """One extraction call; None signals a reply we could not parse at all."""
    response = _client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "user",
                "content": EXTRACTION_PROMPT.format(
                    today=date.today().isoformat(),
                    city=city,
                    url=url,
                    text=text,
                    # Its own paragraph when present, nothing at all when not —
                    # an empty "Notes:" heading reads as an instruction to the
                    # model to find something that is not there.
                    hint=(f"\nNotes on this site:\n{hint}\n" if hint else ""),
                ),
            }
        ],
        temperature=0.0,
    )
    content = strip_fences(response.choices[0].message.content.strip())
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        logger.warning(f"Unparseable extraction reply for {url}: {content[:200]}")
        return None
    return [
        draft
        for entry in entries_from_json(data)
        if (draft := entry_to_draft(_ticket_link(entry, url))) is not None
    ]


# A link as the page wrote it: no spaces, no scheme, a "/" or "?" in it.
_RELATIVE_LINK = re.compile(r"[^\s:]*[/?]\S*")


def _ticket_link(entry: dict, url: str) -> dict:
    """The entry with a ticket link written relative to its page ("/en/placebo",
    "programacio_fitxa.php?idReg=5758": most of the 82 ticket links in the
    graph that were not addresses on 2026-10-30)
    made absolute against the page. Button words and bare domains are left
    as they are, for entry_to_draft to drop."""
    link = entry.get("ticket_url")
    if isinstance(link, str) and _RELATIVE_LINK.fullmatch(link.strip()):
        return {**entry, "ticket_url": urljoin(url, link.strip())}
    return entry
