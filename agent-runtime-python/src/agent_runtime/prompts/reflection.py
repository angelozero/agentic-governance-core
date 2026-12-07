from decimal import Decimal

from agent_runtime.contracts import AccountStatus, AccountTransaction, FraudAssessmentResult
from agent_runtime.masking import mask_identifier

REFLECTION_SYSTEM_PROMPT = (
    "Você é um analista de fraude financeira. Avalie a transação com base nas evidências fornecidas "
    "e responda apenas com o objeto estruturado solicitado. Ações possíveis: ALLOW, BLOCK_PREVENTIVE, "
    "ESCALATE_HITL. Na dúvida, prefira ESCALATE_HITL. O risk_score vai de 0.0 a 1.0. "
    "Quando houver políticas recuperadas, fundamente o rationale apenas nelas e cite a fonte entre colchetes. "
    "Não invente políticas que não estejam listadas."
)


def build_reflection_messages(
    account_id: str,
    amount: Decimal,
    merchant_category: str,
    account_status: AccountStatus,
    history: list[AccountTransaction],
    deterministic: FraudAssessmentResult,
    policy_excerpts: list[str] | None = None,
) -> list[dict[str, str]]:
    average = (
        sum((item.amount for item in history), Decimal("0")) / len(history) if history else None
    )
    history_line = (
        f"{len(history)} transações, média {average:.2f}" if average is not None else "sem histórico"
    )
    policies = (
        "\n".join(f"- {excerpt}" for excerpt in policy_excerpts)
        if policy_excerpts
        else "- Nenhum trecho de política recuperado."
    )
    user = (
        f"Conta: {mask_identifier(account_id)}\n"
        f"Status: {account_status.value}\n"
        f"Valor da transação: {amount:.2f}\n"
        f"Categoria do estabelecimento: {merchant_category}\n"
        f"Histórico recente: {history_line}\n"
        f"Parecer determinístico preliminar: {deterministic.action.value} "
        f"(risco {deterministic.risk_score:.2f}) - {deterministic.rationale}\n"
        f"Políticas recuperadas:\n{policies}"
    )
    return [
        {"role": "system", "content": REFLECTION_SYSTEM_PROMPT},
        {"role": "user", "content": user},
    ]
