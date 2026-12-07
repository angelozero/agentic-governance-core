import pytest

from agent_runtime.config import RuntimeSettings
from agent_runtime.observability import init_tracing
from agent_runtime.workflow import build_graph, open_sqlite_checkpointer


@pytest.fixture(autouse=True)
def isolated_mlflow_tracing(tmp_path, monkeypatch):
    """Isola os testes do MLFLOW_TRACKING_URI do ambiente (ex.: databricks)."""
    monkeypatch.delenv("MLFLOW_TRACKING_URI", raising=False)
    init_tracing(
        RuntimeSettings(
            mlflow_tracking_uri=f"sqlite:///{tmp_path / 'mlflow.db'}",
            mlflow_experiment_name="tests",
        )
    )
    yield


@pytest.fixture
async def graph(tmp_path):
    """Grafo compilado com checkpointer SQLite temporário (não toca o mlflow.db real)."""
    async with open_sqlite_checkpointer(str(tmp_path / "checkpoints.db")) as saver:
        yield build_graph(saver)
