# Projeto Harness

A ideia deste projeto é criar um ambiente reproduzível em qualquer máquina, com o objetivo de
ajudar e poupar trabalho em projetos Java que usam Maven, sejam eles novos ou inacabados.

A harness prepara o projeto com boas práticas de engenharia de software (build, testes,
análise estática, Git, CI/CD, sandbox) e põe um agente de IA local a trabalhar para corrigir erros básicos dentro dos limites definidos por nós. 

📖 [Arquitetura](docs/arquitetura.md) · [Limitações](docs/limitacoes.md) ·
[Decisões técnicas (ADRs)](docs/adr/) · [Erros do projeto de exemplo](examples/ERROS.md)

## Setup

O `git clone` traz o código e a configuração; as ferramentas do sistema (Python, Git,
Docker, Ollama) têm de estar instaladas no PC. O `doctor` diz o que falta e como instalar:

```bash
git clone git@github.com:Andremnaz/Projeto-Harness.git
cd Projeto-Harness
./install.sh          # uma vez: instala o comando "harness"
source ~/.bashrc      # no mesmo terminal (os terminais novos já ficam com ele)
harness doctor        # se "harness" não funcionar, ./bin/harness funciona sempre
```

Exemplo do que o `doctor` mostra num PC onde ainda falta o Ollama:

```
Verificação do sistema

✓ Python                     3.14.4
✓ Git                        2.53.0
✓ Comando harness            /home/utilizador/.local/bin/harness
✓ Docker                     29.1.3 (sandbox disponível)
✓ Java/Maven                 Java 21.0.13.0.3, Maven 3.9.12
✗ Ollama                     não encontrado
    → curl -fsSL https://ollama.com/install.sh | sh
✗ Modelo qwen2.5-coder:7b    Ollama indisponível
    → ollama pull qwen2.5-coder:7b   (depois de instalar o Ollama)

Pode usar: new, init, check
Para usar o fix: resolva os ✗ acima.
```

`✓` está pronto · `–` falta, mas é opcional · `✗` falta e impede algum comando. Por baixo de
cada linha que não está ✓ aparece o comando para resolver (`→`).
O `install.sh` cria um atalho `~/.local/bin/harness` (sem `sudo`); para o desinstalar:
`./install.sh --remover`.

Para ver a harness a funcionar num projeto com erros plantados de propósito:

```bash
cd Projeto-Harness
harness check examples/buggy-shop
```

Para confirmar que tudo funciona neste PC, corre os testes automáticos da harness (os mesmos da CI; ~2 min). No fim deve aparecer OK; testes skipped são os que precisam de algo que não está instalado (ex.: Docker).

```bash
python3 -m unittest discover -s tests
```

## Requisitos do enunciado

| Requisito | Como a harness o cumpre |
|---|---|
| Configuração de novos projetos | `harness new` (projetos novos) e `harness init` (projetos existentes, sem alterar o `pom.xml`) |
| Ambiente reproduzível e isolado | Sandbox Docker: imagem fixada por digest, versões fixas, offline (`--network none`), sem root ([ADR 0002](docs/adr/0002-docker-como-sandbox.md)) |
| Código-fonte e processo rastreável | Git desde o primeiro commit; branches, PRs revistos, tags por fase, issues; o agente trabalha num branch próprio, um commit por correção |
| Build, dependências, testes, qualidade | Maven com versões fixas, JUnit 5, JaCoCo, Checkstyle, PMD/CPD; `harness check` junta tudo numa lista única ([ADR 0004](docs/adr/0004-check-corre-tudo-sem-parar.md)) |
| Integração contínua | GitHub Actions na harness (testes Python, Maven e Docker) e nos projetos gerados |
| Entrega contínua | Release automática por tag na harness e nos projetos gerados ([ADR 0007](docs/adr/0007-entrega-continua-e-pre-commit.md)) |
| Análise estática e diagnóstico | Checkstyle, PMD, CPD, pre-commit; `harness check`, `harness doctor`, relatórios em Markdown |
| Apoio a um agente de desenvolvimento | `harness fix` com modelo local, limites no `harness.toml` impostos pela harness, triagem corrigir/avisar, `AGENTS.md` ([ADR 0006](docs/adr/0006-agente-local-corrige-o-seguro-e-avisa.md)) |
| Documentação | Este README, [arquitetura](docs/arquitetura.md), [limitações](docs/limitacoes.md) e 7 [ADRs](docs/adr/) |

