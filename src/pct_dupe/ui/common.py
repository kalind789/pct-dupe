"""Data loading, labels and small helpers shared by the pages."""

from dataclasses import dataclass

import pandas as pd
import streamlit as st

from pct_dupe.analytics.rating import rate
from pct_dupe.analytics.tables import club_games, find_club_id, player_matches
from pct_dupe.analytics.xg import add_xg, fit_shot_values
from pct_dupe.data.db import load_career, load_matches

XG_HELP = (
    "A coarse estimate: each shot is worth the saved conversion rate for its zone "
    "(inside or outside the box). It ignores distance, angle and defenders."
)


@dataclass(frozen=True)
class Context:
    """Everything a page needs."""

    data: list[dict]          # raw matches that involve our club
    club_id: str
    games: pd.DataFrame       # our results, newest first
    everyone: pd.DataFrame    # rated player-matches, both clubs
    ours: pd.DataFrame        # rated player-matches, our club
    shot_values: tuple[float, float]


@st.cache_data
def load_context(competition: str = "league") -> Context | None:
    """The pages' data for "league" or "playoff" matches. None until a match is saved.

    Ratings compare against every saved match of both kinds, so a rating means the
    same thing in either view. Cleared after fetching.
    """
    data = load_matches()
    club_id = find_club_id(data)
    if club_id is None:
        return None
    # Comparisons use every saved match; the pages show the ones we played.
    table = player_matches(data)
    everyone = rate(add_xg(table))
    ours_data = [m for m in data if club_id in m["clubs"] and m["competition"] == competition]
    shown = {m["matchId"] for m in ours_data}
    everyone = everyone[everyone["match_id"].isin(shown)].reset_index(drop=True)
    return Context(
        data=ours_data,
        club_id=club_id,
        games=club_games(ours_data, club_id) if ours_data else pd.DataFrame(),
        everyone=everyone,
        ours=everyone[everyone["club_id"] == club_id].reset_index(drop=True),
        shot_values=fit_shot_values(table),
    )


@st.cache_data
def load_totals() -> tuple[int, dict] | None:
    return load_career()


COLUMNS = {
    "date": st.column_config.DatetimeColumn("Date", format="MMM D, h:mm a"),
    "opponent": "Opponent",
    "result": "Result",
    "goals_for": "GF",
    "goals_against": "GA",
    "xg_for": st.column_config.NumberColumn("xG", format="%.1f", help=XG_HELP),
    "xg_against": st.column_config.NumberColumn("xG against", format="%.1f", help=XG_HELP),
    "player": "Player",
    "position": "Position",
    "games": "Games",
    "rating": st.column_config.NumberColumn("Rating", format="%.1f"),
    "ea_rating": st.column_config.NumberColumn("EA rating", format="%.1f"),
    "goals": "Goals",
    "assists": "Assists",
    "shots": "Shots",
    "shots_on_target": "On target",
    "xg": st.column_config.NumberColumn("xG", format="%.1f", help=XG_HELP),
    "finishing": st.column_config.NumberColumn("Goals − xG", format="%+.1f"),
    "conversion_pct": st.column_config.NumberColumn("Conversion", format="%.0f%%"),
    "passes_completed": "Passes",
    "pass_attempts": "Attempted",
    "pass_pct": st.column_config.NumberColumn("Pass %", format="%.0f%%"),
    "tackles_won": "Tackles won",
    "tackle_pct": st.column_config.NumberColumn("Tackle %", format="%.0f%%"),
    "interceptions": "Interceptions",
    "saves": "Saves",
    "red_cards": "Reds",
    "mom": "MOTM",
}


def table(frame: pd.DataFrame, columns: list[str], extra: dict | None = None) -> None:
    st.dataframe(frame, hide_index=True, column_order=columns, column_config={**COLUMNS, **(extra or {})})


def escape(text: str) -> str:
    """Stop underscores and asterisks in names being read as markdown."""
    return text.replace("_", "\\_").replace("*", "\\*")


def rating_badge(value: float) -> str:
    """A coloured chip with the number in it, so colour is never the only cue."""
    if pd.isna(value):
        return ":gray-badge[–]"
    shown = round(value, 1)
    colour = "blue" if shown >= 8 else "green" if shown >= 7 else "orange" if shown >= 6 else "red"
    return f":{colour}-badge[{shown:.1f}]"


def match_labels(games: pd.DataFrame) -> dict[str, str]:
    return {
        g.match_id: f"{g.date:%b %d %H:%M} · {g.result} {g.goals_for}-{g.goals_against} vs {g.opponent}"
        for g in games.itertuples()
    }


def in_date_order(rows: pd.DataFrame, games: pd.DataFrame) -> pd.DataFrame:
    """Add each row's match date and sort oldest first."""
    return rows.merge(games[["match_id", "date"]], on="match_id").sort_values("date", ignore_index=True)


def pick_position(rows: pd.DataFrame, key: str) -> tuple[str, pd.DataFrame]:
    """A position switch. Returns the choice and only the games played in it."""
    options = ["All positions", *sorted(p.title() for p in rows["position"].unique())]
    choice = st.segmented_control("Position", options, default=options[0], key=key) or options[0]
    if choice == options[0]:
        return choice, rows
    return choice, rows[rows["position"] == choice.lower()]
