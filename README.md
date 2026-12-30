# fpl-pipeline

A daily pipeline for Fantasy Premier League data: snapshots of the public FPL API, an Airflow DAG that runs
every day in GitHub Actions, and dbt models in BigQuery. Work in progress.

The FPL API is public but unofficial and undocumented. This is a personal, non-commercial project that makes
one set of requests a day, with a pause between each.

## Running it

```bash
pip install -r requirements-ingest.txt
python -m fpl snapshot --out snapshots     # today's snapshot
python -m fpl backfill-live --out snapshots  # every finished gameweek this season
python -m pytest -q tests
```

Airflow runs locally in Docker:

```bash
echo "AIRFLOW_UID=$(id -u)" > .env
docker compose up airflow-init
docker compose up -d
```

---

Built by Tunde Rockson. I'm a data analyst/analytics engineer working in dbt, SQL and PostgreSQL.
[LinkedIn](https://www.linkedin.com/in/akintunderockson/) · [GitHub](https://github.com/TundeRockson)

© 2026 Akintunde Rockson. All rights reserved. You're welcome to read and run this code; please ask before reusing it.
