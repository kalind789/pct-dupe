"""Streamlit entry point.

Run with: uv run streamlit run src/pct_dupe/dashboard.py
"""

import streamlit as st

from pct_dupe.config import CLUB_NAME
from pct_dupe.data.fetch import fetch_latest
from pct_dupe.ui.common import load_context, load_totals
from pct_dupe.ui.pages import arena, career, level_up, matches, method, overview, paper, players

COMPETITIONS = {"League": "league", "Playoffs": "playoff"}
# These pages don't depend on the saved matches of the chosen competition.
ALWAYS_SHOWN = {"career", "ratings", "paper"}

# url path -> (title, icon, module)
PAGES = {
    "overview": ("Overview", "📋", overview),
    "matches": ("Match centre", "⚽", matches),
    "players": ("Players", "👤", players),
    "arena": ("Arena", "🏟️", arena),
    "level-up": ("Level up", "🚀", level_up),
    "career": ("Career totals", "🏆", career),
    "ratings": ("How ratings work", "🧮", method),
    "paper": ("Research paper", "📄", paper),
}


def main() -> None:
    st.set_page_config(page_title="Pro Clubs dashboard", page_icon="⚽", layout="wide")

    label = st.sidebar.segmented_control("Competition", list(COMPETITIONS), default="League") or "League"
    if st.sidebar.button("Fetch latest matches"):
        try:
            added = fetch_latest()
            st.sidebar.success(f"Added {added['league']} league and {added['playoff']} playoff match(es).")
        except Exception as error:  # network/API failures shouldn't kill the page
            st.sidebar.error(f"Fetch failed: {error}")
        finally:  # matches may have been saved even if a later request failed
            load_context.clear()
            load_totals.clear()

    context = load_context(COMPETITIONS[label])
    if context is None:
        st.info("No saved matches yet. Use **Fetch latest matches** in the sidebar.")
        return

    def page(path: str, title: str, icon: str, module) -> st.Page:
        def show() -> None:
            st.title(title)
            if path not in ALWAYS_SHOWN:
                st.caption(f"{CLUB_NAME} · {len(context.games)} saved {label.lower().rstrip('s')} match(es)")
                if context.games.empty:
                    st.info(
                        f"No {label.lower().rstrip('s')} matches saved yet. EA only keeps the last 10, "
                        "so fetch soon after playing them."
                    )
                    return
            module.render(context)

        return st.Page(show, title=title, icon=icon, url_path=path, default=path == "overview")

    st.navigation([page(path, *spec) for path, spec in PAGES.items()]).run()


main()
