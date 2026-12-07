# 1. CLAUDE.md
Este arquivo orienta o Claude Code sobre a visão geral do projeto, comandos de build/teste e o fluxo de trabalho Spec-Driven.
- *Spec-Driven Development (SDD)*: metodologia de desenvolvimento de software onde a especificação (o "spec") guia todo o processo de criação, testes e evolução do sistema.
- *Especificação como Contrato*: Antes de qualquer linha de código ser escrita ou gerada, define-se claramente o escopo, as regras de negócio, os fluxos operacionais, os requisitos de segurança e os critérios de aceite
- *Plano Técnico*: A partir da especificação de alto nível, cria-se o plano técnico e a quebra de tarefas.
- *Implementação (Manual ou via IA)*: O código passa a ser um artefato gerado ou construído estritamente para atender àquela especificação.
- *Evolução Sincronizada*: Se um requisito de negócio muda, a alteração é feita primeiro na especificação e depois refletida no código — e não o contrário.
```yaml
# Agentic Governance Core

Plataforma híbrida de análise de fraude e compliance combinando núcleo transacional determinístico em Java e orquestração agêntica em Python.

## Arquitetura do Sistema
- `core-java/`: Java 27 + Spring Boot seguindo Clean Architecture estrita. Atua como fonte da verdade e expõe ferramentas via MCP Server.
- `agent-runtime-python/`: Python 3.12 + FastAPI + LangGraph + MLflow. Responsável por RAG avançado, grafos cognitivos, guardrails e evals.
- `specs/`: Especificações formais. Nenhuma funcionalidade deve ser implementada sem antes existir um contrato definido aqui.

## Fluxo de Trabalho e Economia de Tokens
1. Antes de gerar código, leia sempre o arquivo correspondente em `specs/` e `.claude/rules/`.
2. Seja direto: não gere explicações textuais longas após executar tarefas.
3. Escreva testes unitários cirúrgicos e enxutos focados apenas nas regras de negócio/Use Cases principais.

## Comandos Principais
- Java Test: `cd core-java && ./mvnw test`
- Python Test: `cd agent-runtime-python && uv run pytest`
```

---
    
# 2. Rules 
Aqui estou aplicando Harness Engineering na prática para impedir que a IA quebre a Clean Architecture no Java ou crie código desestruturado no Python.

## java-clean-arch.md
- Definição de que o pacote domain nunca pode importar anotações ou classes de frameworks (org.springframework.*, jakarta.persistence.*, com.fasterxml.jackson.*).
- Deve usar Java Records para DTOs, Value Objects e contratos de entrada/saída dos Use Cases.
- As regras de negócio devem lançar exceções de domínio explícitas. 
```shell
# Java 27 & Clean Architecture Rules (`core-java/`)

## Arquitetura e Dependências
- **Camada `domain`:** Pura. Zero imports de `org.springframework.*`, `jakarta.persistence.*` ou `com.fasterxml.jackson.*`.
- **Camada `application`:** Contém apenas Use Cases (Interactors) e interfaces de Portas (Repositories/Gateways). Orquestra o domínio sem conhecer detalhes de HTTP, banco ou MCP.
- **Camada `adapters`:** Implementa Controllers REST, servidores/adaptadores MCP e repositórios de persistência.
- **Camada `infrastructure`:** Configurações do Spring Boot, beans e injeção de dependência.

## Padrões de Código (Java 27)
- Use **Java Records** para todos os DTOs, Value Objects e contratos de entrada/saída dos Use Cases.
- Use **Sealed Interfaces** e **Pattern Matching (`switch`)** para modelar estados de decisão e resultados de domínio (ex.: `Aprovado`, `Rejeitado`, `EscalonadoHITL`).
- Prefira injeção de dependência via construtor (sem `@Autowired` em atributos).
- Valide invariantes de negócio no construtor compacto dos Records ou nas entidades de domínio, lançando exceções de domínio explícitas.

## Testes
- Todo Use Case deve ter testes unitários rápidos com JUnit 5 e mocks apenas nas portas de saída.
```

