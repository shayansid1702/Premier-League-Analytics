FROM apache/airflow:2.10.5-python3.12

USER airflow

COPY airflow/requirements-pipeline.txt /requirements-pipeline.txt

RUN pip install --no-cache-dir -r /requirements-pipeline.txt
