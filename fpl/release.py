"""Build the weekly open dataset: Parquet files of the public marts plus a data dictionary.

The dictionary is written from dbt's own manifest, so the column notes in the model yml files are the
single place a column is described.
"""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

TABLES = ("player_daily", "player_gameweeks")


def _dictionary(manifest_path, counts):
    manifest = json.loads(Path(manifest_path).read_text())
    nodes = {n["name"]: n for n in manifest["nodes"].values() if n["resource_type"] == "model"}
    lines = ["# Data dictionary", "",
             "Fantasy Premier League data from the public FPL API, modeled in dbt by fpl-pipeline.",
             "Past seasons come from the vaastav/Fantasy-Premier-League dataset; credit to its maintainers.",
             "The FPL API is public but unofficial. This is a personal, non-commercial project, and the data is",
             "shared for the same kind of use.", ""]
    for table in TABLES:
        node = nodes[table]
        lines += [f"## {table}", "", " ".join(node["description"].split()), "",
                  f"Rows in this release: {counts[table]:,}", "",
                  "| Column | Description |", "| --- | --- |"]
        for name, col in node["columns"].items():
            lines.append(f"| `{name}` | {col.get('description', '').strip()} |")
        lines.append("")
    return "\n".join(lines)


def build_release(database, out_dir, manifest_path="dbt/target/manifest.json"):
    import duckdb

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(database), read_only=True)
    counts, files = {}, {}
    for table in TABLES:
        path = out / f"{table}.parquet"
        con.execute(f"copy (select * from marts.{table}) to '{path}' (format parquet, compression zstd)")
        counts[table] = con.execute(f"select count(*) from marts.{table}").fetchone()[0]
        files[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    span = con.execute("select min(snapshot_date), max(snapshot_date) from marts.player_daily").fetchone()
    con.close()

    (out / "data_dictionary.md").write_text(_dictionary(manifest_path, counts) + "\n")
    meta = {"built_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
            "rows": counts, "daily_snapshots_from": str(span[0]), "daily_snapshots_to": str(span[1]),
            "sha256": files}
    (out / "release.json").write_text(json.dumps(meta, indent=2) + "\n")
    return meta
