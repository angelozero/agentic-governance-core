package com.angelozero.governance.application.port.out;

import com.angelozero.governance.domain.model.AccountStatus;
import com.angelozero.governance.domain.model.AccountTransaction;

import java.util.List;

public interface AccountGateway {

    List<AccountTransaction> getAccountHistory(String accountId);

    AccountStatus getAccountStatus(String accountId);

    void executePreventiveBlock(String accountId, String reason);
}
