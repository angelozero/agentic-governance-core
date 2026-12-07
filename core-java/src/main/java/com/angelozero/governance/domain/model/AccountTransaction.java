package com.angelozero.governance.domain.model;

import com.angelozero.governance.domain.exception.DomainException;

import java.math.BigDecimal;

public record AccountTransaction(String transactionId, BigDecimal amount, String merchantCategory) {

    public AccountTransaction {
        if (transactionId == null || transactionId.isBlank()) {
            throw new DomainException("transactionId é obrigatório");
        }
        if (amount == null || amount.signum() <= 0) {
            throw new DomainException("amount deve ser maior que zero");
        }
        if (merchantCategory == null || merchantCategory.isBlank()) {
            throw new DomainException("merchantCategory é obrigatório");
        }
    }
}
