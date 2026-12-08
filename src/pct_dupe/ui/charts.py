"""Altair charts. Blue is us or above typical; orange is the opposition; red is below."""

import altair as alt
import pandas as pd
import streamlit as st

BLUE, ORANGE, RED = "#2a78d6", "#eb6834", "#e34948"


def goals_by_match(games: pd.DataFrame, scored: str, conceded: str, title: str) -> None:
    """Grouped bars for us and them, oldest match first."""
    frame = games.iloc[::-1].reset_index(drop=True)
    frame["match"] = frame.index + 1
    long = frame.melt(["match", "opponent"], [scored, conceded], "side", "value")
    long["side"] = long["side"].map({scored: "Us", conceded: "Opponent"})
    chart = alt.Chart(long).mark_bar(cornerRadiusEnd=4).encode(
        x=alt.X("match:O", title="Match (oldest to newest)", axis=alt.Axis(labelAngle=0)),
        xOffset=alt.XOffset("side:N", sort=["Us", "Opponent"]),
        y=alt.Y("value:Q", title=title),
        color=alt.Color("side:N", title=None, sort=["Us", "Opponent"],
                        scale=alt.Scale(domain=["Us", "Opponent"], range=[BLUE, ORANGE]),
                        legend=alt.Legend(orient="top")),
        tooltip=["opponent:N", "side:N", alt.Tooltip("value:Q", format=".1f", title=title)],
    )
    st.altair_chart(chart, width="stretch")


def rating_breakdown(parts: list[tuple[str, float]]) -> None:
    """Points each factor moved the rating away from 6.5."""
    if not parts:
        st.caption("Nothing moved this rating from 6.5.")
        return
    frame = pd.DataFrame(parts, columns=["factor", "points"])
    frame["label"] = frame["points"].map("{:+.2f}".format)
    bars = alt.Chart(frame).encode(
        y=alt.Y("factor:N", sort=None, title=None),
        x=alt.X("points:Q", title="Points from 6.5"),
        tooltip=["factor:N", alt.Tooltip("points:Q", format="+.2f")],
    )
    coloured = bars.mark_bar(cornerRadiusEnd=4, height=16).encode(
        color=alt.condition("datum.points >= 0", alt.value(BLUE), alt.value(RED))
    )
    labels = bars.mark_text(align="left", dx=4, color="gray").encode(
        x=alt.X("edge:Q"), text="label:N"
    ).transform_calculate(edge="max(datum.points, 0)")
    st.altair_chart((coloured + labels).properties(height=32 * len(frame) + 40), width="stretch")


def percentile_bars(frame: pd.DataFrame) -> None:
    """frame: metric, category, percentile (0-100). 50 is typical for the position."""
    frame = frame.assign(low=50.0)
    base = alt.Chart(frame).encode(
        y=alt.Y("metric:N", sort=None, title=None, axis=alt.Axis(labelLimit=220)),
        tooltip=["category:N", "metric:N", alt.Tooltip("percentile:Q", format=".0f")],
    )
    bars = base.mark_bar(cornerRadiusEnd=4, height=14).encode(
        x=alt.X("low:Q", scale=alt.Scale(domain=[0, 100]), title="Percentile (50 = typical for position)"),
        x2="percentile:Q",
        color=alt.condition("datum.percentile >= 50", alt.value(BLUE), alt.value(RED)),
    )
    labels = base.mark_text(align="left", dx=4, color="gray").encode(
        x=alt.X("edge:Q"), text=alt.Text("percentile:Q", format=".0f")
    ).transform_calculate(edge="max(datum.percentile, 50)")
    st.altair_chart((bars + labels).properties(height=24 * len(frame) + 40), width="stretch")


def rating_trend(history: pd.DataFrame) -> None:
    """history: game number and rating, with the 6.5 starting line for reference."""
    line = alt.Chart(history).mark_line(color=BLUE, strokeWidth=2, point=alt.OverlayMarkDef(size=64, color=BLUE)).encode(
        x=alt.X("game:O", title="Games (oldest to newest)", axis=alt.Axis(labelAngle=0)),
        y=alt.Y("rating:Q", title="Rating", scale=alt.Scale(domain=[3, 10])),
        tooltip=["game:O", alt.Tooltip("rating:Q", format=".1f")],
    )
    start = alt.Chart(pd.DataFrame({"rating": [6.5]})).mark_rule(color="gray", strokeDash=[4, 4]).encode(
        y=alt.Y("rating:Q", scale=alt.Scale(domain=[3, 10]))
    )
    st.altair_chart(start + line, width="stretch")
