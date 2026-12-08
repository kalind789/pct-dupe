import json
from curl_cffi import requests
import os
from .utils import CLUB_NAME, get_club_id, get_recent_games


def add_to_json(games: list[dict], filename: str = "data.json") -> int:
    """Add new games to the file, skipping ones already saved. Returns how many were added."""
    if os.path.exists(filename):
        with open(filename, "r", encoding="utf-8") as f:
            try:
                all_data = json.load(f)
            except json.JSONDecodeError:
                all_data = []
    else:
        all_data = []

    seen_ids = {game["matchId"] for game in all_data}

    added = 0
    for game in games:
        if game["matchId"] not in seen_ids:
            all_data.append(game)
            seen_ids.add(game["matchId"])
            added += 1

    if added:
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(all_data, f, indent=4)

    print(f"Added {added} new game(s), skipped {len(games) - added} duplicate(s).")
    return added

if __name__ == "__main__":
    COCO_BUTA_ID = get_club_id(CLUB_NAME)
    game_data = get_recent_games(COCO_BUTA_ID)

    add_to_json(games=game_data)