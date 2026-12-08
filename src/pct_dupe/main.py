from curl_cffi import requests

CLUB_NAME = "cocobutakisses"
BASE = "https://proclubs.ea.com/api/fc"
PLATFORM = "common-gen5"

HEADERS = {
    "Accept": "application/json",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.ea.com/",
    "Origin": "https://www.ea.com",
}

session = requests.Session(impersonate="chrome")
session.headers.update(HEADERS)


def get_club_id(club_name: str) -> str:
    """Search the Pro Clubs API to get the club ID."""
    response = session.get(
        f"{BASE}/allTimeLeaderboard/search",
        params={"platform": PLATFORM, "clubName": club_name},
        timeout=15,
    )
    response.raise_for_status()
    data = response.json()

    if not data:
        raise ValueError(f"No club found named {club_name!r}")

    club_id = data[0]["clubId"]
    print(f"Found {data[0].get('clubName')} -> {club_id}")
    return club_id


def get_recent_game_log(club_id: str):
    response = session.get(
        f"{BASE}/clubs/matches",
        params={"platform": PLATFORM, "clubIds": club_id, "matchType": "leagueMatch"},
        timeout=15,
    )
    response.raise_for_status()
    data = response.json()
    print(data)
    return data


if __name__ == "__main__":
    club_id = get_club_id(CLUB_NAME)
    get_recent_game_log(club_id)