## python-agents.md
- A tipagem deve ser estrita e contratos usando Pydantic v2 (BaseModel) para o estado do LangGraph e payloads de ferramentas.
- Toda chamada de grafo e ferramenta deve ser instrumentada para rastreamento com MLflow Tracing.
- É Proíbido prompts hardcoded dentro da lógica de nós do grafo (devem ficar isolados/versionados).
```shell
# Python Agentic Runtime Rules (`agent-runtime-python/`)

## Contratos e Tipagem
- Python 3.12+ gerenciado via `uv`.
- Use **Pydantic v2 (`BaseModel`)** estrito para o estado do LangGraph (`GraphState`), schemas de ferramentas MCP e payloads de entrada/saída.
- Toda assinatura de função deve ter type hints completos.

## Orquestração (LangGraph & Loops)
- Prompts nunca devem ficar hardcoded dentro dos nós do grafo; isole-os em módulos dedicados (`prompts/`).
- Todo loop agêntico deve definir explicitamente condição de parada e `max_iterations` para evitar loops infinitos e gasto excessivo de tokens.
- Pontos de escalonamento humano devem usar `interrupt()` e checkpointers persistentes.

## RAG, Guardrails e Observabilidade
- Toda execução de grafo e chamada de ferramenta deve estar instrumentada com **MLflow Tracing** (`mlflow.langchain.autolog()` ou spans explícitos).
- Dados sensíveis (PII) devem ser mascarados na borda antes do envio ao LLM.
- Não instancie clientes pesados dentro de nós do grafo; injete via configuração.
```

# 3. Escrevendo a Spec 01
Criando o primeiro contrato formal em `specs/01-domain-and-mcp-contracts.md`, metodologia de desenvolvimento de software ( spec - especificação )
```shell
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
```

# 4. Java
- *OBS.: A crição foi feita manualmente para economizar tokens*

## Criando o projeto
Download do projeto e criação de estrutura de pastas seguindo Clean Arch.
```shell
curl https://start.spring.io/starter.zip \
  -d type=maven-project \
  -d language=java \
  -d javaVersion=25 \
  -d baseDir=core-java \
  -d groupId=com.angelozero \
  -d artifactId=core-java \
  -d packageName=com.angelozero.governance \
  -d dependencies=web,validation,lombok \
  -o core-java.zip && unzip core-java.zip && rm core-java.zip
```

## Criando a estrutura de pastas
```shell
mkdir -p core-java/src/main/java/com/angelozero/governance/{domain,application,adapters,infrastructure}
mkdir -p core-java/src/main/java/com/angelozero/governance/domain/{model,exception}
mkdir -p core-java/src/main/java/com/angelozero/governance/application/{usecase,port}
mkdir -p core-java/src/main/java/com/angelozero/governance/adapters/{in,out}
mkdir -p core-java/src/test/java/com/angelozero/governance/domain
```

## Camdas de Classes 
Camadas des classes para atender as especificações determinadas em `.claude/rules/java-clean-arch.md`.

- `domain/model/TransactionRequest.java` (Record com Compact Constructor): Valida no próprio construtor se amount > 0 e se os IDs não são nulos/vazios.
- `domain/model/AccountStatus.java` (Enum): ACTIVE, BLOCKED, UNDER_INVESTIGATION.
- `domain/model/FraudDecision.java` (Sealed Interface + Records): Modelagem moderna para representar o resultado da análise sem estados inválidos:
    - `Allowed(double riskScore, String rationale)`
    - `PreventivelyBlocked(double riskScore, String rationale, String blockCode)`
    - `EscalatedToHuman(double riskScore, String rationale, String priority)`
- `domain/exception/DomainException.java`: Exceção base para violações de regra de negócio (ex.: tentar bloquear uma conta já bloqueada).

