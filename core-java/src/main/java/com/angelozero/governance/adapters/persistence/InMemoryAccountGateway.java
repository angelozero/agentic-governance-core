package com.angelozero.governance.adapters.persistence;

import com.angelozero.governance.application.port.out.AccountGateway;
import com.angelozero.governance.domain.model.AccountStatus;
import com.angelozero.governance.domain.model.AccountTransaction;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

/**
 * Adaptador de persistência em memória, semeado com cenários fixos para estudo (POC).
 * Cada ID cobre uma situação do fluxo de decisão; IDs desconhecidos são contas ativas sem histórico.
 */
public class InMemoryAccountGateway implements AccountGateway {

    private final Map<String, AccountStatus> statuses = new ConcurrentHashMap<>();
    private final Map<String, List<AccountTransaction>> histories = new ConcurrentHashMap<>();

    public InMemoryAccountGateway() {
        seed("acc-001", AccountStatus.ACTIVE, List.of(tx("100.00", "MERCADO"), tx("90.00", "MERCADO")));
        seed("acc-002", AccountStatus.ACTIVE, List.of(tx("100.00", "MERCADO")));
        seed("acc-003", AccountStatus.UNDER_INVESTIGATION, List.of(tx("60.00", "MERCADO")));
        seed("acc-004", AccountStatus.BLOCKED, List.of(tx("10.00", "POSTO")));
        seed("acc-005", AccountStatus.ACTIVE, List.of());
        seed("acc-006", AccountStatus.ACTIVE, List.of(tx("200.00", "REMESSA_INTERNACIONAL")));
    }

    private void seed(String accountId, AccountStatus status, List<AccountTransaction> history) {
        statuses.put(accountId, status);
        histories.put(accountId, history);
    }

    private static AccountTransaction tx(String amount, String merchantCategory) {
        return new AccountTransaction("seed-" + merchantCategory + "-" + amount, new BigDecimal(amount), merchantCategory);
    }

    @Override
    public List<AccountTransaction> getAccountHistory(String accountId) {
        return histories.getOrDefault(accountId, List.of());
    }

    @Override
    public AccountStatus getAccountStatus(String accountId) {
        return statuses.getOrDefault(accountId, AccountStatus.ACTIVE);
    }

    @Override
    public void executePreventiveBlock(String accountId, String reason) {
        statuses.put(accountId, AccountStatus.BLOCKED);
    }
}
