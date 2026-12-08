"""Career totals: EA's all-time numbers for the club and each member."""

from datetime import datetime

import pandas as pd
import streamlit as st

from pct_dupe.ui.common import Context, load_totals

# EA's field -> column heading. Rates arrive as whole percentages.
MEMBER_COLUMNS = {
    "name": "Player",
    "favoritePosition": "Favourite position",
    "gamesPlayed": "Games",
    "winRate": "Win %",
    "ratingAve": "EA rating",
    "goals": "Goals",
    "assists": "Assists",
    "shotSuccessRate": "Shot success %",
    "passesMade": "Passes",
    "passSuccessRate": "Pass %",
    "tacklesMade": "Tackles",
    "tackleSuccessRate": "Tackle %",
    "manOfTheMatch": "MOTM",
    "redCards": "Reds",
    "cleanSheetsDef": "Clean sheets (DEF)",
    "cleanSheetsGK": "Clean sheets (GK)",
}
TEXT = ["Player", "Favourite position"]


def member_table(members: list[dict]) -> pd.DataFrame:
    """One row per member, numbers converted from EA's strings, most games first."""
    table = pd.DataFrame(members).reindex(columns=list(MEMBER_COLUMNS)).rename(columns=MEMBER_COLUMNS)
    numbers = [c for c in table.columns if c not in TEXT]
    table[numbers] = table[numbers].apply(pd.to_numeric, errors="coerce")
    games = table["Games"].where(table["Games"] > 0)
    table.insert(table.columns.get_loc("Assists") + 1, "G+A per game", (table["Goals"] + table["Assists"]) / games)
    return table.sort_values("Games", ascending=False, ignore_index=True)


def render(context: Context) -> None:
    saved = load_totals()
    if saved is None:
        st.info("No totals yet. Use **Fetch latest matches** in the sidebar.")
        return
    fetched_at, career = saved
    club = {key: int(value) for key, value in career["club"].items() if str(value).lstrip("-").isdigit()}
    st.caption(
        f"EA's all-time totals, fetched {datetime.fromtimestamp(fetched_at):%b %d, %H:%M}. "
        "The competition switch does not apply here, and these use EA's rating, not ours."
    )

    st.subheader("Club")
    cols = st.columns(4)
    cols[0].metric("Games", club["gamesPlayed"], border=True)
    cols[1].metric("W-D-L", f"{club['wins']}-{club['ties']}-{club['losses']}", border=True)
    cols[2].metric("Win rate", f"{club['wins'] / max(club['gamesPlayed'], 1):.0%}", border=True)
    cols[3].metric("Goals for / against", f"{club['goals']} / {club['goalsAgainst']}", border=True)
    cols = st.columns(4)
    cols[0].metric("Best division", club.get("bestDivision", "–"), border=True)
    cols[1].metric("Promotions", club.get("promotions", "–"), border=True)
    cols[2].metric("Relegations", club.get("relegations", "–"), border=True)
    cols[3].metric("Skill rating", club.get("skillRating", "–"), border=True)

    st.subheader("League and playoffs")
    cols = st.columns(2)
    cols[0].metric("League games", club.get("leagueAppearances", "–"), border=True)
    cols[1].metric("Playoff games", club.get("gamesPlayedPlayoff", "–"), border=True)
    st.caption(
        "EA only splits the number of games. It does not break down wins, goals or member stats "
        "by competition, and does not say whether member stats include playoffs."
    )
    if career["season_finishes"]:
        finishes = pd.DataFrame([
            {"Season": f["seasonId"], "Best division": f["bestDivision"], "Best finish group": f["bestFinishGroup"]}
            for f in career["season_finishes"]
        ])
        st.markdown("**Best finish by season** (from EA's playoff achievements)")
        st.dataframe(finishes, hide_index=True)

    st.subheader("Members")
    percent = {c: st.column_config.NumberColumn(c, format="%d%%") for c in MEMBER_COLUMNS.values() if c.endswith("%")}
    st.dataframe(
        member_table(career["members"]),
        hide_index=True,
        column_config={
            **percent,
            "EA rating": st.column_config.NumberColumn(format="%.1f"),
            "G+A per game": st.column_config.NumberColumn(format="%.2f"),
        },
    )
