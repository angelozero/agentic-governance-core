import mlflow

from agent_runtime.config import RuntimeSettings, get_settings


def init_tracing(settings: RuntimeSettings | None = None) -> None:
    """Inicializa o MLflow Tracing global. Deve ser chamado uma única vez na inicialização do processo."""
    cfg = settings or get_settings()
    mlflow.set_tracking_uri(cfg.mlflow_tracking_uri)
    mlflow.set_experiment(cfg.mlflow_experiment_name)
    mlflow.litellm.autolog()
    mlflow.tracing.enable()
