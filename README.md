# Agentic Governance Core

Um estudo prático de **engenharia de IA aplicada à detecção de fraude**. O projeto mostra como combinar uma regra de negócio determinística com um modelo de linguagem (LLM), de forma que o modelo ajude na decisão sem poder tomá-la sozinho.

Se você está começando agora, leia na ordem: **o problema → os conceitos → o fluxo → o código → como rodar**.

---

## 1. O problema

Uma transação de cartão chega ao sistema e precisa de uma decisão rápida:

- **Aprovar** (`ALLOW`);
- **Bloquear a conta** por precaução (`BLOCK_PREVENTIVE`);
- **Mandar para um analista humano** (`ESCALATE_HITL`).

Uma decisão errada custa caro nos dois sentidos: bloquear um cliente legítimo gera atrito, e deixar passar uma fraude gera prejuízo. Além disso, um banco precisa **explicar** cada decisão.

A pergunta central do projeto é: **quanto de liberdade dar a um modelo de IA nessa decisão?**

A resposta adotada: **pouca**. A regra de negócio é a dona da decisão. O modelo só entra para revisar e explicar.

---

## 2. Conceitos em linguagem simples

| Conceito | O que é | Onde aparece no projeto |
|---|---|---|
| **LLM** | Modelo que gera texto a partir de um prompt. Aqui: `qwen3.5:4b`, rodando localmente via Ollama. | `llm.py` |
| **Prompt** | As instruções que você entrega ao modelo. | `prompts/reflection.py` |
| **Contexto** | Tudo o que o modelo vê na hora de responder: instruções, dados, trechos de documentos. | nó `reflect_verdict` |
| **Tool** | Uma função que o sistema expõe e que pode ser chamada, por exemplo "consultar o status de uma conta". | `AccountMcpTools.java` |
| **MCP** | Protocolo padrão para expor *tools* e permitir que outro programa as chame. | servidor Java + `mcp_client.py` |
| **RAG** | Buscar trechos relevantes de uma base de documentos e colocá-los no contexto antes de o modelo responder. | `retrieval/policy_retriever.py` |
| **Embedding** | Transformar um texto em uma lista de números que representa seu significado. Textos parecidos ficam com números parecidos. | `nomic-embed-text` |
| **Agente / workflow** | Agente: o modelo decide o que fazer em seguida. Workflow: o fluxo é fixo e o modelo executa um passo dele. Este projeto é um **workflow**. | `workflow.py` |
| **Grafo (LangGraph)** | Os passos do fluxo como nós, ligados por setas (arestas). | `workflow.py` |
| **Loop** | Um ciclo em que o sistema volta a um passo anterior. Precisa de um limite para não girar para sempre. | aresta de coleta |
| **Guardrail** | Um controle que impede uma saída ou uma entrada de causar dano. | seção 5 |
| **HITL** | *Human in the loop*: pausar o sistema para um humano decidir. | `human_review` |
| **Checkpoint** | Uma foto do estado do fluxo, guardada para ser retomada depois. | `mlflow.db` |
| **Eval** | Teste que mede a qualidade de uma resposta do sistema. | `evals/` |
| **LLM as judge** | Usar outro modelo (ou o mesmo) para avaliar uma resposta. | `evals/faithfulness_eval.py` |
| **Harness** | Tudo o que cerca o modelo e o mantém dentro de limites: regras, testes, limites de loop, validações. | seção 6 |

---

## 3. O fluxo de uma transação

Uma transação percorre estes passos. Cada passo abaixo aponta para o trecho de código que o implementa.

```
Transação
   │
   ▼
[1] validate_input ──── categoria fora da lista? ──► revisão humana (sem LLM)
   │
   ▼
[2] execute_mcp_tools ──► consulta status e histórico da conta no core Java (MCP)
   │
   ▼
[3] reflect_verdict
   │   a) regra determinística do core Java  ◄── fonte da verdade
   │   b) RAG: trechos de política relevantes
   │   c) LLM revisa e propõe um parecer
   │   d) guardrail: combina a regra e o parecer do LLM
   │
   ▼
[4] roteamento
       ALLOW ───────────────────────────► fim
       ESCALATE_HITL ───► revisão humana (pausa e aguarda)
       BLOCK_PREVENTIVE ► bloqueia a conta via MCP ──► falhou? ► revisão humana
```

### Passo 1: a entrada é validada antes de qualquer coisa

Categorias de estabelecimento vêm de texto livre, e texto livre pode conter instruções disfarçadas. Por isso existe uma lista fechada, validada antes de o LLM ou qualquer tool ser chamado:

```python
# contracts.py
MERCHANT_CATEGORIES: frozenset[str] = frozenset({
    "MERCADO", "FARMACIA", "POSTO", "TRANSPORTE_URBANO",
    "ELETRONICOS", "JOALHERIA", "CRIPTOATIVOS", "REMESSA_INTERNACIONAL",
})
```

Uma categoria fora dessa lista não é avaliada automaticamente: vai direto para um humano. Há um teste que prova que, com um texto malicioso, o LLM nunca recebe a mensagem.

### Passo 2: o sistema pergunta ao core Java

