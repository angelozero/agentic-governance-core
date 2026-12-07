from typing import Any

import mlflow
from langchain_core.runnables import RunnableConfig
from langgraph.types import interrupt

from agent_runtime.contracts import (
    MERCHANT_CATEGORIES,
    AccountStatus,
    AccountTransaction,
    FraudAction,
    FraudAssessmentResult,
    LlmReview,
)
from agent_runtime.graph_state import GraphState
from agent_runtime.mcp_client import McpToolError
from agent_runtime.prompts.reflection import build_reflection_messages



class MissingDependencyError(RuntimeError):
    """Dependência obrigatória ausente na configuração do grafo."""


def _mcp_client(config: RunnableConfig) -> Any:
    """Recupera o cliente MCP injetado via configuração (nunca instanciado dentro do nó)."""
    client = config.get("configurable", {}).get("mcp_client")
    if client is None:
        raise MissingDependencyError("configurable.mcp_client é obrigatório")
    return client


@mlflow.trace(name="node.validate_input", span_type="CHAIN")
async def validate_input(state: GraphState, config: RunnableConfig) -> dict[str, Any]:
    """Primeiro nó: valida a categoria contra a lista fechada, antes de qualquer tool ou LLM.

    Categoria fora da lista não é ecoada no log nem no parecer (pode conter instruções maliciosas).
    A transação vai para revisão humana, sem chegar ao prompt do LLM.
    """
    if state.request.merchant_category in MERCHANT_CATEGORIES:
        return {"audit_log": [*state.audit_log, "validate: categoria aceita"]}
    verdict = FraudAssessmentResult(
        action=FraudAction.ESCALATE_HITL,
        risk_score=0.9,
        rationale="Categoria de estabelecimento fora da lista permitida; transação não avaliada automaticamente",
    )
    return {
        "verdict": verdict,
        "audit_log": [*state.audit_log, "validate: categoria rejeitada; LLM e tools não foram acionados"],
    }


@mlflow.trace(name="node.analyze", span_type="CHAIN")
async def analyze_transaction(state: GraphState, config: RunnableConfig) -> dict[str, Any]:
    """Análise inicial: registra a transação e indica que os dados da conta devem ser coletados."""
    return {
        "needs_more_data": True,
        "audit_log": [*state.audit_log, f"analyze: conta={state.request.account_id}"],
    }


@mlflow.trace(name="node.execute_mcp_tools", span_type="TOOL")
async def execute_mcp_tools(state: GraphState, config: RunnableConfig) -> dict[str, Any]:
    """Executa as tools MCP do core-java. Falhas são registradas para o nó de reflexão decidir."""
    client = _mcp_client(config)
    account_id = state.request.account_id
    log = [*state.audit_log]
    status: AccountStatus | None = state.account_status
    history: list[AccountTransaction] = state.history

    try:
        status = await client.get_account_status(account_id)
    except McpToolError as exc:
        log.append(f"tools: get_account_status falhou: {exc}")

    try:
        history = await client.get_account_history(account_id)
    except McpToolError as exc:
        log.append(f"tools: get_account_history falhou: {exc}")

    log.append(f"tools: iteração={state.iteration + 1} status={status}")
    return {
        "account_status": status,
        "history": history,
        "iteration": state.iteration + 1,
        "audit_log": log,
    }


_SEVERITY: dict[FraudAction, int] = {
    FraudAction.ALLOW: 0,
    FraudAction.ESCALATE_HITL: 1,
    FraudAction.BLOCK_PREVENTIVE: 2,
}


