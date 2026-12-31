"""Daily FPL pipeline. The same DAG runs on the laptop and, once a day, in GitHub Actions.

Snapshot, load, parse news, build, freeze, status, then BigQuery when BQ_PROJECT is set. Loading, dbt and the freeze run in a separate Python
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
BQ_PROJECT = os.environ.get("BQ_PROJECT", "")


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
                           os.path.join(store, "forecasts"), os.path.join(store, "news", "parsed.csv"))

    @task.external_python(python=ANALYTICS_PYTHON, expect_airflow=False)
    def parse_news(database, store):
        import os

        from fpl.news import parse_new_lines

        # rules first; Claude only sees lines no rule matches, and only if ANTHROPIC_API_KEY is set
        return parse_new_lines(database, os.path.join(store, "news", "parsed.csv"))

    @task.bash(env={**os.environ, "FPL_DUCKDB_PATH": DATABASE, "DBT_PROFILES_DIR": "."}, cwd=f"{PROJECT}/dbt")
    def build():
        return f"{DBT} deps --quiet && {DBT} build"

    @task.external_python(python=ANALYTICS_PYTHON, expect_airflow=False)
    def freeze(database, store):
        import os

        from fpl.forecast import freeze as freeze_forecast

        return freeze_forecast(database, os.path.join(store, "forecasts"))

    @task.external_python(python=ANALYTICS_PYTHON, expect_airflow=False)
    def status(database, store):
        from fpl.status import write_status

        return write_status(database, store)

    @task.external_python(python=ANALYTICS_PYTHON, expect_airflow=False, retries=0)
    def publish_bigquery(database, project, dbt, project_dir, store):
        from fpl.status import mark_bigquery

        if not project:
            mark_bigquery(store, "skipped")
            return {"skipped": "BQ_PROJECT is not set"}
        from fpl.bigquery import publish

        try:
            result = publish(database, project, dbt, project_dir)
        except BaseException:
            mark_bigquery(store, "failed")
            raise
        mark_bigquery(store, "ok")
        return result

    (take_snapshot() >> load(DATABASE, STORE) >> parse_news(DATABASE, STORE) >> build() >> freeze(DATABASE, STORE)\
     >> status(DATABASE, STORE) >> publish_bigquery(DATABASE, BQ_PROJECT, DBT, f"{PROJECT}/dbt", STORE))


fpl_daily()
