"""SQLite storage for matches.

Each match is stored exactly as EA sent it, in one JSON column, so nothing is
lost. The views expose the useful fields as ordinary columns for querying.
"""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

from pct_dupe.config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS matches (
    match_id  TEXT PRIMARY KEY,
    played_at INTEGER NOT NULL,  -- Unix time
    data      TEXT NOT NULL CHECK (json_valid(data))
);

CREATE VIEW IF NOT EXISTS club_results AS
SELECT
    m.match_id,
    datetime(m.played_at, 'unixepoch') AS played_at_utc,
    club.key AS club_id,
    club.value ->> '$.details.name' AS club_name,
    CAST(club.value ->> '$.goals' AS INTEGER) AS goals_for,
    CAST(club.value ->> '$.goalsAgainst' AS INTEGER) AS goals_against,
    CASE
        WHEN club.value ->> '$.wins' = '1' THEN 'W'
        WHEN club.value ->> '$.losses' = '1' THEN 'L'
        ELSE 'D'
    END AS result
FROM matches AS m, json_each(m.data, '$.clubs') AS club;

CREATE VIEW IF NOT EXISTS player_matches AS
SELECT
    m.match_id,
    datetime(m.played_at, 'unixepoch') AS played_at_utc,
    club.key AS club_id,
    player.key AS player_id,
    player.value ->> '$.playername' AS player_name,
    player.value ->> '$.pos' AS position,
    CAST(player.value ->> '$.rating' AS REAL) AS rating,
    CAST(player.value ->> '$.goals' AS INTEGER) AS goals,
    CAST(player.value ->> '$.assists' AS INTEGER) AS assists,
    CAST(player.value ->> '$.shots' AS INTEGER) AS shots,
    CAST(player.value ->> '$.passesmade' AS INTEGER) AS passes_completed,
    CAST(player.value ->> '$.passattempts' AS INTEGER) AS pass_attempts,
    CAST(player.value ->> '$.tacklesmade' AS INTEGER) AS tackles_won,
    CAST(player.value ->> '$.tackleattempts' AS INTEGER) AS tackle_attempts,
    CAST(player.value ->> '$.saves' AS INTEGER) AS saves,
    CAST(player.value ->> '$.redcards' AS INTEGER) AS red_cards,
    CAST(player.value ->> '$.mom' AS INTEGER) AS man_of_the_match
FROM matches AS m,
     json_each(m.data, '$.players') AS club,
     json_each(club.value) AS player;
"""


def connect(path: Path = DB_PATH) -> sqlite3.Connection:
    """Open the database, creating the table and views if needed."""
    connection = sqlite3.connect(path)
    connection.executescript(SCHEMA)
    return connection


def save_matches(matches: list[dict], path: Path = DB_PATH) -> int:
    """Insert matches that aren't saved yet. Returns how many were added."""
    rows = [(m["matchId"], int(m["timestamp"]), json.dumps(m)) for m in matches]
    with closing(connect(path)) as connection, connection:  # the second one commits
        before = connection.total_changes
        connection.executemany("INSERT OR IGNORE INTO matches VALUES (?, ?, ?)", rows)
        return connection.total_changes - before


def load_matches(path: Path = DB_PATH) -> list[dict]:
    """All saved matches, oldest first."""
    with closing(connect(path)) as connection:
        rows = connection.execute("SELECT data FROM matches ORDER BY played_at, match_id")
        return [json.loads(data) for (data,) in rows]
