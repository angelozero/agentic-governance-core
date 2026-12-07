import json
from contextlib import asynccontextmanager
from typing import Any

from mcp.types import CallToolResult, TextContent

from agent_runtime.config import RuntimeSettings
from agent_runtime.contracts import AccountStatus
from agent_runtime.mcp_client import CoreMcpClient, McpToolError


class FakeSession:
    def __init__(self, text: str, is_error: bool = False) -> None:
        self.text = text
        self.is_error = is_error
        self.calls: list[tuple[str, dict[str, Any]]] = []

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> CallToolResult:
        self.calls.append((name, arguments))
        return CallToolResult(content=[TextContent(type="text", text=self.text)], isError=self.is_error)


def _client_with(session: FakeSession) -> CoreMcpClient:
    client = CoreMcpClient(RuntimeSettings(core_mcp_url="http://fake/mcp"))

    @asynccontextmanager
    async def fake_session():
        yield session

    client.session = fake_session  # type: ignore[method-assign]
    return client


async def test_get_account_status_parses_enum_from_json() -> None:
    session = FakeSession(json.dumps("BLOCKED"))
    status = await _client_with(session).get_account_status("acc-1")

    assert status is AccountStatus.BLOCKED
    assert session.calls == [("get_account_status", {"accountId": "acc-1"})]


async def test_get_account_history_maps_transactions() -> None:
    payload = [{"transactionId": "t-1", "amount": "10.00", "merchantCategory": "MERCADO"}]
    history = await _client_with(FakeSession(json.dumps(payload))).get_account_history("acc-1")

    assert history[0].transaction_id == "t-1"


async def test_execute_preventive_block_returns_plain_text() -> None:
    session = FakeSession("Conta acc-1 bloqueada preventivamente")
    result = await _client_with(session).execute_preventive_block("acc-1", "suspeita")

    assert result == "Conta acc-1 bloqueada preventivamente"
    assert session.calls == [
        ("execute_preventive_block", {"accountId": "acc-1", "reason": "suspeita"})
    ]


async def test_tool_error_raises_mcp_tool_error() -> None:
    client = _client_with(FakeSession("falha interna", is_error=True))

    try:
        await client.get_account_status("acc-1")
    except McpToolError as exc:
        assert "falha interna" in str(exc)
    else:
        raise AssertionError("esperava McpToolError")


async def test_unreachable_core_raises_mcp_tool_error() -> None:
    client = CoreMcpClient(RuntimeSettings(core_mcp_url="http://127.0.0.1:9/sse", mcp_timeout_seconds=2))

    try:
        await client.get_account_status("acc-1")
    except McpToolError as exc:
        assert "Falha de transporte" in str(exc)
    else:
        raise AssertionError("esperava McpToolError para core indisponível")
