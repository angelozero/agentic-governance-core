package com.angelozero.governance.application.usecase;

import com.angelozero.governance.application.port.out.AccountGateway;
import com.angelozero.governance.domain.model.AccountStatus;
import com.angelozero.governance.domain.model.AccountTransaction;
import com.angelozero.governance.domain.model.FraudAction;
import com.angelozero.governance.domain.model.FraudAssessmentResult;
import com.angelozero.governance.domain.model.TransactionRequest;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.math.BigDecimal;
import java.util.List;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoMoreInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class EvaluateTransactionFraudUseCaseTest {

    private static final String ACCOUNT_ID = "acc-123";

    @Mock
    private AccountGateway accountGateway;

    private EvaluateTransactionFraudUseCase useCase;

    @BeforeEach
    void setUp() {
        useCase = new EvaluateTransactionFraudUseCase(accountGateway);
    }

    @Test
    void shouldEscalateWhenAmountIsMoreThanTenTimesRecentAverage() {
        when(accountGateway.getAccountStatus(ACCOUNT_ID)).thenReturn(AccountStatus.ACTIVE);
        when(accountGateway.getAccountHistory(ACCOUNT_ID)).thenReturn(List.of(
                new AccountTransaction(UUID.randomUUID().toString(), new BigDecimal("100.00"), "MERCADO"),
                new AccountTransaction(UUID.randomUUID().toString(), new BigDecimal("50.00"), "POSTO")));

        FraudAssessmentResult result = useCase.execute(request(new BigDecimal("2000.00")));

        assertThat(result.action()).isEqualTo(FraudAction.ESCALATE_HITL);
        assertThat(result.riskScore()).isEqualTo(0.7);
        verify(accountGateway).getAccountStatus(ACCOUNT_ID);
        verify(accountGateway).getAccountHistory(ACCOUNT_ID);
        verifyNoMoreInteractions(accountGateway);
    }

    @Test
    void shouldAllowWhenAccountIsActiveAndAmountIsCompatibleWithHistory() {
        when(accountGateway.getAccountStatus(ACCOUNT_ID)).thenReturn(AccountStatus.ACTIVE);
        when(accountGateway.getAccountHistory(ACCOUNT_ID)).thenReturn(List.of(
                new AccountTransaction(UUID.randomUUID().toString(), new BigDecimal("100.00"), "MERCADO")));

        FraudAssessmentResult result = useCase.execute(request(new BigDecimal("120.00")));

        assertThat(result.action()).isEqualTo(FraudAction.ALLOW);
        assertThat(result.riskScore()).isEqualTo(0.1);
    }

    @Test
    void shouldReturnBlockPreventiveWhenAccountIsAlreadyBlocked() {
        when(accountGateway.getAccountStatus(ACCOUNT_ID)).thenReturn(AccountStatus.BLOCKED);

        FraudAssessmentResult result = useCase.execute(request(new BigDecimal("10.00")));

        assertThat(result.action()).isEqualTo(FraudAction.BLOCK_PREVENTIVE);
        assertThat(result.riskScore()).isEqualTo(1.0);
        verifyNoMoreInteractions(accountGateway);
    }

    @Test
    void shouldEscalateWhenAccountIsUnderInvestigation() {
        when(accountGateway.getAccountStatus(ACCOUNT_ID)).thenReturn(AccountStatus.UNDER_INVESTIGATION);

        FraudAssessmentResult result = useCase.execute(request(new BigDecimal("10.00")));

        assertThat(result.action()).isEqualTo(FraudAction.ESCALATE_HITL);
        assertThat(result.riskScore()).isEqualTo(0.8);
        verifyNoMoreInteractions(accountGateway);
    }

    private TransactionRequest request(BigDecimal amount) {
        return new TransactionRequest(
                UUID.randomUUID().toString(),
                ACCOUNT_ID,
                amount,
                "MERCADO",
                "device-fp-001");
    }
}
