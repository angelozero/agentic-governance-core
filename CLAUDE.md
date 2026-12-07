# Agentic Governance Core

Plataforma híbrida de auditoria e compliance financeiro combinando núcleo transacional determinístico em Java e orquestração agêntica em Python.

## Arquitetura do Sistema
- `core-java/`: Java 25 + Spring Boot seguindo Clean Architecture estrita. Atua como fonte da verdade e expõe ferramentas via MCP Server.
- `agent-runtime-python/`: Python 3.12 + FastAPI + LangGraph + MLflow. Responsável por RAG avançado, grafos cognitivos, guardrails e evals.
- `specs/`: Especificações formais. Nenhuma funcionalidade deve ser implementada sem antes existir um contrato definido aqui.

## Fluxo de Trabalho Obrigatório (Spec-Driven Development)
1. Antes de gerar código, leia sempre o arquivo correspondente em `specs/`.
2. Respeite estritamente os contratos de dados (Java Records e Pydantic BaseModel).
3. Após qualquer alteração de código, execute os testes unitários do módulo afetado.

## Comandos Principais
- Java Test: `cd core-java && ./mvnw test`
- Python Test: `cd agent-runtime-python && uv run pytest`