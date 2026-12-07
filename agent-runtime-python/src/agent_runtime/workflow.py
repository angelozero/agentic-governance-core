from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any, Literal

import aiosqlite
import mlflow
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.graph import END, START, StateGraph

from agent_runtime.contracts import FraudAction, TransactionRequest
from agent_runtime.graph_state import GraphState
from agent_runtime.nodes import (
    analyze_transaction,
    validate_input,
    execute_mcp_tools,
    execute_preventive_block,
    human_review,
    reflect_verdict,
)

RECURSION_LIMIT = 25


def route_after_reflection(
    state: GraphState,
) -> Literal["execute_mcp_tools", "human_review", "execute_preventive_block", "__end__"]:
    if state.needs_more_data:
        return "execute_mcp_tools"
    if state.verdict is not None and state.verdict.action is FraudAction.ESCALATE_HITL:
        return "human_review"
    if state.verdict is not None and state.verdict.action is FraudAction.BLOCK_PREVENTIVE:
        return "execute_preventive_block"
    return END


def route_after_validation(state: GraphState) -> Literal["analyze", "human_review"]:
    """Entrada rejeitada pela validação segue direto para revisão humana."""
    return "human_review" if state.verdict is not None else "analyze"


def route_after_block(state: GraphState) -> Literal["human_review", "__end__"]:
    return "human_review" if state.block_error is not None else END


@asynccontextmanager
async def open_sqlite_checkpointer(db_path: str) -> AsyncIterator[AsyncSqliteSaver]:
    """Abre o checkpointer SQLite do LangGraph e cria as tabelas, se necessário."""
    async with aiosqlite.connect(db_path) as conn:
        saver = AsyncSqliteSaver(conn)
        await saver.setup()
        yield saver


def build_graph(checkpointer: BaseCheckpointSaver) -> Any:
    """Monta e compila o StateGraph de avaliação de fraude.

    Ciclo: analyze -> execute_mcp_tools -> reflect_verdict -> (execute_mcp_tools | human_review | END).
    O ciclo é limitado por `GraphState.max_iterations` e por `recursion_limit` na execução.
    """
    graph = StateGraph(GraphState)
    graph.add_node("validate_input", validate_input)
    graph.add_node("analyze", analyze_transaction)
    graph.add_node("execute_mcp_tools", execute_mcp_tools)
    graph.add_node("reflect_verdict", reflect_verdict)
    graph.add_node("execute_preventive_block", execute_preventive_block)
    graph.add_node("human_review", human_review)

    graph.add_edge(START, "validate_input")
    graph.add_conditional_edges(
        "validate_input",
        route_after_validation,
        {"analyze": "analyze", "human_review": "human_review"},
    )
    graph.add_edge("analyze", "execute_mcp_tools")
    graph.add_edge("execute_mcp_tools", "reflect_verdict")
    graph.add_conditional_edges(
        "reflect_verdict",
        route_after_reflection,
        {
            "execute_mcp_tools": "execute_mcp_tools",
            "human_review": "human_review",
            "execute_preventive_block": "execute_preventive_block",
            END: END,
        },
    )
    graph.add_conditional_edges(
        "execute_preventive_block",
        route_after_block,
        {"human_review": "human_review", END: END},
    )
    graph.add_edge("human_review", END)

    return graph.compile(checkpointer=checkpointer)


@mlflow.trace(name="workflow.evaluate_transaction", span_type="CHAIN")
async def evaluate_transaction(
    graph: Any,
    request: TransactionRequest,
    mcp_client: Any,
    thread_id: str,
    max_iterations: int = 3,
    reviewer: Any | None = None,
    policy_retriever: Any | None = None,
) -> dict[str, Any]:
    """Executa o grafo para uma transação. Pode retornar `__interrupt__` se houver escalonamento humano."""
    config = {
        "configurable": {"mcp_client": mcp_client, "thread_id": thread_id, "reviewer": reviewer, "policy_retriever": policy_retriever},
        "recursion_limit": RECURSION_LIMIT,
    }
    initial = GraphState(request=request, max_iterations=max_iterations)
    return await graph.ainvoke(initial, config=config)
