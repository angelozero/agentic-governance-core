Preciso criar uma POC com os seguintes tópicos

Básico:
	Entendimento sobre modelos LLM, Chatbot e agentes.
	Uso básico de Claude Code
	Uso de tools
	Uso de RAGs
	Uso de MCPs


Intermediário:
	Entendimento sobre Prompt Engineering, Context Engineering e Harness Engineering
	Spec driven development
	Entendimento sobre Harness completo, no uso e construção (memory e rules, skills, hooks, agents/subagents, tools, mcps, plugins)
	RAG: Técnicas avançadas de segmentação de dados e recuperação
	Técnicas de garantia de segurança e qualidade (Evals, LLM as a judge, guardrails)

Avançado:
	Entendimento sobre Loop Engineering e Graph Engineering
	Domínio sobre padrões de agentic loops
	Uso avançado de agentes: dynamic workflows, loop, goal
	Definição de estratégias de escalonamento para humano (human in the loop - HITL)

Além de python pensei em adicionar Java para complementar com clean arq

===

[ INÍCIO: Definição da POC ]
             │
             ▼
╔══════════════════════════════════════════════════════════════╗
║ FASE 1: HARNESS, SPEC-DRIVEN DEV & CORE JAVA (CLEAN ARCH)    ║
╚══════════════════════════════════════════════════════════════╝
             │
             ▼
[ 1. Configurar Harness (CLAUDE.md, .claude/rules, Hooks) ]
             │
             ▼
[ 2. Escrever Specs & Contratos (SPEC.md, OpenAPI, Schemas) ]
             │
             ▼
     ◇ Spec Validada? ──(Não)──► [ Ajustar Contratos ]
             │ (Sim)
             ▼
[ 3. Implementar Core Java (Domain ➔ Use Cases ➔ Adapters) ]
             │
             ▼
[ 4. Expor Tools via MCP Server + Rodar Hooks de Teste ]
             │
             ▼
╔══════════════════════════════════════════════════════════════╗
║ FASE 2: RAG AVANÇADO & RUNTIME PYTHON BASE                   ║
╚══════════════════════════════════════════════════════════════╝
             │
             ▼
[ 5. Ingestão de Dados (Semantic Chunking + Parent-Child) ]
             │
             ▼
[ 6. Pipeline de Recuperação (Hybrid Search BM25/Vector + Rerank) ]
             │
             ▼
[ 7. Conectar Agente Python ao MCP Server Java (Tools + Context) ]
             │
             ▼
╔══════════════════════════════════════════════════════════════╗
║ FASE 3: GRAPH ENGINEERING, AGENT LOOPS & HITL                ║
╚══════════════════════════════════════════════════════════════╝
             │
             ▼
[ 8. Modelar StateGraph (Fast-Path vs. Subgrafos Paralelos) ]
             │
             ▼
[ 9. Executar Agentic Loop (Plan ➔ Act ➔ Observe) ]
             │
             ▼
[ 10. Nó de Reflection / Crítica do Parecer ]
             │
             ├──► ◇ Atingiu Goal ou Max Iterations? ──(Não)──► [ Refinar Plano (Loop) ]
             │ (Sim)
             ▼
     ◇ Gatilho HITL Ativado? (Risco Alto / Baixa Confiança)
       ├──(Sim)──► [ Checkpoint: Suspender Grafo ] ──► [ Revisão Humana ] ──┐
       │                                                                    │
       └──(Não)─────────────────────────────────────────────────────────────┤
                                                                            ▼
╔══════════════════════════════════════════════════════════════╗
║ FASE 4: GUARDRAILS, OBSERVABILIDADE & LLM-AS-A-JUDGE         ║
╚══════════════════════════════════════════════════════════════╝
             │
             ▼
[ 11. Aplicar Guardrails de Borda (PII Masking + Anti-Injection) ]
             │
             ▼
[ 12. Executar Pipeline de Evals (Golden Set + LLM-as-a-Judge) ]
             │
             ▼
     ◇ Métricas Aprovadas? (Faithfulness & Tool Accuracy)
       ├──(Não)──► [ Ajustar Prompts, Chunks ou Rules do Harness ] ──► (Volta p/ Fase 2/3)
       │ (Sim)
       ▼
[ 13. Persistir Decisão Final no Core Java (Audit Log) ]
             │
             ▼
   [ FIM: POC Concluída ]