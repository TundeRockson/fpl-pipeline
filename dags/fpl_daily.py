"""Daily FPL pipeline. The same DAG runs on the laptop and, once a day, in GitHub Actions.

Snapshot, load, build, freeze. Loading, dbt and the freeze run in a separate Python
environment (FPL_PYTHON) so dbt's dependencies never have to agree with Airflow's.
"""

import os
from datetime import datetime, timedelta, timezone

from airflow.sdk import dag, task

STORE = os.path.abspath(os.environ.get("FPL_STORE", "store"))
DATABASE = os.path.abspath(os.environ.get("FPL_DUCKDB_PATH", "fpl.duckdb"))
PROJECT = os.environ.get("FPL_PROJECT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ANALYTICS_PYTHON = os.environ.get("FPL_PYTHON", "python3")
DBT = os.environ.get("FPL_DBT", "dbt")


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
        manifest = snapshot(os.path.join(STORE, "data"), ds)
        return {k: manifest[k] for k in ("snapshot_date", "current_gameweek", "players")}

    @task.external_python(python=ANALYTICS_PYTHON, expect_airflow=False)
    def load(database, store):
        import os

        from fpl.load import load_duckdb

        return load_duckdb(database, os.path.join(store, "data"), os.path.join(store, "history"),
                           os.path.join(store, "forecasts"))

    @task.bash(env={**os.environ, "FPL_DUCKDB_PATH": DATABASE, "DBT_PROFILES_DIR": "."}, cwd=f"{PROJECT}/dbt")
    def build():
        return f"{DBT} deps --quiet && {DBT} build"

    @task.external_python(python=ANALYTICS_PYTHON, expect_airflow=False)
    def freeze(database, store):
        import os

        from fpl.forecast import freeze as freeze_forecast

        return freeze_forecast(database, os.path.join(store, "forecasts"))

    (take_snapshot() >> load(DATABASE, STORE) >> build() >> freeze(DATABASE, STORE))


fpl_daily()