O core Java é a **fonte da verdade**. Ele expõe as tools por MCP. Veja uma delas:

```java
// AccountMcpTools.java
@Tool(name = "get_account_status",
      description = "Verifica se a conta está ativa, bloqueada ou sob investigação")
public AccountStatus getAccountStatus(
        @ToolParam(description = "Identificador da conta") String accountId) {
    return accountGateway.getAccountStatus(accountId);
}
```

O Python chama essa tool pelo nome, com um cliente MCP que fala por SSE.

### Passo 3: a regra decide, o LLM revisa

A regra determinística vem do Java (`evaluate_transaction_fraud`). Ela é o **piso** de governança. Depois, o LLM revisa o parecer com os trechos de política recuperados pelo RAG:

```python
# llm.py
response = await litellm.acompletion(
    model=self._model,
    api_base=self._api_base,
    messages=messages,
    response_format=LlmReview,   # a resposta precisa seguir este schema
    temperature=0,
)
return LlmReview.model_validate_json(response.choices[0].message.content)
```

A resposta do modelo precisa seguir um schema. Se não seguir, a validação do Pydantic a rejeita:

```python
# contracts.py
class LlmReview(BaseModel):
    action: FraudAction                       # só ALLOW, BLOCK_PREVENTIVE ou ESCALATE_HITL
    risk_score: float = Field(ge=0.0, le=1.0) # entre 0 e 1
    rationale: str = Field(min_length=1, max_length=500)
```

### Passo 4: o guardrail combina os pareceres

Este é o trecho mais importante para entender governança com IA:

```python
# nodes.py
def _merge_with_guardrail(deterministic, review):
    action = max(deterministic.action, review.action, key=lambda a: _SEVERITY[a])
    if action is FraudAction.BLOCK_PREVENTIVE and deterministic.action is not FraudAction.BLOCK_PREVENTIVE:
        # Bloqueio automático exige regra determinística; o LLM sozinho só escala.
        action = FraudAction.ESCALATE_HITL
    return FraudAssessmentResult(
        action=action,
        risk_score=max(deterministic.risk_score, review.risk_score),
        rationale=f"{deterministic.rationale} | LLM: {review.rationale}",
    )
```

Em português simples:
- O LLM **pode elevar** a severidade (de `ALLOW` para `ESCALATE_HITL`, por exemplo).
- O LLM **nunca reduz** o que a regra decidiu.
- O LLM **sozinho nunca bloqueia** a conta. Se ele sugerir bloqueio sem a regra, o caso vai para um humano.

### Passo 5: o grafo organiza os desfechos

Os passos são ligados no grafo. As arestas condicionais decidem o próximo passo:

```python
# workflow.py
graph.add_conditional_edges(
    "reflect_verdict",
    route_after_reflection,
    {
        "execute_mcp_tools": "execute_mcp_tools",        # faltam dados: coleta de novo
        "human_review": "human_review",                  # dúvida: humano decide
        "execute_preventive_block": "execute_preventive_block",
        END: END,                                        # ALLOW: termina
    },
)
```

Quando o grafo chega em `human_review`, ele chama `interrupt()` e **para**. O estado fica salvo em disco. Quando um analista responde, o fluxo continua de onde parou.

---

## 4. RAG: como o modelo consulta políticas

O RAG tem duas etapas. Os documentos ficam em `docs/politicas/` (quatro arquivos fictícios).

**Indexação** (feita uma vez, ou quando os documentos mudam):
1. Cada documento é dividido em seções, pelos títulos `## `.
2. Cada seção vira um vetor de embedding, com o modelo `nomic-embed-text`.
3. Os vetores são guardados no ChromaDB (`chroma_db/`).

**Consulta** (a cada transação revisada):
1. A pergunta (categoria, valor, justificativa) vira um vetor.
2. O ChromaDB devolve as três seções mais parecidas.
3. Essas seções entram no prompt do LLM, identificadas pela fonte.

Um detalhe importante: a **divisão** em seções é determinística (código comum). Quem gera os vetores é um modelo de embedding, que é diferente do modelo que escreve o parecer.

---

## 5. Guardrails: onde o sistema se protege

Guardrail é qualquer controle que impede dano. No projeto, eles estão em todas as etapas:

| Etapa | Guardrail | Onde |
|---|---|---|
| **Entrada** | Lista fechada de categorias | `validate_input` |
| **Entrada** | Mascaramento do ID da conta antes do LLM | `masking.py` |
| **Fluxo** | Limite de iterações e de passos do grafo | `max_iterations = 3`, `recursion_limit = 25` |
| **Fluxo** | Falha de rede ou de tool vira erro tratado, nunca quebra | `McpToolError` |
| **Saída** | Schema estrito para a resposta do LLM | `LlmReview` |
| **Saída** | LLM não rebaixa a regra e não bloqueia sozinho | `_merge_with_guardrail` |
| **Humano** | Pausa para revisão em caso de dúvida ou falha | `interrupt()` |
| **Desenvolvimento** | Regras de arquitetura para o agente que escreve código | `.claude/rules/` |
| **Desenvolvimento** | Testes rodam automaticamente depois de cada edição | hook em `.claude/settings.json` |

