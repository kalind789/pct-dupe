"""Fetch the club's latest matches and all-time totals from EA.

Run with: uv run pct-dupe
"""

from pct_dupe.config import CLUB_NAME
from pct_dupe.data.api import get_career, get_club_id, get_recent_matches
from pct_dupe.data.db import save_career, save_matches


def fetch_latest() -> dict[str, int]:
    """Save new league and playoff matches and the career totals. Returns new matches by type."""
    club_id = get_club_id(CLUB_NAME)
    added = {
        "league": save_matches(get_recent_matches(club_id, "leagueMatch")),
        "playoff": save_matches(get_recent_matches(club_id, "playoffMatch"), playoff=True),
    }
    # Matches are saved first, so a failure here cannot lose any.
    save_career(get_career(club_id))
    return added


def main() -> None:
    added = fetch_latest()
    print(f"Added {added['league']} league and {added['playoff']} playoff match(es). Career totals are up to date.")


if __name__ == "__main__":
    main()
