package com.angelozero.governance.adapters.mcp;

import com.angelozero.governance.application.port.out.AccountGateway;
import com.angelozero.governance.application.usecase.EvaluateTransactionFraudUseCase;
import com.angelozero.governance.domain.model.AccountStatus;
import com.angelozero.governance.domain.model.AccountTransaction;
import com.angelozero.governance.domain.model.FraudAssessmentResult;
import com.angelozero.governance.domain.model.TransactionRequest;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

import java.math.BigDecimal;
import java.util.List;

public class AccountMcpTools {

    private final AccountGateway accountGateway;
    private final EvaluateTransactionFraudUseCase evaluateTransactionFraudUseCase;

    public AccountMcpTools(AccountGateway accountGateway, EvaluateTransactionFraudUseCase evaluateTransactionFraudUseCase) {
        this.accountGateway = accountGateway;
        this.evaluateTransactionFraudUseCase = evaluateTransactionFraudUseCase;
    }

    @Tool(name = "evaluate_transaction_fraud", description = "Avalia a transação pelas regras determinísticas do core e retorna o parecer (action, riskScore, rationale)")
    public FraudAssessmentResult evaluateTransactionFraud(
            @ToolParam(description = "UUID da transação") String transactionId,
            @ToolParam(description = "Identificador da conta") String accountId,
            @ToolParam(description = "Valor da transação") BigDecimal amount,
            @ToolParam(description = "Categoria do estabelecimento") String merchantCategory,
            @ToolParam(description = "Fingerprint do dispositivo") String deviceFingerprint) {
        return evaluateTransactionFraudUseCase.execute(
                new TransactionRequest(transactionId, accountId, amount, merchantCategory, deviceFingerprint));
    }

    @Tool(name = "get_account_history", description = "Retorna o histórico recente de transações da conta")
    public List<AccountTransaction> getAccountHistory(
            @ToolParam(description = "Identificador da conta") String accountId) {
        return accountGateway.getAccountHistory(accountId);
    }

    @Tool(name = "get_account_status", description = "Verifica se a conta está ativa, bloqueada ou sob investigação")
    public AccountStatus getAccountStatus(
            @ToolParam(description = "Identificador da conta") String accountId) {
        return accountGateway.getAccountStatus(accountId);
    }

    @Tool(name = "execute_preventive_block", description = "Realiza o bloqueio imediato da conta")
    public String executePreventiveBlock(
            @ToolParam(description = "Identificador da conta") String accountId,
            @ToolParam(description = "Motivo do bloqueio") String reason) {
        accountGateway.executePreventiveBlock(accountId, reason);
        return "Conta " + accountId + " bloqueada preventivamente";
    }
}
