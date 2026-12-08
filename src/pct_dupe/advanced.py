"""Advanced stats decoded from EA's match_event_aggregate_0..3 fields.

EA does not document these event ids. The mapping is community research (FC 27):
https://github.com/Interactive-63/eafc-pro-clubs-api-research
Treat the numbers as estimates; some differ slightly from EA's own totals.
"""

import pandas as pd

# category -> {column label: event ids to add together}
CATEGORIES = {
    "Shooting": {
        "On target (box)": [13],
        "Off target (box)": [14],
        "On target (outside)": [18],
        "Off target (outside)": [19],
    },
    "Creating": {
        "Assists": [11],
        "Second assists": [115],
        "Through passes": [152],
        "Through-ball assists": [118],
    },
    "Passing": {
        "Completed": [215],
        "Failed": [216],
        "First-time": [143],
        "Switches": [144],
        "Offside": [153],
    },
    "Pass types": {
        "Forward": [30],
        "Forward failed": [31],
        "Long": [28],
        "Long failed": [29],
        "Crosses": [36],
        "Crosses failed": [37],
    },
    "Dribbling": {
        "Dribbles completed": [174],
        "Players beaten": [112],
        "Skill-move beats": [38],
        "Fouls won": [4],
    },
    "Defending": {
        "Interceptions": [6],
        "Standing tackles won": [229],
        "Sliding tackles won": [230],
        "Dispossessions": [158],
        "Aerials won": [265, 266],
        "Fouls conceded": [2, 3],
    },
    "Possession": {
        "Won: def third": [108],
        "Won: mid third": [109],
        "Won: att third": [110],
        "Lost: def third": [105],
        "Lost: mid third": [106],
        "Lost: att third": [107],
        "Out of position": [219],
    },
}

# category -> {column label: (numerator columns, denominator columns)}
RATES = {
    "Shooting": {
        "On target %": (
            ["On target (box)", "On target (outside)"],
            ["On target (box)", "Off target (box)", "On target (outside)", "Off target (outside)"],
        ),
        "Shots from box %": (
            ["On target (box)", "Off target (box)"],
            ["On target (box)", "Off target (box)", "On target (outside)", "Off target (outside)"],
        ),
    },
    "Passing": {"Completion %": (["Completed"], ["Completed", "Failed"])},
    "Pass types": {
        "Forward %": (["Forward"], ["Forward", "Forward failed"]),
        "Long %": (["Long"], ["Long", "Long failed"]),
        "Cross %": (["Crosses"], ["Crosses", "Crosses failed"]),
    },
}


def parse_events(player: dict) -> dict[int, int]:
    """Merge the four 'id:count,id:count' strings into one {id: count}."""
    events: dict[int, int] = {}
    for bucket in range(4):
        for pair in player.get(f"match_event_aggregate_{bucket}", "").split(","):
            if pair:
                event_id, count = pair.split(":")
                events[int(event_id)] = events.get(int(event_id), 0) + int(count)
    return events


def advanced_stats(matches: list[dict], club_id: str, category: str, per_game: bool = False) -> pd.DataFrame:
    """One row per player for a category, summed (or averaged) over the matches."""
    stats = CATEGORIES[category]
    rows = []
    for match in matches:
        for player in match["players"].get(club_id, {}).values():
            events = parse_events(player)
            row = {"Player": player["playername"]}
            row.update({label: sum(events.get(i, 0) for i in ids) for label, ids in stats.items()})
            rows.append(row)
    if not rows:
        return pd.DataFrame(columns=["Player", "Games", *stats])

    grouped = pd.DataFrame(rows).groupby("Player")
    totals, games = grouped.sum(), grouped.size()
    result = (totals.div(games, axis=0) if per_game else totals).copy()
    # Rates always come from totals, so averaging doesn't change them.
    for label, (top, bottom) in RATES.get(category, {}).items():
        attempts = totals[bottom].sum(axis=1)
        result[label] = 100 * totals[top].sum(axis=1) / attempts.where(attempts > 0)
    result.insert(0, "Games", games)
    return result.reset_index()
