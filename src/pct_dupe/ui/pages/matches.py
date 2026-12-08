"""Match centre: team comparison, both line-ups and why each rating is what it is."""

import pandas as pd
import streamlit as st

from pct_dupe.analytics.rating import BASE, breakdown
from pct_dupe.analytics.summary import match_team_totals
from pct_dupe.ui import charts
from pct_dupe.ui.common import XG_HELP, Context, escape, match_labels, rating_badge, table


def _team_comparison(context: Context, game: pd.Series) -> None:
    totals = match_team_totals(context.everyone).set_index(["match_id", "club_id"])
    sides = [(game["match_id"], context.club_id), (game["match_id"], game["opponent_id"])]
    us, them = (totals.loc[side] if side in totals.index else None for side in sides)
    if us is None or them is None:
        st.caption("No opponent player data for this match.")
        return

    def percent(row: pd.Series, top: str, bottom: str) -> str:
        return f"{row[top] / row[bottom]:.0%}" if row[bottom] else "–"

    rows = [
        ("xG", f"{us['xg']:.1f}", f"{them['xg']:.1f}"),
        ("Shots", f"{us['shots']:.0f}", f"{them['shots']:.0f}"),
        ("Shots on target", f"{us['shots_on_target']:.0f}", f"{them['shots_on_target']:.0f}"),
        ("Passes completed", f"{us['passes_completed']:.0f}", f"{them['passes_completed']:.0f}"),
        ("Pass completion", percent(us, "passes_completed", "pass_attempts"),
         percent(them, "passes_completed", "pass_attempts")),
        ("Tackles won", f"{us['tackles_won']:.0f}", f"{them['tackles_won']:.0f}"),
        ("Interceptions", f"{us['interceptions']:.0f}", f"{them['interceptions']:.0f}"),
    ]
    st.dataframe(pd.DataFrame(rows, columns=["Stat", "Us", game["opponent"]]), hide_index=True)
    st.caption(f"xG: {XG_HELP} Totals cover human players only.")


def _lineup(rows: pd.DataFrame) -> None:
    for player in rows.sort_values("rating", ascending=False).itertuples():
        involvement = f" · {player.goals} G, {player.assists} A" if player.goals or player.assists else ""
        st.markdown(
            f"{rating_badge(player.rating)} **{escape(player.player)}** "
            f":gray[{player.position}{involvement}]"
        )


def render(context: Context) -> None:
    labels = match_labels(context.games)
    match_id = st.selectbox("Match", list(labels), format_func=lambda m: labels.get(m, m))
    game = context.games[context.games["match_id"] == match_id].iloc[0]
    players = context.everyone[context.everyone["match_id"] == match_id]
    ours = players[players["club_id"] == context.club_id]

    st.header(f"{game['goals_for']} - {game['goals_against']} vs {escape(game['opponent'])}")
    st.caption(f"{game['date']:%b %d, %H:%M}")

    left, middle, right = st.columns([2, 2, 3])
    with left:
        st.subheader("Us")
        _lineup(ours)
    with middle:
        st.subheader("Them")
        _lineup(players[players["club_id"] == game["opponent_id"]])
    with right:
        st.subheader("Team stats")
        _team_comparison(context, game)

    st.subheader("Why this rating?")
    names = ours.sort_values("rating", ascending=False)["player"].tolist()
    if names:
        name = st.selectbox("Player", names, key="breakdown_player")
        row = ours[ours["player"] == name].iloc[0]
        if pd.isna(row["rating"]):
            st.caption("Too few minutes to be rated.")
        else:
            st.markdown(f"Starts at {BASE}, finishes at {rating_badge(row['rating'])}")
            charts.rating_breakdown(breakdown(row))

    st.subheader("Our numbers")
    attack, passing, defending = st.tabs(["Attacking", "Passing", "Defending"])
    ordered = ours.sort_values("rating", ascending=False)
    ordered = ordered.assign(
        pass_pct=100 * ordered["passes_completed"] / ordered["pass_attempts"].where(ordered["pass_attempts"] > 0)
    )
    with attack:
        table(ordered, ["player", "position", "goals", "assists", "shots", "shots_on_target", "xg", "ea_rating"])
    with passing:
        table(ordered, ["player", "passes_completed", "pass_attempts", "pass_pct"])
    with defending:
        table(ordered, ["player", "tackles_won", "interceptions", "saves", "red_cards"])
