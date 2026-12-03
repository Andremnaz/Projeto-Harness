# Decisões técnicas (ADRs)

Um **ADR** (*Architecture Decision Record*) regista uma decisão técnica importante: o
contexto, o que se decidiu, que alternativas se consideraram e que consequências tem.
Serve para, mais tarde, se perceber **porquê** o projeto é como é.

Cada ADR tem um número e nunca é apagado. Se uma decisão mudar, escreve-se um ADR novo e o
antigo passa a "substituído por ADR XXXX".

| ADR | Decisão |
|---|---|
| [0001](0001-java-maven-nos-projetos-gerados.md) | Java 21 e Maven como stack dos projetos gerados | 
| [0002](0002-docker-como-sandbox.md) | Docker como sandbox dos projetos e do agente | 
| [0003](0003-harness-em-python-e-template-real.md) | Harness em Python (só stdlib) e template como projeto real | 
| [0004](0004-check-corre-tudo-sem-parar.md) | O check corre todas as ferramentas, sem parar no primeiro erro |
| [0005](0005-projetos-existentes-sem-alterar-o-pom.md) | Suportar projetos existentes sem alterar o pom.xml do utilizador |
| [0006](0006-agente-local-corrige-o-seguro-e-avisa.md) | O agente: modelo local, limites impostos pela harness, corrigir o seguro e avisar o resto |
| [0007](0007-entrega-continua-e-pre-commit.md) | Entrega contínua por tags e pre-commit nos projetos gerados |

## Modelo para um ADR novo

```markdown
# ADR NNNN — Título curto da decisão

- **Estado:** proposto | aceite | substituído por ADR XXXX
- **Data:** AAAA-MM-DD

## Contexto
Que problema há para resolver e que restrições existem.

## Decisão
O que se decidiu fazer.

## Alternativas consideradas
| Alternativa | Porque não |
|---|---|

## Consequências
- **+** vantagens
- **−** desvantagens e limitações
```
