# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

`pct-dupe` (Python >=3.13) is a Streamlit dashboard over EA FC Pro Clubs match data from EA's unofficial API. There is no linter config or CI.

## Commands

Managed with `uv` (build backend `uv_build`; lockfile `uv.lock`).

- Install deps: `uv sync`
- Run the dashboard: `uv run streamlit run src/pct_dupe/dashboard.py`
- Save new matches (live network calls): `uv run pct-dupe`
- Run the tests: `uv run pytest`

## Architecture

All in `src/pct_dupe/`. Data flows `data` → `analytics` → `ui`.

- `config.py`: `CLUB_NAME`, `PLATFORM`, `DB_PATH`.
- `data/api.py`: EA client. Uses `curl_cffi` with `impersonate="chrome"` because EA appears to reject plain `requests`.
- `data/db.py`: SQLite (`pct_clubs.db` at the repo root, committed to git). `matches` keeps EA's raw JSON and is the source of truth; `club_results` and `player_matches` are views over it. `CREATE VIEW IF NOT EXISTS` won't update an existing view: drop it first when changing one.
- `data/fetch.py`: fetch and save; used by the CLI and the sidebar button. A match is a playoff match if its id is in `playoff_matches`; EA's career totals are snapshots in `career`.
- `analytics/` has no Streamlit code. `tables.py` parses matches into one row per player per match (both clubs); everything else starts from it. `events.py` decodes the undocumented `match_event_aggregate_*` ids (community research, so estimates). `xg.py`: shot-zone xG estimate. `rating.py`: the 3-10 rating; metrics, weights and points are constants at the top. `summary.py`: season and explorer tables. `rivalry.py`: crowns, records, targets.
- `dashboard.py`: entry point and navigation. `ui/pages/` has one module per page, each with `render(context)`; `ui/common.py` builds the cached `Context`; `ui/charts.py` holds the Altair charts.
- `assets/research_paper.pdf`: exported snapshot of the methods write-up, shown by `ui/pages/paper.py`. It does not update itself; re-export it when the rating changes.
- `main.ipynb`: old exploratory scratchpad with its own copy of the client. Nothing imports it.

EA sends numbers as strings. xG here is a two-zone estimate, not a real xG model.
