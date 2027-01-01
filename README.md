# fpl-pipeline

[![daily snapshot](https://github.com/TundeRockson/fpl-pipeline/actions/workflows/snapshot.yml/badge.svg)](https://github.com/TundeRockson/fpl-pipeline/actions/workflows/snapshot.yml)
[![ci](https://github.com/TundeRockson/fpl-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/TundeRockson/fpl-pipeline/actions/workflows/ci.yml)

A Fantasy Premier League pipeline that runs every morning and can't afford to miss a day. The FPL API mostly
shows the present: points can be fetched again forever, but it keeps only one price and one ownership figure per
gameweek, and no record of old injury news. The day by day changes are gone unless someone saves them. So the pipeline snapshots the API daily, keeps ten past seasons beside it, models everything in dbt on
DuckDB and BigQuery, reads the injury news, and freezes a points forecast before every deadline so it can be scored
honestly afterward.

**[Live status](https://tunderockson.com/fpl/status/) · [Write-up](https://tunderockson.com/fpl/) ·
[dbt docs](https://tunderockson.com/fpl/docs/) · [Open dataset](https://github.com/TundeRockson/fpl-pipeline/releases)**

![The daily run: three inputs, seven Airflow tasks, four outputs](docs/pipeline.svg)

## Worth a look

| | |
| --- | --- |
| **Never loses a day** | The snapshot is the first task, and it's committed even if a later task fails. A schema check stops the run before saving anything FPL has quietly renamed. |
| **Rules before a model** | Four pattern rules read 133 of 136 injury news lines; Claude Haiku 5.5 reads only what's left. Scored on hand labels: rules 134/136, Claude 136/136, about 2 cents for all of them. |
| **A forecast on the record** | Frozen before each deadline, never touched after, and scored against FPL's own expected points. The commit history proves when each was saved. |
| **One project, two warehouses** | The same dbt models build in DuckDB and BigQuery, and the run fails if any mart's row count differs between them. |
| **No stored keys** | GitHub Actions reaches Claude and Google Cloud with short-lived identity tokens, trusted only from this repo's `main` branch. |
| **Still makes sense in five years** | The season is worked out from the data, players are keyed on the id that survives seasons, history is pinned to one commit and archived, and every choice is dated in [DECISIONS.md](DECISIONS.md). |

Daily snapshots began on 30 December 2026, in gameweek 18 of 2026-27; points history goes back to 2016-17. The FPL
API is public but unofficial and undocumented. This is a personal, non-commercial project that makes one set of
requests a day, two if the first run failed, and pauses between them.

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
6. **News.** `python -m fpl parse-news` turns each new line of player news into fields: reason, body part,
   expected return date, chance of playing, and the club for a transfer. Rules handle FPL's usual templates;
   Claude (`claude-haiku-5-5`, with structured output) sees only lines no rule matches, at most 40 a run, and
   only once Claude access is set up (keyless in GitHub Actions; see below). A line neither can read goes to a review queue, and a dbt test warns
   while any are waiting. Each line is parsed once and kept in `news/parsed.csv` on the `snapshots` branch.
7. **Forecast.** `python -m fpl freeze` saves the next gameweek's forecast to `forecasts/<season>/` on the
   `snapshots` branch. Each run before the deadline replaces it with a fresher one; after the deadline the file
   is never written again, and the branch's commit history shows when each version was saved. Once the
   gameweek is played, `forecast_scores` measures it.

The DAG runs these as seven tasks: snapshot, load, parse news, build, freeze, status, publish to BigQuery. The status task
writes `status/status.json` for the public status page; only a run that gets that far writes it, so a stale file means a
failed or missed run. The BigQuery task then adds its own result, so a failure there shows on the page too. GitHub can
delay or drop a scheduled run, so a second one is set for 18:47 UTC; it stops at once if the day is already complete. Everything after the snapshot runs in a separate
Python environment so dbt's dependencies never have to agree with Airflow's. GitHub Actions runs the DAG inside the
image built from this repo's `Dockerfile`, the same one `docker compose` uses locally, and CI checks on every pull
request that the image builds and the DAG loads in it.

## Rules against a model

On 30 December 2026, four rules read 133 of the 136 distinct news lines in the API. FPL writes nearly all of
them from a template. So the model isn't the main parser; it's the challenger. Both are scored field by field
on hand-labeled lines in `evals/news_labels.csv` with `python -m fpl eval-news` (the `--model` flag scores Claude
too). CI scores the rules on every push and never calls the model, so it costs nothing.

### Claude access without a stored key

GitHub Actions signs in to the Claude API with Workload Identity Federation: each run asks GitHub for a
short-lived identity token, and Anthropic trades it for an access token that lasts ten minutes. No API key is
stored anywhere. A federation rule in the Claude Console only accepts tokens from this repo's `main` branch.
The four ids it needs (organization, service account, federation rule, workspace) sit in the workflow files in
plain sight: none of them grants access without a GitHub token from this repo. If Claude can't be reached, the
pipeline carries on with the rules and sends the odd line to review. To score Claude, run the "score the news
parsers" workflow by hand.

## The forecast

Version 1, first frozen for gameweek 19 of 2026-27 (deadline 1 January 2027, 18:30 UTC), is deliberately
simple so later versions have something honest to beat:

- **Expected minutes** are the player's average over the last four finished gameweeks, times his chance of
  playing from FPL's injury news, times the number of fixtures his team has that gameweek.
- **Points per 90** come from his last six gameweeks, blended with his position's average as if he'd also played
  270 minutes at that rate. A player with little time stays close to the average; a regular is mostly himself.
- **Forecast** = expected minutes / 90 × points per 90.

It is scored against two baselines frozen at the same moment: the player's average points over his last four
gameweeks, and FPL's own expected points (`ep_next`). Scores are mean absolute error over every player, and
again over only the players who played, since the many who don't play flatter every method.

## Two warehouses

DuckDB is the development warehouse and the one CI builds. Since 31 December 2026 the daily run also copies
the raw tables to BigQuery (project `fpl-pipeline-519400`, US) in free batch load jobs, builds the same dbt
project there, and fails if any mart's row count differs between the two. GitHub Actions signs in to Google
Cloud with Workload Identity Federation, so no service account key exists; `scripts/setup_gcp.sh` is the
one-time setup. Every query is capped at 1 GB scanned, the project as a whole at about 30 GiB of queries a day (so a month can never pass BigQuery's free 1 TiB), and a $1 budget watches the project. Passing it does more than send an email: a small Cloud Run function (`billing_shutoff/`, set up by `scripts/setup_billing_shutoff.sh`) unlinks billing from the project, which stops every paid service until billing is linked again.

The daily BigQuery work is kept small on purpose. The raw snapshot tables are partitioned by month on
`snapshot_date`, and a run replaces only the current month's partition. `player_daily` is incremental, partitioned
the same way and clustered by player, so a run rewrites one month. `player_gameweeks` is incremental and clustered by
season and player, and a run merges only the current season, since past seasons never change. A run that needs a full
rebuild is started by hand with the `full_refresh` option.

## Open dataset

Every Monday a workflow publishes a GitHub release named `data-<date>` with two Parquet files and a data
dictionary written from the dbt model docs:

| File | Grain |
| --- | --- |
| `player_daily.parquet` | One row per player per day since 30 December 2026: price, ownership, status, injury news and its parsed fields |
| `player_gameweeks.parquet` | One row per player per gameweek, every season since 2016-17 |

`release.json` beside them gives row counts and a checksum for each file.

## Repository layout

| Path | What's in it |
| --- | --- |
| `fpl/` | The API client, schema checks, snapshot, history and load code |
| `dags/fpl_daily.py` | The Airflow DAG |
| `dbt/` | The dbt project: `staging`, `intermediate`, `marts`, macros and tests |
| `tests/` | Python tests, with small saved samples of each API response |
| `.github/workflows/` | `snapshot.yml` for the daily run, `ci.yml` for tests and a full dbt build on every push |
| `docs/` | The pictures in this README |
| `scripts/setup_gcp.sh` | One-time Google Cloud setup: service account, keyless sign-in for GitHub |
| `DECISIONS.md` | A dated log of every design choice and data fix |

## The 16 models

![The dbt lineage graph, from nine raw tables to four marts](docs/lineage.png)

| Model | Grain |
| --- | --- |
| **Staging** | |
| `stg_fpl__snapshot_seasons` | One row per snapshot date, with its season |
| `stg_fpl__players` | One row per player per snapshot date |
| `stg_fpl__teams` | One row per club per season, from the newest snapshot |
| `stg_fpl__gameweeks` | One row per gameweek, with its deadline and whether it has finished |
| `stg_fpl__fixtures` | One row per match, with kickoff time and score |
| `stg_fpl__live` | One row per player per gameweek, from the newest snapshot of that gameweek |
| `stg_history__players` | One row per player per past season |
| `stg_history__gameweeks` | One row per player per fixture, past seasons, with exact repeats dropped |
| `stg_news__parsed` | One row per news line and posted date, with the parser that read it |
| `stg_forecasts__frozen` | One row per player per frozen gameweek forecast |
| **Intermediate** | |
| `int_players` | One row per player per season, keyed on the player code that survives FPL's yearly id reset |
| `int_player_gameweeks` | One row per player per gameweek, with double gameweeks added together |
| **Marts** | |
| `player_daily` | One row per player per snapshot day, with the parsed news |
| `player_gameweeks` | One row per player per gameweek, every season since 2016-17, under a model contract |
| `forecast_candidates` | One row per player for the next gameweek, as of the newest snapshot |
| `forecast_scores` | One row per frozen gameweek and method, once the gameweek has finished |

[Real rows from each layer](https://tunderockson.com/fpl/#tables) are in the write-up, and every column is described in
the [dbt docs](https://tunderockson.com/fpl/docs/).

## Running it

```bash
pip install -r requirements.txt
python -m fpl snapshot --out snapshots       # today's snapshot
python -m fpl backfill-live --out snapshots  # every finished gameweek of the season in progress
python -m fpl history --out data             # past seasons, at the pinned commit
python -m fpl load-duckdb --database fpl.duckdb --snapshots snapshots --history data/history --forecasts forecasts
python -m fpl parse-news --database fpl.duckdb --cache news/parsed.csv
python -m pytest -q tests

cd dbt
DBT_PROFILES_DIR=. FPL_DUCKDB_PATH=../fpl.duckdb dbt deps
DBT_PROFILES_DIR=. FPL_DUCKDB_PATH=../fpl.duckdb dbt build
cd ..
python -m fpl freeze --database fpl.duckdb --out forecasts  # only writes before the deadline
```

### Airflow

There is no Airflow server to visit: GitHub Actions starts Airflow in a container once a day, runs the DAG and throws
the container away. To see its screens, run it locally in the same Docker image the daily job uses:

```bash
git worktree add --detach store origin/snapshots   # the saved data, where the DAG looks for it
echo "AIRFLOW_UID=$(id -u)" > .env
docker compose up airflow-init                     # first time only
docker compose up -d
```

Open http://localhost:8080 and sign in with `airflow` as both the user name and the password. Open `fpl_daily` and turn
on its switch, since new DAGs start paused. **Trigger** starts another run. A local run writes only to `store/` and
skips BigQuery. `docker compose down` stops it.

The `store` line can't be skipped. Without the past seasons, the build fails with
`Table with name history_gameweeks does not exist!`

![A local run in Airflow with all seven tasks green](docs/airflow-run.png)

## Versions

Airflow 3.4.1, Python 3.12, dbt-core 1.9 to 1.12 with dbt-duckdb and dbt-bigquery, dbt_utils 1.3.0.

---

Built by Tunde Rockson. I'm a data analyst/analytics engineer working in dbt, SQL and PostgreSQL.
[LinkedIn](https://www.linkedin.com/in/akintunderockson/) · [GitHub](https://github.com/TundeRockson)

© 2026 Akintunde Rockson. All rights reserved. You're welcome to read and run this code; please ask before reusing it.
