"""Copy the raw tables from DuckDB to BigQuery, then build the dbt project there.

Raw tables go over as Parquet in batch load jobs, which BigQuery doesn't charge for. The snapshot tables are
partitioned by month on snapshot_date, and a daily run replaces only the current month's partition (and last
month's in the first three days of a month). Past seasons are reloaded only when their row count changes;
the small tables are replaced whole.
"""

import os
import subprocess
import tempfile
from datetime import timedelta
from pathlib import Path

RAW_DATASET = "raw"
LOCATION = "US"


def _months_to_load(newest):
    """The months a daily load replaces: this one, and the one before while it is three days old or less."""
    first = (newest - timedelta(days=3)).replace(day=1)
    months = [first]
    if (first.year, first.month) != (newest.year, newest.month):
        months.append(newest.replace(day=1))
    return months


def load_raw(database, project):
    import duckdb
    from google.api_core.exceptions import NotFound
    from google.cloud import bigquery

    client = bigquery.Client(project=project, location=LOCATION)
    dataset = bigquery.Dataset(f"{project}.{RAW_DATASET}")
    dataset.location = LOCATION
    client.create_dataset(dataset, exists_ok=True)
    by_month = bigquery.TimePartitioning(type_=bigquery.TimePartitioningType.MONTH, field="snapshot_date")

    con = duckdb.connect(str(database), read_only=True)
    tables = [r[0] for r in con.execute(
        "select table_name from information_schema.tables where table_schema = 'raw' order by 1").fetchall()]
    counts = {}
    with tempfile.TemporaryDirectory() as tmp:
        def load(table, select, destination, partitioning=None):
            path = Path(tmp) / f"{table}.parquet"
            con.execute(f"copy ({select}) to '{path}' (format parquet)")
            config = bigquery.LoadJobConfig(source_format=bigquery.SourceFormat.PARQUET,
                                            write_disposition="WRITE_TRUNCATE", time_partitioning=partitioning)
            with open(path, "rb") as f:
                client.load_table_from_file(f, destination, job_config=config).result()

        for table in tables:
            target = f"{project}.{RAW_DATASET}.{table}"
            columns = [r[0] for r in con.execute(
                "select column_name from information_schema.columns "
                "where table_schema = 'raw' and table_name = ?", [table]).fetchall()]
            # JSON goes over as text; the staging models read it with json_value
            replace = ["cast(payload as varchar) as payload"] if "payload" in columns else []
            try:
                existing = client.get_table(target)
            except NotFound:
                existing = None

            if table.startswith("snapshot_"):
                replace.append("cast(snapshot_date as date) as snapshot_date")
                select = f"select * replace ({', '.join(replace)}) from raw.{table}"
                if existing is None or existing.time_partitioning is None:
                    # first load, or the table from before partitioning: drop it and load every month
                    client.delete_table(target, not_found_ok=True)
                    load(table, select, target, by_month)
                else:
                    newest = con.execute(f"select max(cast(snapshot_date as date)) from raw.{table}").fetchone()[0]
                    for month in _months_to_load(newest):
                        end = (month + timedelta(days=32)).replace(day=1)
                        load(table, f"{select} where cast(snapshot_date as date) >= '{month}' "
                                    f"and cast(snapshot_date as date) < '{end}'",
                             f"{target}${month:%Y%m}", by_month)
            else:
                local = con.execute(f"select count(*) from raw.{table}").fetchone()[0]
                if not (table.startswith("history_") and existing is not None and existing.num_rows == local):
                    select = f"select * replace ({', '.join(replace)}) from raw.{table}" if replace \
                        else f"select * from raw.{table}"
                    load(table, select, target)
            counts[table] = client.get_table(target).num_rows
    con.close()
    return counts


def clear_expirations(project):
    """Remove the 60-day expiry the BigQuery sandbox puts on datasets, tables and partitions. The sandbox
    refuses this, so it only takes effect once billing is linked; until then it reports what is still set."""
    from google.api_core.exceptions import GoogleAPIError
    from google.cloud import bigquery

    client = bigquery.Client(project=project, location=LOCATION)
    still_set = []
    for item in client.list_datasets():
        dataset = client.get_dataset(item.reference)
        try:
            if dataset.default_table_expiration_ms or dataset.default_partition_expiration_ms:
                dataset.default_table_expiration_ms = None
                dataset.default_partition_expiration_ms = None
                client.update_dataset(dataset, ["default_table_expiration_ms", "default_partition_expiration_ms"])
            for listed in client.list_tables(dataset):
                table = client.get_table(listed.reference)
                fields = []
                if table.expires:
                    table.expires = None
                    fields.append("expires")
                if table.time_partitioning and table.time_partitioning.expiration_ms:
                    table.time_partitioning.expiration_ms = None
                    fields.append("time_partitioning")
                if fields:
                    client.update_table(table, fields)
        except GoogleAPIError:
            still_set.append(dataset.dataset_id)
    return still_set


def publish(database, project, dbt="dbt", project_dir="dbt"):
    expiring = clear_expirations(project)
    loaded = load_raw(database, project)
    env = {**os.environ, "DBT_TARGET": "prod", "BQ_PROJECT": project, "DBT_PROFILES_DIR": "."}
    build = ["build", "--full-refresh"] if os.environ.get("FPL_DBT_FULL_REFRESH") == "true" else ["build"]
    for args in (["deps", "--quiet"], build):
        subprocess.run([dbt, *args], cwd=project_dir, env=env, check=True)
    return {"loaded": loaded, "marts": compare_marts(database, project), "datasets_still_expiring": expiring}


def compare_marts(database, project):
    """Fail if any mart has a different row count in BigQuery than in DuckDB. Reads table
    metadata, so it costs nothing."""
    import duckdb
    from google.cloud import bigquery

    client = bigquery.Client(project=project, location=LOCATION)
    con = duckdb.connect(str(database), read_only=True)
    marts = [r[0] for r in con.execute(
        "select table_name from information_schema.tables where table_schema = 'marts' order by 1").fetchall()]
    counts, mismatched = {}, []
    for mart in marts:
        local = con.execute(f"select count(*) from marts.{mart}").fetchone()[0]
        remote = client.get_table(f"{project}.marts.{mart}").num_rows
        counts[mart] = local
        if local != remote:
            mismatched.append(f"{mart}: DuckDB {local}, BigQuery {remote}")
    con.close()
    if mismatched:
        raise RuntimeError("marts differ between warehouses: " + "; ".join(mismatched))
    return counts
