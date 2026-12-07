package com.angelozero.governance.infrastructure.config;

import com.angelozero.governance.adapters.mcp.AccountMcpTools;
import com.angelozero.governance.adapters.persistence.InMemoryAccountGateway;
import com.angelozero.governance.application.port.out.AccountGateway;
import com.angelozero.governance.application.usecase.EvaluateTransactionFraudUseCase;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class GovernanceConfig {

    @Bean
    public AccountGateway accountGateway() {
        return new InMemoryAccountGateway();
    }

    @Bean
    public EvaluateTransactionFraudUseCase evaluateTransactionFraudUseCase(AccountGateway accountGateway) {
        return new EvaluateTransactionFraudUseCase(accountGateway);
    }

    @Bean
    public ToolCallbackProvider accountMcpToolCallbackProvider(
            AccountGateway accountGateway, EvaluateTransactionFraudUseCase evaluateTransactionFraudUseCase) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(new AccountMcpTools(accountGateway, evaluateTransactionFraudUseCase))
                .build();
    }
}
