from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from agent_runtime.contracts import AccountStatus, AccountTransaction, FraudAction, TransactionRequest


def test_transaction_request_accepts_valid_payload() -> None:
    request = TransactionRequest(
        transaction_id=uuid4(),
        account_id="acc-1",
        amount=Decimal("10.00"),
        merchant_category="MERCADO",
        device_fingerprint="fp-1",
    )
    assert request.amount == Decimal("10.00")


def test_transaction_request_rejects_non_positive_amount() -> None:
    with pytest.raises(ValidationError):
        TransactionRequest(
            transaction_id=uuid4(),
            account_id="acc-1",
            amount=Decimal("0"),
            merchant_category="MERCADO",
            device_fingerprint="fp-1",
        )


def test_account_status_matches_java_enum_names() -> None:
    assert AccountStatus("UNDER_INVESTIGATION") is AccountStatus.UNDER_INVESTIGATION
    assert FraudAction("ESCALATE_HITL") is FraudAction.ESCALATE_HITL


def test_account_transaction_parses_java_payload() -> None:
    tx = AccountTransaction.model_validate(
        {"transactionId": "t-1", "amount": "42.50", "merchantCategory": "POSTO"}
    )
    assert tx.transaction_id == "t-1"
