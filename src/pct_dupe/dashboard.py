"""Streamlit dashboard. Run with: uv run streamlit run src/pct_dupe/dashboard.py"""

import json
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

# Absolute imports: Streamlit runs this file as a script, so relative imports fail.
from pct_dupe.advanced import CATEGORIES, RATES, advanced_stats
from pct_dupe.arena import show_arena, show_level_up
from pct_dupe.performance import AREAS, WEIGHTS, performance_scores
from pct_dupe.update_json_file import add_to_json
from pct_dupe.utils import CLUB_NAME, get_club_id, get_recent_games

DATA_FILE = Path(__file__).resolve().parents[2] / "data.json"

# Per-player, per-match numbers to pull from the API (all arrive as strings).
STAT_FIELDS = [
    "goals", "assists", "shots", "passesmade", "passattempts",
    "tacklesmade", "tackleattempts", "saves", "redcards", "mom", "rating",
]


def load_data(path: Path = DATA_FILE) -> list[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def find_club_id(data: list[dict], club_name: str = CLUB_NAME) -> str | None:
    """Look the club up in the saved matches, so viewing needs no network call."""
    for match in data:
        for club_id, club in match["clubs"].items():
            if club.get("details", {}).get("name", "").lower() == club_name.lower():
                return club_id
    return None


def get_games(data: list[dict], club_id: str) -> pd.DataFrame:
    """One row per match from our club's point of view, newest first."""
    rows = []
    for match in data:
        us = match["clubs"][club_id]
        them = next((c for i, c in match["clubs"].items() if i != club_id), {})
        if us["wins"] == "1":
            result = "W"
        elif us["losses"] == "1":
            result = "L"
        else:
            result = "D"
        rows.append({
            "match_id": match["matchId"],
            "date": datetime.fromtimestamp(match["timestamp"]),
            "opponent": them.get("details", {}).get("name", "Unknown"),
            "result": result,
            "goals_for": int(us["goals"]),
            "goals_against": int(us["goalsAgainst"]),
        })
    return pd.DataFrame(rows).sort_values("date", ascending=False, ignore_index=True)


def conversion_by_position(data: list[dict]) -> dict[str, float]:
    """Goals per shot for each position, over every player from both clubs."""
    goals, shots = {}, {}
    for match in data:
        for club in match["players"].values():
            for player in club.values():
                position = player.get("pos", "")
                goals[position] = goals.get(position, 0) + int(player.get("goals", 0))
                shots[position] = shots.get(position, 0) + int(player.get("shots", 0))
    return {p: goals[p] / shots[p] if shots[p] else 0.0 for p in shots}


def get_player_stats(data: list[dict], club_id: str, baselines: dict[str, float]) -> pd.DataFrame:
    """One row per player per match.

    expected_goals is shots times the average conversion rate for that position.
    It is NOT xG: it ignores where each shot was taken, so every shot counts the same.
    """
    rows = []
    for match in data:
        for player in match["players"].get(club_id, {}).values():
            row = {
                "match_id": match["matchId"],
                "player": player["playername"],
                "position": player.get("pos", ""),
            }
            row.update({field: float(player.get(field, 0)) for field in STAT_FIELDS})
            row["expected_goals"] = row["shots"] * baselines.get(row["position"], 0.0)
            rows.append(row)
    columns = ["match_id", "player", "position", *STAT_FIELDS, "expected_goals"]
    return pd.DataFrame(rows, columns=columns)


def player_total_stats(player_stats: pd.DataFrame) -> pd.DataFrame:
    """One row per player, aggregated over all their matches."""
    sums = [f for f in STAT_FIELDS if f != "rating"]
    totals = player_stats.groupby("player").agg(
        games=("match_id", "nunique"),
        rating=("rating", "mean"),
        expected_goals=("expected_goals", "sum"),
        **{f: (f, "sum") for f in sums},
    )
    totals[sums] = totals[sums].astype(int)
    totals["goal_involvements"] = totals["goals"] + totals["assists"]
    totals["conversion_pct"] = 100 * totals["goals"] / totals["shots"].where(totals["shots"] > 0)
    totals["shots_not_scored"] = (totals["shots"] - totals["goals"]).clip(lower=0)
    totals["finishing"] = totals["goals"] - totals["expected_goals"]
    # Percentages come from summed counts; zero attempts shows as blank, not 0%.
    totals["pass_pct"] = 100 * totals["passesmade"] / totals["passattempts"].where(totals["passattempts"] > 0)
    totals["tackle_pct"] = 100 * totals["tacklesmade"] / totals["tackleattempts"].where(totals["tackleattempts"] > 0)
    return totals.reset_index().sort_values(
        ["goal_involvements", "rating"], ascending=False, ignore_index=True
    )


def refresh_data() -> int:
    """Fetch recent matches from EA and append any new ones to the data file."""
    games = get_recent_games(get_club_id(CLUB_NAME))
    return add_to_json(games, str(DATA_FILE))


SHOOTING_HELP = (
    "Shots times the average conversion rate for that position across all saved matches. "
    "Not true xG: it ignores shot location, so every shot counts the same."
)
FINISHING_HELP = "Goals minus expected goals. Above zero means scoring more than average from the same number of shots."

# Blue for us / the main series, orange for the opposition.
BLUE, ORANGE = "#2a78d6", "#eb6834"

COLUMNS = {
    "date": st.column_config.DatetimeColumn("Date", format="MMM D, h:mm a"),
    "opponent": "Opponent",
    "result": "Result",
    "goals_for": "GF",
    "goals_against": "GA",
    "player": "Player",
    "position": "Position",
    "games": "Games",
    "goals": "Goals",
    "assists": "Assists",
    "shots": "Shots",
    "expected_goals": st.column_config.NumberColumn("Exp. goals", format="%.1f", help=SHOOTING_HELP),
    "passesmade": "Passes",
    "passattempts": "Attempted",
    "pass_pct": st.column_config.NumberColumn("Pass %", format="%.0f%%"),
    "tacklesmade": "Tackles won",
    "tackleattempts": "Attempted",
    "tackle_pct": st.column_config.NumberColumn("Tackle %", format="%.0f%%"),
    "saves": "Saves",
    "redcards": "Reds",
    "rating": st.column_config.NumberColumn("EA rating", format="%.1f"),
}


def table(frame: pd.DataFrame, columns: list[str], extra: dict | None = None) -> None:
    st.dataframe(frame, hide_index=True, column_order=columns, column_config={**COLUMNS, **(extra or {})})


def score_column(label: str):
    return st.column_config.ProgressColumn(label, min_value=0, max_value=100, format="%.0f")


def match_labels(games: pd.DataFrame) -> dict[str, str]:
    return {
        g.match_id: f"{g.date:%b %d %H:%M} · {g.result} {g.goals_for}-{g.goals_against} vs {g.opponent}"
        for g in games.itertuples()
    }


def pick_match(games: pd.DataFrame, key: str) -> str:
    labels = match_labels(games)
    return st.selectbox("Match", list(labels), format_func=lambda m: labels.get(m, m), key=key)


CARDS_PER_PAGE = 9
RESULT_BADGES = {"W": ":green-badge[WIN]", "D": ":gray-badge[DRAW]", "L": ":red-badge[LOSS]"}


def match_cards(games: pd.DataFrame) -> str:
    """A grid of match cards, newest first. Returns the id of the selected match."""
    if st.session_state.get("selected_match") not in set(games["match_id"]):
        st.session_state["selected_match"] = games.iloc[0]["match_id"]
    selected = st.session_state["selected_match"]

    pages = (len(games) - 1) // CARDS_PER_PAGE + 1
    page = 1
    if pages > 1:
        page = st.segmented_control("Page (newest first)", range(1, pages + 1), default=1, key="match_page") or 1
    shown = games.iloc[(page - 1) * CARDS_PER_PAGE : page * CARDS_PER_PAGE]

    for start in range(0, len(shown), 3):
        for col, game in zip(st.columns(3), shown.iloc[start : start + 3].itertuples()):
            with col.container(border=True):
                st.markdown(f"{RESULT_BADGES[game.result]} {game.date:%b %d, %H:%M}")
                st.markdown(f"### {game.goals_for} - {game.goals_against}")
                opponent = game.opponent.replace("_", "\\_").replace("*", "\\*")
                st.markdown(f"vs **{opponent}**")
                active = game.match_id == selected
                st.button(
                    "Viewing" if active else "View stats",
                    key=f"card_{game.match_id}",
                    type="primary" if active else "secondary",
                    width="stretch",
                    # A callback updates the choice before the page redraws.
                    on_click=st.session_state.__setitem__,
                    args=("selected_match", game.match_id),
                )
    return selected


def bar(frame: pd.DataFrame, column: str, title: str) -> None:
    """A small single-measure ranking of players."""
    st.markdown(f"**{title}**")
    st.bar_chart(
        frame, x="player", y=column, x_label="", y_label="", color=BLUE,
        horizontal=True, sort=f"-{column}", height=260,
    )


def show_overview(games: pd.DataFrame, player_stats: pd.DataFrame) -> None:
    counts = games["result"].value_counts()
    goals_for, goals_against = games["goals_for"].sum(), games["goals_against"].sum()
    cols = st.columns(5)
    cols[0].metric("Played", len(games), border=True)
    cols[1].metric("W-D-L", "-".join(str(counts.get(r, 0)) for r in "WDL"), border=True)
    cols[2].metric("Win rate", f"{counts.get('W', 0) / len(games):.0%}", border=True)
    cols[3].metric("Goals for / against", f"{goals_for} / {goals_against}", border=True)
    cols[4].metric("Goal difference", f"{goals_for - goals_against:+d}", border=True)

    # Player goals and shots only, so both sides of each ratio cover the same people.
    shots, goals = player_stats["shots"].sum(), player_stats["goals"].sum()
    expected = player_stats["expected_goals"].sum()
    cols = st.columns(5)
    cols[0].metric("Shots", int(shots), border=True)
    cols[1].metric("Shot conversion", f"{goals / shots:.0%}" if shots else "–", border=True)
    cols[2].metric("Shots not scored", int(max(shots - goals, 0)), border=True)
    cols[3].metric("Expected goals", f"{expected:.1f}", help=SHOOTING_HELP, border=True)
    cols[4].metric("Finishing +/-", f"{goals - expected:+.1f}", help=FINISHING_HELP, border=True)

    chart_col, table_col = st.columns([3, 2])
    with chart_col:
        st.subheader("Goals by match")
        timeline = games.iloc[::-1].reset_index(drop=True)
        timeline["match"] = timeline.index + 1
        timeline = timeline.rename(columns={"goals_for": "Scored", "goals_against": "Conceded"})
        st.bar_chart(
            timeline, x="match", y=["Scored", "Conceded"], color=[BLUE, ORANGE],
            stack=False, x_label="Match (oldest to newest)", y_label="Goals",
        )
    with table_col:
        st.subheader("Results")
        table(games, ["date", "opponent", "result", "goals_for", "goals_against"])


def show_match(games: pd.DataFrame, player_stats: pd.DataFrame, scores: pd.DataFrame) -> None:
    # Stats sit above the cards, so a click shows its result without scrolling past the list.
    detail = st.container()
    match_id = match_cards(games)
    game = games[games["match_id"] == match_id].iloc[0]
    lineup = player_stats[player_stats["match_id"] == match_id].copy()
    lineup = lineup.merge(scores[scores["match_id"] == match_id][["player", "score"]], on="player")
    lineup = lineup.sort_values("score", ascending=False)

    with detail:
        st.subheader(f"{game['date']:%b %d, %H:%M} vs {game['opponent']}")
        cols = st.columns(4)
        outcome = {"W": "Win", "D": "Draw", "L": "Loss"}[game["result"]]
        cols[0].metric(outcome, f"{game['goals_for']} - {game['goals_against']}", border=True)
        cols[1].metric("Shots", int(lineup["shots"].sum()), border=True)
        attempts = lineup["passattempts"].sum()
        cols[2].metric("Pass completion", f"{lineup['passesmade'].sum() / attempts:.0%}" if attempts else "–", border=True)
        if len(lineup):
            best = lineup.iloc[0]
            cols[3].metric(f"Top score: {best['player']}", f"{best['score']:.0f}/100", border=True)

        attack, passing, defending = st.tabs(["Attacking", "Passing", "Defending"])
        with attack:
            table(lineup, ["player", "position", "goals", "assists", "shots", "expected_goals", "rating"])
        with passing:
            lineup["pass_pct"] = 100 * lineup["passesmade"] / lineup["passattempts"].where(lineup["passattempts"] > 0)
            table(lineup, ["player", "passesmade", "passattempts", "pass_pct"])
        with defending:
            table(lineup, ["player", "tacklesmade", "tackleattempts", "saves", "redcards"])
        st.divider()
        st.subheader("All matches")


PER_GAME = ["goals", "assists", "mom", "redcards", "finishing", "passesmade", "tacklesmade"]


def per_game_stats(totals: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Per-game values for each player, plus the squad's average for the same stats.

    The squad average is per player per game: all totals divided by all appearances.
    """
    players = totals.copy()
    players[PER_GAME] = players[PER_GAME].div(players["games"], axis=0)

    summed = totals.sum(numeric_only=True)
    ratio = lambda top, bottom: 100 * summed[top] / summed[bottom] if summed[bottom] else float("nan")
    squad = {column: summed[column] / summed["games"] for column in PER_GAME}
    squad["rating"] = (totals["rating"] * totals["games"]).sum() / summed["games"]
    squad["conversion_pct"] = ratio("goals", "shots")
    squad["pass_pct"] = ratio("passesmade", "passattempts")
    squad["tackle_pct"] = ratio("tacklesmade", "tackleattempts")
    return players, squad


def show_players(totals: pd.DataFrame) -> None:
    players, squad = per_game_stats(totals)
    st.subheader("Player profile")
    name = st.selectbox("Player", players["player"])
    p = players[players["player"] == name].iloc[0]
    st.caption(f"{p['games']} game(s) played. Arrows compare with the squad average per player per game.")

    # label, column, number format, suffix
    cards = [
        ("Goals per game", "goals", ".2f", ""),
        ("Assists per game", "assists", ".2f", ""),
        ("EA rating", "rating", ".2f", ""),
        ("Man of the match per game", "mom", ".2f", ""),
        ("Finishing +/- per game", "finishing", "+.2f", ""),
        ("Passes per game", "passesmade", ".1f", ""),
        ("Tackles won per game", "tacklesmade", ".2f", ""),
        ("Shot conversion", "conversion_pct", ".0f", "%"),
        ("Pass completion", "pass_pct", ".0f", "%"),
        ("Tackle success", "tackle_pct", ".0f", "%"),
        ("Red cards per game", "redcards", ".2f", ""),
    ]
    for start in range(0, len(cards), 4):
        for col, (label, column, form, suffix) in zip(st.columns(4), cards[start:start + 4]):
            value, average = p[column], squad[column]
            missing = pd.isna(value)
            difference = None
            if not missing and not pd.isna(average):
                gap = value - average
                # A gap too small to show at this precision is neither up nor down.
                if float(format(abs(gap), form.lstrip("+"))):
                    difference = f"{gap:+{form.lstrip('+')}}{' pts' if suffix else ''} vs squad"
                else:
                    difference = "level with squad"
            col.metric(
                label,
                "–" if missing else f"{value:{form}}{suffix}",
                difference,
                delta_color="off" if difference == "level with squad" else "inverse" if column == "redcards" else "normal",
                delta_arrow="off" if difference == "level with squad" else "auto",
                help=FINISHING_HELP if column == "finishing" else None,
                border=True,
            )

    st.subheader("Squad comparison")
    groups = {
        "Attacking": [("goals", "Goals per game"), ("assists", "Assists per game"), ("conversion_pct", "Shot conversion %")],
        "Passing": [("passesmade", "Passes per game"), ("pass_pct", "Pass completion %")],
        "Defending": [("tacklesmade", "Tackles won per game"), ("tackle_pct", "Tackle success %")],
    }
    for tab, charts in zip(st.tabs(list(groups)), groups.values()):
        with tab:
            for col, (column, title) in zip(st.columns(len(charts)), charts):
                with col:
                    bar(players, column, title)


def show_performance(games: pd.DataFrame, scores: pd.DataFrame) -> None:
    st.caption(
        "A home-made score, not an EA stat. Each number is compared with every saved player in the "
        "same position (both clubs), so **50 is typical**. Scores shift as more matches are saved."
    )
    with st.expander("How the score is weighted"):
        weights = pd.DataFrame(WEIGHTS).T.reindex(columns=list(AREAS))
        weights.index.name = "Position"
        st.dataframe(weights.fillna(0).astype(int))
        for area, metrics in AREAS.items():
            names = ", ".join(m.replace("_", " ") + ("" if up else " (fewer is better)") for m, up in metrics.items())
            st.markdown(f"- **{area}:** {names}")

    season, single, trend = st.tabs(["Season", "By match", "Trend"])
    with season:
        average = (
            scores.groupby("player")
            .agg(games=("match_id", "nunique"), score=("score", "mean"), rating=("rating", "mean"))
            .reset_index()
            .sort_values("score", ascending=False)
        )
        by_position = scores.pivot_table(index="player", columns="position", values="score", aggfunc=["mean", "size"])
        extra = {"score": score_column("Avg score /100")}
        shown = []
        for position in sorted(scores["position"].unique()):
            name = position.title()
            average[f"{position}_score"] = average["player"].map(by_position["mean"][position])
            average[f"{position}_games"] = average["player"].map(by_position["size"][position])
            extra[f"{position}_score"] = st.column_config.NumberColumn(f"{name} score", format="%.1f")
            extra[f"{position}_games"] = st.column_config.NumberColumn(f"{name} games", format="%d")
            shown += [f"{position}_score", f"{position}_games"]
        table(average, ["player", "games", "score", *shown, "rating"], extra)
    with single:
        match_id = pick_match(games, "performance_match")
        match = scores[scores["match_id"] == match_id].sort_values("score", ascending=False)
        # Only show areas that count for someone in this match.
        areas = [a for a in AREAS if match[a].notna().any()]
        table(
            match,
            ["player", "position", "score", *areas, "rating"],
            {"score": score_column("Score /100"), **{a: st.column_config.NumberColumn(format="%.0f") for a in areas}},
        )
    with trend:
        name = st.selectbox("Player", sorted(scores["player"].unique()), key="trend_player")
        history = scores[scores["player"] == name].merge(games[["match_id", "date"]], on="match_id")
        history = history.sort_values("date", ignore_index=True)
        history["game"] = history.index + 1
        st.line_chart(
            history, x="game", y="score", color=BLUE,
            x_label=f"{name}'s games (oldest to newest)", y_label="Score /100",
        )


def show_advanced(games: pd.DataFrame, data: list[dict], club_id: str) -> None:
    st.caption(
        "Decoded from EA's undocumented event codes using "
        "[community research](https://github.com/Interactive-63/eafc-pro-clubs-api-research). "
        "Treat as estimates; they can differ slightly from the Matches and Players tabs."
    )
    labels = {"all": "All matches", **match_labels(games)}
    scope = st.selectbox("Matches", list(labels), format_func=lambda key: labels.get(key, key))
    per_game = scope == "all" and st.toggle("Per game average")
    matches = data if scope == "all" else [m for m in data if m["matchId"] == scope]

    for tab, category in zip(st.tabs(list(CATEGORIES)), CATEGORIES):
        with tab:
            table = advanced_stats(matches, club_id, category, per_game)
            config = {
                label: st.column_config.NumberColumn(format="%.0f%%")
                for label in RATES.get(category, {})
            }
            if per_game:
                config.update({label: st.column_config.NumberColumn(format="%.1f") for label in CATEGORIES[category]})
            st.dataframe(table, hide_index=True, column_config=config)


def main() -> None:
    st.set_page_config(page_title="Pro Clubs dashboard", page_icon="⚽", layout="wide")
    st.title("⚽ Pro Clubs dashboard")

    if st.sidebar.button("Fetch latest matches"):
        try:
            st.sidebar.success(f"Added {refresh_data()} new match(es).")
        except Exception as error:  # network/API failures shouldn't kill the page
            st.sidebar.error(f"Fetch failed: {error}")

    data = load_data()
    club_id = find_club_id(data)
    if club_id is None:
        st.info("No saved matches yet. Use **Fetch latest matches** in the sidebar.")
        return

    data = [m for m in data if club_id in m["clubs"]]
    games = get_games(data, club_id)
    st.caption(f"{CLUB_NAME} · {len(games)} saved league matches")
    player_stats = get_player_stats(data, club_id, conversion_by_position(data))
    scores = performance_scores(data, club_id)

    arena, level_up, overview, match, players, performance, advanced = st.tabs(
        ["🏟️ Arena", "🚀 Level up", "Overview", "Matches", "Players", "Performance", "Advanced"]
    )
    with arena:
        show_arena(games, scores)
    with level_up:
        show_level_up(games, scores)
    with overview:
        show_overview(games, player_stats)
    with match:
        show_match(games, player_stats, scores)
    with players:
        show_players(player_total_stats(player_stats))
    with performance:
        show_performance(games, scores)
    with advanced:
        show_advanced(games, data, club_id)


if __name__ == "__main__":
    main()
