# Arquitetura

Como a harness está organizada: as peças, como falam umas com as outras, e porquê. As
decisões estão justificadas nos [ADRs](adr/); as limitações em [limitacoes.md](limitacoes.md).

## Visão geral

A harness é uma **ferramenta de linha de comandos em Python** que
cria e mantém **projetos Java/Maven**. Tem dois "mundos" separados:

```
┌──────────────── repositório da harness (este) ──────────────────────────────┐
│                                                                              │
│  bin/harness ─▶ harness/cli.py ─┬─ doctor ─▶ doctor.py                       │
│                                 ├─ new    ─▶ scaffold.py ◀── templates/java-maven/
│                                 ├─ init   ─▶ scaffold.py                     │
│                                 ├─ check  ─▶ diagnose.py ─▶ report.py        │
│                                 │                 │                          │
│                                 │                 └──▶ sandbox.py (Docker)   │
│                                 └─ fix    ─▶ agent.py                        │
│                                               ├─ policy.py  (harness.toml)   │
│                                               ├─ triage.py                   │
│                                               ├─ llm.py ──▶ Ollama (local)   │
│                                               └─ diagnose.py (o "juiz")      │
└──────────────────────────────────────────────────────────────────────────────┘
                     │ new / init
                     ▼
┌──────────────── projeto do utilizador ──────────────────────────────────────┐
│ pom.xml · checkstyle.xml · Dockerfile · harness.toml · AGENTS.md             │
│ .editorconfig · .pre-commit-config.yaml · .github/workflows/ci.yml · src/    │
└──────────────────────────────────────────────────────────────────────────────┘
```

- **O repositório da harness** contém a ferramenta, o template, os testes e a documentação.
  Não é um projeto Java: o `pom.xml` está em `templates/java-maven/` porque pertence aos
  projetos que a harness cria.
- **O projeto do utilizador** recebe a configuração (`new` ou `init`) e passa a ser
  verificado (`check`) e corrigido (`fix`) pela harness.

## Módulos

| Módulo | Responsabilidade | Depende de |
|---|---|---|
| `cli.py` | Lê os argumentos (`argparse`), chama o módulo certo, mostra mensagens e devolve o código de saída. Não tem lógica. | todos |
| `doctor.py` | Verifica as ferramentas do PC (Python, Git, Docker, Java/Maven, Ollama, modelo, comando `harness`) e diz como instalar o que falta | `llm`, `policy` |
| `scaffold.py` | `new`: copia o template, troca `groupId`/`artifactId`/package, move as pastas, `git init` e pre-commit. `init`: acrescenta a um projeto existente só os ficheiros que faltam | — |
| `diagnose.py` | Corre o Maven em modo diagnóstico e converte os relatórios (compilação, surefire, Checkstyle, PMD, CPD, JaCoCo) numa lista única de `Problema` | — |
| `report.py` | Resumo no terminal e relatórios Markdown do `check` e do `fix` | — |
| `sandbox.py` | Corre comandos no Docker com as regras de segurança; constrói a imagem quando é preciso | — |
| `policy.py` | Lê o `harness.toml` e valida cada alteração proposta pelo modelo | — |
| `triage.py` | Decide, por regras, o que o agente corrige e o que só avisa | `policy` |
| `llm.py` | Fala com o Ollama por HTTP (`urllib`); `ModeloFalso` para os testes | — |
| `agent.py` | O ciclo do `fix`: prompt → política → grava → check → commit ou desfaz | `diagnose`, `policy`, `triage` |

**Regra de dependências:** o `cli.py` é o único que conhece o terminal. Os outros módulos
recebem valores e devolvem valores (ou lançam exceções próprias: `ErroScaffold`,
`ErroSandbox`, `ErroModelo`, `ErroFix`), por isso são testados diretamente, sem simular o
terminal.

## Estruturas de dados principais

```
Problema       ferramenta, mensagem, ficheiro, linha, regra, envolvidos, detalhe
Diagnostico    problemas, compilou, testes_total, cobertura, verificadas, saida_maven
Politica       os limites do harness.toml (pode_editar, proibido, max_linhas_alteradas, ...)
Tarefa         um ficheiro e os problemas a corrigir nele
Aviso          um problema que fica para um humano, o motivo e a hipótese do modelo
ResultadoFix   branch, diagnóstico antes/depois, commits, tentativas rejeitadas, avisos
```

## Fluxo de cada comando

### `check`

```
diagnosticar(pasta, executar)
  1. apaga target/ (relatórios antigos)
  2. comando_diagnostico(pasta)   mvn verify em modo diagnóstico (não pára nas falhas)
                                  + ferramentas em falta no pom, com versões fixas
  3. executar(pasta, comando)     ── executar_docker (sandbox, por defeito)
                                  └─ executar_local  (--sem-docker)
  4. ler_relatorios(pasta)        XML → lista de Problema; ferramentas verificadas
report.resumo_terminal + report.escrever  →  terminal + target/harness-report.md
```

### `fix`

```
_preparar_git              repositório limpo; cria o branch harness/fix-<data>
diagnosticar               problemas iniciais
triar                      → tarefas (por ficheiro)  +  avisos
para cada tarefa, enquanto houver problemas e tentativas:
    construir_prompt       problemas + regras + (código do teste) + ficheiro atual
    modelo.perguntar       o modelo devolve o ficheiro corrigido (texto)
    extrair_codigo         bloco ```java da resposta
    policy.validar         ficheiro permitido? tamanho? texto proibido?   ── não → rejeita
    grava e diagnosticar   (na sandbox)
    _avaliar               compila, resolveu ≥ 1 problema, nenhum novo?  ── não → desfaz
    _commit                um commit por correção aceite (progresso parcial)
problemas que sobram       → avisos
_hipotese                  explicação do modelo para os testes a falhar (marcada como tal)
finally                    volta ao branch original; apaga o branch se não houve commits
```

### `new` e `init`

```
new:   valida nome/groupId → copia o template (sem target/) → troca groupId/artifactId
       no pom e o package nos .java → move as pastas do package → git init + commit
       → pre-commit install
init:  confirma pom.xml (recusa Gradle e vários módulos) → copia só os ficheiros em
       falta → garante target/ no .gitignore → nunca toca no pom.xml
```

## A sandbox

```
docker build   imagem harness-<projeto>:<hash do Dockerfile, pom.xml, checkstyle.xml>
               (só as ferramentas: Java 21, Maven, plugins e dependências, descarregados
                num mini-projeto descartável; o código do projeto nunca entra na imagem)
docker run     --rm --network none -u <uid>:<gid> -v <projeto>:/app <imagem> mvn -o ...
```

As regras de segurança estão escritas num só sítio (`sandbox.comando_docker`) e há testes
que falham se alguma desaparecer. Ver ADR 0002.

## Testes

Projetos de exemplo usados nos testes e na demonstração:

| Pasta | Para quê |
|---|---|
| `examples/buggy-shop` | 8 erros plantados (11 problemas), lista em `examples/ERROS.md` |
| `tests/fixtures/buggy-shop/target` | Relatórios reais do `buggy-shop`, sem dados pessoais |
| `tests/fixtures/projeto-existente` | Projeto "alheio": JUnit 4, Java 17, sem ferramentas no pom |
| `tests/fixtures/projeto-com-jacoco` | JaCoCo no pom só com `prepare-agent` (issue #6) |
