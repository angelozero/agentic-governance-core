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