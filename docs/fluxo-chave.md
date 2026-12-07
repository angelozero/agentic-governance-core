# Fluxo-chave de ponta a ponta

Os marcadores `[tópico]` indicam em qual item do plano cada passo se encaixa.

## Visão geral

```
Transação
  → Grafo LangGraph (Python)
      1. analyze
      2. execute_mcp_tools ──MCP──► core-java (Java)
      3. reflect_verdict
            a. regra determinística (core-java)     ──MCP──►
            b. RAG: trechos de política             ──► ChromaDB
            c. chamada ao LLM (qwen3.5 via LiteLLM) ──► Ollama
            d. guardrail: combina os pareceres
      4. roteamento:
            ALLOW                → END
            ESCALATE_HITL        → human_review (interrupt) → aguarda humano
            BLOCK_PREVENTIVE     → execute_preventive_block ──MCP──► core-java
                                       └ falha → human_review
```

## Passo a passo

### 1. Entrada
- Uma `TransactionRequest` (id, conta, valor, categoria, dispositivo) entra no grafo. Hoje quem a envia é `main.py` (cenários) ou o eval. `[Básico: agentes]`

### 2. Coleta de dados via MCP  `[Uso de tools]` `[Uso de MCPs]`
- `analyze` marca que faltam dados.
- `execute_mcp_tools` chama as tools `get_account_status` e `get_account_history` no core-java, pelo cliente SSE (`CoreMcpClient`).
- Falha de transporte ou de tool vira `McpToolError` e não quebra o grafo.

### 3. Reflexão (`reflect_verdict`)  `[Loop engineering]` `[Graph engineering]`
- **Sem status da conta**: volta para a coleta, até `max_iterations = 3`. Esgotado o limite, escala para humano.
- **Regra determinística**: `evaluate_transaction_fraud` (MCP → `EvaluateTransactionFraudUseCase` no Java). Esta é a fonte da verdade e o piso de governança. `[Uso de tools]`
- **RAG de políticas**: busca os 3 trechos mais próximos no ChromaDB, usando embeddings do `nomic-embed-text`. Se o índice estiver vazio ou falhar, segue sem trechos e registra no log. `[Uso de RAGs]`
- **Chamada ao LLM**: `nodes.py` (linha 169) → `LlmReviewer.review()` (`llm.py`) → `litellm.acompletion` → Ollama com `qwen3.5:4b`. A saída é validada como `LlmReview`, com `action`, `risk_score` e `rationale`. `[Modelos LLM]` `[Prompt engineering]` `[Saída estruturada]`
  - O prompt vem de `prompts/reflection.py`. Ele traz as evidências, os trechos de política e o ID da conta mascarado. `[Context engineering]` `[Segurança: PII]`
  - Se a chamada falhar, o veredito fica com a regra do core. `[Guardrails]`
- **Guardrail** (`_merge_with_guardrail`): a ação mais severa vence. O LLM só pode elevar a severidade. Se ele sozinho sugerir `BLOCK_PREVENTIVE`, vira `ESCALATE_HITL`. `[Guardrails]`

### 4. Roteamento e desfechos
- **ALLOW**: termina.
- **ESCALATE_HITL**: `human_review` chama `interrupt()`. O estado fica salvo no checkpointer (`mlflow.db`) até um humano decidir. `[HITL]`
- **BLOCK_PREVENTIVE**: `execute_preventive_block` chama a tool MCP de bloqueio. Se falhar, vai para `human_review`. `[Uso de tools]` `[HITL]`
- Conta bloqueada não é erro: o desfecho é o bloqueio executado, e o sistema segue normalmente.

### 5. Observabilidade  `[Evals]`
- Cada nó e cada chamada MCP têm `@mlflow.trace`. As chamadas ao LLM são registradas via `mlflow.litellm.autolog()`. Tudo vai para `mlflow.db`.

## Fora do fluxo de decisão

### Evals  `[Evals]` `[LLM as judge]`
- `evals/faithfulness_eval.py` roda 6 casos pelo grafo real.
- Um segundo LLM (o juiz, também qwen3.5) avalia se a justificativa é fiel aos trechos de política usados.
- O juiz roda com `think=False`, o que deixa a chamada rápida.
- Limitação: o mesmo modelo gera e julga, e nenhum caso é negativo. Ainda não sabemos se o juiz reprova algo.

### Índice de políticas  `[Uso de RAGs]`
- `open_policy_index` reconstrói o índice só quando os Markdown mudam (comparação por hash). Caso contrário, reaproveita o `chroma_db/`.

## Cenários de validação (`main.py`)

| Cenário | Caminho no grafo | Desfecho |
|---|---|---|
| Sucesso (`acc-001`) | coleta → regra → RAG → LLM → ALLOW | ALLOW |
| Escalonamento (`acc-002`) | ... → ESCALATE_HITL | pausa para humano |
| Conta bloqueada (`acc-004`) | ... → BLOCK_PREVENTIVE → bloqueio via MCP | bloqueado |
| Core indisponível | coleta falha → escala | pausa para humano, sem quebra |

## Pontos de falha e o que acontece

| Falha | Comportamento |
|---|---|
| Core-java fora do ar | `McpToolError`; escala para humano |
| Regra do core indisponível | escala para humano (não decide sem a fonte da verdade) |
| LLM fora do ar | mantém a regra do core, registra no `audit_log` |
| Índice de políticas vazio ou ausente | segue sem trechos, registra no log |
| Bloqueio falha | escala para humano |

## Lacunas que ainda afetam o estudo

- Não há tela ou canal em que o analista decide o `interrupt()`. `[HITL]`
- O gateway Java é em memória, com cenários fixos (POC). `[Uso de tools]`
- Sem avaliação de regressão de rotas. `[Evals]`
