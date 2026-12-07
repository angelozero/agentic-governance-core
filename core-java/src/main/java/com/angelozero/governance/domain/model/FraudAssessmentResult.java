package com.angelozero.governance.domain.model;

import com.angelozero.governance.domain.exception.DomainException;

public record FraudAssessmentResult(FraudAction action, Double riskScore, String rationale) {

    public FraudAssessmentResult {
        if (action == null) {
            throw new DomainException("action é obrigatória");
        }
        if (riskScore == null || riskScore < 0.0 || riskScore > 1.0) {
            throw new DomainException("riskScore deve estar entre 0.0 e 1.0");
        }
        if (rationale == null || rationale.isBlank()) {
            throw new DomainException("rationale é obrigatório");
        }
    }
}
