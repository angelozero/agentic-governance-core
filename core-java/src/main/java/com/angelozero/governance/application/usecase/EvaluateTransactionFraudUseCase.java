package com.angelozero.governance.application.usecase;

import com.angelozero.governance.application.port.out.AccountGateway;
import com.angelozero.governance.domain.model.AccountStatus;
import com.angelozero.governance.domain.model.AccountTransaction;
import com.angelozero.governance.domain.model.FraudAction;
import com.angelozero.governance.domain.model.FraudAssessmentResult;
import com.angelozero.governance.domain.model.TransactionRequest;

import java.math.BigDecimal;
import java.util.List;

public class EvaluateTransactionFraudUseCase {

    private static final BigDecimal SUSPICIOUS_MULTIPLIER = BigDecimal.TEN;

    private final AccountGateway accountGateway;

    public EvaluateTransactionFraudUseCase(AccountGateway accountGateway) {
        this.accountGateway = accountGateway;
    }

    public FraudAssessmentResult execute(TransactionRequest request) {
        AccountStatus status = accountGateway.getAccountStatus(request.accountId());

        return switch (status) {
            case BLOCKED -> new FraudAssessmentResult(
                    FraudAction.BLOCK_PREVENTIVE, 1.0, "Conta já se encontra bloqueada");
            case UNDER_INVESTIGATION -> new FraudAssessmentResult(
                    FraudAction.ESCALATE_HITL, 0.8, "Conta sob investigação; revisão humana necessária");
            case ACTIVE -> evaluateHistory(request);
        };
    }

    private FraudAssessmentResult evaluateHistory(TransactionRequest request) {
        List<AccountTransaction> history = accountGateway.getAccountHistory(request.accountId());

        if (history.isEmpty()) {
            return new FraudAssessmentResult(FraudAction.ALLOW, 0.1, "Sem histórico recente para comparação");
        }

        BigDecimal average = history.stream()
                .map(AccountTransaction::amount)
                .reduce(BigDecimal.ZERO, BigDecimal::add)
                .divide(BigDecimal.valueOf(history.size()), 2, java.math.RoundingMode.HALF_UP);

        if (request.amount().compareTo(average.multiply(SUSPICIOUS_MULTIPLIER)) > 0) {
            return new FraudAssessmentResult(
                    FraudAction.ESCALATE_HITL, 0.7, "Valor acima de 10x a média do histórico recente");
        }

        return new FraudAssessmentResult(FraudAction.ALLOW, 0.1, "Transação compatível com o histórico recente");
    }
}
