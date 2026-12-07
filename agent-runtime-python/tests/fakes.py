"""Dublês compartilhados pelos testes do grafo."""

from decimal import ROUND_HALF_UP, Decimal

from agent_runtime.contracts import AccountStatus, AccountTransaction, FraudAction, FraudAssessmentResult, TransactionRequest


def core_rules(status: AccountStatus, amount: Decimal, history: list[AccountTransaction]) -> FraudAssessmentResult:
    """Espelha as regras do EvaluateTransactionFraudUseCase do core-java, apenas para os testes."""
    if status is AccountStatus.BLOCKED:
        return FraudAssessmentResult(action=FraudAction.BLOCK_PREVENTIVE, risk_score=1.0, rationale="Conta já se encontra bloqueada")
    if status is AccountStatus.UNDER_INVESTIGATION:
        return FraudAssessmentResult(action=FraudAction.ESCALATE_HITL, risk_score=0.8, rationale="Conta sob investigação; revisão humana necessária")
    if not history:
        return FraudAssessmentResult(action=FraudAction.ALLOW, risk_score=0.1, rationale="Sem histórico recente para comparação")
    total = sum((item.amount for item in history), Decimal("0"))
    average = (total / len(history)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if amount > average * Decimal("10"):
        return FraudAssessmentResult(action=FraudAction.ESCALATE_HITL, risk_score=0.7, rationale="Valor acima de 10x a média do histórico recente")
    return FraudAssessmentResult(action=FraudAction.ALLOW, risk_score=0.1, rationale="Transação compatível com o histórico recente")


async def fake_evaluate(client, request: TransactionRequest) -> FraudAssessmentResult:
    return core_rules(client._status, request.amount, client._history)
