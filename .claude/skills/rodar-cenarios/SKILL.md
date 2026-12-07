---
name: rodar-cenarios
description: Roda os cenários de ponta a ponta do runtime Python contra o core-java (sucesso, escalonamento, bloqueio, core indisponível e injeção). Use quando pedirem para testar o fluxo completo, validar o grafo ou reproduzir um cenário.
---

# Rodar cenários de ponta a ponta

Use esta skill para executar o fluxo real: grafo LangGraph → core-java via MCP → LLM local → revisão humana quando necessário.

## Pré-requisitos
- Java 25 instalado e o build do core-java gerado (`core-java/target/core-java-0.0.1-SNAPSHOT.jar`). Se não existir, rode `cd core-java && mvn clean install`.
- Ollama no ar em `http://localhost:11434` com `qwen3.5:4b` e `nomic-embed-text`.

## Passos
1. Suba o core-java em outra porta para não conflitar com instâncias existentes:
   `java -jar core-java/target/core-java-0.0.1-SNAPSHOT.jar --server.port=8081`
2. Aguarde o log `Started CoreJavaApplication`.
3. Rode o relatório:
   `cd agent-runtime-python && AGENT_CORE_MCP_URL=http://localhost:8081/sse uv run python -m agent_runtime.main`
4. Encerre o core-java ao final.

## Como interpretar o relatório
- `ALLOW`: caminho feliz, sem revisão humana.
- `PAUSADO para revisão humana (interrupt)`: escalonamento esperado. O estado fica no checkpointer (`mlflow.db`).
- `BLOCK_PREVENTIVE` com `bloqueio=...`: conta bloqueada e bloqueio executado via MCP.
- `PAUSADO ... categoria rejeitada antes do LLM`: a categoria foi bloqueada pela lista fechada, e o LLM nunca recebeu a entrada.
- `ERRO INESPERADO`: falha que precisa investigação. Não deve aparecer em nenhum cenário.

## Não faça
- Não rode os cenários contra a instância do IntelliJ na porta 8080 sem avisar: ela pode ter estado diferente.
- Não resuma o relatório com interpretações próprias. Reporte o resultado como saiu.
