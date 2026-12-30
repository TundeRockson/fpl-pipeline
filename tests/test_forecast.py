import csv
from datetime import datetime, timezone

import duckdb

from fpl.forecast import COLUMNS, freeze


def _database(tmp_path):
    path = tmp_path / "fpl.duckdb"
    con = duckdb.connect(str(path))
    con.execute("create schema marts")
    numeric = {"gameweek", "availability", "expected_minutes", "points_per_90", "forecast_points",
               "baseline_last_4_average"}
    cols = ", ".join(f"{c} {'double' if c in numeric else 'varchar'}"
                     for c in COLUMNS if c not in ("deadline_at", "frozen_at"))
    con.execute(f"create table marts.forecast_candidates ({cols}, deadline_at timestamp)")
    row = {c: "1" for c in COLUMNS}
    row.update(season="2026-27", gameweek=19, web_name="Haaland", forecast_points=7.8)
    values = [row[c] for c in COLUMNS if c not in ("deadline_at", "frozen_at")] + ["2027-01-01 18:30:00"]
    con.execute(f"insert into marts.forecast_candidates values ({', '.join('?' * len(values))})", values)
    con.close()
    return path


def test_freezes_before_the_deadline(tmp_path):
    result = freeze(_database(tmp_path), tmp_path / "out", now=datetime(2027, 1, 1, 6, 17, tzinfo=timezone.utc))
    assert result["frozen"]
    rows = list(csv.DictReader(open(result["path"])))
    assert rows[0]["frozen_at"] == "2027-01-01T06:17:00+00:00"
    assert list(rows[0]) == COLUMNS


def test_never_writes_after_the_deadline(tmp_path):
    result = freeze(_database(tmp_path), tmp_path / "out", now=datetime(2027, 1, 1, 18, 30, tzinfo=timezone.utc))
    assert not result["frozen"]
    assert not (tmp_path / "out").exists()
