import mlflow

from agent_runtime.config import RuntimeSettings
from agent_runtime.observability import init_tracing


def test_init_tracing_configures_global_tracking(tmp_path) -> None:
    uri = f"sqlite:///{tmp_path / 'mlflow.db'}"
    init_tracing(RuntimeSettings(mlflow_tracking_uri=uri, mlflow_experiment_name="test-exp"))

    assert mlflow.get_tracking_uri() == uri
    assert mlflow.get_experiment_by_name("test-exp") is not None
