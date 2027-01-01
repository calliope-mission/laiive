"""The deeper search's merge, review and writer selection. No test reaches a live system."""

import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

from agent.scripts.deep_search import doubts, merge, review, write

FIRST, LAST = date(2026, 12, 24), date(2027, 2, 28)
GUARD = Path(__file__).parents[3] / ".claude" / "hooks" / "deep_search_guard.py"
WEEK = GUARD.parents[2] / "services" / "search" / "data" / "deep" / "2026-12-31"


def deep(name, day, venue, **more):
    row = {
        "name": name,
        "artists": [],
        "date": day,
        "time": None,
        "venue": venue,
        "town": "Porto",
    }
    row.update(
        origin="rock",
        n=more.pop("n", 0),
        source_url="https://hall.example/agenda",
        **more,
    )
    return row


def graph(events=(), halls=()):
    return {
        "events": [
            {"name": n, "start_at": s, "venue": v, "city": c} for n, s, v, c in events
        ],
        "halls": [{"venue": v, "city": c} for v, c in halls],
    }


def merged_of(rows, sweep=(), events=()):
    return merge.merge_city(
        "Porto", list(rows), list(sweep), graph(events), FIRST, LAST
    )


def final_of(rows, rules=None, halls=(), **more):
    merged = merged_of(rows)
    rules = {"city": "Porto", **(rules or {})}
    return review.review_city(merged, rules, graph(halls=halls), **more)


def test_a_hall_key_drops_the_words_every_hall_has():
    assert merge.vkey("Sala Apolo Barcelona") == merge.vkey("Apolo") == "apolo"
    assert merge.vkey("Sala But Madrid") == merge.vkey("Sala But") == "but"
    assert merge.vkey("The Club") == "the club"  # nothing left: the plain name stands


def hall_file(**night):
    night = {"date": "2027-01-10", "name": "Ánimas de Índigo", **night}
    return json.dumps([{"venue": "Hard Club", "nights": [night]}], ensure_ascii=False)


def test_a_readers_files_become_one_row_a_night(tmp_path):
    hall = {"venue": "Hard Club", "town": "Porto", "kind": "concert"}
    nights = [
        {"date": "2027-01-10", "name": "Capicua", "artists": ["Capicua"]},
        {"date": "2027-01-11", "name": "Vinyl Night", "kind": "party"},
    ]
    files = {
        "listings-agenda": [{"venue": "Fira", "date": "2027-01-12", "name": "B"}],
        "rock-hard-club": [{**hall, "nights": nights}, {**hall, "nights": []}],
    }
    for stem, entries in files.items():
        (tmp_path / f"{stem}.json").write_text(json.dumps(entries), encoding="utf-8")
    rows = merge.load_parts(tmp_path)
    assert [(r["origin"], r["n"], r["name"], r["kind"]) for r in rows] == [
        ("rock", "hard-club-0", "Capicua", "concert"),
        ("rock", "hard-club-1", "Vinyl Night", "party"),
        ("listings", "agenda-0", "B", None),
    ]
    assert [r["artists"] for r in rows] == [["Capicua"], [], []]


@pytest.mark.parametrize(
    ("path", "content", "refused_for"),
    [
        (WEEK / "porto/parts/rock-hard-club.json", hall_file(), None),
        (WEEK / "porto/addresses.json", "[]", None),
        (WEEK / "porto/decisions.json", "[]", "you may only write"),
        (WEEK / "porto/parts/../../../../../agent/x.json", "[]", "you may only write"),
        (GUARD.parents[2] / ".git/hooks/post-checkout", "x", "you may only write"),
        (WEEK / "porto/parts/rock-a.json", '[{"venue" "A"}]', "Not valid JSON"),
        (WEEK / "porto/parts/rock-a.json", hall_file(name=""), "without a `name`"),
        (WEEK / "porto/parts/rock-a.json", hall_file(date="Thursdays"), "'Ánimas de"),
        (None, None, "could not read this write"),
    ],
)
def test_the_guard_keeps_a_reader_to_its_own_files(path, content, refused_for):
    """Exit code 2 is the only one that stops the write: anything else lets it through."""
    wanted = {"file_path": str(path), "content": content} if path else None
    asked = json.dumps({"tool_input": wanted}, ensure_ascii=False).encode()
    done = subprocess.run([sys.executable, GUARD], input=asked, capture_output=True)
    assert done.returncode == (2 if refused_for else 0)
    assert (refused_for or "") in done.stderr.decode()


