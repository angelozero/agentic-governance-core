import litellm

from agent_runtime.config import RuntimeSettings
from agent_runtime.contracts import LlmReview


class LlmReviewer:
    """Revisor de reflexão via LiteLLM apontando para o Ollama local."""

    def __init__(self, settings: RuntimeSettings) -> None:
        self._model = settings.model_name
        self._api_base = settings.ollama_api_base

    async def review(self, messages: list[dict[str, str]]) -> LlmReview:
        response = await litellm.acompletion(
            model=self._model,
            api_base=self._api_base,
            messages=messages,
            response_format=LlmReview,
            temperature=0,
        )
        return LlmReview.model_validate_json(response.choices[0].message.content)
