# Spec 01: Domínio de Análise de Fraude e Contratos MCP

## 1. Visão Geral do Domínio
O sistema avalia solicitações de transações financeiras em tempo real para detectar potenciais fraudes, combinando regras determinísticas em Java e avaliação de risco baseada em IA.

## 2. Contratos de Dados (Java Records / Pydantic)

### Transação de Entrada (`TransactionRequest`)
- `transactionId` (String, UUID)
- `accountId` (String)
- `amount` (BigDecimal)
- `merchantCategory` (String)
- `deviceFingerprint` (String)

### Parecer de Risco (`FraudAssessmentResult`)
- `action` (Enum: `ALLOW`, `BLOCK_PREVENTIVE`, `ESCALATE_HITL`)
- `riskScore` (Double, 0.0 a 1.0)
- `rationale` (String)

## 3. Ferramentas MCP Expostas pelo Core Java
O microsserviço Spring Boot exporá as seguintes tools via protocolo MCP para o agente Python:
1. `get_account_history(accountId: String)`: Retorna o histórico recente de transações da conta.
2. `get_account_status(accountId: String)`: Verifica se a conta está ativa, bloqueada ou sob investigação.
3. `execute_preventive_block(accountId: String, reason: String)`: Realiza o bloqueio imediato da conta no banco relacional.