def test_a_night_the_graph_holds_is_dropped_as_a_twin():
    events = [("Capicua ao vivo", "2027-01-10T21:30:00", "Hard Club", "Porto")]
    merged = merged_of(
        [deep("Capicua", "2027-01-10", "Hard Club Porto")], events=events
    )
    assert merged["kept"] == []
    assert merged["dropped"][0]["why"].startswith(
        "twin: same day, name and hall (graph)"
    )


def test_a_hall_filed_under_its_own_town_is_checked_there_too():
    # Fabrik is in Humanes de Madrid; a listing of Madrid calls it a Madrid club.
    row = dict(deep("CODE 182", "2027-02-13", "FABRIK"), town="Madrid")
    held = graph([("CODE 182", "2027-02-13T20:00:00", "Fabrik", "Humanes de Madrid")])
    towns = merge.load_rules("madrid")["hall_town"].values()
    merged = merge.merge_city("Madrid", [row], [], held, FIRST, LAST, towns)
    assert merged["kept"] == []


def test_a_set_after_midnight_is_the_twin_of_the_evening_before():
    events = [("Dj Nobu", "2027-01-09T23:00:00", "Gare Porto", "Porto")]
    late = deep("Dj Nobu", "2027-01-10", "Gare", time="02:00")
    assert merged_of([late], events=events)["kept"] == []


def test_another_act_in_the_same_hall_that_day_is_kept():
    events = [("Capicua", "2027-01-10T21:30:00", "Hard Club", "Porto")]
    merged = merged_of([deep("Mão Morta", "2027-01-10", "Hard Club")], events=events)
    assert [row["name"] for row in merged["kept"]] == ["Mão Morta"]


def test_a_row_outside_the_window_or_with_no_hall_is_dropped():
    rows = [
        deep("Old", "2026-11-01", "Hard Club"),
        deep("Nowhere", "2027-01-10", "", n=1),
    ]
    assert [row["why"] for row in merged_of(rows)["dropped"]] == [
        "no date or outside the window",
        "no name or no hall",
    ]


def test_a_sweep_row_keeps_what_its_deep_twin_knew():
    report = {
        "id": "report-one-of-porto",
        "city": "Porto",
        "candidates": [
            {"dedup_status": "new", "source_url": "https://www.songkick.com/x",
             "draft": {"name": "Capicua", "start_at": "2027-01-10", "venue": "Hard Club", "city": "Porto"}},
            {"dedup_status": "exists", "draft": {"name": "Known", "start_at": "2027-01-11"}},
        ],
    }  # fmt: skip
    sweep = merge.sweep_rows(report, {})
    assert [(row["id"], row["sweep_verdict"], row["sweep_code"]) for row in sweep] == [
        ("report-o-0", "doubt", "unjudged")
    ]
    twin = deep("Capicua", "2027-01-10", "Hard Club", time="21:30", address="Rua X 1")
    merged = merged_of([twin], sweep=sweep)
    assert merged["kept"] == []
    assert merged["sweep"][0]["also"][0]["time"] == "21:30"

    merged["report_id"] = report["id"]
    final = review.review_city(merged, {"city": "Porto"}, graph(), report)
    assert final[0]["verdict"] == "keep"  # a deep row confirms the row nobody judged
    assert final[0]["draft"]["start_at"] == "2027-01-10T21:30:00"
    assert final[0]["draft"]["address"] == "Rua X 1"


