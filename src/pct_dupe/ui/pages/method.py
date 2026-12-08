"""How ratings work, generated from the settings so it can't drift from the code."""

import pandas as pd
import streamlit as st

from pct_dupe.analytics import rating
from pct_dupe.ui.common import Context


def render(context: Context) -> None:
    st.markdown(
        f"Everyone starts at **{rating.BASE}** and finishes between **{rating.LOWEST:.0f}** and "
        f"**{rating.HIGHEST:.0f}**. Categories compare you with every saved player in the same position "
        f"(both clubs): above typical adds points, below takes them away. This is **our own formula**, "
        "modelled on how public rating sites describe theirs. It is not Sofascore's or EA's."
    )
    st.subheader("Category weights by position (%)")
    weights = pd.DataFrame(rating.WEIGHTS).T.reindex(columns=list(rating.CATEGORIES)).fillna(0).astype(int)
    weights.index = weights.index.str.title()
    weights.index.name = "Position"
    st.dataframe(weights)

    st.subheader("What each category measures")
    for category, group in rating.CATEGORIES.items():
        names = ", ".join(m.label + ("" if m.higher_is_better else " (fewer is better)") for m in group)
        st.markdown(f"- **{category}:** {names}")

    st.subheader("Match events")
    for label, points in rating.EVENT_POINTS.values():
        st.markdown(f"- **{label}:** {points:+.1f} each" + (" (defenders and goalkeepers)" if label == "Clean sheet" else ""))

    inside, outside = context.shot_values
    st.subheader("Expected goals")
    st.markdown(f"A shot inside the box is currently worth **{inside:.2f}** and outside it **{outside:.2f}**.")

    st.subheader("Caveats")
    st.markdown(
        f"- Positions with under {rating.MIN_POOL} saved appearances are compared with everyone.\n"
        "- Ratings of past matches shift as more matches are saved.\n"
        "- Most detail comes from undocumented event codes, so treat it as an estimate.\n"
        "- There are no pass locations, so a risky pass and a safe one can look the same."
    )
