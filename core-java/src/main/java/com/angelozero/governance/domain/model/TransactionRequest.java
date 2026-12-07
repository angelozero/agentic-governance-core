package com.angelozero.governance.domain.model;

import com.angelozero.governance.domain.exception.DomainException;

import java.math.BigDecimal;
import java.util.UUID;

public record TransactionRequest(
        String transactionId,
        String accountId,
        BigDecimal amount,
        String merchantCategory,
        String deviceFingerprint) {

    public TransactionRequest {
        if (transactionId == null) {
            throw new DomainException("transactionId é obrigatório");
        }
        try {
            UUID.fromString(transactionId);
        } catch (IllegalArgumentException e) {
            throw new DomainException("transactionId deve ser um UUID válido");
        }
        if (accountId == null || accountId.isBlank()) {
            throw new DomainException("accountId é obrigatório");
        }
        if (amount == null || amount.signum() <= 0) {
            throw new DomainException("amount deve ser maior que zero");
        }
        if (merchantCategory == null || merchantCategory.isBlank()) {
            throw new DomainException("merchantCategory é obrigatório");
        }
        if (deviceFingerprint == null || deviceFingerprint.isBlank()) {
            throw new DomainException("deviceFingerprint é obrigatório");
        }
    }
}