def test_the_judges_words_become_keep_doubt_and_out():
    report = {"id": "report-one-of-porto", "city": "Porto", "candidates": [
        {"dedup_status": "new", "draft": {"name": "A", "start_at": "2027-01-10T20:00:00", "venue": "Fira"}},
        {"dedup_status": "new", "draft": {"name": "B", "start_at": "2027-01-11T20:00:00", "venue": "Fira"}},
    ]}  # fmt: skip
    review_file = {
        "report-o-0": {"verdict": "publish"},
        "report-o-1": {"verdict": "reject"},
    }
    assert [row["sweep_verdict"] for row in merge.sweep_rows(report, review_file)] == [
        "keep",
        "out",
    ]


def test_a_sweep_row_with_no_hall_is_out_and_leaves_its_deep_twin():
    """Two of seven cities had one on 2026-12-24; `review` stopped at it, unjudged."""
    report = {"id": "report-one-of-porto", "city": "Porto", "candidates": [
        {"dedup_status": "new", "draft": {"name": "Capicua ao vivo", "start_at": "2027-01-10T20:00:00", "venue": None}},
    ]}  # fmt: skip
    sweep = merge.sweep_rows(report, {})
    merged = merged_of([deep("Capicua ao vivo", "2027-01-10", "Hard Club")], sweep)
    final = review.review_city(merged, {"city": "Porto"}, graph(), report)
    assert [(row["key"], row["verdict"]) for row in final] == [("rock-0", "keep")]


def sweep_report(*drafts, city="Porto"):
    """A waiting report of the sweep, every row new."""
    page = "https://hall.example/agenda"
    return {
        "id": "report-one-of-porto",
        "city": city,
        "status": "dry_run",
        "created_at": "2026-12-30T06:00:00",
        "candidates": [
            {"dedup_status": "new", "source_url": page, "draft": draft}
            for draft in drafts
        ],
    }


def test_a_sweep_night_the_graph_words_differently_is_not_written_again():
    """24 nights went in twice on 2026-12-24: only the agents' rows met the graph."""
    at = {"start_at": "2027-01-13", "venue": "Le Cepac Silo", "city": "Marseille"}
    names = ["La Rue Kétanou, Tournée", "Autre Groupe"]
    report = sweep_report(*({"name": name, **at} for name in names), city="Marseille")
    held = graph([("La Rue Ketanou", "2027-01-13T20:30:00", at["venue"], at["city"])])
    judged = {f"report-o-{n}": {"verdict": "publish"} for n in range(2)}
    sweep = merge.sweep_rows(report, judged)
    merged = merge.merge_city("Marseille", [], sweep, held, FIRST, LAST)
    rules = {"city": "Marseille"}
    final = review.review_city(merged, rules, held, report)
    assert [(item["verdict"], item["group"]) for item in final] == [
        ("out", "the graph already holds this night"),
        ("keep", ""),
    ]
    # The owner's answer on one row outranks this rule too.
    answered = {"keys": {"sweep-0": "keep"}}
    final = review.review_city(merged, rules, held, report, answered)
    assert final[0]["verdict"] == "keep"


def test_a_sweep_night_past_or_with_no_date_is_out():
    """Girona's newest waiting report was two months old on 2026-12-30."""
    days = ["2026-10-25T21:00:00", None, "2027-01-10T21:00:00"]
    drafts = [{"name": "Act", "start_at": day, "venue": "Hard Club"} for day in days]
    merged = merged_of([], sweep=merge.sweep_rows(sweep_report(*drafts), {}))
    assert [row["sweep_verdict"] for row in merged["sweep"]] == ["out", "out", "doubt"]


