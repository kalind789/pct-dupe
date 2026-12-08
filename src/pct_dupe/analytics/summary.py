"""Season totals, per-game values and the decoded-event tables."""

import pandas as pd

from pct_dupe.analytics.events import CATEGORIES, parse_events

SUMMED = [
    "goals", "assists", "shots", "shots_on_target", "xg", "passes_completed", "pass_attempts",
    "tackles_won", "tackle_attempts", "interceptions", "saves", "red_cards", "mom",
]

# Explorer rates: category -> {column label: (numerator columns, denominator columns)}
_SHOT_ZONES = ["On target (box)", "Off target (box)", "On target (outside)", "Off target (outside)"]
RATES = {
    "Shooting": {
        "On target %": (["On target (box)", "On target (outside)"], _SHOT_ZONES),
        "Shots from box %": (["On target (box)", "Off target (box)"], _SHOT_ZONES),
    },
    "Passing": {"Completion %": (["Completed"], ["Completed", "Failed"])},
    "Pass types": {
        "Forward %": (["Forward"], ["Forward", "Forward failed"]),
        "Long %": (["Long"], ["Long", "Long failed"]),
        "Cross %": (["Crosses"], ["Crosses", "Crosses failed"]),
    },
}


def _percent(top: pd.Series, bottom: pd.Series) -> pd.Series:
    """Zero attempts shows as blank, not 0%."""
    return 100 * top / bottom.where(bottom > 0)


def season_table(rated: pd.DataFrame) -> pd.DataFrame:
    """One row per player: average rating, totals and percentages from the totals."""
    totals = rated.groupby("player").agg(
        games=("match_id", "nunique"),
        rating=("rating", "mean"),
        ea_rating=("ea_rating", "mean"),
        **{column: (column, "sum") for column in SUMMED},
    )
    totals["conversion_pct"] = _percent(totals["goals"], totals["shots"])
    totals["pass_pct"] = _percent(totals["passes_completed"], totals["pass_attempts"])
    totals["tackle_pct"] = _percent(totals["tackles_won"], totals["tackle_attempts"])
    totals["finishing"] = totals["goals"] - totals["xg"]
    return totals.reset_index().sort_values("rating", ascending=False, ignore_index=True)


def match_team_totals(table: pd.DataFrame) -> pd.DataFrame:
    """One row per club per match, summed over its human players."""
    return table.groupby(["match_id", "club_id"])[SUMMED].sum().reset_index()


def explorer_table(data: list[dict], club_id: str, category: str, per_game: bool = False) -> pd.DataFrame:
    """One row per player for a category of decoded events, summed or per game."""
    stats = CATEGORIES[category]
    rows = []
    for match in data:
        for player in match["players"].get(club_id, {}).values():
            events = parse_events(player)
            row = {"Player": player["playername"]}
            row.update({label: sum(events.get(i, 0) for i in ids) for label, ids in stats.items()})
            rows.append(row)
    if not rows:
        return pd.DataFrame(columns=["Player", "Games", *stats])

    grouped = pd.DataFrame(rows).groupby("Player")
    totals, games = grouped.sum(), grouped.size()
    result = (totals.div(games, axis=0) if per_game else totals).copy()
    # Rates always come from totals, so averaging doesn't change them.
    for label, (top, bottom) in RATES.get(category, {}).items():
        result[label] = _percent(totals[top].sum(axis=1), totals[bottom].sum(axis=1))
    result.insert(0, "Games", games)
    return result.reset_index()
