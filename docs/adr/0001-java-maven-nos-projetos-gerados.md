# ADR 0001 — Java 21 e Maven como stack dos projetos gerados

- **Estado:** aceite
- **Data:** 2026-11-24

## Contexto

A harness tem de criar projetos e automatizar build, dependências, testes e validação de
qualidade. Para isso precisa de uma linguagem e de um sistema de build concretos: cada
ferramenta de qualidade depende da linguagem.

## Decisão

Os projetos gerados pela harness são **Java 21** geridos com **Maven 3.9**, com:

- **JUnit 5** para testes unitários;
- **JaCoCo** para cobertura de testes;
- **Checkstyle** com regras próprias (`checkstyle.xml`) para estilo;
- **PMD** (regras `quickstart`) e **CPD** para más práticas e código duplicado.

Todas as ferramentas estão ligadas à fase `verify`, por isso um único comando
(`mvn verify`) compila, testa e valida a qualidade. Todas as versões estão fixas no
`pom.xml`.

## Alternativas consideradas

| Alternativa | Porque não |
|---|---|
| **Python** (pytest, ruff) | Ecossistema de qualidade bom, mas o Checkstyle e o PMD são de Java. |
| **Várias linguagens** | Duplicaria templates e testes. A estrutura `templates/<nome>/` permite acrescentar outras no futuro. |

## Consequências

- **+** `mvn verify` é o "juiz" único: o `harness check` e o `harness fix` só precisam de o
  correr e ler os relatórios XML que ele gera.
- **+** Versões fixas tornam a build reproduzível.
- **−** Só serve projetos Java/Maven; projetos Gradle ou noutras linguagens ficam de fora.
- **−** Regras escolhidas por nós não cobrem tudo o que um guia de estilo completo cobriria.
