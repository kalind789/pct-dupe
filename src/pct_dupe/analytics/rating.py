"""A match rating from 3 to 10, built the way public rating sites describe theirs.

Everyone starts at 6.5. Two things then move the number:

1. Performance: each category (shooting, passing, ...) compares the player with
   every saved player-match in the same position, both clubs. Above the typical
   level adds points, below it takes them away, weighted by position.
2. Match events: goals, assists, red cards and clean sheets add or take a fixed
   amount.

Sofascore publishes the 6.5 start, the 3-10 range and the kinds of action that
count, but not its weights. The metrics and weights here are our own judgement
calls. Edit them below.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

BASE, LOWEST, HIGHEST = 6.5, 3.0, 10.0
# Points a category set would add if every metric were the best in its position.
SPREAD = 3.0
MIN_MINUTES = 10    # shorter appearances are not rated
MIN_POOL = 20       # positions with fewer saved rows are compared with everyone
PRIOR_ATTEMPTS = 5  # weight of the typical rate when shrinking small samples


@dataclass(frozen=True)
class Metric:
    key: str
    label: str
    top: tuple[str, ...]                 # columns added together
    bottom: tuple[str, ...] = ()         # empty = a count per 90; otherwise a rate
    higher_is_better: bool = True


CATEGORIES: dict[str, tuple[Metric, ...]] = {
    "Shooting": (
        Metric("xg", "xG (zone estimate)", ("xg",)),
        Metric("shots_on_target", "Shots on target", ("shots_on_target",)),
        Metric("shot_accuracy", "Shot accuracy", ("shots_on_target",), ("shots",)),
    ),
    "Creating": (
        Metric("shot_setups", "Shot setups (est.)", ("shot_setups",)),
        Metric("second_assists", "Second assists", ("second_assists",)),
        Metric("through_passes", "Through passes", ("through_passes",)),
    ),
    "Passing": (
        Metric("pass_completion", "Pass completion", ("passes_completed",), ("pass_attempts",)),
        Metric("passes_completed", "Passes completed", ("passes_completed",)),
        Metric("forward_passes", "Forward passes", ("forward_passes",)),
    ),
    "Dribbling": (
        Metric("dribbles", "Dribbles completed", ("dribbles",)),
        Metric("players_beaten", "Players beaten", ("players_beaten",)),
        Metric("fouls_won", "Fouls won", ("fouls_won",)),
    ),
    "Defending": (
        Metric("tackles_won", "Tackles won", ("tackles_won",)),
        Metric("tackle_success", "Tackle success", ("tackles_won",), ("tackle_attempts",)),
        Metric("interceptions", "Interceptions", ("interceptions",)),
        Metric("dispossessions", "Dispossessions", ("dispossessions",)),
        Metric("aerials_won", "Aerials won", ("aerials_won",)),
    ),
    "Discipline": (
        # A rate, so players who see more of the ball are not punished for it.
        Metric("loss_rate", "Possession lost rate", ("possession_lost",),
               ("pass_attempts", "dribbles", "possession_lost"), higher_is_better=False),
        Metric("out_of_position", "Out of position", ("out_of_position",), higher_is_better=False),
        Metric("fouls", "Fouls conceded", ("fouls",), higher_is_better=False),
    ),
    "Goalkeeping": (
        Metric("saves", "Saves", ("saves",)),
        Metric("save_rate", "Save rate", ("saves",), ("saves", "goals_conceded")),
        Metric("goals_conceded", "Goals conceded", ("goals_conceded",), higher_is_better=False),
    ),
}

# position -> {category: weight}; each row adds up to 100
WEIGHTS: dict[str, dict[str, int]] = {
    "forward": {"Shooting": 35, "Creating": 20, "Passing": 10, "Dribbling": 15, "Defending": 10, "Discipline": 10},
    "midfielder": {"Shooting": 15, "Creating": 25, "Passing": 25, "Dribbling": 10, "Defending": 15, "Discipline": 10},
    "defender": {"Shooting": 5, "Creating": 5, "Passing": 20, "Dribbling": 5, "Defending": 50, "Discipline": 15},
    "goalkeeper": {"Goalkeeping": 70, "Passing": 20, "Discipline": 10},
}

# column -> (label, points each)
EVENT_POINTS: dict[str, tuple[str, float]] = {
    "goals": ("Goals", 0.5),
    "assists": ("Assists", 0.3),
    "red_cards": ("Red card", -1.5),
    "clean_sheet": ("Clean sheet", 0.4),  # defenders and goalkeepers only
}


def metrics() -> list[Metric]:
    return [metric for group in CATEGORIES.values() for metric in group]


def _typical_rate(pool: pd.DataFrame, metric: Metric) -> float:
    bottom = pool[list(metric.bottom)].to_numpy().sum()
    return float(pool[list(metric.top)].to_numpy().sum() / bottom) if bottom else 0.0


def _values(frame: pd.DataFrame, metric: Metric, pool: pd.DataFrame) -> pd.Series:
    """The metric for each row of frame. NaN means no attempts."""
    top = frame[list(metric.top)].sum(axis=1)
    if not metric.bottom:
        return top * 90 / frame["minutes"].clip(lower=MIN_MINUTES)
    bottom = frame[list(metric.bottom)].sum(axis=1)
    # Shrink towards the pool's rate, so 1 from 1 does not outrank 18 from 20.
    shrunk = (top + PRIOR_ATTEMPTS * _typical_rate(pool, metric)) / (bottom + PRIOR_ATTEMPTS)
    return shrunk.where(bottom > 0)


def _percentiles(values: pd.Series, pool: pd.Series, higher_is_better: bool) -> np.ndarray:
    """0-100, counting ties as half. A missing value scores a neutral 50."""
    ordered = np.sort(pool.dropna().to_numpy(float))
    wanted = values.to_numpy(float)
    if not len(ordered):
        return np.full(len(wanted), 50.0)
    below = np.searchsorted(ordered, wanted, side="left")
    through = np.searchsorted(ordered, wanted, side="right")
    result = 100 * (below + through) / 2 / len(ordered)
    if not higher_is_better:
        result = 100 - result
    return np.where(np.isnan(wanted), 50.0, result)


def rate(table: pd.DataFrame) -> pd.DataFrame:
    """Add ratings to a player_matches table that already has an xg column.

    New columns: pct_<metric> (percentile within position), one 0-100 column per
    category that counts for the position, pts_<category or event> (points moved
    from 6.5), pts_limit (adjustment for the 3-10 range) and rating.
    """
    table = table.reset_index(drop=True)
    new = pd.DataFrame(index=table.index)
    for metric in metrics():
        new[f"pct_{metric.key}"] = np.nan

    eligible = table["minutes"] >= MIN_MINUTES
    for position, group in table.groupby("position"):
        pool = table[eligible & (table["position"] == position)]
        if len(pool) < MIN_POOL:
            pool = table[eligible]
        for metric in metrics():
            new.loc[group.index, f"pct_{metric.key}"] = _percentiles(
                _values(group, metric, pool), _values(pool, metric, pool), metric.higher_is_better
            )

    weights = pd.DataFrame(
        [WEIGHTS.get(p, WEIGHTS["midfielder"]) for p in table["position"]],
        index=table.index, columns=list(CATEGORIES),
    )
    for category, group in CATEGORIES.items():
        score = new[[f"pct_{m.key}" for m in group]].mean(axis=1)
        new[category] = score.where(weights[category].notna())
        new[f"pts_{category}"] = (SPREAD * weights[category].fillna(0) / 100 * (score - 50) / 50)

    keeps_clean = table["position"].isin(["defender", "goalkeeper"]) & (table["goals_conceded"] == 0)
    counts = table.assign(clean_sheet=keeps_clean.astype(int))
    for column, (_, points) in EVENT_POINTS.items():
        new[f"pts_{column}"] = counts[column] * points

    moved = new[[c for c in new.columns if c.startswith("pts_")]].sum(axis=1)
    unlimited = BASE + moved
    limited = unlimited.clip(LOWEST, HIGHEST)
    new["pts_limit"] = limited - unlimited
    new["rating"] = limited.where(eligible)
    return pd.concat([table, new], axis=1)


def breakdown(row: pd.Series) -> list[tuple[str, float]]:
    """(label, points) from 6.5 to the rating, leaving out anything that moved nothing."""
    parts = [(category, row[f"pts_{category}"]) for category in CATEGORIES]
    parts += [(label, row[f"pts_{column}"]) for column, (label, _) in EVENT_POINTS.items()]
    parts.append(("3-10 limit", row["pts_limit"]))
    return [(label, float(points)) for label, points in parts if abs(points) >= 0.005]
