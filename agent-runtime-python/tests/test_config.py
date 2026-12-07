from agent_runtime.config import RuntimeSettings


def test_ollama_settings_read_plain_env_names(monkeypatch) -> None:
    monkeypatch.setenv("MODEL_NAME", "ollama/qwen3.5:4b")
    monkeypatch.setenv("OLLAMA_API_BASE", "http://localhost:11434")

    settings = RuntimeSettings(_env_file=None)

    assert settings.model_name == "ollama/qwen3.5:4b"
    assert settings.ollama_api_base == "http://localhost:11434"


def test_ollama_settings_have_local_defaults(monkeypatch) -> None:
    monkeypatch.delenv("MODEL_NAME", raising=False)
    monkeypatch.delenv("OLLAMA_API_BASE", raising=False)

    settings = RuntimeSettings(_env_file=None)

    assert settings.ollama_api_base == "http://localhost:11434"
    assert settings.model_name.startswith("ollama/")
