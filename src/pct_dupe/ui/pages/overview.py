"""Overview: club record, expected goals and results."""

import streamlit as st

from pct_dupe.analytics.summary import match_team_totals
from pct_dupe.ui import charts
from pct_dupe.ui.common import XG_HELP, Context, escape, rating_badge, table


def render(context: Context) -> None:
    games = context.games
    totals = match_team_totals(context.everyone).set_index(["match_id", "club_id"])["xg"]
    games = games.assign(
        xg_for=[totals.get((g.match_id, context.club_id), 0.0) for g in games.itertuples()],
        xg_against=[totals.get((g.match_id, g.opponent_id), 0.0) for g in games.itertuples()],
    )

    counts = games["result"].value_counts()
    goals_for, goals_against = games["goals_for"].sum(), games["goals_against"].sum()
    cols = st.columns(4)
    cols[0].metric("Played", len(games), border=True)
    cols[1].metric("W-D-L", "-".join(str(counts.get(r, 0)) for r in "WDL"), border=True)
    cols[2].metric("Win rate", f"{counts.get('W', 0) / len(games):.0%}", border=True)
    cols[3].metric("Goals for / against", f"{goals_for} / {goals_against}", border=True)
    cols = st.columns(4)
    cols[0].metric("xG for", f"{games['xg_for'].sum():.1f}", help=XG_HELP, border=True)
    cols[1].metric("xG against", f"{games['xg_against'].sum():.1f}", help=XG_HELP, border=True)
    shots, goals = context.ours["shots"].sum(), context.ours["goals"].sum()
    cols[2].metric("Shot conversion", f"{goals / shots:.0%}" if shots else "–", border=True)
    cols[3].metric("Team rating", f"{context.ours['rating'].mean():.2f}", border=True)

    latest = games.iloc[0]
    last = context.ours[context.ours["match_id"] == latest["match_id"]].dropna(subset=["rating"])
    if len(last):
        star = last.loc[last["rating"].idxmax()]
        st.markdown(
            f"⭐ **Star of the last match:** {escape(star['player'])} {rating_badge(star['rating'])} "
            f"({star['goals']} G, {star['assists']} A) vs {escape(latest['opponent'])}"
        )

    left, right = st.columns(2)
    with left:
        st.subheader("Goals by match")
        charts.goals_by_match(games, "goals_for", "goals_against", "Goals")
    with right:
        st.subheader("Expected goals by match")
        charts.goals_by_match(games, "xg_for", "xg_against", "xG")

    st.subheader("Results")
    table(games, ["date", "opponent", "result", "goals_for", "goals_against", "xg_for", "xg_against"])
    st.caption("Opponent totals cover their human players only.")
