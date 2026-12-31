"""Contract tests for the Airflow DAG configuration.

The local test venv does not need Apache Airflow installed: lightweight stubs
capture the DAG and operator arguments so scheduling, retry, overlap and
dependency settings can be asserted in normal pytest runs.
"""

from __future__ import annotations

import importlib.util
import logging
import sys
import types
from datetime import datetime, timedelta, timezone
from pathlib import Path

DAG_PATH = (
    Path(__file__).resolve().parents[1]
    / "airflow"
    / "dags"
    / "premier_league_pipeline.py"
)

EXPECTED_CHAINS = {
    "standings": [
        "standings_get_season_standing",
        "standings_transform_standings",
        "standings_load_standings",
    ],
    "fixtures": [
        "fixtures_extract_features",
        "fixtures_transform_features",
        "fixtures_load_fixtures",
    ],
    "players": [
        "players_get_player_stats",
        "players_transform_player_stats",
        "players_load_player_stats",
    ],
}


class _FakeDAG:
    active = None

    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.tasks = {}
        for name, value in kwargs.items():
            setattr(self, name, value)

    def __enter__(self):
        _FakeDAG.active = self
        return self

    def __exit__(self, exc_type, exc, traceback):
        _FakeDAG.active = None
        return False


class _FakeBashOperator:
    def __init__(self, task_id, bash_command, **kwargs):
        self.task_id = task_id
        self.bash_command = bash_command
        self.kwargs = kwargs
        self.dag = _FakeDAG.active
        self.upstream_task_ids = set()
        self.downstream_task_ids = set()
        if self.dag is not None:
            self.dag.tasks[task_id] = self

    def __rshift__(self, other):
        self.downstream_task_ids.add(other.task_id)
        other.upstream_task_ids.add(self.task_id)
        return other


def _load_dag(monkeypatch):
    airflow_module = types.ModuleType("airflow")
    airflow_module.DAG = _FakeDAG
    operators_module = types.ModuleType("airflow.operators")
    bash_module = types.ModuleType("airflow.operators.bash")
    bash_module.BashOperator = _FakeBashOperator
    monkeypatch.setitem(sys.modules, "airflow", airflow_module)
    monkeypatch.setitem(sys.modules, "airflow.operators", operators_module)
    monkeypatch.setitem(sys.modules, "airflow.operators.bash", bash_module)

    spec = importlib.util.spec_from_file_location("phase4_airflow_dag", DAG_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_dag_schedule_overlap_retry_and_timeout_configuration(monkeypatch):
    module = _load_dag(monkeypatch)
    dag = module.dag

    assert dag.dag_id == "premier_league_pipeline"
    assert dag.schedule == "0 6 * * *"
    assert dag.start_date == datetime(2026, 1, 1, tzinfo=timezone.utc)
    assert dag.catchup is False
    assert dag.max_active_runs == 1
    assert dag.max_active_tasks == 3
    assert dag.dagrun_timeout == timedelta(hours=2)

    defaults = dag.default_args
    assert defaults["retries"] == 2
    assert defaults["retry_delay"] == timedelta(minutes=2)
    assert defaults["retry_exponential_backoff"] is True
    assert defaults["max_retry_delay"] == timedelta(minutes=15)
    assert defaults["execution_timeout"] == timedelta(minutes=30)
    assert defaults["depends_on_past"] is False
    assert callable(defaults["on_failure_callback"])
    assert callable(defaults["on_retry_callback"])


def test_dag_task_dependencies_and_commands(monkeypatch):
    module = _load_dag(monkeypatch)
    dag = module.dag

    all_expected = {
        task_id
        for chain in EXPECTED_CHAINS.values()
        for task_id in chain
    }
    assert set(dag.tasks) == all_expected
    assert len(dag.tasks) == 9

    for pipeline_name, chain in EXPECTED_CHAINS.items():
        for index, task_id in enumerate(chain):
            task = dag.tasks[task_id]
            expected_upstream = {chain[index - 1]} if index > 0 else set()
            expected_downstream = (
                {chain[index + 1]} if index < len(chain) - 1 else set()
            )
            assert task.upstream_task_ids == expected_upstream
            assert task.downstream_task_ids == expected_downstream
            assert "PYTHONUNBUFFERED=1 python " in task.bash_command
            assert task.bash_command.endswith(f" {module.PIPELINES[pipeline_name][index]}")
            assert "/opt/airflow/repo" in task.bash_command

    # Pipeline chains are independent; no task crosses pipeline boundaries.
    for pipeline_name, chain in EXPECTED_CHAINS.items():
        chain_set = set(chain)
        for task_id in chain:
            task = dag.tasks[task_id]
            assert task.upstream_task_ids <= chain_set
            assert task.downstream_task_ids <= chain_set


def test_dag_callbacks_log_structured_failure_and_retry(monkeypatch, caplog):
    module = _load_dag(monkeypatch)

    task_instance = types.SimpleNamespace(
        task_id="fixtures_extract_features",
        run_id="manual__2026-12-30T12:00:00+00:00",
        try_number=1,
        max_tries=3,
    )
    context = {
        "task_instance": task_instance,
        "dag": module.dag,
        "exception": RuntimeError("upstream unavailable"),
    }

    with caplog.at_level(
        logging.DEBUG, logger="airflow.task.premier_league_pipeline"
    ):
        module.log_task_retry(context)
        module.log_task_failure(context)

    messages = [record.getMessage() for record in caplog.records]
    assert any("will be retried" in message for message in messages)
    assert any("task failed" in message for message in messages)
    combined = "\n".join(messages)
    assert "fixtures_extract_features" in combined
    assert "manual__2026-12-30T12:00:00+00:00" in combined
    assert "upstream unavailable" in combined
