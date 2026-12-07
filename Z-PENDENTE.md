1 - Injetar os prompts e chamadas a um LLM (via LiteLLM ou LangChain) dentro desses mesmos nós. - Aqui podemos usar meu Ollama local, tenho instalado no mac e o modelo que utilio é qwen 3.5

2 - Na nossa arquitetura de governança, o ideal é que o Java seja a única fonte da verdade para as regras transacionais rígidas, enquanto o Python/LangGraph atue como o orquestrador inteligente que consulta o Java via MCP e toma decisões baseadas no contexto recolhido. Como garantir isso ?

3 - Ajuste para produção: Antes de ir para produção, devemos trocar o MemorySaver por um checkpointer persistente, como o SqliteSaver (aproveitando o mesmo arquivo sqlite:// ou banco de dados que já usamos para o MLflow). Vamos aproveitar o mesmo arquivo sqlite

4 - Precisamos expor uma ferramenta MCP no Java (block_account) e garantir que o grafo em Python saiba invocá-la quando o veredito for BLOCK_PREVENTIVE.
vamos criar 