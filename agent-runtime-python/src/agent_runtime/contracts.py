from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class FraudAction(StrEnum):
    ALLOW = "ALLOW"
    BLOCK_PREVENTIVE = "BLOCK_PREVENTIVE"
    ESCALATE_HITL = "ESCALATE_HITL"


class AccountStatus(StrEnum):
    ACTIVE = "ACTIVE"
    BLOCKED = "BLOCKED"
    UNDER_INVESTIGATION = "UNDER_INVESTIGATION"


# Lista fechada de categorias aceitas. Categoria fora da lista nunca chega ao prompt do LLM.
MERCHANT_CATEGORIES: frozenset[str] = frozenset({
    "MERCADO",
    "FARMACIA",
    "POSTO",
    "TRANSPORTE_URBANO",
    "ELETRONICOS",
    "JOALHERIA",
    "CRIPTOATIVOS",
    "REMESSA_INTERNACIONAL",
})


class TransactionRequest(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True)

    transaction_id: UUID
    account_id: str = Field(min_length=1)
    amount: Decimal = Field(gt=0)
    merchant_category: str = Field(min_length=1)
    device_fingerprint: str = Field(min_length=1)


class AccountTransaction(BaseModel):
    """Espelha o record Java AccountTransaction (JSON em camelCase)."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, frozen=True)

    transaction_id: str = Field(min_length=1)
    amount: Decimal = Field(gt=0)
    merchant_category: str = Field(min_length=1)


class FraudAssessmentResult(BaseModel):
    """Parecer devolvido pelo core-java (JSON em camelCase) ou produzido pelo grafo."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, frozen=True)

    action: FraudAction
    risk_score: float = Field(ge=0.0, le=1.0)
    rationale: str = Field(min_length=1)


class LlmReview(BaseModel):
    """Saída estruturada esperada do LLM na etapa de reflexão."""

    model_config = ConfigDict(frozen=True)

    action: FraudAction
    risk_score: float = Field(ge=0.0, le=1.0)
    rationale: str = Field(min_length=1, max_length=500)
