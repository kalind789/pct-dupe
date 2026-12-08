# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

`pct-dupe` is an early-stage Python (>=3.13) project that pulls EA FC Pro Clubs match data from EA's unofficial API (`https://proclubs.ea.com/api/fc`). `README.md` is empty and there is no test suite, linter config, or CI yet.

## Commands

Managed with `uv` (build backend `uv_build`; lockfile `uv.lock`).

- Install deps: `uv sync`
- Run the script: `uv run python src/pct_dupe/main.py` (makes live network calls and prints the raw response)
- Run the dashboard: `uv run streamlit run src/pct_dupe/dashboard.py` (reads the root `data.json`)
- Append new matches to `data.json`: `uv run python -m pct_dupe.update_json_file` (run from the repo root)
- Note: the `pct-dupe` console script points at `pct_dupe:main` in `src/pct_dupe/__init__.py`, which is still the placeholder "Hello from pct-dupe!" and does not call the API code.

## Architecture

- `src/pct_dupe/main.py` holds the API client logic: a module-level `curl_cffi` `Session` with `impersonate="chrome"` plus EA-style `Referer`/`Origin` headers. Impersonation is needed because EA's endpoint appears to reject plain `requests` clients, so don't swap it for `requests`. The flow has two steps:
  1. `get_club_id(name)` calls `/allTimeLeaderboard/search` to resolve a club name to a `clubId`.
  2. `get_recent_game_log(club_id)` calls `/clubs/matches` with `matchType=leagueMatch`.
  `CLUB_NAME`, `PLATFORM` (`common-gen5`) and `BASE` are hardcoded constants at the top.
- `src/pct_dupe/main.ipynb` is the exploratory scratchpad. It mirrors `main.py` and dumps responses to `data.json`. Keep it in sync if you change the client functions.
- `src/pct_dupe/data.json` is a saved sample response from `/clubs/matches`: a list of matches, each with `matchId`, `timestamp`, and a `clubs` dict keyed by club ID. Use it to inspect the response shape without hitting the API. Numeric values in it are strings.
- `requests` is declared in `pyproject.toml` but the code uses `curl_cffi`.
