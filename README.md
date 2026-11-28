# Projeto Harness

A ideia deste projeto é criar um ambiente reproduzível em qualquer máquina, com o objetivo de
ajudar e poupar trabalho em projetos Java que usam Maven, sejam eles novos ou inacabados.

A harness prepara o projeto com boas práticas de engenharia de software (build, testes, análise
estática, Git, CI) e põe um agente de IA a trabalhar dentro dos limites definidos por
nós. A ideia central é, o agente corrige o que é seguro e explica o resto. 

## Comandos

| `new` | Cria um projeto Java/Maven novo, já com tudo configurado para se começar | Não usa IA |
| `check` | Verifica um projeto e produz um diagnóstico (compilação, testes, estilo, más práticas)
| `fix` | Corrige os erros simples num branch à parte e avisa dos mais complexos | Sim |

Opcionalmente, o `check` poderá usar o modelo de IA só para explicar os erros em linguagem simples.

### Como funciona o `fix`

1. Corre o `mvn verify` e recolhe todos os erros.
2. Separa os erros **simples** (compilação, estilo, um teste local) dos **complexos** (vários
   ficheiros, contexto complexo).
3. Para os simples, o modelo propõe uma correção. A harness verifica se a correção respeita os
   limites (que ficheiros pode alterar, tamanho da alteração) e volta a correr o `mvn verify`.
   Se passar, faz commit num branch `harness/fix-...` para revisão humana. Se não, desfaz.
4. Para os complexos, não altera nada: gera um aviso com os factos (teste que falhou, ficheiros envolvidos) e uma hipótese do modelo.

Princípios:

- Quem diz se uma correção está certa é o compilador, os testes e os linters, nunca o modelo.
- Tudo passa por um branch e por revisão humana, nunca vai diretamente para o main.
- O modelo é aberto e corre localmente (Ollama), por isso o código nunca sai da máquina.

## Requisitos

| Ferramenta | Versão | Para quê |
| Git | qualquer recente | Controlo de versões |
| Java (JDK) | 21 | Compilar e correr os projetos |
| Maven | 3.9 | Build, dependências, testes e qualidade |
| Python | ≥ 3.11 | Correr a harness (`new`, `check`, `fix`) |
| Docker | — | Ambiente isolado e reproduzível (sandbox) |
| Ollama | — | Correr o modelo de IA localmente (só para o `fix`) |

## Utilização

> Os comandos `new`, `check` e `fix` ainda estão em desenvolvimento (ver [Roadmap](#roadmap)).

Por agora já é possível testar o projeto modelo (template):

```bash
cd templates/java-maven
mvn verify
```

O `mvn verify` corre, por esta ordem:

1. **Compilação** (`maven-compiler-plugin`)
2. **Testes unitários** com JUnit 5 (`maven-surefire-plugin`)
3. **Cobertura dos testes** com JaCoCo → `target/site/jacoco/`
4. **Estilo** com Checkstyle, segundo as regras de `checkstyle.xml`
5. **Más práticas e código duplicado** com PMD e CPD

Se algum passo falhar, a build falha.

## Estrutura do repositório

```
Projeto_PES/
├── README.md
├── .gitignore
└── templates/
    └── java-maven/          projeto modelo, copiado pelo comando "new"
        ├── pom.xml          build, dependências e plugins de qualidade
        ├── checkstyle.xml   regras de estilo
        └── src/             código e testes de exemplo
```

Este repositório **é a harness** (a ferramenta), não um projeto Java. O `pom.xml` está dentro de `templates/java-maven/` porque pertence aos projetos que a harness vai criar.

## Regras de qualidade

**Checkstyle** (`templates/java-maven/checkstyle.xml`):

- Texto: ficheiro acaba com linha vazia, sem tabs, linhas com no máximo 100 caracteres.
- Imports: sem imports não usados nem `import x.*`.
- Nomes: convenções Java para classes, métodos, variáveis e constantes.
- Blocos: `if`/`for`/`while` sempre com chavetas, sem blocos vazios.
- Boas práticas: `equals` sempre com `hashCode`, sem `if (x) return true; else return false;`.

**PMD**: conjunto de regras `quickstart` recomendado pelo PMD.
**CPD**: código duplicado a partir de 50 tokens iguais seguidos.

Todas as versões das ferramentas estão fixas no `pom.xml`, para a build ser igual em qualquer
máquina.

## Roadmap

**Fase 1** — Template Java/Maven: projeto pequeno onde o `mvn verify` compila, testa e
      verifica a qualidade do código
**Fase 2** — Comando `new` e sandbox Docker
**Fase 3** — Comando `check`: diagnóstico unificado e projeto de exemplo com erros
**Fase 4** — Limites do agente (`harness.yaml`) e triagem entre corrigir e avisar
**Fase 5** — Comando `fix` com modelo local (Ollama)
**Fase 6** — Integração contínua (GitHub Actions), documentação e entrega

## Como contribuir

- Ninguém faz push diretamente para o `main`.
- Cada funcionalidade é feita num branch próprio (`feat/...`, `fix/...`, `docs/...`).
- Quando está pronta, abre-se um Pull Request e **o outro elemento do grupo revê** antes do
  merge.
- Commits pequenos, cada um com um único propósito, e mensagens no formato `tipo: descrição`
  (`feat`, `fix`, `docs`, `test`, `chore`).
- No fim de cada fase, cria-se uma tag de versão (`v0.1.0`, `v0.2.0`, ...).
- Antes de cada commit, o `mvn verify` tem de passar.
