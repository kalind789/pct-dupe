"""Fetch the club's latest matches from EA and save the new ones.

Run with: uv run pct-dupe
"""

from pct_dupe.data.api import get_club_id, get_recent_matches
from pct_dupe.config import CLUB_NAME
from pct_dupe.data.db import save_matches


def fetch_new_matches() -> int:
    """Returns how many new matches were saved."""
    return save_matches(get_recent_matches(get_club_id(CLUB_NAME)))


def main() -> None:
    print(f"Added {fetch_new_matches()} new match(es).")


if __name__ == "__main__":
    main()
