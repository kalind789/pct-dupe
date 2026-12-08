"""Research paper: the methods write-up, shown as a PDF."""

from pathlib import Path

import streamlit as st

from pct_dupe.ui.common import Context

# An export of the write-up, so its numbers don't change as matches are saved.
PAPER = Path(__file__).resolve().parents[2] / "assets" / "research_paper.pdf"


def render(context: Context) -> None:
    st.caption(
        "A snapshot from 8 December 2026, based on 13 matches. "
        "The other pages use your latest saved data, so numbers can differ."
    )
    st.download_button(
        "Download PDF", PAPER.read_bytes(), file_name="pro_clubs_rating_methods.pdf", mime="application/pdf"
    )
    st.pdf(PAPER, height=900)
