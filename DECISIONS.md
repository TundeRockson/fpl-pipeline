# Decisions

Every design choice and data fix, newest first, with the date it was made. If something in the code looks odd,
the reason should be here.

| Date | Decision | Why |
| --- | --- | --- |
| 2026-12-31 | Exact repeats in the vaastav files are dropped in staging, and a test fails on any player with two different rows for one fixture in a gameweek | The 2025-26 file lists player 100 (Kroupi.Jr) twice in gameweeks 1 to 9 and player 391 (Gannon-Doak) twice in gameweek 1, and summing both copies doubled their minutes, points, goals and xG. The gameweek is in the key because a 2019-20 match postponed in March 2020 is listed in both gameweeks, with no minutes in the first |
| 2026-12-31 | A second daily run is scheduled for 18:47 UTC and stops if every step already finished that day | GitHub's scheduled runs can be late or dropped; the first one started eight hours late. If the morning run failed partway, the second takes a fresh snapshot that replaces the morning's, and git keeps both |
| 2026-12-31 | The BigQuery task writes its own result into the status file | The status file is written before BigQuery runs, so a failure there left the public page looking healthy |
| 2026-12-31 | Corrected: FPL does keep one price and one ownership figure per gameweek (its `element-summary` endpoint) | Earlier notes here said past prices and ownership can't be fetched at all; what is lost is the daily movement and the injury news |
| 2026-12-31 | A function unlinks billing from the project when the monthly budget ($1) is passed | Google's own spend caps don't cover BigQuery; this turns a warning into a stop, and the snapshots on GitHub mean nothing is lost if it trips |
| 2026-12-31 | The project's BigQuery quota is 31,457 MiB (about 30.7 GiB) of queries a day | 31 days of that stays under the free 1 TiB a month, so a runaway query is refused instead of billed; a normal day uses about 1 GiB |
| 2026-12-31 | The daily job runs the DAG in the image built from the repo's Dockerfile, with layers cached between runs | Local and scheduled runs use one environment, so a dependency can't work on the laptop and break at 06:17 |
| 2026-12-31 | Airflow is pinned with its constraints file in the image | Installing the pipeline's own packages must never move Airflow's version underneath it |
| 2026-12-31 | Raw snapshot tables and `player_daily` are partitioned by month, not by day | A day of snapshots is about 700 rows; daily partitions would be thousands of tiny files, which BigQuery advises against |
| 2026-12-31 | A daily run reloads the current month's raw partition, and last month's too in a month's first three days | A late fix to the last days of a month still reaches BigQuery without reloading everything |
| 2026-12-31 | `player_daily` rebuilds whole months (insert overwrite) and `player_gameweeks` merges only the newest season | A partition is replaced whole, so the model returns whole months; past seasons never change, so only the current one is merged |
| 2026-12-31 | `player_daily` reads a month of extra history on incremental runs | The first rebuilt day still needs the day before it for `price_change` |
| 2026-12-31 | `player_gameweeks` is clustered, not partitioned | At about 250,000 rows it is far below the size where partitions pay off; clustering by season and player does the pruning |
| 2026-12-31 | The publish step clears any expiry on BigQuery datasets, tables and partitions | The project began in the BigQuery sandbox, which expires everything after 60 days; the check stays in case billing ever lapses |
| 2026-12-31 | BigQuery gets a full reload of the raw tables each day rather than appends (replaced the same day by monthly partitions, above) | The raw layer is a few MB and batch loads are free; a reload can't drift from the snapshots branch |
| 2026-12-31 | The daily run fails if any mart's row count differs between DuckDB and BigQuery | The same models run on two engines; a silent difference in SQL behaviour would otherwise go unnoticed |
| 2026-12-31 | The snapshot is committed even when a later task fails | A failed BigQuery step shouldn't lose a day of prices and news that can't be fetched again |
| 2026-12-30 | GitHub Actions reaches Claude through Workload Identity Federation, not an API key | Nothing long-lived to leak or rotate, and the rule only trusts runs from this repo's main branch |
| 2026-12-30 | The first labels cover reason only; the evaluation scores only the columns the labels file has | Reason is the judgment call; the other fields are copied from the text and can be labeled later |
| 2026-12-30 | News is parsed by rules first; Claude only sees lines no rule matches | Four rules read 134 of 136 lines; paying a model to do a regex's job would be waste, and the head-to-head is the more honest result |
| 2026-12-30 | Each news line is parsed once and cached with its posted date | The model is paid once per line, the same text in a later season resolves its date against its own posted date, and reruns cost nothing |
| 2026-12-30 | The model gets at most 40 calls a run; lines past that go to review | A hard ceiling on spend if FPL changes its templates and every line suddenly misses the rules |
| 2026-12-30 | An "expected back" day and month without a year takes the posted year, or the next year when the month is more than a month earlier than the posting | FPL never writes the year; "2 Jan" posted in December means January of the next year |
| 2026-12-30 | Forecasts are frozen to CSV on the `snapshots` branch, rewritten until the deadline and never after | A forecast only counts if it existed before the deadline, and git's history is the proof of when |
| 2026-12-30 | Forecast version 1 is minutes times shrunk points per 90, scored against last-four average and FPL's `ep_next` | A plain first version gives later ones a fair bar; beating FPL's own number is the real test |
| 2026-12-30 | A forecast is built from finished gameweeks only | A gameweek in progress has partial points that would drag averages down |
| 2026-12-30 | Load, dbt and the freeze run in their own Python environment, called from the DAG | dbt's pinned dependencies and Airflow's constraints file can't be relied on to agree |
| 2026-12-30 | The season of a snapshot is worked out from the year of its gameweek 1 deadline, not set by hand | A typed-in season would mislabel every snapshot from August 2027 on unless someone remembered to change it |
| 2026-12-30 | Past seasons are pinned to vaastav/Fantasy-Premier-League commit `7ca01d3` and archived on the `snapshots` branch | The dataset is volunteer-run; the project shouldn't depend on it staying online or unchanged |
| 2026-12-30 | Where our snapshots and the vaastav dataset cover the same season, our snapshots win | One source per season, so no player gameweek is counted twice |
| 2026-12-30 | 2019-20 gameweeks 39 to 47 are mapped back to 30 to 38 in staging | After the COVID pause, FPL numbered the restarted gameweeks 39 to 47 |
| 2026-12-30 | 2022-23 keeps 37 gameweeks | Gameweek 7 was postponed after the Queen's death and its fixtures moved into other gameweeks; nothing is missing |
| 2026-12-30 | Players are keyed on `player_code` across seasons | FPL's `id` resets every season; `code` stays with the player |
| 2026-12-30 | Mart columns are cast to explicit types and the mart has a dbt model contract | DuckDB sums whole numbers into a 128-bit type, which the contract caught; types should only change on purpose |
| 2026-12-30 | Raw snapshot rows store each API record as JSON; staging picks the fields | A new or renamed API field never breaks a load, and the raw history keeps every field |
| 2026-12-30 | A JSON helper macro (`json_field`) works in both DuckDB and BigQuery | The same models run locally on DuckDB and in BigQuery |
| 2026-12-30 | A DAG run for any date other than today is skipped | The API only shows the present, so a snapshot can't be taken for a past date |
| 2026-12-30 | Until BigQuery is set up, snapshots are committed to a `snapshots` branch | Keeps main to code only, and a daily commit counts as activity, so GitHub doesn't turn off the schedule after 60 quiet days |
| 2026-12-30 | The daily run is at 06:17 UTC | After FPL's overnight price changes |
| 2026-12-30 | Snapshots started on 30 December 2026, in gameweek 18 of 2026-27, with that season's 17 finished gameweeks backfilled the same day | That's when the project started; points per gameweek can be pulled later, prices and ownership can't |

## Known limitations

| Since | Limitation |
| --- | --- |
| 2026-12-30 | A gameweek forecast can be frozen before the previous gameweek has finished (gameweek 20's deadline is 5 January 2027, while gameweek 19 runs to 2 January), so it may only use gameweeks up to two back |
| 2026-12-30 | For seasons built from our snapshots, `player_gameweeks.team_code` is the player's team on the newest snapshot, so a player who moves club mid-season shows his new club for earlier gameweeks |
