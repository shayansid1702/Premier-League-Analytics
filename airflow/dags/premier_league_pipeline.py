"""Premier League Analytics - medallion pipeline.

Each pipeline runs extract -> transform -> load against the shared MySQL
database. The repository is mounted at /opt/airflow/repo inside the Airflow
containers (see docker-compose.yml).
"""

import os
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.bash import BashOperator

REPO_DIR = os.getenv("PIPELINE_REPO_DIR", "/opt/airflow/repo")

PIPELINES = {
    "standings": [
        "get_season_standing.py",
        "transform_standings.py",
        "load_standings.py",
    ],
    "fixtures": [
        "extract_features.py",
        "transform_features.py",
        "load_fixtures.py",
    ],
    "players": [
        "get_player_stats.py",
        "transform_player_stats.py",
        "load_player_stats.py",
    ],
}

default_args = {
    "owner": "premier-league-analytics",
    "retries": 2,
    "retry_delay": timedelta(minutes=2),
    "email_on_failure": False,
}

with DAG(
    dag_id="premier_league_pipeline",
    description="Extract, transform and load Premier League standings, fixtures and player stats",
    doc_md=__doc__,
    schedule="0 6 * * *",
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    default_args=default_args,
    tags=["premier-league", "etl"],
) as dag:

    for pipeline_name, scripts in PIPELINES.items():

        previous_task = None

        for script in scripts:

            task_id = (
                f"{pipeline_name}_"
                f"{os.path.splitext(script)[0]}"
            )

            task = BashOperator(
                task_id=task_id,
                bash_command=f"cd {REPO_DIR} && python {script}",
            )

            if previous_task is not None:
                previous_task >> task

            previous_task = task
