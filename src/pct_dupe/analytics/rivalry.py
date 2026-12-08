"""Who leads what: category crowns, records, streaks and next targets.

Works on our club's rows of the rated table from rating.rate().
"""

import math
from dataclasses import dataclass

import pandas as pd

MIN_GAMES = 3   # games needed to hold a crown
MIN_SHOTS = 5   # shots needed to qualify for the finishing crown


@dataclass(frozen=True)
class Crown:
    icon: str
    title: str
    unit: str
    columns: tuple[str, ...]          # added together
    per: str | None = None            # divide by this column's total; None = per game
    higher_is_better: bool = True
    decimals: int = 1

    def show(self, value: float) -> str:
        return f"{value:.0%}" if self.per else f"{value:.{self.decimals}f}"


CROWNS = [
    Crown("👑", "MVP", "avg match rating", ("rating",), decimals=2),
    Crown("🎯", "Goal Machine", "goals per game", ("goals",)),
    Crown("🅰️", "Playmaker", "assists per game", ("assists",)),
    Crown("🧪", "Chance Getter", "xG per game", ("xg",), decimals=2),
    Crown("🪄", "Dribble King", "dribbles per game", ("dribbles",)),
    Crown("🧵", "Threader", "through passes per game", ("through_passes",)),
    Crown("🥶", "Ice Cold", "shot conversion", ("goals",), per="shots"),
    Crown("🎼", "Metronome", "pass completion", ("passes_completed",), per="pass_attempts"),
    Crown("🛡️", "Ball Winner", "tackles + interceptions per game", ("tackles_won", "interceptions")),
    Crown("🔒", "Safe Feet", "possessions lost per game (fewest wins)", ("possession_lost",), higher_is_better=False),
]

RECORDS = {
    "rating": "Best rating",
    "goals": "Most goals",
    "assists": "Most assists",
    "through_passes": "Most through passes",
    "passes_completed": "Most passes",
    "tackles_won": "Most tackles won",
    "interceptions": "Most interceptions",
    "dribbles": "Most dribbles",
}


def min_games(rows: pd.DataFrame) -> int:
    """The qualifying bar, lowered while nobody has played MIN_GAMES yet."""
    return min(MIN_GAMES, int(rows.groupby("player").size().max()))


def standings(rows: pd.DataFrame, crown: Crown) -> pd.DataFrame:
    """Qualified players ranked for one crown. Equal values share a rank."""
    grouped = rows.groupby("player")
    games = grouped.size()
    total = grouped[list(crown.columns)].sum().sum(axis=1)
    eligible = games >= min_games(rows)
    if crown.per:
        attempts = grouped[crown.per].sum()
        if crown.per == "shots":
            eligible &= attempts >= MIN_SHOTS
        eligible &= attempts > 0
        value = total / attempts.where(attempts > 0)
    else:
        value = total / games
    if crown.columns == ("rating",):
        value = grouped["rating"].mean()  # unrated cameos don't count as zero
    table = pd.DataFrame({"value": value, "total": total, "games": games})[eligible & value.notna()]
    table["rank"] = table["value"].rank(method="min", ascending=not crown.higher_is_better).astype(int)
    return table.sort_values(["rank", "games"], ascending=[True, False]).reset_index()


def crown_counts(rows: pd.DataFrame) -> pd.Series:
    """How many crowns each player holds (shared crowns count for each holder)."""
    holders = [name for c in CROWNS for name in standings(rows, c).query("rank == 1")["player"]]
    counts = pd.Series(holders, dtype=str).value_counts()
    return counts.reindex(sorted(rows["player"].unique()), fill_value=0).sort_values(ascending=False)


def records(rows: pd.DataFrame) -> list[tuple[str, float, str]]:
    """(record, best single-match value, holders)."""
    result = []
    for column, label in RECORDS.items():
        best = rows[column].max()
        if best > 0:
            holders = ", ".join(sorted(rows.loc[rows[column] == best, "player"].unique()))
            result.append((label, best, holders))
    return result


def current_streak(history: pd.DataFrame) -> int:
    """Games in a row, up to the latest, with a goal or an assist. Oldest row first."""
    streak = 0
    for involved in reversed(((history["goals"] + history["assists"]) > 0).tolist()):
        if not involved:
            break
        streak += 1
    return streak


def next_target(table: pd.DataFrame, crown: Crown, player: str) -> str | None:
    """What it takes to climb one place. None if the player isn't ranked."""
    mine = table[table["player"] == player]
    if mine.empty:
        return None
    me = mine.iloc[0]
    if me["rank"] == 1:
        return "You hold this crown. Defend it."
    rival = table[table["rank"] < me["rank"]].iloc[-1]
    gap = abs(rival["value"] - me["value"])
    if crown.per:
        return f"{gap * 100:.1f} points behind {rival['player']}."
    if crown.title == "MVP":
        return f"{gap:.2f} rating points behind {rival['player']}."
    if not crown.higher_is_better:
        return f"Lose the ball {gap:.1f} fewer times per game to catch {rival['player']}."
    if crown.title == "Chance Getter":  # xG is not a whole number
        return f"{gap:.2f} xG per game behind {rival['player']}."
    # Smallest whole number in one more game that lifts the average above the rival's.
    needed = math.floor(rival["value"] * (me["games"] + 1) - me["total"] + 1e-9) + 1
    return f"{needed} {crown.unit.removesuffix(' per game')} next game takes you past {rival['player']}."