## Executando o primeiro comando no Claude
```shell
Leia @specs/01-domain-and-mcp-contracts.md e @.claude/rules/java-clean-arch.md.
1. Crie os Use Cases na camada `application/usecase/` para processar a avaliação de fraude (orquestrando o domínio).
2. Crie os adaptadores MCP na camada `adapters/` utilizando o Spring AI MCP Server para expor as ferramentas: `get_account_history`, `get_account_status` e `execute_preventive_block`.
3. Crie um teste unitário focado (JUnit 5 + Mockito) para o Use Case principal.
Não escreva explicações, não tente caminhos alternativos e não use outros comandos de build. Ao terminar, execute exatamente `cd core-java && mvn clean install` para validar tudo.
```

## Resolvendo conflitos no projeto
**Problemas de compilação**: Tive problemas de compilação ao utilizar o Java 27, pois a versão ainda não possui suporte completo e gerava conflitos entre o Maven e o compilador do IntelliJ. Alterei o projeto e o ambiente para o Java 25 (que já é uma versão LTS consolidada) e sincronizei as dependências. Tudo funcionando perfeitamente.
- Informações de log com sucesso
    - **Registered tools: 3**: O Spring AI reconheceu e registrou perfeitamente as 3 ferramentas MCP (get_account_history, get_account_status e execute_preventive_block) que o Claude gerou na classe AccountMcpTools.
    - **Tomcat**: Está rodando na porta 8080 sem erros críticos de inicialização.

