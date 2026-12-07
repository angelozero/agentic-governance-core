## 1. CLAUDE.md: orientação do agente
*Palavras-chave: harness, contexto persistente, economia de tokens, Spec-Driven Development*

O `CLAUDE.md` é lido pelo Claude Code no início de cada sessão. Ele diz o que o agente precisa saber sobre o projeto sem precisar perguntar.

- **Spec-Driven Development (SDD)**: a especificação guia criação, testes e evolução do sistema.
- **Especificação como contrato**: escopo, regras de negócio, fluxos, requisitos de segurança e critérios de aceite são definidos antes do código.
- **Plano técnico**: a partir da spec, quebra-se o trabalho em tarefas.
- **Evolução sincronizada**: se o requisito muda, muda primeiro a spec e depois o código.
- **Economia de tokens**: respostas diretas, testes enxutos e foco nas regras de negócio.

Comandos registrados no `CLAUDE.md`:
- Java: `cd core-java && ./mvnw test`
- Python: `cd agent-runtime-python && uv run pytest`

---

## 2. Rules: harness aplicado ao código
*Palavras-chave: harness engineering, rules, Clean Architecture, guardrails de código*

As rules em `.claude/rules/` impedem que a IA quebre a arquitetura ao gerar código.

### `java-clean-arch.md`
- Camada `domain` pura: sem `org.springframework.*`, `jakarta.persistence.*` ou `com.fasterxml.jackson.*`.
- DTOs, Value Objects e contratos de Use Case como Java Records.
- Invariantes validados no construtor compacto, com exceções de domínio explícitas.

### `python-agents.md`
- Pydantic v2 para o estado do LangGraph e os payloads.
- Type hints completos.
- Prompts isolados em `prompts/`, nunca dentro dos nós.
- Todo ciclo com condição de parada e `max_iterations`.
- Escalonamento humano com `interrupt()` e checkpointer persistente.
- Tracing com MLflow em grafos e chamadas de tool.
- PII mascarada antes do LLM.

---

## 3. Spec 01: contratos do domínio
*Palavras-chave: contrato, contratos MCP, Pydantic, Java Records*

`specs/01-domain-and-mcp-contracts.md` define:
- `TransactionRequest`: transactionId, accountId, amount, merchantCategory, deviceFingerprint.
- `FraudAssessmentResult`: action (`ALLOW`, `BLOCK_PREVENTIVE`, `ESCALATE_HITL`), riskScore (0.0 a 1.0), rationale.
- Tools MCP: `get_account_history`, `get_account_status`, `execute_preventive_block`.

Depois, a spec ganhou a tool `evaluate_transaction_fraud`, que expõe a regra determinística do Use Case Java.

---

## 4. Java: core determinístico
*Palavras-chave: Clean Architecture, Use Case, porta e adaptador, MCP Server, Spring AI, fonte da verdade*

### Criação do projeto
- Estrutura criada com `domain`, `application`, `adapters` e `infrastructure`.
- Primeiro comando ao Claude com a spec e as rules como entrada. O resultado foi o Use Case, os adaptadores MCP e o teste com JUnit 5 e Mockito.

### Problemas de compilação
- O Java 27 causava conflito entre o Maven e o compilador do IntelliJ. O projeto foi para **Java 25 (LTS)**.
- Log de sucesso: `Registered tools: 3` e Tomcat na porta 8080.

### Exposição do MCP
- O Spring AI usa `/sse` e `/mcp/message` por padrão. `/mcp` (Streamable HTTP) não estava ativo e retornou 404.
- A rota pode ser fixada no `application.properties` com `spring.ai.mcp.server.sse-endpoint`.

### Evolução recente do core
- A tool `evaluate_transaction_fraud` passou a chamar o `EvaluateTransactionFraudUseCase`. Antes, o Use Case existia como bean, mas o fluxo de decisão não passava por ele.
- O gateway em memória foi semeado com cenários fixos por ID (`acc-001` a `acc-006`), cobrindo cada status e cada tipo de histórico.
- Testes do core: 10 passando no `mvn clean install`.

---

## 5. Python: estado e grafo
*Palavras-chave: LangGraph, StateGraph, estado, nós, edges, loop, max_iterations, MLflow Tracing*

### Estado do grafo (`GraphState`)
- Entrada, status e histórico vindos do Java, iteração atual e limite, veredito, decisão humana e log de auditoria.
- Depois, o estado ganhou `policy_excerpts`, para que a avaliação use exatamente os trechos que o LLM recebeu.

### Nós e arestas
- `analyze` → `execute_mcp_tools` → `reflect_verdict` → (volta para coleta | `human_review` | `execute_preventive_block` | END).
- O ciclo de coleta é limitado por `max_iterations = 3`. A execução também tem `recursion_limit = 25`.

