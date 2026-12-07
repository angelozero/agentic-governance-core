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