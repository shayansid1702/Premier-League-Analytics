"""Premier League Analytics - automated medallion pipeline.

Each pipeline runs extract -> transform -> load against the shared MySQL
database. The repository is mounted at /opt/airflow/repo inside the Airflow
containers (see docker-compose.yml).

Scheduling
----------
The DAG runs daily at 06:00 UTC with catch-up disabled. Only one DAG run may
be active at a time (``max_active_runs=1``), so a slow or failed run never
overlaps the next scheduled or manually triggered run.

Manual execution
----------------
Trigger the DAG from the Airflow UI or with::

    airflow dags trigger premier_league_pipeline

Individual stages can be exercised with::

    airflow tasks test premier_league_pipeline fixtures_extract_features 2026-12-30

Retries and failures
--------------------
Each task retries twice with a 2-minute base delay and exponential backoff
with deterministic jitter (2–4 minutes, then 4–8 minutes, capped at 15 minutes)
and has a 30-minute execution timeout. A failed task
blocks its downstream stages in that pipeline; the other two pipeline chains
remain independent. Pipeline failures are persisted to MySQL
``etl_run_logs``/``data_quality_logs`` by the shared pipeline runner and are
also written to structured Airflow task logs by the callbacks below.
"""

from __future__ import annotations

import logging
import os
import shlex
from datetime import datetime, timedelta, timezone
from typing import Any

from airflow import DAG
from airflow.operators.bash import BashOperator

REPO_DIR = os.getenv("PIPELINE_REPO_DIR", "/opt/airflow/repo")

SCHEDULE = "0 6 * * *"
RETRIES = 2
RETRY_DELAY = timedelta(minutes=2)
MAX_RETRY_DELAY = timedelta(minutes=15)
TASK_EXECUTION_TIMEOUT = timedelta(minutes=30)
DAG_RUN_TIMEOUT = timedelta(hours=2)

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

logger = logging.getLogger("airflow.task.premier_league_pipeline")


def _task_event_fields(context: dict[str, Any]) -> dict[str, Any]:
    task_instance = context.get("task_instance")
    exception = context.get("exception")
    return {
        "dag_id": context.get("dag").dag_id
        if context.get("dag") is not None
        else "premier_league_pipeline",
        "task_id": getattr(task_instance, "task_id", None),
        "run_id": getattr(task_instance, "run_id", None),
        "try_number": getattr(task_instance, "try_number", None),
        "max_tries": getattr(task_instance, "max_tries", None),
        "error": str(exception) if exception is not None else None,
    }


def log_task_failure(context: dict[str, Any]) -> None:
    """Write a structured Airflow log entry when a task exhausts retries."""
    logger.error("Premier League task failed: %s", _task_event_fields(context))


def log_task_retry(context: dict[str, Any]) -> None:
    """Write a structured Airflow log entry before a task retry."""
    logger.warning(
        "Premier League task failed and will be retried: %s",
        _task_event_fields(context),
    )


def _python_command(script: str) -> str:
    return (
        f"cd {shlex.quote(REPO_DIR)} && "
        f"PYTHONUNBUFFERED=1 python {shlex.quote(script)}"
    )


default_args = {
    "owner": "premier-league-analytics",
    "depends_on_past": False,
    "wait_for_downstream": False,
    "retries": RETRIES,
    "retry_delay": RETRY_DELAY,
    "retry_exponential_backoff": True,
    "max_retry_delay": MAX_RETRY_DELAY,
    "execution_timeout": TASK_EXECUTION_TIMEOUT,
    "email_on_failure": False,
    "email_on_retry": False,
    "on_failure_callback": log_task_failure,
    "on_retry_callback": log_task_retry,
}

with DAG(
    dag_id="premier_league_pipeline",
    description=(
        "Extract, transform and load Premier League standings, fixtures "
        "and player stats"
    ),
    doc_md=__doc__,
    schedule=SCHEDULE,
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    end_date=None,
    catchup=False,
    max_active_runs=1,
    max_active_tasks=3,
    dagrun_timeout=DAG_RUN_TIMEOUT,
    default_args=default_args,
    tags=["premier-league", "etl"],
) as dag:

    for pipeline_name, scripts in PIPELINES.items():

        previous_task = None

        for script in scripts:

            task_id = (
                f"{pipeline_name}_"
                f"{script.removesuffix('.py')}"
            )

            task = BashOperator(
                task_id=task_id,
                bash_command=_python_command(script),
            )

            if previous_task is not None:
                previous_task >> task

            previous_task = task