**Expondo porta `MCP`**
- O Spring AI define os defaults no próprio starter (verifiquei no metadata do 
```properties
spring-ai-autoconfigure-mcp-server-common 2.0.0-M4):
spring.ai.mcp.server.sse-endpoint = /sse
spring.ai.mcp.server.sse-message-endpoint = /mcp/message
spring.ai.mcp.server.streamable-http.mcp-endpoint = /mcp (propriedade existe, mas o transporte Streamable não estava ativo, por isso o /mcp deu 404)
```

Se quiser mudar /sse você deve deixar a rota explícita no projeto adicionando no application.properties:
```properties
spring.ai.mcp.server.sse-endpoint=/sse
spring.ai.mcp.server.sse-message-endpoint=/mcp/message
```

## Testando a comunicação
- Comando para teste
```shell
angelo ~/Projects/POC/agentic-governance-core/agent-runtime-python [main] $ uv run python -c "
import asyncio
from agent_runtime.mcp_client import CoreMcpClient

async def test():
    client = CoreMcpClient()
    # Tenta invocar a análise ou a tool que aciona o Use Case
    result = await client.get_account_history('acc-test-123')
    print('Histórico:', result)

asyncio.run(test())
"
```
- Trecho invocado 
```java
public class AccountMcpTools {

    // some code here ...

    @Tool(name = "get_account_history", description = "Retorna o histórico recente de transações da conta")
    public List<AccountTransaction> getAccountHistory(
            @ToolParam(description = "Identificador da conta") String accountId) {
        return accountGateway.getAccountHistory(accountId);
    }
```
- Resposta da aplicação JAVA
```shell
Resposta do Core Java: Histórico: []
2026/12/06 01:06:30 INFO mlflow.tracing.export.async_export_queue: Flushing the async trace logging queue before program exit. This may take a while...
```

# 5. Python

## MLFlow
- Para `MLFlow`: Estou usando um banco leve em SQLite (`mlflow.db`) local, acionado direto pelo comando `uv run mlflow ui`.
- A classe responsável pela configuração esta em `agent-runtime-python/src/agent_runtime/config.py`
```python
class RuntimeSettings(BaseSettings):
    """Configuração injetada por variáveis de ambiente (prefixo AGENT_)."""

    model_config = SettingsConfigDict(env_prefix="AGENT_", env_file=".env", extra="ignore")

    core_mcp_url: str = Field(
        default="http://localhost:8080/sse",
        description="Endpoint SSE do MCP Server exposto pelo core-java.",
    )
    mcp_timeout_seconds: float = Field(default=10.0, gt=0)
    mlflow_tracking_uri: str = Field(default="sqlite:///mlflow.db")
    mlflow_experiment_name: str = Field(default="agentic-governance-core")
```
## LangGraph
Aqui vou transformar minha aplicação em um estado de grafo ( `GraphState` ) com 4 pontos importantes.
1. Dados de entrada 
2. Histórico e Status da conta obtido no Java
3. Raciocínio intermediário da LLM
4. Veredito final (`ALLOW`, `BLOCK_PREVENTIVE`, ou `ESCALATE_HITL`)

Os nós de decisão e ação serão baseados em:
1. Nó de Análise: Análisa a transação e decide qual `tool` MCP chamar primeiro.
2. Nó de Execução: De forma assíncrona interage com o servidor Java via MCP
3. Nó de Reflexão: Avalia se os dados obtidos são suficientes ou se é necessário consultar mais dados.

## Edges & Loop
O LangGraph permite que o agente possa consultar uma ferramenta, refletir, e se precisar de mais dados, consultar outras ferramentas antes de finalizar. Para ter um controle definimos um limite de iterações para isso ( `max_iteractions` )

- Prompt para Claude criar a estrutura de estado de grafo ( `LangGraph` )
```shell
Leia @specs/01-domain-and-mcp-contracts.md e @.claude/rules/python-agents.md.
1. Crie a modelagem do estado do grafo (`GraphState`) usando Pydantic em `agent-runtime-python/src/agent_runtime/graph_state.py`.
2. Implemente os nós do LangGraph em `agent-runtime-python/src/agent_runtime/nodes.py`: nó de análise inicial, nó de execução de ferramentas MCP (usando o CoreMcpClient) e nó de reflexão/veredito final.
3. Monte e compile o StateGraph em `agent-runtime-python/src/agent_runtime/workflow.py`, garantindo controle de loop e instrumentação com MLflow Tracing.
4. Crie um teste de integração básico em `agent-runtime-python/tests/` para validar o fluxo do grafo.
Não escreva explicações longas. Ao terminar, execute `cd agent-runtime-python && uv run pytest` para validar tudo.
```

## Fluxo do grafo 
- Nos arquivo `agent-runtime-python/src/agent_runtime/graph_state.py` crio a estrutura base (`BaseModel`) 
```python
class GraphState(BaseModel):
    """Estado do grafo de avaliação de fraude.

    `max_iterations` limita os ciclos de coleta de dados via MCP (controle explícito de loop).
    """

    model_config = ConfigDict(validate_assignment=True, extra="forbid")

    request: TransactionRequest
    account_status: AccountStatus | None = None
    history: list[AccountTransaction] = Field(default_factory=list)
    iteration: int = Field(default=0, ge=0)
    max_iterations: int = Field(default=3, ge=1)
    needs_more_data: bool = False
    verdict: FraudAssessmentResult | None = None
    human_decision: str | None = None
    audit_log: list[str] = Field(default_factory=list)
```

- No arquivo `agent-runtime-python/src/agent_runtime/nodes.py` crio a estrutura de nós.
```python
@mlflow.trace(name="node.analyze", span_type="CHAIN")
async def analyze_transaction(state: GraphState, config: RunnableConfig) -> dict[str, Any]:
    """Análise inicial: registra a transação e indica que os dados da conta devem ser coletados."""
#...

@mlflow.trace(name="node.execute_mcp_tools", span_type="TOOL")
async def execute_mcp_tools(state: GraphState, config: RunnableConfig) -> dict[str, Any]:
    """Executa as tools MCP do core-java. Falhas são registradas para o nó de reflexão decidir."""

#...

@mlflow.trace(name="node.reflect_verdict", span_type="CHAIN")
async def reflect_verdict(state: GraphState, config: RunnableConfig) -> dict[str, Any]:
    """Reflexão: pede nova coleta enquanto houver dado faltante e orçamento, senão emite o veredito final.

    Com `configurable.chat_model`, o LLM local revisa o parecer determinístico. Ele só pode
    elevar a severidade: as regras determinísticas são o piso de governança.
    """

# ...

@mlflow.trace(name="node.human_review", span_type="CHAIN")
async def human_review(state: GraphState, config: RunnableConfig) -> dict[str, Any]:
```

- No arquivo `agent-runtime-python/src/agent_runtime/workflow.py` crio o ciclo de vida do grafo.
```python
def build_graph(checkpointer: BaseCheckpointSaver | None = None) -> Any:
    """Monta e compila o StateGraph de avaliação de fraude.

    Ciclo: analyze -> execute_mcp_tools -> reflect_verdict -> (execute_mcp_tools | human_review | END).
    O ciclo é limitado por `GraphState.max_iterations` e por `recursion_limit` na execução.
    """
    graph = StateGraph(GraphState)
    graph.add_node("analyze", analyze_transaction)
    graph.add_node("execute_mcp_tools", execute_mcp_tools)
    graph.add_node("reflect_verdict", reflect_verdict)
    graph.add_node("human_review", human_review)

    graph.add_edge(START, "analyze")
    graph.add_edge("analyze", "execute_mcp_tools")
    graph.add_edge("execute_mcp_tools", "reflect_verdict")
    graph.add_conditional_edges(
        "reflect_verdict",
        route_after_reflection,
        {"execute_mcp_tools": "execute_mcp_tools", "human_review": "human_review", END: END},
    )
    graph.add_edge("human_review", END)

    return graph.compile(checkpointer=checkpointer or MemorySaver())
```

# 6. LLM
## Integrando com a LLM do Ollama
- No arquivo `agent-runtime-python/src/agent_runtime/config.py` foi adicionado o seguinte trecho
```python
model_name: str = Field(
        default="ollama/qwen3.5:4b",
        validation_alias=AliasChoices("MODEL_NAME", "AGENT_MODEL_NAME"),
        description="Modelo local no formato `ollama/<nome>:<tag>`.",
)

ollama_api_base: str = Field(
        default="http://localhost:11434",
        validation_alias=AliasChoices("OLLAMA_API_BASE", "AGENT_OLLAMA_API_BASE"),
        description="URL base do servidor Ollama local.",
)
```
- No arquivo `agentic-governance-core/agent-runtime-python/src/agent_runtime/llm.py` a conexão. O método `create_chat_model(settings)` cria o ChatOllama a partir do config.py. Ele é injetado no evaluate_transaction pelo parâmetro chat_model.
```python
def create_chat_model(settings: RuntimeSettings) -> BaseChatModel:
    """Cria o modelo local via Ollama. Deve ser chamado uma vez e injetado no grafo."""
    model = settings.model_name.removeprefix("ollama/")
    return ChatOllama(model=model, base_url=settings.ollama_api_base, temperature=0)
```

- `contracts.py`: novo LlmReview, o schema da saída do modelo.
```python

class LlmReview(BaseModel):
    """Saída estruturada esperada do LLM na etapa de reflexão."""

    model_config = ConfigDict(frozen=True)

    action: FraudAction
    risk_score: float = Field(ge=0.0, le=1.0)
    rationale: str = Field(min_length=1, max_length=500)
```

- Pontos importantes com a nova adição da LLM
    1. nodes.py: reflect_verdict pega o chat_model de configurable. Se ele existir, o LLM revisa o parecer determinístico. Sem modelo, o comportamento é o de antes.
    2. Guarda de governança: o LLM só pode elevar a severidade (ALLOW < ESCALATE_HITL < BLOCK_PREVENTIVE) e o risco final é o maior entre os dois. Assim, conta bloqueada continua bloqueada mesmo se o modelo disser ALLOW.
    3. Falha do LLM: se o modelo estiver fora do ar, o grafo segue com o veredito determinístico e registra a falha no audit_log.
    4.  prompts/reflection.py: prompt isolado, conforme a regra do projeto. O ID da conta vai mascarado (masking.py) antes de chegar ao modelo. As mensagens passaram para o formato de dicionário {"role", "content"} que o LiteLLM espera.
        - `reflection.py`
            ```python
            REFLECTION_SYSTEM_PROMPT = (
                "Você é um analista de fraude financeira. Avalie a transação com base nas evidências fornecidas "
                "e responda apenas com o objeto estruturado solicitado. Ações possíveis: ALLOW, BLOCK_PREVENTIVE, "
                "ESCALATE_HITL. Na dúvida, prefira ESCALATE_HITL. O risk_score vai de 0.0 a 1.0."
            )
            ```
        - `masking.py`
            ```python
            def mask_identifier(value: str, visible: int = 3) -> str:
            """Mascara identificadores sensíveis na borda, antes do envio ao LLM."""
            if len(value) <= visible:
                return "*" * len(value)
            return "*" * (len(value) - visible) + value[-visible:]
            ```
## Conexão com o Litellm
- arquivo `agent-runtime-python/src/agent_runtime/llm.py`
```python
class LlmReviewer:
    """Revisor de reflexão via LiteLLM apontando para o Ollama local."""

    def __init__(self, settings: RuntimeSettings) -> None:
        self._model = settings.model_name
        self._api_base = settings.ollama_api_base

    async def review(self, messages: list[dict[str, str]]) -> LlmReview:
        response = await litellm.acompletion(
            model=self._model,
            api_base=self._api_base,
            messages=messages,
            response_format=LlmReview,
            temperature=0,
        )
        return LlmReview.model_validate_json(response.choices[0].message.content)
```

## Acessando a interface do LiteLLM
Para abrir a interface:

```shell
cd agent-runtime-python
docker compose up -d
```

Depois acesse `http://localhost:4000/ui` e faça login com a chave LITELLM_MASTER_KEY. Ela já está no seu .env

- postgres: o banco que o LiteLLM usa para login e chaves. Os dados ficam no volume litellm-db.
- litellm: o proxy com a UI, na porta 4000. Ele lê o modelo e a chave mestra de litellm/config.yaml e do .env, e recebe a DATABASE_URL apontando para o serviço postgres.

## Alterando `MemorySaver` pelo `SqliteSaver`
O que foi feito
- workflow.py: MemorySaver foi removido. build_graph(checkpointer) agora exige um checkpointer. Adicionei open_sqlite_checkpointer(db_path), que abre a conexão com aiosqlite, cria as tabelas e entrega o saver.
- config.py: novo campo checkpoint_db_path, com padrão mlflow.db.

Para usar em uma execução real:
```python
async with open_sqlite_checkpointer(get_settings().checkpoint_db_path) as saver:
    graph = build_graph(saver)
    await evaluate_transaction(graph, request, mcp_client, thread_id=...)
```

**!!!Um risco importante!!!**: MLflow e LangGraph escrevendo no mesmo SQLite podem gerar database is locked sob carga concorrente. Se aparecer o erro, a solução é ativar WAL no arquivo ou separar os dois bancos.

# 7. Fechando as pontas
1. Checkpointer Assíncrono com SQLite (AsyncSqliteSaver): O `workflow.py` agora utiliza o mesmo banco de dados do MLflow (mlflow.db) gerencia os estados e checkpoints do LangGraph de forma assíncrona, garantindo resiliência total. Se o processo Python cair enquanto houver uma pendência de revisão humana (human_review), o estado não é perdido.   

2. Nó de Bloqueio Preventivo (`execute_preventive_block`): Quando o veredito aponta para BLOCK_PREVENTIVE, o grafo desvia para esse nó específico, aciona o CoreMcpClient para chamar a ferramenta de escrita no Java, e valida o sucesso. Se ocorrer uma falha na chamada MCP, o erro é capturado e direcionado com segurança para a revisão humana (`human_review`) em vez de falhar silenciosamente.   

3. Guardrail de Governança Estrito: A sua decisão em relação ao LLM é o grande destaque de segurança da arquitetura: o LLM local (`qwen3.5:4b`) atua como revisor analítico, mas nunca tem autonomia isolada para disparar um bloqueio automático. Se o modelo sugerir um bloqueio sem o respaldo de uma regra determinística sólida, o sistema força um escalonamento (ESCALATE_HITL). Isso evita falsos positivos catastróficos em produção.  