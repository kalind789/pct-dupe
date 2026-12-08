"""EA's match_event_aggregate_0..3 fields.

EA does not document these event ids. The mapping is community research (FC 27):
https://github.com/Interactive-63/eafc-pro-clubs-api-research
Treat the numbers as estimates; some differ slightly from EA's own totals.
"""

# column name -> event ids to add together. These feed the ratings.
EVENTS: dict[str, tuple[int, ...]] = {
    "box_on_target": (13,),
    "box_off_target": (14,),
    "outside_on_target": (18,),
    "outside_off_target": (19,),
    "second_assists": (115,),
    "through_passes": (152,),
    "through_ball_assists": (118,),
    # Unnamed by the research. A commenter there reads it as "passes that lead to a shot".
    "shot_setups": (114,),
    "forward_passes": (30,),
    "dribbles": (174,),
    "players_beaten": (112,),
    "fouls_won": (4,),
    "interceptions": (6,),
    "dispossessions": (158,),
    "aerials_won": (265, 266),
    "fouls": (2, 3),
    "possession_lost": (105, 106, 107),
    "out_of_position": (219,),
}

# category -> {column label: event ids}. These are the Stats explorer tables.
CATEGORIES: dict[str, dict[str, tuple[int, ...]]] = {
    "Shooting": {
        "On target (box)": (13,),
        "Off target (box)": (14,),
        "On target (outside)": (18,),
        "Off target (outside)": (19,),
    },
    "Creating": {
        "Assists": (11,),
        "Second assists": (115,),
        "Through passes": (152,),
        "Through-ball assists": (118,),
        "Shot setups (est.)": (114,),
    },
    "Passing": {
        "Completed": (215,),
        "Failed": (216,),
        "First-time": (143,),
        "Switches": (144,),
        "Offside": (153,),
    },
    "Pass types": {
        "Forward": (30,),
        "Forward failed": (31,),
        "Long": (28,),
        "Long failed": (29,),
        "Crosses": (36,),
        "Crosses failed": (37,),
    },
    "Dribbling": {
        "Dribbles completed": (174,),
        "Players beaten": (112,),
        "Skill-move beats": (38,),
        "Fouls won": (4,),
    },
    "Defending": {
        "Interceptions": (6,),
        "Standing tackles won": (229,),
        "Sliding tackles won": (230,),
        "Dispossessions": (158,),
        "Aerials won": (265, 266),
        "Fouls conceded": (2, 3),
    },
    "Possession": {
        "Won: def third": (108,),
        "Won: mid third": (109,),
        "Won: att third": (110,),
        "Lost: def third": (105,),
        "Lost: mid third": (106,),
        "Lost: att third": (107,),
        "Out of position": (219,),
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
