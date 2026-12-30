"""Daily FPL pipeline. The same DAG runs on the laptop and, once a day, in GitHub Actions."""

import os
from datetime import datetime, timedelta, timezone

from airflow.sdk import dag, task

SNAPSHOT_DIR = os.environ.get("FPL_SNAPSHOT_DIR", "snapshots")


@dag(
    dag_id="fpl_daily",
    schedule="17 6 * * *",
    start_date=datetime(2026, 12, 30),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5)},
    tags=["fpl"],
)
def fpl_daily():
    @task
    def take_snapshot(ds=None):
        from airflow.sdk.exceptions import AirflowSkipException

        from fpl.snapshot import take_snapshot as snapshot

        # the API only shows today's state, so a past date can't be snapshotted after the fact
        today = datetime.now(timezone.utc).date().isoformat()
        if ds != today:
            raise AirflowSkipException(f"run is for {ds}, snapshots can only be taken for {today}")
        manifest = snapshot(SNAPSHOT_DIR, ds)
        return {k: manifest[k] for k in ("snapshot_date", "current_gameweek", "players")}

    take_snapshot()


fpl_daily()
