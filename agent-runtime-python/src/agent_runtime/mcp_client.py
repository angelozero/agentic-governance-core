import json
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator
from typing import Any

import mlflow
from mcp import ClientSession
from mcp.client.sse import sse_client
from mcp.types import CallToolResult, TextContent

from agent_runtime.config import RuntimeSettings, get_settings
from agent_runtime.contracts import (
    AccountStatus,
    AccountTransaction,
    FraudAssessmentResult,
    TransactionRequest,
)


class McpToolError(RuntimeError):
    """Falha ao invocar uma tool MCP no core-java."""


class CoreMcpClient:
    """Cliente MCP que invoca as tools expostas pelo core-java (Spring AI MCP Server).

    Cada chamada abre uma sessão SSE curta; o volume esperado é baixo
    e isso evita estado de conexão compartilhado entre nós do grafo.
    """

    def __init__(self, settings: RuntimeSettings | None = None) -> None:
        self._settings = settings or get_settings()

    @asynccontextmanager
    async def session(self) -> AsyncIterator[ClientSession]:
        async with sse_client(self._settings.core_mcp_url) as (read, write):
            async with ClientSession(
                read,
                write,
                read_timeout_seconds=self._settings.mcp_timeout_seconds,
            ) as session:
                await session.initialize()
                yield session

    async def _call(self, name: str, arguments: dict[str, Any]) -> Any:
        # Qualquer falha de transporte (core-java fora do ar, timeout, conexão recusada) vira
        # McpToolError, para que os nós do grafo tratem a indisponibilidade sem quebrar o fluxo.
        try:
            async with self.session() as session:
                result: CallToolResult = await session.call_tool(name, arguments)
        except McpToolError:
            raise
        except Exception as exc:
            raise McpToolError(f"Falha de transporte ao chamar '{name}': {type(exc).__name__}") from exc
        if result.is_error:
            raise McpToolError(f"Tool '{name}' retornou erro: {_first_text(result)}")
        text = _first_text(result)
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return text

    @mlflow.trace(name="mcp.get_account_history", span_type="TOOL")
    async def get_account_history(self, account_id: str) -> list[AccountTransaction]:
        payload = await self._call("get_account_history", {"accountId": account_id})
        return [AccountTransaction.model_validate(item) for item in payload]

    @mlflow.trace(name="mcp.get_account_status", span_type="TOOL")
    async def get_account_status(self, account_id: str) -> AccountStatus:
        payload = await self._call("get_account_status", {"accountId": account_id})
        return AccountStatus(payload)

    @mlflow.trace(name="mcp.evaluate_transaction_fraud", span_type="TOOL")
    async def evaluate_transaction_fraud(self, request: TransactionRequest) -> FraudAssessmentResult:
        payload = await self._call(
            "evaluate_transaction_fraud",
            {
                "transactionId": str(request.transaction_id),
                "accountId": request.account_id,
                "amount": str(request.amount),
                "merchantCategory": request.merchant_category,
                "deviceFingerprint": request.device_fingerprint,
            },
        )
        return FraudAssessmentResult.model_validate(payload)

    @mlflow.trace(name="mcp.execute_preventive_block", span_type="TOOL")
    async def execute_preventive_block(self, account_id: str, reason: str) -> str:
        payload = await self._call(
            "execute_preventive_block", {"accountId": account_id, "reason": reason}
        )
        return str(payload)


def _first_text(result: CallToolResult) -> str:
    for block in result.content:
        if isinstance(block, TextContent):
            return block.text
    raise McpToolError("Resposta MCP sem conteúdo textual")
