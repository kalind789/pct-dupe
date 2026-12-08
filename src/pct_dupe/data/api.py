"""Client for EA's unofficial Pro Clubs API."""

# curl_cffi impersonates a real browser; EA appears to reject plain `requests`.
from curl_cffi import requests

from pct_dupe.config import PLATFORM

BASE_URL = "https://proclubs.ea.com/api/fc"
HEADERS = {
    "Accept": "application/json",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.ea.com/",
    "Origin": "https://www.ea.com",
}

session = requests.Session(impersonate="chrome")
session.headers.update(HEADERS)


def _get(path: str, **params) -> list[dict]:
    response = session.get(f"{BASE_URL}/{path}", params={"platform": PLATFORM, **params}, timeout=15)
    response.raise_for_status()
    return response.json()


def get_club_id(club_name: str) -> str:
    """Resolve a club name to its id."""
    results = _get("allTimeLeaderboard/search", clubName=club_name)
    if not results:
        raise ValueError(f"No club found named {club_name!r}")
    return results[0]["clubId"]


def get_recent_matches(club_id: str) -> list[dict]:
    """The club's most recent league matches. EA only returns the latest few."""
    return _get("clubs/matches", clubIds=club_id, matchType="leagueMatch")
