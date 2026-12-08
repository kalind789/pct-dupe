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


def get_recent_matches(club_id: str, match_type: str = "leagueMatch") -> list[dict]:
    """The latest matches of one type ("leagueMatch" or "playoffMatch"). EA keeps only the last 10."""
    return _get("clubs/matches", clubIds=club_id, matchType=match_type, maxResultCount=10)


def get_career(club_id: str) -> dict:
    """All-time totals for the club and its members, as EA sends them."""
    return {
        "club": _get("clubs/overallStats", clubIds=club_id)[0],
        "season_finishes": _get("club/playoffAchievements", clubId=club_id),
        "members": _get("members/stats", clubId=club_id)["members"],
    }
