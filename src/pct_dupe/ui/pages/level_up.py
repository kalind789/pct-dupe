"""Level up tab: one player's averages, skill areas and next targets."""

import pandas as pd
import streamlit as st

from pct_dupe.analytics.rating import CATEGORIES
from pct_dupe.analytics.rivalry import CROWNS, crown_counts, current_streak, min_games, next_target, standings
from pct_dupe.ui.common import Context, escape, in_date_order, pick_position


def render(context: Context) -> None:
    games, scores = context.games, context.ours
    name = st.selectbox("Who are you?", sorted(scores["player"].unique()), key="level_up")
    played = scores.loc[scores["player"] == name, "position"].unique()
    # Offer only this player's positions, but rank them against everyone in the chosen one.
    options = scores[scores["position"].isin(played)]
    # The switch only appears for players who have played more than one position.
    position = "All positions"
    if len(played) > 1:
        position, _ = pick_position(options, f"level_up_position_{name}")
    all_games = in_date_order(scores[scores["player"] == name], games)
    if position != "All positions":
        scores = scores[scores["position"] == position.lower()]
    history = in_date_order(scores[scores["player"] == name], games)

    cols = st.columns(4)
    average, best = history["rating"].mean(), history["rating"].max()
    label = f"Average rating · {len(history)} game(s)"
    cols[0].metric(label, f"{average:.2f}", border=True)
    cols[1].metric("Personal best", f"{best:.1f}", border=True)
    cols[2].metric("G/A streak", f"{current_streak(all_games)} game(s)", border=True)
    cols[3].metric("Crowns held", int(crown_counts(scores)[name]), border=True)

    areas = history[list(CATEGORIES)].mean().dropna()
    st.info(
        f"💪 Strongest area: **{areas.idxmax()}** ({areas.max():.0f}/100). "
        f"📈 Biggest room to grow: **{areas.idxmin()}** ({areas.min():.0f}/100)."
    )
    for area, value in areas.items():
        st.progress(int(round(value)), text=f"{area}: {value:.0f}/100")

    st.subheader(f"🎯 Your next targets · {position}")
    ranked = False
    for crown in CROWNS:
        table = standings(scores, crown)
        target = next_target(table, crown, name)
        if target:
            ranked = True
            rank = int(table.loc[table["player"] == name, "rank"].iloc[0])
            st.markdown(f"{crown.icon} **{crown.title}** (#{rank} of {len(table)}): {escape(target)}")
    if not ranked:
        st.caption(f"Play {min_games(scores)} games to get ranked.")
