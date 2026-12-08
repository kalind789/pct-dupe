"""Players: season table, scouting profile, head-to-head and the stats explorer."""

import pandas as pd
import streamlit as st

from pct_dupe.analytics.events import CATEGORIES as EVENT_CATEGORIES
from pct_dupe.analytics.rating import CATEGORIES, WEIGHTS
from pct_dupe.analytics.summary import RATES, explorer_table, season_table
from pct_dupe.ui import charts
from pct_dupe.ui.common import Context, in_date_order, match_labels, pick_position, rating_badge, table


def _season(context: Context) -> None:
    _, rows = pick_position(context.ours, "season_position")
    table(season_table(rows), [
        "player", "games", "rating", "goals", "assists", "xg", "finishing", "conversion_pct",
        "pass_pct", "tackle_pct", "ea_rating", "mom",
    ])


def _position_games(context: Context, key: str) -> tuple[str, str, pd.DataFrame]:
    """Pick a player and one of their positions; percentiles only make sense per position."""
    left, right = st.columns(2)
    names = season_table(context.ours)["player"].tolist()
    name = left.selectbox("Player", names, key=f"{key}_player")
    mine = context.ours[context.ours["player"] == name]
    positions = mine["position"].value_counts().index.tolist()
    position = right.selectbox("Position", positions, format_func=str.title, key=f"{key}_position_{name}")
    return name, position, mine[mine["position"] == position]


def _profile(context: Context) -> None:
    name, position, rows = _position_games(context, "profile")
    cols = st.columns(4)
    cols[0].metric("Average rating", f"{rows['rating'].mean():.2f}", border=True)
    cols[1].metric("Best", f"{rows['rating'].max():.1f}", border=True)
    cols[2].metric(f"Games as {position}", len(rows), border=True)
    cols[3].metric("Goals + assists per game", f"{(rows['goals'] + rows['assists']).mean():.2f}", border=True)

    st.subheader("Scouting profile")
    st.caption(f"Average percentile against every saved {position}, both clubs.")
    profile = pd.DataFrame([
        {"category": category, "metric": metric.label, "percentile": rows[f"pct_{metric.key}"].mean()}
        for category in WEIGHTS.get(position, WEIGHTS["midfielder"])
        for metric in CATEGORIES[category]
    ])
    charts.percentile_bars(profile)

    st.subheader("Rating trend")
    history = in_date_order(rows, context.games)
    history["game"] = range(1, len(history) + 1)
    charts.rating_trend(history[["game", "rating"]])


def _compare(context: Context) -> None:
    season = season_table(context.ours)
    names = season["player"].tolist()
    if len(names) < 2:
        st.caption("Needs at least two players.")
        return
    left, right = st.columns(2)
    first = left.selectbox("Player A", names, index=0)
    second = right.selectbox("Player B", [n for n in names if n != first], index=0)

    stats = [
        ("Games", "games", "{:.0f}", False), ("Average rating", "rating", "{:.2f}", False),
        ("Goals", "goals", "{:.2f}", True), ("Assists", "assists", "{:.2f}", True),
        ("xG", "xg", "{:.2f}", True), ("Shots", "shots", "{:.2f}", True),
        ("Passes completed", "passes_completed", "{:.1f}", True), ("Pass %", "pass_pct", "{:.0f}%", False),
        ("Tackles won", "tackles_won", "{:.2f}", True), ("Interceptions", "interceptions", "{:.2f}", True),
    ]
    rows = []
    for label, column, form, per_game in stats:
        values = []
        for name in (first, second):
            player = season[season["player"] == name].iloc[0]
            value = player[column] / player["games"] if per_game else player[column]
            values.append("–" if pd.isna(value) else form.format(value))
        rows.append((label + (" per game" if per_game else ""), *values))
    st.dataframe(pd.DataFrame(rows, columns=["Stat", first, second]), hide_index=True)

    shared = context.ours[context.ours["player"].isin([first, second])]
    averages = shared.groupby("player")[list(CATEGORIES)].mean().T.dropna(how="all")
    averages.index.name = "Category"
    st.markdown("**Category scores** (percentile within the positions each played)")
    st.dataframe(averages.reset_index(), hide_index=True, column_config={
        n: st.column_config.ProgressColumn(n, min_value=0, max_value=100, format="%.0f") for n in averages.columns
    })


def _explorer(context: Context) -> None:
    st.caption(
        "Decoded from EA's undocumented event codes using "
        "[community research](https://github.com/Interactive-63/eafc-pro-clubs-api-research). "
        "Treat as estimates."
    )
    labels = {"all": "All matches", **match_labels(context.games)}
    scope = st.selectbox("Matches", list(labels), format_func=lambda key: labels.get(key, key))
    per_game = scope == "all" and st.toggle("Per game average")
    matches = context.data if scope == "all" else [m for m in context.data if m["matchId"] == scope]
    category = st.segmented_control("Category", list(EVENT_CATEGORIES), default="Shooting") or "Shooting"

    config = {label: st.column_config.NumberColumn(format="%.0f%%") for label in RATES.get(category, {})}
    if per_game:
        config.update({label: st.column_config.NumberColumn(format="%.1f") for label in EVENT_CATEGORIES[category]})
    st.dataframe(explorer_table(matches, context.club_id, category, per_game), hide_index=True, column_config=config)


def render(context: Context) -> None:
    season, profile, compare, explorer = st.tabs(["Season", "Profile", "Compare", "Stats explorer"])
    with season:
        _season(context)
    with profile:
        _profile(context)
    with compare:
        _compare(context)
    with explorer:
        _explorer(context)
