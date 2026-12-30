FROM apache/airflow:3.4.1-python3.12

COPY requirements-ingest.txt /tmp/requirements-ingest.txt
RUN pip install --no-cache-dir -r /tmp/requirements-ingest.txt
