from pydantic import BaseModel, ConfigDict, Field

from agent_runtime.contracts import (
    AccountStatus,
    AccountTransaction,
    FraudAssessmentResult,
    TransactionRequest,
)


class GraphState(BaseModel):
    """Estado do grafo de avaliação de fraude.

    `max_iterations` limita os ciclos de coleta de dados via MCP (controle explícito de loop).
    """

    model_config = ConfigDict(validate_assignment=True, extra="forbid")

    request: TransactionRequest
    account_status: AccountStatus | None = None
    history: list[AccountTransaction] = Field(default_factory=list)
    iteration: int = Field(default=0, ge=0)
    max_iterations: int = Field(default=3, ge=1)
    needs_more_data: bool = False
    verdict: FraudAssessmentResult | None = None
    policy_excerpts: list[str] = Field(default_factory=list)
    human_decision: str | None = None
    block_result: str | None = None
    block_error: str | None = None
    audit_log: list[str] = Field(default_factory=list)
