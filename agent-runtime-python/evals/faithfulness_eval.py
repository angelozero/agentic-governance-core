"""Eval de faithfulness do parecer final contra os trechos de política recuperados (MLflow evaluate).

Uso: uv run python evals/faithfulness_eval.py

Todo o trabalho async (LLM, RAG, checkpointer) roda em um único event loop de fundo, para que
clientes e conexões não fiquem presos a loops diferentes entre as chamadas do `predict_fn`.
"""

import asyncio
import tempfile
import threading
from collections.abc import Callable, Coroutine
from decimal import Decimal
from pathlib import Path
from typing import Any, TypeVar
from uuid import uuid4

import litellm
import mlflow
from mlflow.entities import Feedback
from mlflow.genai.scorers import scorer

from agent_runtime.config import RuntimeSettings, get_settings
from agent_runtime.contracts import TransactionRequest
from agent_runtime.mcp_client import CoreMcpClient
from agent_runtime.llm import LlmReviewer
from agent_runtime.observability import init_tracing
from agent_runtime.prompts.faithfulness import build_faithfulness_messages
from agent_runtime.retrieval.policy_retriever import PolicyRetriever, make_litellm_embedder, open_policy_index
from agent_runtime.workflow import build_graph, evaluate_transaction, open_sqlite_checkpointer

T = TypeVar("T")
DOCS_DIR = Path(__file__).resolve().parent.parent / "docs" / "politicas"

# IDs semeados no InMemoryAccountGateway do core-java (cada um cobre uma situação de status/histórico).
CASES: list[dict[str, Any]] = [
    {"account_id": "acc-001", "amount": "120.00", "merchant": "MERCADO"},
    {"account_id": "acc-002", "amount": "5000.00", "merchant": "ELETRONICOS"},
    {"account_id": "acc-003", "amount": "50.00", "merchant": "MERCADO"},
    {"account_id": "acc-004", "amount": "10.00", "merchant": "POSTO"},
    {"account_id": "acc-005", "amount": "300.00", "merchant": "MERCADO"},
    {"account_id": "acc-006", "amount": "250.00", "merchant": "REMESSA_INTERNACIONAL"},
]


def judge_model_name(settings: RuntimeSettings) -> str:
    """Juiz via `ollama_chat/`, que aceita desligar o raciocínio (`think=False`) do qwen3.5."""
    _, model = settings.model_name.split("/", 1)
    return f"ollama_chat/{model}"


class BackgroundLoop:
    """Um único event loop em uma thread, usado por todo o eval."""

    def __init__(self) -> None:
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._loop.run_forever, daemon=True)
        self._thread.start()

    def run(self, coro: Coroutine[Any, Any, T]) -> T:
        return asyncio.run_coroutine_threadsafe(coro, self._loop).result()

    def close(self) -> None:
        self._loop.call_soon_threadsafe(self._loop.stop)
        self._thread.join()


async def _run_case(
    inputs: dict[str, Any],
    graph: Any,
    retriever: PolicyRetriever | None,
    reviewer: LlmReviewer,
    client: CoreMcpClient,
) -> dict[str, Any]:
    request = TransactionRequest(
        transaction_id=uuid4(),
        account_id=inputs["account_id"],
        amount=Decimal(inputs["amount"]),
        merchant_category=inputs["merchant"],
        device_fingerprint="eval-device",
    )
    result = await evaluate_transaction(
        graph,
        request,
        client,
        thread_id=f"eval-{uuid4()}",
        reviewer=reviewer,
        policy_retriever=retriever,
    )
    verdict = result["verdict"]
    # Contexto = exatamente os trechos que o LLM recebeu no reflect_verdict.
    return {
        "action": verdict.action.value,
        "rationale": verdict.rationale,
        "context": result["policy_excerpts"],
    }


def build_judge_scorer(model: str, api_base: str):
    """Scorer de faithfulness executado pelo `mlflow.genai.evaluate`.

    O juiz é chamado direto pelo LiteLLM com `think=False`: com o raciocínio ativo, o qwen3.5
    ultrapassava 300 s por caso. Sem timeout do scorer, para não cortar chamadas legítimas.
    """

    @scorer(name="faithfulness", timeout=0)
    def faithfulness(inputs: dict[str, Any], outputs: dict[str, Any]) -> Feedback:
        response = litellm.completion(
            model=model,
            api_base=api_base,
            messages=build_faithfulness_messages(outputs["rationale"], outputs["context"]),
            think=False,
            temperature=0,
            max_tokens=200,
        )
        text = (response.choices[0].message.content or "").strip()
        verdict_line, _, reason = text.partition("\n")
        grounded = verdict_line.strip().upper().startswith("SIM")
        return Feedback(value=grounded, rationale=reason.strip() or verdict_line.strip())

    return faithfulness


def main() -> None:
    init_tracing()
    settings = get_settings()
    loop = BackgroundLoop()
    tmp = tempfile.TemporaryDirectory()
    try:
        checkpoint_path = str(Path(tmp.name) / "checkpoints.db")

        async def setup() -> tuple[Any, PolicyRetriever | None, LlmReviewer, Any]:
            # Mesmo índice persistente do runtime (reaproveitado se os documentos não mudaram).
            retriever = await open_policy_index(DOCS_DIR, make_litellm_embedder(settings), settings.chroma_path)
            ctx = open_sqlite_checkpointer(checkpoint_path)
            saver = await ctx.__aenter__()
            return build_graph(saver), retriever, LlmReviewer(settings), ctx

        graph, retriever, reviewer, _ctx = loop.run(setup())

        client = CoreMcpClient(settings)

        def predict_fn(account_id: str, amount: str, merchant: str) -> dict[str, Any]:
            inputs = {"account_id": account_id, "amount": amount, "merchant": merchant}
            return loop.run(_run_case(inputs, graph, retriever, reviewer, client))

        data = [{"inputs": case} for case in CASES]
        with mlflow.start_run(run_name="faithfulness-qwen3.5"):
            results = mlflow.genai.evaluate(
                data=data,
                predict_fn=predict_fn,
                scorers=[build_judge_scorer(judge_model_name(settings), settings.ollama_api_base)],
            )
        print(results.result_df.to_string())
    finally:
        loop.close()
        tmp.cleanup()


if __name__ == "__main__":
    main()
