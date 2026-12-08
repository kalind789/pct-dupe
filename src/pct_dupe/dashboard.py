"""Streamlit entry point.

Run with: uv run streamlit run src/pct_dupe/dashboard.py
"""

import streamlit as st

from pct_dupe.config import CLUB_NAME
from pct_dupe.data.fetch import fetch_new_matches
from pct_dupe.ui.common import load_context
from pct_dupe.ui.pages import arena, level_up, matches, method, overview, paper, players

# url path -> (title, icon, module)
PAGES = {
    "overview": ("Overview", "📋", overview),
    "matches": ("Match centre", "⚽", matches),
    "players": ("Players", "👤", players),
    "arena": ("Arena", "🏟️", arena),
    "level-up": ("Level up", "🚀", level_up),
    "ratings": ("How ratings work", "🧮", method),
    "paper": ("Research paper", "📄", paper),
}


def main() -> None:
    st.set_page_config(page_title="Pro Clubs dashboard", page_icon="⚽", layout="wide")

    if st.sidebar.button("Fetch latest matches"):
        try:
            st.sidebar.success(f"Added {fetch_new_matches()} new match(es).")
            load_context.clear()
        except Exception as error:  # network/API failures shouldn't kill the page
            st.sidebar.error(f"Fetch failed: {error}")

    context = load_context()
    if context is None:
        st.info("No saved matches yet. Use **Fetch latest matches** in the sidebar.")
        return

    def page(path: str, title: str, icon: str, module) -> st.Page:
        def show() -> None:
            st.title(title)
            st.caption(f"{CLUB_NAME} · {len(context.games)} saved league matches")
            module.render(context)

        return st.Page(show, title=title, icon=icon, url_path=path, default=path == "overview")

    st.navigation([page(path, *spec) for path, spec in PAGES.items()]).run()


main()
