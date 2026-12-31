"""Write status/status.json: what the last run did, for the public status page.

Only a run that gets this far writes the file, so a stale `generated_at` is the alarm for a run
that failed or never started. BigQuery comes after it, so that task fills in its own result.
"""

import csv
import json
from datetime import datetime, timezone
from pathlib import Path


def _latest_manifest(snapshot_dir):
    manifests = sorted(p for p in Path(snapshot_dir).glob("*/manifest.json") if p.parent.name[:4].isdigit())
    return json.loads(manifests[-1].read_text()) if manifests else None


def _run_history(log_path, limit=30):
    if not Path(log_path).is_file():
        return []
    by_day = {}
    for line in Path(log_path).read_text().splitlines():
        if line.strip():
            run = json.loads(line)
            by_day[run["snapshot_date"]] = run  # the last run of a day stands for that day
    return [by_day[d] for d in sorted(by_day)][-limit:]


def _forecasts(forecast_dir):
    out = []
    for path in sorted(Path(forecast_dir).glob("*/gameweek-*.csv")):
        with open(path, newline="") as f:
            rows = list(csv.DictReader(f))
        if rows:
            top = sorted(rows, key=lambda r: float(r["forecast_points"] or 0), reverse=True)[:5]
            out.append({"season": rows[0]["season"], "gameweek": int(rows[0]["gameweek"]),
                        "deadline_at": rows[0]["deadline_at"], "frozen_at": rows[0]["frozen_at"],
                        "model_version": rows[0]["model_version"], "players": len(rows),
                        "top": [{"name": r["web_name"], "points": round(float(r["forecast_points"]), 2)} for r in top]})
    return out


def _news(cache_path):
    if not Path(cache_path).is_file():
        return None
    with open(cache_path, newline="") as f:
        rows = list(csv.DictReader(f))
    counts = {}
    for r in rows:
        counts[r["parser"]] = counts.get(r["parser"], 0) + 1
    return {"lines": len(rows), "by_parser": counts,
            "waiting_for_review": sorted({r["news"] for r in rows if r["parser"] == "review"})}


def _from_warehouse(database):
    import duckdb

    con = duckdb.connect(str(database), read_only=True)
    try:
        nxt = con.execute("select season, gameweek, deadline_at from staging.stg_fpl__gameweeks "
                          "where is_next order by season desc limit 1").fetchone()
        scores = con.execute("""
            select season, gameweek, method, players, mean_absolute_error, mean_absolute_error_played
            from marts.forecast_scores order by season, gameweek, method
        """).fetchall()
    finally:
        con.close()
    return ({"season": nxt[0], "gameweek": nxt[1], "deadline_at": nxt[2].replace(tzinfo=timezone.utc).isoformat()}
            if nxt else None,
            [{"season": s, "gameweek": g, "method": m, "players": n,
              "mean_absolute_error": round(a, 3), "mean_absolute_error_played": round(p, 3) if p is not None else None}
             for s, g, m, n, a, p in scores])


def write_status(database, store):
    store = Path(store)
    next_gameweek, scores = _from_warehouse(database)
    status = {
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "last_snapshot": _latest_manifest(store / "data"),
        "next_gameweek": next_gameweek,
        "runs": _run_history(store / "runs" / "log.jsonl"),
        "forecasts": _forecasts(store / "forecasts"),
        "forecast_scores": scores,
        "news": _news(store / "news" / "parsed.csv"),
        "bigquery": {"state": "not finished"},
    }
    if status["last_snapshot"]:
        status["last_snapshot"].pop("files", None)
        # this run's line is added to the log after the DAG, so fold it in here
        keep = ("snapshot_date", "fetched_at", "current_gameweek", "players", "players_with_news", "fixtures")
        today = {k: status["last_snapshot"].get(k) for k in keep}
        status["runs"] = [r for r in status["runs"] if r["snapshot_date"] != today["snapshot_date"]] + [today]
    out = store / "status" / "status.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(status, indent=2, default=str) + "\n")
    return {"path": str(out), "runs": len(status["runs"]), "forecasts": len(status["forecasts"])}


def mark_bigquery(store, state):
    """Record how the BigQuery task ended: ok, failed or skipped."""
    path = Path(store) / "status" / "status.json"
    status = json.loads(path.read_text())
    status["bigquery"] = {"state": state,
                          "finished_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat()}
    path.write_text(json.dumps(status, indent=2) + "\n")


def needs_run(store, today):
    """True unless a run already finished every step today; the afternoon run asks this first."""
    path = Path(store) / "status" / "status.json"
    if not path.is_file():
        return True
    status = json.loads(path.read_text())
    done_today = (status["generated_at"][:10] == today
                  and (status["last_snapshot"] or {}).get("snapshot_date") == today)
    return not (done_today and status.get("bigquery", {}).get("state") in ("ok", "skipped"))
