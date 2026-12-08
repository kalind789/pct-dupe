"""Storage keeps league and playoff matches apart, on a temporary database."""

from pct_dupe.data.db import load_career, load_matches, save_career, save_matches


def match(match_id: str, timestamp: int) -> dict:
    return {"matchId": match_id, "timestamp": timestamp}


def test_matches_are_tagged_by_competition(tmp_path):
    path = tmp_path / "test.db"
    assert save_matches([match("1", 1)], path) == 1
    assert save_matches([match("2", 2)], path, playoff=True) == 1
    assert save_matches([match("2", 2)], path, playoff=True) == 0
    assert [m["competition"] for m in load_matches(path)] == ["league", "playoff"]


def test_career_keeps_a_snapshot_only_when_totals_change(tmp_path):
    path = tmp_path / "test.db"
    assert load_career(path) is None
    save_career({"games": 1}, path)
    first = load_career(path)
    save_career({"games": 1}, path)
    assert load_career(path) == first
    save_career({"games": 2}, path)
    assert load_career(path)[1] == {"games": 2}
