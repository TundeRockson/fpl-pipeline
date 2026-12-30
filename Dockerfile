FROM apache/airflow:3.4.1-python3.12

COPY requirements-ingest.txt requirements.txt /tmp/
RUN pip install --no-cache-dir -r /tmp/requirements-ingest.txt
# dbt and DuckDB get their own environment so their pins never fight Airflow's
RUN python -m venv /home/airflow/analytics \
    && /home/airflow/analytics/bin/pip install --no-cache-dir -r /tmp/requirements.txt