@mlflow.trace(name="node.reflect_verdict", span_type="CHAIN")
async def reflect_verdict(state: GraphState, config: RunnableConfig) -> dict[str, Any]:
    """Reflexão: pede nova coleta enquanto houver dado faltante e orçamento, senão emite o veredito final.

    Com `configurable.reviewer`, o LLM local revisa o parecer determinístico. Ele só pode
    elevar a severidade: as regras determinísticas são o piso de governança.
    """
    if state.account_status is None:
        if state.iteration < state.max_iterations:
            return {
                "needs_more_data": True,
                "audit_log": [*state.audit_log, "reflect: dado ausente, nova coleta"],
            }
        verdict = FraudAssessmentResult(
            action=FraudAction.ESCALATE_HITL,
            risk_score=0.5,
            rationale=f"Dados insuficientes após {state.iteration} tentativas de coleta",
        )
        return {
            "needs_more_data": False,
            "verdict": verdict,
            "audit_log": [*state.audit_log, f"reflect: veredito={verdict.action}"],
        }

    client = _mcp_client(config)
    try:
        deterministic = await client.evaluate_transaction_fraud(state.request)
    except McpToolError as exc:
        # Sem as regras do core (fonte da verdade) não há decisão automática: escalar para humano.
        verdict = FraudAssessmentResult(
            action=FraudAction.ESCALATE_HITL,
            risk_score=0.5,
            rationale=f"Regras determinísticas do core indisponíveis: {exc}",
        )
        return {
            "needs_more_data": False,
            "verdict": verdict,
            "audit_log": [*state.audit_log, f"reflect: veredito={verdict.action.value} (core indisponível)"],
        }
    log = [*state.audit_log]
    verdict = deterministic

    configurable = config.get("configurable", {})
    reviewer = configurable.get("reviewer")
    excerpts: list[str] = []
    if reviewer is not None:
        excerpts = await _policy_excerpts(configurable.get("policy_retriever"), state, deterministic, log)
        try:
            review = await _llm_review(reviewer, state, deterministic, excerpts)
            verdict = _merge_with_guardrail(deterministic, review)
            log.append(f"reflect: revisão LLM={review.action.value} risco={review.risk_score:.2f}")
        except Exception as exc:  # LLM indisponível não derruba a governança: vale o determinístico
            log.append(f"reflect: revisão LLM falhou, usando determinístico: {type(exc).__name__}")

    log.append(f"reflect: veredito={verdict.action.value}")
    return {"needs_more_data": False, "verdict": verdict, "policy_excerpts": excerpts, "audit_log": log}


async def _policy_excerpts(
    retriever: Any, state: GraphState, deterministic: FraudAssessmentResult, log: list[str]
) -> list[str]:
    """Contexto de políticas (RAG). Falha de recuperação não impede a revisão, mas é auditada."""
    if retriever is None:
        return []
    query = (
        f"{state.request.merchant_category} conta {state.account_status.value} "
        f"valor {state.request.amount:.2f} {deterministic.rationale}"
    )
    try:
        chunks = await retriever.retrieve(query)
    except Exception as exc:
        log.append(f"reflect: recuperação de políticas falhou: {type(exc).__name__}")
        return []
    log.append(f"reflect: políticas recuperadas={[f'{c.source}#{c.section}' for c in chunks]}")
    return [f"[{c.source} — {c.section}] {c.text}" for c in chunks]


async def _llm_review(
    reviewer: Any,
    state: GraphState,
    deterministic: FraudAssessmentResult,
    policy_excerpts: list[str],
) -> LlmReview:
    assert state.account_status is not None
    messages = build_reflection_messages(
        account_id=state.request.account_id,
        amount=state.request.amount,
        merchant_category=state.request.merchant_category,
        account_status=state.account_status,
        history=state.history,
        deterministic=deterministic,
        policy_excerpts=policy_excerpts,
    )
    return await reviewer.review(messages)


def _merge_with_guardrail(
    deterministic: FraudAssessmentResult, review: LlmReview
) -> FraudAssessmentResult:
    """Combina pareceres: a ação mais severa vence e o LLM nunca reduz o determinístico."""
    action = max(deterministic.action, review.action, key=lambda a: _SEVERITY[a])
    if action is FraudAction.BLOCK_PREVENTIVE and deterministic.action is not FraudAction.BLOCK_PREVENTIVE:
        # Bloqueio automático exige regra determinística; o LLM sozinho só escala para revisão humana.
        action = FraudAction.ESCALATE_HITL
    return FraudAssessmentResult(
        action=action,
        risk_score=max(deterministic.risk_score, review.risk_score),
        rationale=f"{deterministic.rationale} | LLM: {review.rationale}",
    )


@mlflow.trace(name="node.execute_preventive_block", span_type="TOOL")
async def execute_preventive_block(state: GraphState, config: RunnableConfig) -> dict[str, Any]:
    """Executa o bloqueio preventivo no core-java. Falha vira escalonamento humano, nunca silêncio."""
    client = _mcp_client(config)
    assert state.verdict is not None
    try:
        result = await client.execute_preventive_block(state.request.account_id, state.verdict.rationale)
    except McpToolError as exc:
        return {
            "block_error": str(exc),
            "audit_log": [*state.audit_log, f"block: falhou, escalando para revisão humana: {exc}"],
        }
    return {
        "block_result": result,
        "audit_log": [*state.audit_log, f"block: {result}"],
    }


@mlflow.trace(name="node.human_review", span_type="CHAIN")
async def human_review(state: GraphState, config: RunnableConfig) -> dict[str, Any]:
    """Ponto de escalonamento humano: pausa o grafo via interrupt() até uma decisão externa."""
    assert state.verdict is not None
    decision = interrupt(
        {
            "transactionId": str(state.request.transaction_id),
            "accountId": state.request.account_id,
            "verdict": state.verdict.model_dump(mode="json"),
        }
    )
    return {
        "human_decision": str(decision),
        "audit_log": [*state.audit_log, f"human_review: decisão={decision}"],
    }
