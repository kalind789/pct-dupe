"""Arena tab: podium, category crowns, leaderboards and records."""

import pandas as pd
import streamlit as st

from pct_dupe.analytics.rivalry import CROWNS, MIN_SHOTS, crown_counts, current_streak, min_games, records, standings
from pct_dupe.ui.common import Context, escape, in_date_order, pick_position

MEDALS = ["🥇", "🥈", "🥉"]


def render(context: Context) -> None:
    games, scores = context.games, context.ours
    choices = {"All matches": len(games), "Last 10": 10, "Last 5": 5}
    window = st.segmented_control("Form window", list(choices), default="All matches") or "All matches"
    recent_ids = games.head(choices[window])["match_id"]  # games are newest first
    position, in_position = pick_position(scores, "arena_position")
    rows = in_position[in_position["match_id"].isin(recent_ids)]

    if rows.empty:
        st.info("No games in that position in this window.")
        return

    st.subheader(f"🏆 Podium · {position}")
    board = rows.groupby("player").agg(games=("match_id", "size"), rating=("rating", "mean"))
    board = board[board["games"] >= min_games(rows)].sort_values("rating", ascending=False)
    crowns = crown_counts(rows)
    for col, medal, (name, player) in zip(st.columns(3), MEDALS, board.head(3).iterrows()):
        history = in_date_order(in_position[in_position["player"] == name], games)
        change = None
        if len(history) >= 4:
            # Last three games against everything before them.
            change = f"{history['rating'].tail(3).mean() - history['rating'].iloc[:-3].mean():+.2f} recent form"
        with col.container(border=True):
            st.metric(f"{medal} {escape(name)}", f"{player['rating']:.2f}", change)
            streak = current_streak(in_date_order(scores[scores["player"] == name], games))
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
                st.markdown(f"### {escape(' & '.join(leaders['player']))}")
                st.markdown(f"**{crown.show(leaders.iloc[0]['value'])}** {crown.unit}")
                chasers = table[table["rank"] > 1]
                if len(chasers):
                    chaser = chasers.iloc[0]
                    st.caption(f"Chasing: {escape(chaser['player'])} ({crown.show(chaser['value'])})")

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
            pd.DataFrame(
                [(label, f"{value:.1f}" if label == "Best rating" else f"{value:.0f}", holders)
                 for label, value, holders in records(rows)],
                columns=["Record", "Value", "Holder"],
            ),
            hide_index=True,
        )
