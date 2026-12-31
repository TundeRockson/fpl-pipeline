"""Copy the raw tables from DuckDB to BigQuery, then build the dbt project there.

Each raw table goes over as Parquet in a batch load job, which BigQuery doesn't charge for, and
replaces the table it had. The whole raw layer is a few MB, so a full reload each day is cheaper and
simpler than appending.
"""

import os
import subprocess
import tempfile
from pathlib import Path

RAW_DATASET = "raw"
LOCATION = "US"


def load_raw(database, project):
    import duckdb
    from google.cloud import bigquery

    client = bigquery.Client(project=project, location=LOCATION)
    dataset = bigquery.Dataset(f"{project}.{RAW_DATASET}")
    dataset.location = LOCATION
    client.create_dataset(dataset, exists_ok=True)

    con = duckdb.connect(str(database), read_only=True)
    tables = [r[0] for r in con.execute(
        "select table_name from information_schema.tables where table_schema = 'raw' order by 1").fetchall()]
    counts = {}
    with tempfile.TemporaryDirectory() as tmp:
        for table in tables:
            columns = [r[0] for r in con.execute(
                "select column_name from information_schema.columns "
                "where table_schema = 'raw' and table_name = ?", [table]).fetchall()]
            # JSON goes over as text; the staging models read it with json_value
            select = "select * replace (cast(payload as varchar) as payload)" if "payload" in columns else "select *"
            path = Path(tmp) / f"{table}.parquet"
            con.execute(f"copy ({select} from raw.{table}) to '{path}' (format parquet)")
            job = client.load_table_from_file(
                open(path, "rb"), f"{project}.{RAW_DATASET}.{table}",
                job_config=bigquery.LoadJobConfig(source_format=bigquery.SourceFormat.PARQUET,
                                                  write_disposition="WRITE_TRUNCATE"))
            job.result()
            counts[table] = client.get_table(f"{project}.{RAW_DATASET}.{table}").num_rows
    con.close()
    return counts


def publish(database, project, dbt="dbt", project_dir="dbt"):
    loaded = load_raw(database, project)
    env = {**os.environ, "DBT_TARGET": "prod", "BQ_PROJECT": project, "DBT_PROFILES_DIR": "."}
    for args in (["deps", "--quiet"], ["build"]):
        subprocess.run([dbt, *args], cwd=project_dir, env=env, check=True)
    return {"loaded": loaded, "marts": compare_marts(database, project)}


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
