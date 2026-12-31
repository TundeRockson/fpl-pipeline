{% docs __overview__ %}
# fpl-pipeline

The dbt project behind a daily Fantasy Premier League pipeline. Every morning a snapshot of the FPL API is loaded
next to ten past seasons, these models are built and tested in DuckDB and BigQuery, and a points forecast for the
next gameweek is frozen before its deadline.

**Start with the marts.** `player_gameweeks` has one row per player per gameweek since 2016-17. `player_daily` has
one row per player per day since 30 December 2026, with daily prices, ownership and parsed injury news that only daily
snapshots keep. `forecast_candidates` is the next gameweek's forecast and `forecast_scores` measures each frozen
forecast against two baselines.

**How it's layered.** `raw` keeps each API record as JSON. `staging` types and renames one source at a time.
`intermediate` joins the seasons on `player_code`, the id that lasts across seasons. The lineage graph (the button
at the bottom right) shows every step.

Code and write-up: [github.com/TundeRockson/fpl-pipeline](https://github.com/TundeRockson/fpl-pipeline) ·
[tunderockson.com/fpl](https://tunderockson.com/fpl/)
{% enddocs %}