### Entrada validada antes de tudo
- `validate_input` é o primeiro nó. Categoria fora da lista fechada (`MERCHANT_CATEGORIES`) vai direto para revisão humana, sem tools e sem LLM.

### Checkpointer
- Começou com `MemorySaver` e agora usa `AsyncSqliteSaver` sobre o `mlflow.db`. O estado de uma pausa humana sobrevive a um reinício do processo.
- Atenção: MLflow e LangGraph escrevendo no mesmo SQLite podem gerar `database is locked` sob concorrência. A solução prevista é WAL ou bancos separados.

---

## 6. LLM local: Ollama, LiteLLM e saída estruturada
*Palavras-chave: modelo de linguagem, Ollama, LiteLLM, saída estruturada, prompt engineering, context engineering, PII*

### Configuração
- `config.py` lê `MODEL_NAME` e `OLLAMA_API_BASE` do `.env`.
- Modelo padrão: `ollama/qwen3.5:4b`.

### Conexão
- `LlmReviewer.review()` chama `litellm.acompletion` com `response_format=LlmReview`. A resposta é validada por Pydantic.
- A versão anterior usava `ChatOllama` via `with_structured_output`. Foi substituída pelo LiteLLM para manter uma única biblioteca de chamada.

### Prompt e contexto
- `prompts/reflection.py` define as instruções (prompt engineering).
- O contexto montado no nó de reflexão inclui os trechos do RAG, o parecer determinístico e o ID da conta mascarado (context engineering).
- `masking.py` mantém só os últimos 3 caracteres do ID antes de qualquer envio ao modelo.

### Guardrail de governança
- O LLM só pode **elevar** a severidade: `ALLOW < ESCALATE_HITL < BLOCK_PREVENTIVE`.
- O LLM sozinho nunca dispara `BLOCK_PREVENTIVE`. Vira `ESCALATE_HITL`.
- Se o LLM falhar, o veredito fica com a regra do core e o registro vai para o `audit_log`.

### Proxy LiteLLM (Docker)
- `docker compose up -d` sobe o Postgres e o proxy LiteLLM (porta 4000, com UI em `/ui`).
- O runtime **não** passa pelo proxy: ele chama o LiteLLM como biblioteca. Por isso, guardrails configurados no proxy não se aplicam hoje.

---

## 7. RAG de políticas
*Palavras-chave: RAG, embeddings, chunking, recuperação por similaridade, ChromaDB, índice persistente*

- Documentos fictícios em `docs/politicas/` (4 arquivos, divididos por seção `## `).
- Embeddings com `nomic-embed-text` via LiteLLM/Ollama, 768 dimensões.
- Índice no ChromaDB (`chroma_db/`, cosseno), com top-3 por consulta.
- **Índice persistente**: um hash dos documentos decide se o índice é reaproveitado ou reconstruído.
- **Sem documentos ou com falha de embedding**: o runtime segue sem RAG e registra um aviso. A revisão continua, sem trechos.
- Limitação conhecida: técnicas avançadas de recuperação (reranking, busca híbrida, filtros por metadado) não foram implementadas.

---

## 8. Human-in-the-loop (HITL)
*Palavras-chave: interrupt, checkpointer, retomada, escalonamento, Command(resume)*

- `human_review` pausa com `interrupt()` em três casos: `ESCALATE_HITL`, falha no bloqueio e categoria rejeitada.
- O estado fica no checkpointer, e a retomada é feita com `Command(resume=decisão)` no mesmo `thread_id`.
- Pendente: o canal pelo qual o analista decide (tela ou API), o prazo de resposta e a fila de responsáveis.

---

## 9. Segurança: injeção e entrada validada
*Palavras-chave: prompt injection, validação de entrada, lista fechada, defesa em profundidade*

- `merchantCategory` é texto livre. Sem validação, ele chegava ao prompt do LLM.
- Solução: lista fechada (`MERCHANT_CATEGORIES`) validada **antes** de tools e LLM.
- Prova em teste: um espião conta as chamadas e garante zero invocações ao LLM e às tools para um texto malicioso. A transação termina em revisão humana.
- Limitação: o Java ainda aceita qualquer categoria se chamado diretamente. A lista precisa ir também para o `TransactionRequest` do core.

---

## 10. Evals e LLM as judge
*Palavras-chave: MLflow evaluate, faithfulness, LLM as judge, viés de autojulgamento, controle negativo*

- `evals/faithfulness_eval.py` roda 6 casos pelo grafo real (core-java, RAG e LLM).
- O scorer usa o mesmo modelo como juiz, via LiteLLM com `think=False`. Sem esse parâmetro, cada chamada passava de 300 s.
- O juiz recebe o contexto que o LLM de fato viu (`policy_excerpts` do estado).
- Limitações: mesmo modelo gera e julga, e ainda não há casos negativos para provar que o juiz reprova algo.

