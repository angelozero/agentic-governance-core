# Política 01 — Bloqueio Preventivo de Contas

> DOCUMENTO FICTÍCIO, criado apenas para testes de recuperação (RAG). Não representa política real de nenhuma instituição.

## 1.1 Quando o bloqueio preventivo é permitido
O bloqueio preventivo só pode ser executado quando a conta estiver ativa e existir evidência determinística de fraude, como status de conta já bloqueado ou regra de limite violada de forma reiterada.
Indícios apenas probabilísticos, como o parecer de um modelo de linguagem, não bastam para bloqueio automático.

## 1.2 Procedimento
1. Confirmar o status atual da conta junto ao core de transações.
2. Registrar o motivo do bloqueio em texto objetivo, citando a regra aplicada.
3. Executar o bloqueio preventivo e confirmar a mudança de status para BLOQUEADA.
4. Notificar a equipe de prevenção a fraudes no mesmo ciclo.

## 1.3 Desbloqueio
O desbloqueio só ocorre após revisão humana registrada, com justificativa anexada ao caso. O prazo máximo de análise é de 2 dias úteis.
