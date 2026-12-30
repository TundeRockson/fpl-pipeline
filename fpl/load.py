"""Load snapshots and history into the warehouse's raw schema.

Snapshot rows keep the API's JSON as it came, one row per record, so a new or renamed field
never breaks a load. Staging models pick out the fields they need.
"""

import gzip
import json
from pathlib import Path

import pandas as pd


def _read_gz(path):
    with gzip.open(path) as f:
        return json.load(f)


def snapshot_rows(snapshot_root):
    """Yield (table, row) pairs for every snapshot folder under snapshot_root."""
    for manifest_path in sorted(Path(snapshot_root).glob("*/manifest.json")):
        folder = manifest_path.parent
        snapshot_date = json.loads(manifest_path.read_text())["snapshot_date"]

        bootstrap = folder / "bootstrap-static.json.gz"
        if bootstrap.exists():
            payload = _read_gz(bootstrap)
            for table, key in (("snapshot_players", "elements"), ("snapshot_teams", "teams"),
                               ("snapshot_gameweeks", "events")):
                for record in payload[key]:
                    yield table, {"snapshot_date": snapshot_date, "record_id": record["id"],
                                  "payload": json.dumps(record)}

        fixtures = folder / "fixtures.json.gz"
        if fixtures.exists():
            for record in _read_gz(fixtures):
                yield "snapshot_fixtures", {"snapshot_date": snapshot_date, "record_id": record["id"],
                                            "payload": json.dumps(record)}

        for live in sorted(folder.glob("event-*-live.json.gz")):
            gameweek = int(live.name.split("-")[1])
            for record in _read_gz(live)["elements"]:
                yield "snapshot_live", {"snapshot_date": snapshot_date, "gameweek": gameweek,
                                        "record_id": record["id"], "payload": json.dumps(record)}


def load_duckdb(database, snapshot_root, history_dir, forecast_dir=None, news_cache=None):
    import duckdb

    con = duckdb.connect(str(database))
    con.execute("create schema if not exists raw")

    tables = {}
    for table, row in snapshot_rows(snapshot_root):
        tables.setdefault(table, []).append(row)
    counts = {}
    for table, rows in tables.items():
        frame = pd.DataFrame(rows)  # noqa: F841, read by name in the query below
        con.execute(f"create or replace table raw.{table} as "
                    f"select * replace (payload::json as payload) from frame")
        counts[table] = len(rows)

    history = Path(history_dir)
    for table, pattern in (("history_gameweeks", "gameweeks_*.parquet"),
                           ("history_players", "players_*.parquet")):
        files = sorted(str(p) for p in history.glob(pattern))
        if files:
            con.execute(f"create or replace table raw.{table} as "
                        f"select * from read_parquet({files}, union_by_name = true)")
            counts[table] = con.execute(f"select count(*) from raw.{table}").fetchone()[0]

    # frozen forecasts, read back so they can be scored once the gameweek is played
    from fpl.forecast import COLUMNS
    files = sorted(str(p) for p in Path(forecast_dir).glob("*/gameweek-*.csv")) if forecast_dir else []
    if files:
        con.execute(f"create or replace table raw.forecasts as "
                    f"select * from read_csv({files}, header = true, all_varchar = true, union_by_name = true)")
    else:
        con.execute("create or replace table raw.forecasts ("
                    + ", ".join(f"{c} varchar" for c in COLUMNS) + ")")
    counts["forecasts"] = con.execute("select count(*) from raw.forecasts").fetchone()[0]
    con.close()

    from fpl.news import load_cache
    load_cache(database, news_cache)
    return counts