---

## 11. Orquestração completa e cenários
*Palavras-chave: ponto de entrada, cenários de ponta a ponta, falha controlada, resiliência*

`main.py` executa cinco cenários contra o core-java real, cada um com `try` próprio:

| Cenário | Resultado esperado |
|---|---|
| Sucesso (`acc-001`) | ALLOW |
| Escalonamento (`acc-002`) | pausa para revisão humana |
| Conta bloqueada (`acc-004`) | BLOCK_PREVENTIVE com bloqueio via MCP |
| Core indisponível | pausa para revisão humana, sem quebra |
| Injeção na categoria | rejeitada antes do LLM, pausa para revisão humana |

- Falhas de transporte viram `McpToolError` e nunca derrubam o grafo.

---

## 12. Skill: procedimento sob demanda
*Palavras-chave: skill, progressive disclosure, procedimento reutilizável, SKILL.md*

**O que é:** um pacote de instruções que o agente carrega quando a tarefa pede. A descrição fica sempre disponível; o conteúdo completo só entra no contexto quando a skill é acionada.

**Arquivo:** `.claude/skills/rodar-cenarios/SKILL.md`
- Descreve pré-requisitos, passos para subir o core-java na porta 8081, como rodar o relatório e como interpretar cada resultado.
- A instrução "não faça" evita rodar contra a instância do IntelliJ na 8080, que pode ter estado diferente.

**Por que aqui:** o procedimento de cenários é longo e só é necessário quando alguém pede para testar o fluxo. Carregá-lo sempre gastaria contexto à toa.

---

## 13. Hook: automação determinística
*Palavras-chave: hook, PostToolUse, evento, matcher, determinístico vs. probabilístico*

**O que é:** um comando que o próprio Claude Code executa em um evento, sem depender de o modelo lembrar.

**Configuração:** `.claude/settings.json`, evento `PostToolUse` com matcher `Edit|Write|MultiEdit`.

**Script:** `.claude/hooks/pytest-on-python-edit.sh`
- Lê o JSON do evento da entrada padrão e pega o `file_path`.
- Se o arquivo for um `.py` do runtime Python, roda `uv run pytest -q`.
- Devolve ao agente a linha de resultado (`35 passed` ou o erro). Não bloqueia a edição (`exit 0`).

**Trade-off:** cada edição em Python dispara a suíte inteira (cerca de 25 s). Para um projeto maior, o hook poderia rodar só os testes do módulo editado.

**Por que um hook e não uma instrução no CLAUDE.md:** a regra "rode os testes depois de editar" é garantida pelo harness. Uma instrução depende de o modelo seguir.

---

## 14. Subagent: contexto isolado e permissões restritas
*Palavras-chave: subagent, agente especializado, isolamento de contexto, least privilege, ferramentas restritas*

**O que é:** um agente com prompt próprio, contexto separado e conjunto de ferramentas limitado.

**Arquivo:** `.claude/agents/revisor-governanca.md`
- Ferramentas: `Read`, `Grep` e `Glob`. Não edita arquivos.
- Checklist fixo: piso determinístico, bloqueio automático, validação antes do LLM, PII, loops, falhas, prompts fora dos nós e camada `domain` do Java.
- Responde com `arquivo:linha`, a regra violada e o impacto.

**Diferença para a skill:** a skill entra no contexto principal. O subagent roda em contexto separado e devolve só o resultado, sem poluir a conversa.

---

## 15. Plugins: pacotes de peças
*Palavras-chave: plugin, marketplace, empacotamento, reuso, MCP, skills, hooks, agents*

**O que é:** um pacote que reúne skills, hooks, subagents, comandos e servidores MCP, instalável de uma vez.

**Exemplos reais usados neste projeto:**
- **superpowers**: skills de processo, como brainstorming, TDD, plano de escrita e verificação antes de concluir.
- **postman**: servidor MCP com ferramentas de API e um hook de `SessionStart`.

**Onde se conecta:** um plugin não cria comportamento novo. Ele distribui peças que já existem: skills (procedimento), hooks (automação), agents (contexto isolado) e MCP (acesso a ferramentas externas).

---

## Pendências
- Canal de decisão do analista no HITL.
- Lista fechada também no `TransactionRequest` do Java.
- Persistência do bloqueio no banco relacional (hoje o gateway é em memória).
- Ponto de entrada da API para receber transações de fora.
- Evals de regressão de rotas e casos negativos para o juiz.
- Separar MLflow e LangGraph em bancos distintos, ou ativar WAL.
