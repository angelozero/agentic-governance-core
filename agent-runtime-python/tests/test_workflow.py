from decimal import Decimal
from typing import Any
from uuid import uuid4

from langgraph.types import Command

from agent_runtime.contracts import AccountStatus, AccountTransaction, FraudAction, FraudAssessmentResult, TransactionRequest
from agent_runtime.mcp_client import McpToolError
from tests.fakes import core_rules
from agent_runtime.workflow import evaluate_transaction


class FakeMcpClient:
    """Dublê do CoreMcpClient: falhas programáveis por tool e contagem de chamadas."""

    def __init__(
        self,
        status: AccountStatus | None,
        history: list[AccountTransaction] | None = None,
        status_failures: int = 0,
        block_fails: bool = False,
    ) -> None:
        self.block_calls: list[tuple[str, str]] = []
        self.block_fails = block_fails
        self._status = status
        self._history = history or []
        self._status_failures = status_failures
        self.status_calls = 0
        self.history_calls = 0

    async def get_account_status(self, account_id: str) -> AccountStatus:
        self.status_calls += 1
        if self.status_calls <= self._status_failures:
            raise McpToolError("timeout simulado")
        assert self._status is not None
        return self._status

    async def evaluate_transaction_fraud(self, request: TransactionRequest) -> FraudAssessmentResult:
        return core_rules(self._status, request.amount, self._history)

    async def execute_preventive_block(self, account_id: str, reason: str) -> str:
        self.block_calls.append((account_id, reason))
        if self.block_fails:
            raise McpToolError("core-java indisponível")
        return f"Conta {account_id} bloqueada preventivamente"

    async def get_account_history(self, account_id: str) -> list[AccountTransaction]:
        self.history_calls += 1
        return self._history


def _request(amount: str = "120.00") -> TransactionRequest:
    return TransactionRequest(
        transaction_id=uuid4(),
        account_id="acc-1",
        amount=Decimal(amount),
        merchant_category="MERCADO",
        device_fingerprint="fp-1",
    )


def _history(amount: str = "100.00") -> list[AccountTransaction]:
    return [AccountTransaction(transaction_id="t-1", amount=Decimal(amount), merchant_category="MERCADO")]


async def test_active_account_with_compatible_amount_is_allowed_without_hitl(graph) -> None:
    client = FakeMcpClient(AccountStatus.ACTIVE, _history())

    result: dict[str, Any] = await evaluate_transaction(graph, _request(), client, thread_id="t-allow")

    assert "__interrupt__" not in result
    assert result["verdict"].action is FraudAction.ALLOW
    assert client.status_calls == 1
    assert client.history_calls == 1


async def test_under_investigation_pauses_for_human_review_and_resumes(graph) -> None:
    client = FakeMcpClient(AccountStatus.UNDER_INVESTIGATION)
    config: dict[str, Any] = {"configurable": {"mcp_client": client, "thread_id": "t-hitl"}}

    paused = await evaluate_transaction(graph, _request(), client, thread_id="t-hitl")
    assert "__interrupt__" in paused

    resumed = await graph.ainvoke(Command(resume="aprovado pelo analista"), config=config)
    assert resumed["human_decision"] == "aprovado pelo analista"
    assert resumed["verdict"].action is FraudAction.ESCALATE_HITL


async def test_transient_tool_failure_loops_once_and_recovers(graph) -> None:
    client = FakeMcpClient(AccountStatus.ACTIVE, _history(), status_failures=1)

    result: dict[str, Any] = await evaluate_transaction(graph, _request(), client, thread_id="t-retry")

    assert client.status_calls == 2
    assert result["iteration"] == 2
    assert result["verdict"].action is FraudAction.ALLOW


async def test_persistent_failure_stops_at_max_iterations_and_escalates(graph) -> None:
    client = FakeMcpClient(AccountStatus.ACTIVE, status_failures=100)

    paused = await evaluate_transaction(graph, _request(), client, thread_id="t-bounded", max_iterations=3)

    assert client.status_calls == 3
    assert "__interrupt__" in paused
    assert paused["verdict"].action is FraudAction.ESCALATE_HITL


async def test_blocked_account_triggers_preventive_block_via_mcp(graph) -> None:
    client = FakeMcpClient(AccountStatus.BLOCKED)

    result: dict[str, Any] = await evaluate_transaction(graph, _request(), client, thread_id="t-block")

    assert result["verdict"].action is FraudAction.BLOCK_PREVENTIVE
    assert len(client.block_calls) == 1
    assert client.block_calls[0][0] == "acc-1"
    assert result["block_result"] == "Conta acc-1 bloqueada preventivamente"
    assert "__interrupt__" not in result


async def test_failed_block_escalates_to_human_review(graph) -> None:
    client = FakeMcpClient(AccountStatus.BLOCKED, block_fails=True)

    paused = await evaluate_transaction(graph, _request(), client, thread_id="t-block-fail")

    assert "__interrupt__" in paused
    assert paused["block_error"] is not None
