from decimal import Decimal
from typing import Any
from uuid import uuid4

from agent_runtime.contracts import (
    FraudAssessmentResult,
    AccountStatus,
    AccountTransaction,
    FraudAction,
    LlmReview,
    TransactionRequest,
)
from agent_runtime.mcp_client import McpToolError
from tests.fakes import core_rules
from agent_runtime.workflow import evaluate_transaction


class FakeReviewer:
    """Dublê do LlmReviewer: registra as mensagens recebidas e responde sem rede."""

    def __init__(self, review: LlmReview | None = None, error: Exception | None = None) -> None:
        self.review_result = review
        self.error = error
        self.received: list[list[dict[str, str]]] = []

    async def review(self, messages: list[dict[str, str]]) -> LlmReview:
        self.received.append(messages)
        if self.error is not None:
            raise self.error
        assert self.review_result is not None
        return self.review_result


class FakeMcpClient:
    def __init__(self, status: AccountStatus, history: list[AccountTransaction]) -> None:
        self._status = status
        self._history = history
        self.block_calls: list[tuple[str, str]] = []
        self.block_fails = False

    async def get_account_status(self, account_id: str) -> AccountStatus:
        return self._status

    async def evaluate_transaction_fraud(self, request: TransactionRequest) -> FraudAssessmentResult:
        return core_rules(self._status, request.amount, self._history)

    async def execute_preventive_block(self, account_id: str, reason: str) -> str:
        self.block_calls.append((account_id, reason))
        if self.block_fails:
            raise McpToolError("core-java indisponível")
        return f"Conta {account_id} bloqueada preventivamente"

    async def get_account_history(self, account_id: str) -> list[AccountTransaction]:
        return self._history


def _request(account_id: str = "acc-123456", amount: str = "120.00") -> TransactionRequest:
    return TransactionRequest(
        transaction_id=uuid4(),
        account_id=account_id,
        amount=Decimal(amount),
        merchant_category="MERCADO",
        device_fingerprint="fp-1",
    )


def _history() -> list[AccountTransaction]:
    return [AccountTransaction(transaction_id="t-1", amount=Decimal("100.00"), merchant_category="MERCADO")]


async def _run(
    graph: Any, status: AccountStatus, reviewer: FakeReviewer, account_id: str = "acc-123456"
) -> dict[str, Any]:
    return await evaluate_transaction(
        graph,
        _request(account_id=account_id),
        FakeMcpClient(status, _history()),
        thread_id=f"llm-{uuid4()}",
        reviewer=reviewer,
    )


async def test_llm_can_escalate_an_allowed_transaction(graph) -> None:
    llm = FakeReviewer(LlmReview(action=FraudAction.ESCALATE_HITL, risk_score=0.9, rationale="padrão atípico"))

    result = await _run(graph, AccountStatus.ACTIVE, llm)

    assert result["verdict"].action is FraudAction.ESCALATE_HITL
    assert result["verdict"].risk_score == 0.9
    assert "padrão atípico" in result["verdict"].rationale
    assert "__interrupt__" in result


async def test_llm_cannot_downgrade_a_blocked_account(graph) -> None:
    llm = FakeReviewer(LlmReview(action=FraudAction.ALLOW, risk_score=0.0, rationale="parece normal"))

    result = await _run(graph, AccountStatus.BLOCKED, llm)

    assert result["verdict"].action is FraudAction.BLOCK_PREVENTIVE
    assert result["verdict"].risk_score == 1.0


async def test_llm_failure_falls_back_to_deterministic_verdict(graph) -> None:
    llm = FakeReviewer(error=ConnectionError("ollama fora do ar"))

    result = await _run(graph, AccountStatus.ACTIVE, llm)

    assert result["verdict"].action is FraudAction.ALLOW
    assert any("revisão LLM falhou" in line for line in result["audit_log"])


async def test_prompt_masks_account_identifier(graph) -> None:
    llm = FakeReviewer(LlmReview(action=FraudAction.ALLOW, risk_score=0.1, rationale="ok"))

    await _run(graph, AccountStatus.ACTIVE, llm, account_id="acc-987654")

    prompt_text = " ".join(message["content"] for message in llm.received[0])
    assert "acc-987654" not in prompt_text
    assert "654" in prompt_text


async def test_llm_alone_cannot_trigger_automatic_block(graph) -> None:
    llm = FakeReviewer(LlmReview(action=FraudAction.BLOCK_PREVENTIVE, risk_score=0.95, rationale="fraude clara"))
    client = FakeMcpClient(AccountStatus.ACTIVE, _history())

    result = await evaluate_transaction(
        graph, _request(), client, thread_id=f"llm-block-{uuid4()}", reviewer=llm
    )

    assert result["verdict"].action is FraudAction.ESCALATE_HITL
    assert client.block_calls == []
    assert "__interrupt__" in result


class FakePolicyRetriever:
    def __init__(self) -> None:
        self.queries: list[str] = []

    async def retrieve(self, query: str, k: int = 3) -> list[Any]:
        from agent_runtime.retrieval.policy_retriever import PolicyChunk

        self.queries.append(query)
        return [
            PolicyChunk(
                source="02-limites-e-escalonamento.md",
                section="2.1 Transações acima do padrão da conta",
                text="Valor acima de 10 vezes a média deve ser escalonado.",
                distance=0.1,
            )
        ]


async def test_policy_excerpts_are_included_in_llm_prompt(graph) -> None:
    llm = FakeReviewer(LlmReview(action=FraudAction.ALLOW, risk_score=0.1, rationale="ok"))
    retriever = FakePolicyRetriever()
    client = FakeMcpClient(AccountStatus.ACTIVE, _history())

    result = await evaluate_transaction(
        graph,
        _request(),
        client,
        thread_id=f"rag-{uuid4()}",
        reviewer=llm,
        policy_retriever=retriever,
    )

    prompt_text = " ".join(message["content"] for message in llm.received[0])
    assert "02-limites-e-escalonamento.md" in prompt_text
    assert "10 vezes a média" in prompt_text
    assert retriever.queries
    assert any("recuperadas" in line for line in result["audit_log"])
    assert result["policy_excerpts"] == [
        "[02-limites-e-escalonamento.md — 2.1 Transações acima do padrão da conta] "
        "Valor acima de 10 vezes a média deve ser escalonado."
    ]