Os **cinco cenários** de ponta a ponta mostram esses controles funcionando contra o core Java real:

| Cenário | Desfecho |
|---|---|
| Conta ativa, valor normal | `ALLOW` |
| Valor 10 vezes acima da média | pausa para humano |
| Conta bloqueada | bloqueio executado via MCP |
| Core Java fora do ar | pausa para humano, sem quebrar |
| Categoria maliciosa | rejeitada antes do LLM, pausa para humano |

---

## 6. Harness: a estrutura em volta do modelo

O modelo é o motor. O **harness** é tudo o que controla o motor. O projeto separa duas partes:

**Para quem escreve código (tempo de desenvolvimento)**
- `CLAUDE.md`: instruções lidas no início de cada sessão do agente de código.
- `.claude/rules/`: regras de arquitetura (camadas do Java, tipagem do Python).
- `specs/`: contratos escritos **antes** do código. O código precisa cumprir a spec.
- `.claude/skills/`: procedimentos carregados quando necessários (ex.: rodar os cenários).
- `.claude/agents/`: um revisor de governança que só lê código e aponta violações.
- `.claude/settings.json`: um hook que roda os testes Python após cada edição.

**Para o sistema em execução (tempo de execução)**
- O grafo em `workflow.py`, que impõe a ordem dos passos.
- Os guardrails da seção 5.
- O checkpointer, que guarda o estado para retomada.
- O MLflow, que registra cada passo para auditoria (`@mlflow.trace`).

---

## 7. Estrutura do repositório

```
agentic-governance-core/
├── CLAUDE.md                  instruções para o agente de código
├── specs/                     contratos (escritos antes do código)
├── .claude/                   harness de desenvolvimento
│   ├── rules/                 regras de arquitetura
│   ├── skills/                procedimentos sob demanda
│   ├── agents/                subagentes
│   └── settings.json          hooks
├── core-java/                 core determinístico (Java 25 + Spring Boot)
│   └── src/main/java/.../
│       ├── domain/            regras puras, sem framework
│       ├── application/       casos de uso e portas
│       ├── adapters/          servidor MCP e persistência
│       └── infrastructure/    configuração do Spring
├── agent-runtime-python/      camada cognitiva (Python 3.12 + LangGraph)
│   ├── src/agent_runtime/
│   │   ├── workflow.py        o grafo
│   │   ├── nodes.py           o que cada passo faz
│   │   ├── contracts.py       schemas e listas fechadas
│   │   ├── prompts/           instruções do LLM
│   │   ├── retrieval/         RAG
│   │   └── main.py            cenários de ponta a ponta
│   ├── evals/                 avaliação de qualidade
│   └── docs/politicas/        documentos fictícios para o RAG
└── docs/                      material de estudo
```

---

## 8. Como rodar

Você precisa de Java 25, Python 3.12 com `uv`, Ollama e Docker (opcional, para a interface do LiteLLM).

**1. Modelos locais**
```bash
ollama pull qwen3.5:4b
ollama pull nomic-embed-text
```

**2. Core Java (testes e build)**
```bash
cd core-java && mvn clean install
```

**3. Runtime Python (testes)**
```bash
cd agent-runtime-python && uv run pytest
```

**4. Cenários de ponta a ponta**

Em um terminal, suba o core Java em uma porta livre:
```bash
java -jar core-java/target/core-java-0.0.1-SNAPSHOT.jar --server.port=8081
```

Em outro, rode os cenários:
```bash
cd agent-runtime-python
AGENT_CORE_MCP_URL=http://localhost:8081/sse uv run python -m agent_runtime.main
```

**5. Interface do LiteLLM (opcional)**
```bash
cd agent-runtime-python && docker compose up -d
# depois acesse http://localhost:4000/ui
```

---

## 9. Limitações conhecidas

Este é um projeto de estudo. Pontos que não estão prontos para produção:

- **Gateway em memória.** Os dados das contas são fixos e o bloqueio não persiste.
- **Sem canal para o analista.** A revisão humana só é retomada por código, não por uma tela ou API.
- **Avaliação com limites.** O juiz usa o mesmo modelo que gera a resposta, e ainda não há casos negativos para provar que ele reprova.
- **Lista de categorias só no Python.** O core Java ainda aceita qualquer texto como categoria se for chamado diretamente.
- **Sem ponto de entrada HTTP.** Transações entram pelo código de teste e pelos cenários, não por uma API.

Cada uma dessas limitações é uma boa pergunta de entrevista: explicar o problema e como você resolveria é tão importante quanto ter a solução.

---

## 10. Próximos passos para aprender mais

Se quiser ir além, siga esta ordem:

1. Rode os testes e leia `workflow.py` do início ao fim, seguindo as setas.
2. Mude um valor em `docs/politicas/` e veja o índice ser reconstruído.
3. Troque a categoria de um cenário por uma inválida e observe que o LLM não é chamado.
4. Leia `_merge_with_guardrail` e tente criar um caso em que o LLM tenta bloquear sozinho.
5. Leia `.claude/rules/` e compare com o código que o agente de IA gerou.
