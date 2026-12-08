"""A home-made performance score out of 100 for each player in each match.

1. Each metric is turned into a percentile against every saved player-match
   (both clubs) in the same position, so 50 means a typical performance.
2. Metrics are averaged into areas (attacking, creating, ...).
3. Areas are combined with position weights.

The metrics and weights are judgement calls, not anything from EA. Edit them below.
"""

import pandas as pd

from pct_dupe.advanced import parse_events

# Positions with fewer saved rows than this are compared with everyone instead.
MIN_POOL = 20

# area -> {metric: True if higher is better}
AREAS = {
    "Attacking": {"goals": True, "shots_on_target": True, "conversion": True},
    "Creating": {"assists": True, "through_passes": True, "second_assists": True},
    "Passing": {"pass_completion": True, "passes_completed": True},
    "Defending": {"interceptions": True, "tackles_won": True, "tackle_success": True},
    "Discipline": {"possession_lost": False, "out_of_position": False, "red_cards": False},
    "Goalkeeping": {"saves": True, "goals_conceded": False},
}

# position -> {area: weight}; each row adds up to 100
WEIGHTS = {
    "forward": {"Attacking": 40, "Creating": 25, "Passing": 15, "Defending": 10, "Discipline": 10},
    "midfielder": {"Attacking": 20, "Creating": 30, "Passing": 25, "Defending": 15, "Discipline": 10},
    "defender": {"Attacking": 5, "Creating": 10, "Passing": 25, "Defending": 45, "Discipline": 15},
    "goalkeeper": {"Goalkeeping": 70, "Passing": 20, "Discipline": 10},
}


def _metrics(player: dict) -> dict:
    """The raw numbers for one player in one match. None means no attempts."""
    events = parse_events(player)
    number = lambda field: int(player.get(field, 0))
    ratio = lambda top, bottom: top / bottom if bottom else None
    return {
        "goals": number("goals"),
        "shots": number("shots"),
        "pass_attempts": number("passattempts"),
        "shots_on_target": events.get(217, 0),
        "conversion": ratio(number("goals"), number("shots")),
        "assists": number("assists"),
        "through_passes": events.get(152, 0),
        "second_assists": events.get(115, 0),
        "pass_completion": ratio(number("passesmade"), number("passattempts")),
        "passes_completed": number("passesmade"),
        "interceptions": events.get(6, 0),
        "tackles_won": number("tacklesmade"),
        "tackle_success": ratio(number("tacklesmade"), number("tackleattempts")),
        "possession_lost": sum(events.get(i, 0) for i in (105, 106, 107)),
        "out_of_position": events.get(219, 0),
        "red_cards": number("redcards"),
        "saves": number("saves"),
        "goals_conceded": number("goalsconceded"),
    }


def _percentile(value: float, pool: pd.Series, higher_is_better: bool) -> float:
    """0-100, counting ties as half. A missing value scores a neutral 50."""
    pool = pool.dropna()
    if pd.isna(value) or pool.empty:
        return 50.0
    beaten = (pool < value) if higher_is_better else (pool > value)
    return 100 * (beaten.sum() + 0.5 * (pool == value).sum()) / len(pool)


def performance_scores(data: list[dict], club_id: str) -> pd.DataFrame:
    """One row per player per match for our club: raw metrics, area scores and overall score."""
    everyone = pd.DataFrame([
        {
            "match_id": match["matchId"],
            "club_id": club,
            "player": player["playername"],
            "position": player.get("pos", ""),
            "rating": float(player.get("rating", 0)),
            **_metrics(player),
        }
        for match in data
        for club, players in match["players"].items()
        for player in players.values()
    ])
    metric_names = [m for metrics in AREAS.values() for m in metrics]
    everyone[metric_names] = everyone[metric_names].astype(float)

    rows = []
    for _, row in everyone[everyone["club_id"] == club_id].iterrows():
        pool = everyone[everyone["position"] == row["position"]]
        if len(pool) < MIN_POOL:
            pool = everyone
        weights = WEIGHTS.get(row["position"], WEIGHTS["midfielder"])
        areas = {
            area: sum(_percentile(row[m], pool[m], up) for m, up in AREAS[area].items()) / len(AREAS[area])
            for area in weights
        }
        rows.append({
            "match_id": row["match_id"],
            "player": row["player"],
            "position": row["position"],
            "score": sum(areas[a] * w for a, w in weights.items()) / 100,
            "rating": row["rating"],
            **{m: row[m] for m in ["shots", "pass_attempts", *metric_names]},
            **areas,
        })
    columns = ["match_id", "player", "position", "score", "rating", "shots", "pass_attempts", *metric_names, *AREAS]
    return pd.DataFrame(rows, columns=columns)
