package com.angelozero.governance.adapters.mcp;

import com.angelozero.governance.application.port.out.AccountGateway;
import com.angelozero.governance.application.usecase.EvaluateTransactionFraudUseCase;
import com.angelozero.governance.domain.model.AccountStatus;
import com.angelozero.governance.domain.model.FraudAction;
import com.angelozero.governance.domain.model.FraudAssessmentResult;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.math.BigDecimal;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class AccountMcpToolsTest {

    @Mock
    private AccountGateway accountGateway;

    @Test
    void evaluateTransactionFraudDelegatesToUseCaseAndReturnsItsVerdict() {
        when(accountGateway.getAccountStatus("acc-003")).thenReturn(AccountStatus.UNDER_INVESTIGATION);
        var tools = new AccountMcpTools(accountGateway, new EvaluateTransactionFraudUseCase(accountGateway));

        FraudAssessmentResult result = tools.evaluateTransactionFraud(
                UUID.randomUUID().toString(), "acc-003", new BigDecimal("50.00"), "MERCADO", "fp-1");

        assertThat(result.action()).isEqualTo(FraudAction.ESCALATE_HITL);
        verify(accountGateway).getAccountStatus("acc-003");
    }

    @Test
    void executePreventiveBlockCallsGatewayPort() {
        var tools = new AccountMcpTools(accountGateway, new EvaluateTransactionFraudUseCase(accountGateway));

        String message = tools.executePreventiveBlock("acc-001", "teste");

        verify(accountGateway).executePreventiveBlock("acc-001", "teste");
        assertThat(message).contains("acc-001");
    }
}