## Comandos

| Comando | O que faz | Usa IA? |
|---|---|---|
| `doctor` | Verifica se o PC tem o que a harness precisa e diz como instalar o que falta | Não | 
| `new` | Cria um projeto Java/Maven novo, já com tudo configurado para se começar | Não |
| `init` | Prepara um projeto Maven que já existe (sandbox, regras, `AGENTS.md`), sem alterar o `pom.xml` | Não |
| `check` | Verifica um projeto e produz um diagnóstico (compilação, testes, estilo, más práticas, cobertura) | Não | 
| `fix` | Corrige os erros simples num branch à parte e avisa dos mais complexos | Sim |

### Como funciona o `fix`

1. Corre o `mvn verify` e recolhe todos os erros.
2. Separa os erros **simples** (compilação, estilo, um teste local) dos **complexos** (vários
   ficheiros, contexto complexo). A separação é feita por regras da harness, não pelo modelo
   (`harness/triage.py`).
3. Para os simples, o modelo propõe uma correção. A harness verifica se a correção respeita os
   limites do `harness.toml` (que ficheiros pode alterar, tamanho da alteração, nada de
   `@SuppressWarnings`) e volta a correr o `check` na sandbox. Se os problemas desapareceram e
   não apareceram outros, faz commit num branch `harness/fix-...` para revisão humana. Se não,
   desfaz e tenta outra vez; à segunda falha, passa a aviso.
4. Para os complexos, não altera nada: gera um aviso com os factos (teste que falhou, ficheiros
   envolvidos) e uma hipótese do modelo, marcada como hipótese.

Ver [ADR 0006](docs/adr/0006-agente-local-corrige-o-seguro-e-avisa.md).

Princípios:

- Quem diz se uma correção está certa é o compilador, os testes e os linters, nunca o modelo.
- Tudo passa por um branch e por revisão humana, nunca vai diretamente para o main.
- O modelo é aberto e corre localmente (Ollama), por isso o código nunca sai da máquina.

## Requisitos

| Ferramenta | Versão | Para quê |
|---|---|---|
| Git | qualquer recente | Controlo de versões |
| Java (JDK) | 21 | Compilar e correr os projetos |
| Maven | 3.9 | Build, dependências, testes e qualidade |
| Python | ≥ 3.11 | Correr a harness (`new`, `check`, `fix`) |
| Docker | — | Ambiente isolado e reproduzível (sandbox) |
| Ollama | — | Correr o modelo de IA localmente (só para o `fix`; ex.: `qwen2.5-coder:7b`) |

## Utilização

### Criar um projeto novo

```bash
harness new loja-online --group-id io.github.maria
```

Cria a pasta `loja-online/` com:

- `pom.xml` com o `groupId` e o `artifactId` do projeto;
- o código de exemplo no package `io.github.maria.lojaonline` (o nome sem hífenes);
- `checkstyle.xml`, `.gitignore`, `Dockerfile`, `.dockerignore`, `AGENTS.md` e `harness.toml`;
- `.editorconfig` e `.pre-commit-config.yaml` (estilo dos ficheiros e Checkstyle antes de
  cada commit; os hooks ficam instalados se o `pre-commit` existir no PC);
- `.github/workflows/ci.yml`: CI (`mvn verify` em cada push/PR) e CD (o `.jar` é publicado
  numa GitHub Release em cada tag `v*`);
- um repositório Git já iniciado, com um primeiro commit.

### Preparar um projeto que já existe

```bash
cd o-meu-projeto
/caminho/para/Projeto_PES/bin/harness init #ou apenas harness init com o install.sh feito
```

