"""Turn raw match dicts into tidy tables. Everything downstream starts here."""

from datetime import datetime

import pandas as pd

from pct_dupe.analytics.events import EVENTS, parse_events
from pct_dupe.config import CLUB_NAME

# our column name -> EA's field name (all values arrive as strings)
FIELDS = {
    "goals": "goals",
    "assists": "assists",
    "shots": "shots",
    "passes_completed": "passesmade",
    "pass_attempts": "passattempts",
    "tackles_won": "tacklesmade",
    "tackle_attempts": "tackleattempts",
    "saves": "saves",
    "goals_conceded": "goalsconceded",
    "red_cards": "redcards",
    "mom": "mom",
}
KEYS = ["match_id", "club_id", "player", "position", "minutes", "ea_rating"]


def find_club_id(data: list[dict], club_name: str = CLUB_NAME) -> str | None:
    """Look the club up in the saved matches, so viewing needs no network call."""
    for match in data:
        for club_id, club in match["clubs"].items():
            if club.get("details", {}).get("name", "").lower() == club_name.lower():
                return club_id
    return None


def player_matches(data: list[dict]) -> pd.DataFrame:
    """One row per player per match, for both clubs."""
    rows = []
    for match in data:
        for club_id, players in match["players"].items():
            for player in players.values():
                events = parse_events(player)
                row = {
                    "match_id": match["matchId"],
                    "club_id": club_id,
                    "player": player["playername"],
                    "position": player.get("pos", ""),
                    # secondsPlayed is in match-clock seconds, so 5400 is a full 90.
                    "minutes": int(player.get("secondsPlayed", 5400)) / 60,
                    "ea_rating": float(player.get("rating", 0)),
                }
                row.update({name: int(player.get(field, 0)) for name, field in FIELDS.items()})
                row.update({name: sum(events.get(i, 0) for i in ids) for name, ids in EVENTS.items()})
                rows.append(row)
    table = pd.DataFrame(rows, columns=[*KEYS, *FIELDS, *EVENTS])
    table["shots_on_target"] = table["box_on_target"] + table["outside_on_target"]
    table["box_shots"] = table["box_on_target"] + table["box_off_target"]
    table["outside_shots"] = table["outside_on_target"] + table["outside_off_target"]
    return table


def club_games(data: list[dict], club_id: str) -> pd.DataFrame:
    """One row per match from our club's point of view, newest first."""
    rows = []
    for match in data:
        if club_id not in match["clubs"]:
            continue
        us = match["clubs"][club_id]
        them_id, them = next(((i, c) for i, c in match["clubs"].items() if i != club_id), ("", {}))
        result = "W" if us["wins"] == "1" else "L" if us["losses"] == "1" else "D"
        rows.append({
            "match_id": match["matchId"],
            "date": datetime.fromtimestamp(match["timestamp"]),
            "opponent_id": them_id,
            "opponent": them.get("details", {}).get("name", "Unknown"),
            "result": result,
            "goals_for": int(us["goals"]),
            "goals_against": int(us["goalsAgainst"]),
        })
    return pd.DataFrame(rows).sort_values("date", ascending=False, ignore_index=True)
