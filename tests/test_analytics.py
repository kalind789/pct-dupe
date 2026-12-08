"""Checks on the rating, xG and leaderboard logic, using made-up matches."""

import pandas as pd
import pytest

from pct_dupe.analytics import rating, rivalry
from pct_dupe.analytics.events import parse_events
from pct_dupe.analytics.tables import player_matches
from pct_dupe.analytics.xg import add_xg, fit_shot_values


def player(name="a", position="forward", events="", **fields) -> dict:
    base = {"playername": name, "pos": position, "secondsPlayed": "5400", "match_event_aggregate_0": events}
    return base | {key: str(value) for key, value in fields.items()}


def table(*players: dict) -> pd.DataFrame:
    matches = [{"matchId": str(i), "players": {"1": {"p": p}}} for i, p in enumerate(players)]
    return add_xg(player_matches(matches))


def rated(*players: dict) -> pd.DataFrame:
    return rating.rate(table(*players))


def test_parse_events_merges_buckets():
    assert parse_events({"match_event_aggregate_0": "6:2,30:1", "match_event_aggregate_1": "6:1"}) == {6: 3, 30: 1}


def test_identical_players_start_at_base():
    result = rated(*[player() for _ in range(3)])
    assert result["rating"].tolist() == pytest.approx([rating.BASE] * 3)


def test_goals_add_points_and_rating_is_capped():
    result = rated(player(), player(goals=1, shots=1), player(goals=20, shots=20))
    assert result["rating"][1] > result["rating"][0]
    assert result["rating"][2] == rating.HIGHEST


def test_breakdown_adds_up_to_rating():
    result = rated(player(), player(goals=9, assists=4, shots=9, events="30:5,6:2"), player(redcards=1))
    for _, row in result.iterrows():
        assert rating.BASE + sum(points for _, points in rating.breakdown(row)) == pytest.approx(row["rating"], abs=0.02)


def test_fewer_fouls_is_better():
    result = rated(player(events="2:3"), player())
    assert result["Discipline"][1] > result["Discipline"][0]


def test_small_samples_are_shrunk():
    one_of_one = player(passesmade=1, passattempts=1)
    many = player(passesmade=19, passattempts=20)
    poor = player(passesmade=5, passattempts=20)
    result = rated(one_of_one, many, poor)
    assert result["pct_pass_completion"][1] > result["pct_pass_completion"][0]


def test_no_attempts_is_neutral():
    result = rated(player(), player(tacklesmade=1, tackleattempts=2))
    assert result["pct_tackle_success"][0] == 50


def test_short_appearance_is_not_rated():
    result = rated(player(), player() | {"secondsPlayed": "120"})
    assert pd.isna(result["rating"][1])


def test_xg_falls_back_to_overall_rate_with_few_shots():
    rows = table(player(goals=1, shots=2, events="13:2"), player(goals=0, shots=2, events="18:2"))
    assert fit_shot_values(rows) == (0.25, 0.25)


def test_crown_goes_to_best_average_rating():
    rows = rated(*[player("good", goals=2, shots=2)] * 3, *[player("other")] * 3)
    standings = rivalry.standings(rows, rivalry.CROWNS[0])
    assert standings.iloc[0]["player"] == "good"


def test_xg_values_box_shots_above_outside_shots():
    box = [player(goals=1, shots=2, events="13:2")] * 20
    outside = [player(goals=0, shots=2, events="18:2")] * 20
    inside_value, outside_value = fit_shot_values(table(*box, *outside))
    assert inside_value == pytest.approx(0.5)
    assert outside_value == pytest.approx(0, abs=1e-9)