Acrescenta só o que falta (`Dockerfile`, `.dockerignore`, `checkstyle.xml`, `AGENTS.md`,
`harness.toml`, `.editorconfig`, `.pre-commit-config.yaml`, `.github/workflows/ci.yml` e
`target/` no `.gitignore`). **Não escreve por cima** de ficheiros que já existem e **não
altera o `pom.xml`**: as ferramentas de qualidade que lá faltem são chamadas pelo `check`
(ver [ADR 0005](docs/adr/0005-projetos-existentes-sem-alterar-o-pom.md)).

### Diagnosticar um projeto

```bash
harness check examples/buggy-shop
```

Saída real no projeto de exemplo com erros plantados (mensagens encurtadas):

```
(na sandbox Docker, sem rede)
Diagnóstico de buggy-shop

✓ Compilação        sem erros
✗ Testes            2 de 9 falharam
    CheckoutTest.java:61         expected: <5> but was: <3>
    DescontoTest.java:16         expected: <9000> but was: <10000>
✗ Checkstyle        4 problema(s)
    Carrinho.java:3              [AvoidStarImport] ...
    Carrinho.java:13             [NeedBraces] ...
    Relatorio.java:41            [MethodName] ...
    Desconto.java:3              [UnusedImports] ...
✗ PMD               4 problema(s)
    Carrinho.java:14             [ControlStatementBraces] ...
    Carrinho.java:24             [UnusedLocalVariable] ...
    Desconto.java:3              [UnnecessaryImport] ...
    Relatorio.java:41            [MethodNamingConventions] ...
✗ Duplicação (CPD)  1 problema(s)
    Relatorio.java:13            [CodigoDuplicado] ...
  Cobertura         linhas 61% (39/64), ramos 38% (9/24)

11 problema(s) encontrado(s).
Relatório completo: examples/buggy-shop/target/harness-report.md
```

- Corre **todas** as ferramentas, sem parar no primeiro erro
  ([ADR 0004](docs/adr/0004-check-corre-tudo-sem-parar.md)), e junta os resultados numa
  lista única.
- Por defeito corre **na sandbox Docker** (sem rede, sem root); a imagem é construída
  sozinha na primeira vez. Com `--sem-docker` corre o Maven diretamente no PC. Se o Docker
  não estiver disponível, avisa e corre sem sandbox.
- `✓` verificado sem problemas, `✗` com problemas, `–` não verificado (ex.: projeto sem
  `checkstyle.xml`).
- O relatório completo (com os stack traces dos testes) fica em
  `target/harness-report.md`.
- Código de saída: `0` sem problemas, `1` com problemas.

A lista dos erros plantados no `buggy-shop` está em [`examples/ERROS.md`](examples/ERROS.md).

### Corrigir com o agente

Precisa do [Ollama](https://ollama.com) com o modelo descarregado (`ollama pull qwen2.5-coder:7b`;
o `harness doctor` diz se está pronto).

O projeto tem de ser um repositório Git sem alterações por gravar (o agente trabalha num
branch novo):

```bash
harness fix
```

Saída real (encurtada) numa cópia do `buggy-shop`, com o `qwen2.5-coder:7b`:

```
(modelo qwen2.5-coder:7b, na sandbox Docker, sem rede)
A diagnosticar o projeto...
3 ficheiro(s) para corrigir, 2 aviso(s).
[1] Desconto.java (3 problema(s))...
    corrigido em parte (UnnecessaryImport, UnusedImports); falta: DescontoTest.descontoExatamenteEm100Euros
[2] Desconto.java (1 problema(s))...
    corrigido (DescontoTest.descontoExatamenteEm100Euros)
[3] Relatorio.java (2 problema(s))...
    corrigido (MethodName, MethodNamingConventions)
[4] Carrinho.java (4 problema(s))...
    corrigido em parte (UnusedLocalVariable); falta: AvoidStarImport, NeedBraces, ControlStatementBraces
[5] Carrinho.java (3 problema(s))...
    rejeitado: a alteração não compila
...
✓ 5 correção(ões) no branch harness/fix-20261203-001608
! 3 aviso(s) para um humano
Problemas: 11 antes → 3 depois (no branch do fix).
Para rever:   git diff main..harness/fix-20261203-001608
Para aceitar: git merge harness/fix-20261203-001608
```

- Cada correção aceite é um commit no branch `harness/fix-<data>`. No fim volta ao branch
  original: nada muda no código até se fazer `git merge`.
