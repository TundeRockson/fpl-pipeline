# fpl-pipeline

A daily data pipeline for Fantasy Premier League. It snapshots the public FPL API every morning, keeps ten
past seasons alongside the snapshots, and models all of it in dbt. The same Airflow DAG runs on a laptop for
development and once a day in GitHub Actions.

Daily snapshots began on 30 December 2026, during gameweek 18 of the 2026-27 season. Points history goes back to
2016-17. Prices, ownership and injury news only exist from 30 December 2026 onward, because the API only ever
shows their current value and they can't be recovered later.

The FPL API is public but unofficial and undocumented. This is a personal, non-commercial project. It makes one
set of requests a day and pauses between them.

## How the data moves

1. **Snapshot.** Each morning at 06:17 UTC, `python -m fpl snapshot` pulls the player list, fixtures, and the
   current and previous gameweek's stats. A schema check stops the run before anything is saved if a field the
   pipeline relies on has gone missing.
2. **Store.** The daily job commits each snapshot, gzipped with a manifest and checksums, to the `snapshots`
   branch, and adds a line to `runs/log.jsonl`. Main only holds code.
3. **History.** Seasons 2016-17 to 2025-26 come from
   [vaastav/Fantasy-Premier-League](https://github.com/vaastav/Fantasy-Premier-League), pinned to commit
   `7ca01d3` and archived on the `snapshots` branch under `history/`, so the project never depends on that
   repository staying online.
4. **Load.** `python -m fpl load-duckdb` puts snapshots and history in the warehouse's `raw` schema. Snapshot
   rows keep each API record as JSON, so a new or renamed field never breaks a load.
5. **Model.** dbt turns the raw tables into staging, intermediate and mart models, with tests at every layer.

## Repository layout

| Path | What's in it |
| --- | --- |
| `fpl/` | The API client, schema checks, snapshot, history and load code |
| `dags/fpl_daily.py` | The Airflow DAG |
| `dbt/` | The dbt project: `staging`, `intermediate`, `marts`, macros and tests |
| `tests/` | Python tests, with small saved samples of each API response |
| `.github/workflows/` | `snapshot.yml` for the daily run, `ci.yml` for tests and a full dbt build on every push |
| `DECISIONS.md` | A dated log of every design choice and data fix |

## Models so far

| Model | Grain |
| --- | --- |
| `stg_fpl__snapshot_seasons` | One row per snapshot date, with its season |
| `stg_fpl__players` | One row per player per snapshot date |
| `stg_fpl__live` | One row per player per gameweek, from the newest snapshot of that gameweek |
| `stg_history__gameweeks` | One row per player per fixture, past seasons |
| `int_players` | One row per player per season, keyed on the player code that survives FPL's yearly id reset |
| `player_gameweeks` | One row per player per gameweek, every season since 2016-17, under a model contract |

## Running it

```bash
pip install -r requirements.txt
python -m fpl snapshot --out snapshots       # today's snapshot
python -m fpl backfill-live --out snapshots  # every finished gameweek of the season in progress
python -m fpl history --out data             # past seasons, at the pinned commit
python -m fpl load-duckdb --database fpl.duckdb --snapshots snapshots --history data/history
python -m pytest -q tests

cd dbt
DBT_PROFILES_DIR=. FPL_DUCKDB_PATH=../fpl.duckdb dbt deps
DBT_PROFILES_DIR=. FPL_DUCKDB_PATH=../fpl.duckdb dbt build
```

Airflow runs locally in Docker:

```bash
echo "AIRFLOW_UID=$(id -u)" > .env
docker compose up airflow-init
docker compose up -d
```

## Versions

Airflow 3.4.1, Python 3.12, dbt-duckdb 1.9 or later within 1.x, dbt_utils 1.3.0. The BigQuery target is
configured in `dbt/profiles.yml` but not yet in use as of 30 December 2026.

---

Built by Tunde Rockson. I'm a data analyst/analytics engineer working in dbt, SQL and PostgreSQL.
[LinkedIn](https://www.linkedin.com/in/akintunderockson/) · [GitHub](https://github.com/TundeRockson)

© 2026 Akintunde Rockson. All rights reserved. You're welcome to read and run this code; please ask before reusing it.
