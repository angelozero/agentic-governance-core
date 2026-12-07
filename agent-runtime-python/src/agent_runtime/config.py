from functools import lru_cache

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class RuntimeSettings(BaseSettings):
    """Configuração do runtime.

    Campos do core/MLflow usam o prefixo `AGENT_`. As configurações do LLM local (Ollama)
    usam os nomes diretos `MODEL_NAME` e `OLLAMA_API_BASE`, conforme o `.env` do projeto.
    """

    model_config = SettingsConfigDict(env_prefix="AGENT_", env_file=".env", extra="ignore")

    core_mcp_url: str = Field(
        default="http://localhost:8080/sse",
        description="Endpoint SSE do MCP Server exposto pelo core-java.",
    )
    mcp_timeout_seconds: float = Field(default=10.0, gt=0)
    mlflow_tracking_uri: str = Field(default="sqlite:///mlflow.db")
    mlflow_experiment_name: str = Field(default="agentic-governance-core")
    embedding_model: str = Field(
        default="ollama/nomic-embed-text",
        description="Modelo de embeddings local para o RAG de políticas.",
    )
    policy_docs_dir: str = Field(default="docs/politicas")
    chroma_path: str = Field(default="chroma_db")
    checkpoint_db_path: str = Field(
        default="mlflow.db",
        description="Arquivo SQLite dos checkpoints do LangGraph (o mesmo arquivo do MLflow).",
    )

    model_name: str = Field(
        default="ollama/qwen3.5:4b",
        validation_alias=AliasChoices("MODEL_NAME", "AGENT_MODEL_NAME"),
        description="Modelo local no formato `ollama/<nome>:<tag>`.",
    )
    ollama_api_base: str = Field(
        default="http://localhost:11434",
        validation_alias=AliasChoices("OLLAMA_API_BASE", "AGENT_OLLAMA_API_BASE"),
        description="URL base do servidor Ollama local.",
    )


@lru_cache
def get_settings() -> RuntimeSettings:
    return RuntimeSettings()
