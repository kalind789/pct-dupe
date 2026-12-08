# pct-dupe

A Streamlit dashboard for an EA FC Pro Clubs side: results, a match centre,
player scouting profiles, squad leaderboards and a match rating from 3 to 10.
Data comes from EA's unofficial API.

## Run

```bash
uv sync
uv run streamlit run src/pct_dupe/dashboard.py --server.address localhost
```

## Ratings

Everyone starts at 6.5. Position-weighted categories and match events move the
number between 3 and 10. It is a home-made formula, not Sofascore's or EA's; the
**How ratings work** page shows the weights, and
`src/pct_dupe/analytics/rating.py` is where to change them.

## Test

```bash
uv run pytest
```

## Get new matches

Click **Fetch latest matches** in the sidebar, or run `uv run pct-dupe`.
This saves league and playoff matches and EA's career totals. EA only returns
the last 10 matches of each kind, so fetch after each session.

The sidebar switch shows league or playoff matches; **Career totals** shows
EA's all-time numbers.

To use another club, change `CLUB_NAME` in `src/pct_dupe/config.py`.

## Data

Matches are saved in `pct_clubs.db` (SQLite). The `matches` table keeps each
match as EA sent it; the `club_results` and `player_matches` views are for
querying:

```bash
sqlite3 pct_clubs.db "SELECT player_name, SUM(goals) FROM player_matches
  WHERE club_id = '620614' GROUP BY player_name ORDER BY 2 DESC"
```