- O relatório completo, com as tentativas rejeitadas e os avisos (factos + hipótese do
  modelo), fica em `target/harness-fix.md`.
- Opções: `--modelo` (outro modelo do Ollama, ex.: `qwen2.5-coder:3b`, mais rápido em PCs
  sem GPU), `--sem-hipoteses` (mais rápido) e `--sem-docker` (sem sandbox: o código
  proposto pelo modelo corre no PC).

### Resultados com o modelo real

`harness fix` no `buggy-shop` (11 problemas plantados, ver
[`examples/ERROS.md`](examples/ERROS.md)), com o `qwen2.5-coder:7b` no CPU (sem GPU), na
sandbox Docker:

| | Progresso parcial (atual) |
|---|---|
| Problemas | 11 → **3** |
| Correções aceites (commits) | 5 |
| Ficheiros corrigidos | `Relatorio`, `Desconto`; `Carrinho` em parte |
| Tentativas rejeitadas pela harness | 3 (todas: "não compila") |
| Avisos | 3 |
| Tempo | 28,8 min |

- Em CPU, o modelo usa o processador a 100% durante o `fix` (calor, ruído). O modelo
  `qwen2.5-coder:3b` é mais leve.

### Os limites do agente: `harness.toml`

Cada projeto tem um `harness.toml` (criado pelo `new` e pelo `init`) com os limites que o
programador impõe. Quem os aplica é a harness (`harness/policy.py`), antes de qualquer
alteração tocar no projeto:

| Opção | Por defeito | Para quê |
|---|---|---|
| `pode_editar` | `src/main/java/**` | Ficheiros que o agente pode alterar |
| `proibido` | testes, `pom.xml`, `checkstyle.xml`, `Dockerfile`, ... | Nunca alterados (os testes são o juiz) |
| `max_linhas_alteradas` | 30 | Tamanho máximo de uma correção |
| `texto_proibido` | `@SuppressWarnings`, `CHECKSTYLE:OFF`, ... | Desligar regras não é corrigir |
| `max_iteracoes`, `max_tentativas_por_problema` | 10, 2 | Para o agente não andar às voltas |
| `auto_corrigir`, `so_avisar` | ... / `cpd`, `maven` | Que ferramentas se corrigem e quais só avisam |
| `max_classes_envolvidas` | 2 | Teste que usa mais classes → só aviso |

## Estrutura do repositório

```
Projeto_PES/
├── README.md
├── bin/harness              atalho para correr a harness
├── install.sh               instala o comando harness (atalho em ~/.local/bin)
├── harness/                 código da harness (Python, só biblioteca standard)
│   ├── cli.py               lê os argumentos do terminal (doctor, new, init, check, fix)
│   ├── doctor.py            comando doctor: verifica as ferramentas do PC
│   ├── scaffold.py          comandos new e init: cria / prepara projetos
│   ├── diagnose.py          comando check: corre o Maven e lê os relatórios
│   ├── report.py            resumo no terminal e relatório Markdown
│   ├── sandbox.py           corre comandos no Docker com as regras de segurança
│   ├── policy.py            limites do agente (harness.toml)
│   ├── triage.py            decide o que corrigir e o que só avisar
│   ├── llm.py               ligação ao modelo local (Ollama)
│   └── agent.py             comando fix: o ciclo do agente
├── tests/                   testes da harness (unittest)
│   └── fixtures/            relatórios e projetos de exemplo usados nos testes
├── examples/
│   ├── buggy-shop/          projeto com erros plantados (demonstração do check/fix)
│   └── ERROS.md             lista desses erros
├── templates/
│   └── java-maven/          projeto modelo, copiado pelo comando "new"
│       ├── pom.xml          build, dependências e plugins de qualidade
│       ├── checkstyle.xml   regras de estilo
│       ├── Dockerfile       sandbox (Java 21 + Maven, offline)
│       ├── AGENTS.md        instruções para o agente de IA
│       ├── harness.toml     limites do agente
│       └── src/             código e testes de exemplo
├── docs/adr/                decisões técnicas (ADRs)
└── .github/workflows/
    ├── ci.yml               integração contínua (testes em cada push/PR)
    └── release.yml          entrega contínua (release em cada tag v*)
```