def test_a_town_no_agent_searches_is_merged_from_the_sweep_alone(
    tmp_path, monkeypatch, capsys
):
    draft = {"name": "Coro", "start_at": "2027-01-06", "venue": "Piazza Cavour"}
    week = {"graph": graph(), "reports": [sweep_report(draft, city="Chieri")]}
    for name, data in week.items():
        (tmp_path / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")
    asked = ["merge", str(tmp_path), "chieri", "--from", "2026-12-31"]
    monkeypatch.setattr(sys, "argv", asked)
    assert merge.main() == 0
    merged = merge.read_json(tmp_path / "chieri" / "merged.json")
    assert [row["name"] for row in merged["sweep"]] == ["Coro"]
    assert "sweep report: 2026-12-30" in capsys.readouterr().out


@pytest.mark.parametrize(
    "rules, row, wanted",
    [
        ("chieri", {"source_url": "https://www.casadeljazz.com/x"}, "out"),
        ("pinerolo", {"venue": "Tempio Valdese", "town": "Rorà"}, "doubt"),
        ("pinerolo", {"venue": "Vie del borgo", "town": "Pomaretto"}, "out"),
        ("pinerolo", {"venue": "Teatro Regio", "town": "Torino"}, "out"),
        ("ivrea", {"name": "Quinto concerto"}, "doubt"),
        ("torino", {"venue": "Teatro Concordia"}, "Teatro della Concordia, Venaria Reale"),
        ("pinerolo", {"venue": "Fondazione Accademia di Musica"}, "Accademia di Musica, Pinerolo"),
        ("marseille", {"venue": "THEATRE DU JEU DE PAUME"}, "Théâtre du Jeu de Paume, Aix-en-Provence"),
        ("marseille", {"venue": "Grande Salle"}, "out"),
        ("girona", {"venue": "Sala La Mirona de Salt"}, "La Mirona, Salt"),
    ],
)  # fmt: skip
def test_a_town_only_the_sweep_reads_keeps_what_its_reports_taught(rules, row, wanted):
    rules = merge.load_rules(rules)
    row = {**deep("Act", "2027-01-10", "Duomo"), "town": rules["city"], **row}
    item = final_of([row], rules)[0]
    kept = f"{item['draft']['venue']}, {item['draft']['city']}"
    assert (kept if item["verdict"] == "keep" else item["verdict"]) == wanted


def test_a_hall_takes_the_name_the_graph_holds():
    final = final_of(
        [deep("Capicua", "2027-01-10", "hard club porto")],
        halls=[("Hard Club", "Porto")],
    )
    assert final[0]["draft"]["venue"] == "Hard Club"


@pytest.mark.parametrize("last", ["Sala Apolo", "Teatre Apolo"])
def test_of_two_graph_halls_under_one_key_the_busier_names_the_row(last):
    """The last hall listed used to win: Teatre Apolo, for Sala Apolo's nights."""
    names = sorted(["Sala Apolo", "Teatre Apolo"], key=lambda name: name == last)
    events = [("Act", "2027-01-09T21:00:00", "Sala Apolo", "Barcelona")]
    held = graph(events, [(name, "Barcelona") for name in names])
    rows = [
        dict(deep(f"Act {n}", "2027-01-10", name, n=n), town="Barcelona")
        for n, name in enumerate(names)
    ]
    final = review.review_city(merged_of(rows), merge.load_rules("barcelona"), held)
    assert [item["draft"]["venue"] for item in final] == names


def test_a_hall_name_set_in_the_rules_is_final_and_may_name_a_stage():
    rules = {"halls": {"Hard Club Sala 2": ["Hard Club", "Sala 2"]}}
    final = final_of([deep("Capicua", "2027-01-10", "Hard Club Sala 2")], rules)
    assert (final[0]["draft"]["venue"], final[0]["draft"]["stage"]) == (
        "Hard Club",
        "Sala 2",
    )


def test_madrids_two_movistar_halls_stay_two():
    halls = ["Movistar Arena", "La Sala del Movistar Arena"]
    rows = [deep(f"Act {n}", "2027-01-10", hall, n=n) for n, hall in enumerate(halls)]
    final = final_of(
        [dict(row, town="Madrid") for row in rows],
        merge.load_rules("madrid"),
        halls=[(hall, "Madrid") for hall in halls],
    )
    assert [item["draft"]["venue"] for item in final] == halls


@pytest.mark.parametrize(
    "source, note, verdict",
    [
        ("https://moeclub.com/agenda", "weekly jam session", "keep"),
        ("https://moeclub.com/agenda", "weekly jam, dates made by rule", "out"),
        ("https://listing.example", "weekly jam session", "out"),
    ],
)
def test_a_weekly_jam_of_madrid_stays_if_the_halls_calendar_dates_it(
    source, note, verdict
):
    row = dict(deep("La Otra Jam", "2027-01-10", "Moe Club", note=note), town="Madrid")
    final = final_of([dict(row, source_url=source)], merge.load_rules("madrid"))
    assert final[0]["verdict"] == verdict


def test_a_night_after_midnight_keeps_its_listed_date():
    draft = final_of([deep("Dj Nobu", "2027-01-10", "Gare", time="02:00")])[0]["draft"]
    assert draft["start_at"] == "2027-01-10T23:59:00"
    assert draft["description"] == "Starts after midnight, at 02:00."


def test_the_first_rule_that_fits_gives_the_verdict():
    rules = {
        "out_halls": ["Fira de Nadal"],
        "out_towns": ["Lisboa"],
        "groups": [
            {"group": "nightly fado for visitors", "verdict": "out", "venue": "fado"}
        ],
    }
    rows = [
        deep("Fado show", "2027-01-10", "Casa de Fado"),
        deep("Banda", "2027-01-10", "Fira de Nadal", n=1),
        deep("Far away", "2027-01-10", "Lux", n=2, town="Lisboa"),
        deep(
            "Jam",
            "2027-01-10",
            "Bar X",
            n=3,
            note="weekly jam, dates built from the rule",
        ),
        deep("Fine", "2027-01-10", "Hard Club", n=4),
    ]
    verdicts = [(item["verdict"], item["group"]) for item in final_of(rows, rules)]
    assert verdicts == [
        ("out", "nightly fado for visitors"),
        ("out", "not a hall"),
        ("out", "town outside the area"),
        ("out", "dates built from a weekly or daily rule, not read off a calendar"),
        ("keep", ""),
    ]


def test_the_weeks_answer_on_one_row_outranks_the_rules():
    rules = {"out_halls": ["Fira de Nadal"]}
    decisions = {
        "keys": {"rock-0": "keep"},
        "patch": {"rock-0": {"start_at": "2027-01-10T19:00:00"}},
    }
    final = final_of(
        [deep("Banda", "2027-01-10", "Fira de Nadal")], rules, decisions=decisions
    )
    assert (final[0]["verdict"], final[0]["draft"]["start_at"]) == (
        "keep",
        "2027-01-10T19:00:00",
    )


def test_two_rows_that_meet_under_one_hall_name_leave_one():
    rules = {"halls": {"Maus Hábitos": "Maus Habitos"}}
    rows = [
        deep("Noite A", "2027-01-10", "Maus Hábitos"),
        deep("Noite A.", "2027-01-10", "Xpto", n=1),
    ]
    rows[1]["venue"] = "Maus Habitos"
    merged = {"city": "Porto", "sweep": [], "kept": [dict(r, flags=[]) for r in rows]}
    final = review.review_city(merged, {"city": "Porto", **rules}, graph())
    assert [item["verdict"] for item in final] == ["keep", "out"]
    assert final[1]["group"] == "twin after hall names were merged"


def auditori(name, hall, n=0, **more):
    row = deep(name, "2027-01-13", hall, n=n, **more)
    return dict(row, town="Barcelona")


SALA_1, CITY_LIST = "L'Auditori, Sala 1 Pau Casals", "L'Auditori de Barcelona"


def test_one_concert_under_two_wordings_of_its_hall_is_one_night():
    """27 nights of L'Auditori went in twice on 2026-12-24: the hall's page, the city's list."""
    rows = [
        auditori("Jove Capella Reial de Catalunya", SALA_1),
        auditori('Concert "Jove Capella Reial de Catalunya"', CITY_LIST, 1, time="19:00", price_min=25),
        auditori("Heroica de Beethoven", CITY_LIST, 2),
    ]  # fmt: skip
    assert len(merged_of(rows)["kept"]) == 3  # the merge sees two halls
    first, second, other = final_of(rows, merge.load_rules("barcelona"))
    assert (second["verdict"], second["group"]) == (
        "out",
        "twin after hall names were merged",
    )
    assert (first["verdict"], other["verdict"]) == ("keep", "keep")
    # The row that stays has the hour and the price that only its twin knew.
    assert first["draft"]["start_at"] == "2027-01-13T19:00:00"
    assert (first["draft"]["price_min"], first["confirmed_by"]) == (25, 1)


@pytest.mark.parametrize(
    ("note", "decisions", "wanted"),
    [
        # A doubt joins the sure row, whichever comes first.
        ("time unclear", {}, ["out", "keep"]),
        # A row the rules put out takes nobody with it.
        ("weekly, by rule", {}, ["out", "keep"]),
        # The owner's answer on one row outranks this rule too.
        (None, {"keys": {"rock-1": "keep"}}, ["keep", "keep"]),
    ],
)
def test_of_two_wordings_the_surer_row_stays(note, decisions, wanted):
    rows = [
        auditori("Trio Orelon", SALA_1, note=note),
        auditori('Concert "Trio Orelon"', CITY_LIST, 1),
    ]
    final = final_of(rows, merge.load_rules("barcelona"), decisions=decisions)
    assert [item["verdict"] for item in final] == wanted


def test_a_night_the_graph_knows_by_its_artists_is_not_written_again():
    """The graph called it "Boof", the sweep by its headliner."""
    row = deep("Dreamhouse NYE ft. Lushious Massacr", "2026-12-31", "Public Works")
    held = graph([("Boof", "2026-12-31T21:00:00", "Public Works", "Porto")])
    rules = {"city": "Porto"}
    assert review.review_city(merged_of([row]), rules, held)[0]["verdict"] == "keep"
    held["events"][0]["artists"] = ["Kyruh", "Lushious Massacr"]
    final = review.review_city(merged_of([row]), rules, held)
    assert final[0]["group"] == "the graph already holds this night"


def test_a_price_takes_the_citys_currency():
    rows = [deep("Gig", "2027-01-10", "Jazz Cafe", price_min=12)]
    final = final_of(rows, {"city": "London", "currency": "GBP"})
    assert final[0]["draft"]["price_currency"] == "GBP"


def test_kept_halls_with_no_address_are_listed_for_the_lookup():
    final = final_of(
        [
            deep("A", "2027-01-10", "Hard Club"),
            deep("B", "2027-01-11", "Hard Club", n=1),
        ]
    )
    assert review.halls_without_address(final) == [
        {
            "hall": "Hard Club",
            "town": "Porto",
            "nights": 2,
            "a_source_page": "https://hall.example/agenda",
        }
    ]


def test_the_writer_takes_kept_rows_only_and_skips_the_settled(tmp_path):
    final = final_of(
        [deep("A", "2027-01-10", "Hard Club"), deep("B", "2027-01-11", "Fira", n=1)],
        {"out_halls": ["Fira"]},
    )
    (tmp_path / "porto").mkdir()
    (tmp_path / "porto" / "final.json").write_text(json.dumps(final), encoding="utf-8")
    rows = write.kept_rows(tmp_path, ["porto"])
    assert [row["key"] for row in rows] == ["porto:rock-0"]
    assert not write.problems(rows)
    (tmp_path / "results.tsv").write_text(
        "porto:rock-0\tcreated\tuid\t\nporto:rock-9\terror\t\tboom\n", encoding="utf-8"
    )
    assert write.settled(tmp_path / "results.tsv") == {"porto:rock-0"}


def test_a_doubts_kind_drops_what_is_particular_to_one_row():
    assert doubts.kind_of("town farther out: Monza") == "town farther out"
    assert doubts.kind_of("the searcher was unsure") == "the searcher was unsure"


@pytest.mark.parametrize(
    "path", sorted(merge.RULES.glob("*.json")), ids=lambda p: p.stem
)
def test_every_rules_file_is_well_formed(path):
    rules = merge.load_rules(path.stem)
    assert rules["city"]
    for group in rules.get("groups", []):
        assert group["verdict"] in ("keep", "doubt", "out")
        for field in ("venue", "name", "note", "source", "town", "genre"):
            re.compile(group.get(field, ""))
    review.City(rules)
