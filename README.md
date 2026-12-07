# Análise de Fraude e Bloqueio Preventivo

Nesse cenário, quando uma transação suspeita chega:

1. O Core Java (Clean Architecture): Atua como a barreira determinística. Ele valida o contrato da transação, consulta o histórico relacional e aplica regras de negócio rígidas (ex.: limites de valor, status da conta).

2. O Agentic Runtime (Python + LangGraph): Atua na camada cognitiva. Ele recebe o alerta, consulta manuais de compliance via RAG Avançado, roda raciocínio em loop para avaliar risco e decide se aciona ferramentas MCP para bloquear preventivamente a conta ou escalar para um analista humano (HITL).