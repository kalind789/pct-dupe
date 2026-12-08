"""The competitive tabs: Arena and Level up."""

import pandas as pd
import streamlit as st

from pct_dupe.performance import AREAS
from pct_dupe.rivalry import (
    CROWNS, MIN_SHOTS, crown_counts, current_streak, min_games, next_target, records, standings,
)

MEDALS = ["🥇", "🥈", "🥉"]


def _safe(name: str) -> str:
    """Stop underscores in gamertags being read as markdown."""
    return name.replace("_", "\\_").replace("*", "\\*")


def _in_order(scores: pd.DataFrame, games: pd.DataFrame) -> pd.DataFrame:
    return scores.merge(games[["match_id", "date"]], on="match_id").sort_values("date")


def pick_position(scores: pd.DataFrame, key: str) -> tuple[str, pd.DataFrame]:
    """A position switch. Returns the choice and only the games played in it."""
    options = ["All positions", *sorted(p.title() for p in scores["position"].unique())]
    choice = st.segmented_control("Position", options, default=options[0], key=key) or options[0]
    if choice == options[0]:
        return choice, scores
    return choice, scores[scores["position"] == choice.lower()]


def show_arena(games: pd.DataFrame, scores: pd.DataFrame) -> None:
    choices = {"All matches": len(games), "Last 10": 10, "Last 5": 5}
    window = st.segmented_control("Form window", list(choices), default="All matches") or "All matches"
    recent_ids = games.head(choices[window])["match_id"]  # games are newest first
    position, in_position = pick_position(scores, "arena_position")
    rows = in_position[in_position["match_id"].isin(recent_ids)]

    latest = games.iloc[0]
    last = scores[scores["match_id"] == latest["match_id"]]
    if len(last):
        star = last.loc[last["score"].idxmax()]
        st.success(
            f"⭐ **Star of the last match: {_safe(star['player'])}** with {star['score']:.0f}/100 "
            f"({int(star['goals'])} G, {int(star['assists'])} A) vs {_safe(latest['opponent'])}"
        )

    if rows.empty:
        st.info("No games in that position in this window.")
        return

    st.subheader(f"🏆 Podium · {position}")
    board = rows.groupby("player").agg(games=("match_id", "size"), score=("score", "mean"))
    board = board[board["games"] >= min_games(rows)].sort_values("score", ascending=False)
    crowns = crown_counts(rows)
    for col, medal, (name, player) in zip(st.columns(3), MEDALS, board.head(3).iterrows()):
        history = _in_order(in_position[in_position["player"] == name], games)
        change = None
        if len(history) >= 4:
            # Last three games against everything before them.
            change = f"{history['score'].tail(3).mean() - history['score'].iloc[:-3].mean():+.1f} recent form"
        with col.container(border=True):
            st.metric(f"{medal} {_safe(name)}", f"{player['score']:.1f}/100", change)
            streak = current_streak(_in_order(scores[scores["player"] == name], games))
            fire = f" · 🔥 {streak}-game G/A streak" if streak >= 2 else ""
            st.caption(f"👑 {crowns[name]} crown(s) · {int(player['games'])} games{fire}")

    st.subheader("👑 Category crowns")
    st.caption(
        f"Per-game averages. Needs {min_games(rows)}+ games in this window; "
        f"Ice Cold also needs {MIN_SHOTS}+ shots."
    )
    for start in range(0, len(CROWNS), 4):
        for col, crown in zip(st.columns(4), CROWNS[start:start + 4]):
            table = standings(rows, crown)
            with col.container(border=True, height=250):
                st.markdown(f"**{crown.icon} {crown.title}**")
                if table.empty:
                    st.caption("Nobody qualifies yet.")
                    continue
                leaders = table[table["rank"] == 1]
                st.markdown(f"### {_safe(' & '.join(leaders['player']))}")
                st.markdown(f"**{crown.show(leaders.iloc[0]['value'])}** {crown.unit}")
                chasers = table[table["rank"] > 1]
                if len(chasers):
                    chaser = chasers.iloc[0]
                    st.caption(f"Chasing: {_safe(chaser['player'])} ({crown.show(chaser['value'])})")

    left, right = st.columns(2)
    with left:
        st.subheader("📊 Full leaderboard")
        titles = {f"{c.icon} {c.title}": c for c in CROWNS}
        crown = titles[st.selectbox("Category", list(titles))]
        table = standings(rows, crown)
        table["place"] = [MEDALS[r - 1] if r <= 3 else str(r) for r in table["rank"]]
        table["shown"] = table["value"].map(crown.show)
        st.dataframe(
            table, hide_index=True, column_order=["place", "player", "shown", "games"],
            column_config={"place": "#", "player": "Player", "shown": crown.unit, "games": "Games"},
        )
    with right:
        st.subheader("📜 Single-match records")
        st.dataframe(
            pd.DataFrame(records(rows), columns=["Record", "Value", "Holder"]).round({"Value": 0}),
            hide_index=True,
        )


def show_level_up(games: pd.DataFrame, scores: pd.DataFrame) -> None:
    name = st.selectbox("Who are you?", sorted(scores["player"].unique()), key="level_up")
    played = scores.loc[scores["player"] == name, "position"].unique()
    # Offer only this player's positions, but rank them against everyone in the chosen one.
    options = scores[scores["position"].isin(played)]
    # The switch only appears for players who have played more than one position.
    position = "All positions"
    if len(played) > 1:
        position, _ = pick_position(options, f"level_up_position_{name}")
    all_games = _in_order(scores[scores["player"] == name], games)
    if position != "All positions":
        scores = scores[scores["position"] == position.lower()]
    history = _in_order(scores[scores["player"] == name], games)

    cols = st.columns(4)
    average, best = history["score"].mean(), history["score"].max()
    label = f"Average score · {len(history)} game(s)"
    cols[0].metric(label, f"{average:.1f}/100", border=True)
    cols[1].metric("Personal best", f"{best:.0f}/100", border=True)
    cols[2].metric("G/A streak", f"{current_streak(all_games)} game(s)", border=True)
    cols[3].metric("Crowns held", int(crown_counts(scores)[name]), border=True)

    areas = history[list(AREAS)].mean().dropna()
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
            st.markdown(f"{crown.icon} **{crown.title}** (#{rank} of {len(table)}): {_safe(target)}")
    if not ranked:
        st.caption(f"Play {min_games(scores)} games to get ranked.")
