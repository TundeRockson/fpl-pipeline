FROM apache/airflow:3.4.1-python3.12

ARG AIRFLOW_VERSION=3.4.1
COPY requirements-ingest.txt requirements.txt /tmp/
# pinning Airflow with its own constraints keeps pip from moving it while installing the rest
RUN pip install --no-cache-dir "apache-airflow==${AIRFLOW_VERSION}" -r /tmp/requirements-ingest.txt \
      --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-${AIRFLOW_VERSION}/constraints-3.12.txt"
# dbt and DuckDB get their own environment so their pins never fight Airflow's
RUN python -m venv /home/airflow/analytics \
    && /home/airflow/analytics/bin/pip install --no-cache-dir -r /tmp/requirements.txt