Este repositório **é a harness** (a ferramenta), não um projeto Java. O `pom.xml` está dentro de `templates/java-maven/` porque pertence aos projetos que a harness vai criar.
Os testes estão em `tests/`, separados do código, tal como `src/test` está separado de
`src/main` no Maven.

## Testes e integração contínua

Em cada push e em cada Pull Request, o GitHub Actions (`.github/workflows/ci.yml`) corre
automaticamente:

- os testes da harness;
- o `mvn verify` do template, guardando os relatórios (JaCoCo, Checkstyle, PMD).

**Entrega contínua** (`.github/workflows/release.yml`): ao fazer push de uma tag `v*`
(`git tag -a v1.0.0 -m "..." && git push origin v1.0.0`), os testes correm e, se passarem,
é criada uma GitHub Release com o pacote da harness (`.zip` e `.tar.gz`) e as notas geradas
a partir dos commits e PRs. Ver [ADR 0007](docs/adr/0007-entrega-continua-e-pre-commit.md).

## Documentação

- [**Arquitetura**](docs/arquitetura.md): módulos, fluxo de cada comando, sandbox, estratégia
  de testes e onde está cada prática das aulas.
- [**Limitações**](docs/limitacoes.md): o que não é suportado ou não foi testado, os
  problemas encontrados durante o desenvolvimento e o trabalho futuro.
- [**Decisões técnicas (ADRs)**](docs/adr/): cada decisão importante, com as alternativas
  consideradas:

- [ADR 0001](docs/adr/0001-java-maven-nos-projetos-gerados.md) — Java 21 e Maven
- [ADR 0002](docs/adr/0002-docker-como-sandbox.md) — Docker como sandbox
- [ADR 0003](docs/adr/0003-harness-em-python-e-template-real.md) — Harness em Python e template como projeto real
- [ADR 0004](docs/adr/0004-check-corre-tudo-sem-parar.md) — O check corre todas as ferramentas, sem parar no primeiro erro
- [ADR 0005](docs/adr/0005-projetos-existentes-sem-alterar-o-pom.md) — Projetos existentes sem alterar o pom.xml
- [ADR 0006](docs/adr/0006-agente-local-corrige-o-seguro-e-avisa.md) — O agente: modelo local, limites e corrigir/avisar
- [ADR 0007](docs/adr/0007-entrega-continua-e-pre-commit.md) — Entrega contínua por tags e pre-commit nos projetos gerados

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

- [x] **Fase 1** (`v0.1.0`) — Template Java/Maven: projeto pequeno onde o `mvn verify`
      compila, testa e verifica a qualidade do código
- [x] **Fase 2** (`v0.2.0`) — Comando `new`, sandbox Docker, testes da harness e CI
- [x] **Fase 3** (`v0.3.0`) — Comandos `check` (diagnóstico unificado, na sandbox Docker) e
      `init` (projetos existentes), e projeto de exemplo com erros
- [x] **Fases 4 e 5** (`v0.5.0`) — Limites do agente (`harness.toml`), triagem entre corrigir
      e avisar, e comando `fix` com modelo local (Ollama)
- [x] **Fase 6** (`v0.6.0`, `v1.0.0`) — Entrega contínua (releases por tag), pre-commit e
      CI/CD nos projetos gerados, `harness doctor`, `install.sh`, correção do
      [issue #6](https://github.com/Andremnaz/Projeto-Harness/issues/6), arquitetura e
      limitações

## Como contribuir

- Ninguém faz push diretamente para o `main`.
- Cada funcionalidade é feita num branch próprio (`feat/...`, `fix/...`, `docs/...`).
- Quando está pronta, abre-se um Pull Request e **o outro elemento do grupo revê** antes do
  merge.
- Commits pequenos, cada um com um único propósito, e mensagens no formato `tipo: descrição`
  (`feat`, `fix`, `docs`, `test`, `chore`).
- No fim de cada fase, cria-se uma tag de versão (`v0.1.0`, `v0.2.0`, ...).
- Antes de cada commit, o `mvn verify` tem de passar.
