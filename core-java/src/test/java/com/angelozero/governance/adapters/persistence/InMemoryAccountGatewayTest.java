package com.angelozero.governance.adapters.persistence;

import com.angelozero.governance.domain.model.AccountStatus;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class InMemoryAccountGatewayTest {

    @Test
    void seededScenariosCoverEachStatus() {
        var gateway = new InMemoryAccountGateway();

        assertThat(gateway.getAccountStatus("acc-001")).isEqualTo(AccountStatus.ACTIVE);
        assertThat(gateway.getAccountStatus("acc-003")).isEqualTo(AccountStatus.UNDER_INVESTIGATION);
        assertThat(gateway.getAccountStatus("acc-004")).isEqualTo(AccountStatus.BLOCKED);
        assertThat(gateway.getAccountHistory("acc-001")).hasSize(2);
    }

    @Test
    void unknownAccountIsActiveWithoutHistory() {
        var gateway = new InMemoryAccountGateway();

        assertThat(gateway.getAccountStatus("desconhecida")).isEqualTo(AccountStatus.ACTIVE);
        assertThat(gateway.getAccountHistory("desconhecida")).isEmpty();
    }

    @Test
    void preventiveBlockChangesStatus() {
        var gateway = new InMemoryAccountGateway();

        gateway.executePreventiveBlock("acc-002", "teste");

        assertThat(gateway.getAccountStatus("acc-002")).isEqualTo(AccountStatus.BLOCKED);
    }
}
