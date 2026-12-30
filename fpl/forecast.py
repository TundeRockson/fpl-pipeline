"""Freeze the next gameweek's forecast before its deadline.

A forecast only counts if it was saved before the deadline. Each run before the deadline
rewrites the file with fresher news; after the deadline the file is never touched again,
and the git history of the snapshots branch shows when each version was written.
"""

import csv
from datetime import datetime, timezone
from pathlib import Path

COLUMNS = [
    "model_version", "season", "gameweek", "deadline_at", "as_of_snapshot_date", "frozen_at",
    "player_code", "player_id", "web_name", "position_id", "team_id", "status",
    "fixtures_next", "availability", "expected_minutes", "points_per_90", "forecast_points",
    "baseline_last_4_average", "baseline_fpl_expected_points",
]


def forecast_path(out_dir, season, gameweek):
    return Path(out_dir) / season / f"gameweek-{int(gameweek):02d}.csv"


def freeze(database, out_dir, now=None):
    import duckdb

    now = now or datetime.now(timezone.utc)
    con = duckdb.connect(str(database), read_only=True)
    rows = con.execute("select * from marts.forecast_candidates order by forecast_points desc, player_code").fetchall()
    names = [d[0] for d in con.description]
    con.close()
    if not rows:
        return {"frozen": False, "reason": "no next gameweek in the newest snapshot"}

    records = [dict(zip(names, row)) for row in rows]
    first = records[0]
    deadline = first["deadline_at"].replace(tzinfo=timezone.utc)
    path = forecast_path(out_dir, first["season"], first["gameweek"])
    summary = {"season": first["season"], "gameweek": first["gameweek"],
               "deadline_at": deadline.isoformat(), "path": str(path)}
    if now >= deadline:
        return {**summary, "frozen": False, "reason": "deadline has passed"}

    path.parent.mkdir(parents=True, exist_ok=True)
    frozen_at = now.replace(microsecond=0).isoformat()
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        for record in records:
            record["frozen_at"] = frozen_at
            record["deadline_at"] = deadline.isoformat()
            for key in ("availability", "expected_minutes", "points_per_90", "forecast_points",
                        "baseline_last_4_average"):
                if record[key] is not None:
                    record[key] = round(record[key], 4)
            writer.writerow({k: record[k] for k in COLUMNS})
    return {**summary, "frozen": True, "frozen_at": frozen_at, "players": len(records)}
