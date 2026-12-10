from agent.scripts.ops.genre_tree import OVERRIDES, match, tree_score


def g(en, links=1, parents=(), aliases=()):
    return {
        "links": links,
        "parents": list(parents),
        "labels": {"en": en},
        "aliases": list(aliases),
    }


WD = {
    "Q1": g("rock music", 100, ["Q9"]),
    "Q2": g("blues", 90, ["Q9"]),
    "Q3": g("garage rock", 10, ["Q1"], aliases=["garage"]),
    "Q4": g("rock and roll", 50, ["Q1"], aliases=["rock n roll"]),
    "Q5": g("rock", 1),  # a rare item sharing the word: loses to Q1
    "Q9": g("popular music", 200),
    **{q: g(q) for qs in OVERRIDES.values() for q in qs},
}


def test_a_whole_slug_matches_the_most_known_item():
    assert match(["rock"], WD) == {"rock": ["Q1"]}


def test_a_compound_slug_matches_its_longest_parts():
    assert match(["garage-blues-rock-n-roll"], WD) == {
        "garage-blues-rock-n-roll": ["Q3", "Q2", "Q4"]
    }


def test_an_event_format_is_not_a_genre():
    assert match(["workshop", "party"], WD) == {"workshop": [], "party": []}


def test_a_parent_is_close_and_a_shared_bucket_is_not():
    children = {"Q9": {f"Q{i}" for i in range(100)}, "Q1": {"Q3", "Q4"}}
    assert tree_score("Q1", "Q3", WD, children) == 1.0
    assert tree_score("Q3", "Q4", WD, children) == 0.7  # narrow shared parent
    assert tree_score("Q1", "Q2", WD, children) == 0.3  # both under a bucket
