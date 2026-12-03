# Projeto Harness

A ideia deste projeto é criar um ambiente reproduzível em qualquer máquina, com o objetivo de
ajudar e poupar trabalho em projetos Java que usam Maven, sejam eles novos ou inacabados.

A harness prepara o projeto com boas práticas de engenharia de software (build, testes, análise
estática, Git, CI) e põe um agente de IA a trabalhar dentro dos limites definidos por
nós. A ideia central é, o agente corrige o que é seguro e explica o resto. 

## Começar em 5 minutos

O `git clone` traz o código e a configuração; as ferramentas do sistema (Python, Git,
Docker, Ollama) têm de estar instaladas no PC. O `doctor` diz o que falta e como instalar:

```bash
git clone git@github.com:Andremnaz/Projeto-Harness.git
cd Projeto-Harness
./install.sh          # uma vez: passa a poder escrever só "harness" (num terminal novo)
./bin/harness doctor
```

```
Verificação do sistema

✓ Python                     3.14.4
✓ Git                        2.53.0
✓ Docker                     29.1.3 (sandbox disponível)
✓ Java/Maven                 Java 21.0.13.0.3, Maven 3.9.12
✗ Ollama                     instalado, mas não está a correr
    → sudo systemctl start ollama   (ou: ollama serve)
✗ Modelo qwen2.5-coder:7b    Ollama indisponível
    → ollama pull qwen2.5-coder:7b   (depois de instalar o Ollama)

Pode usar: new, init, check
Para usar o fix: resolva os ✗ acima.
```

Depois, para ver a harness a funcionar num projeto com erros plantados de propósito:

```bash
./bin/harness check examples/buggy-shop
```

E para confirmar que tudo funciona como esperado, os testes da harness:

```bash
python3 -m unittest discover -s tests
```

## Comandos

| Comando | O que faz | Usa IA? | Estado |
|---|---|---|---|
| `doctor` | Verifica se o PC tem o que a harness precisa e diz como instalar o que falta | Não | ✅ feito |
| `new` | Cria um projeto Java/Maven novo, já com tudo configurado para se começar | Não | ✅ feito |
| `init` | Prepara um projeto Maven que já existe (sandbox, regras, `AGENTS.md`), sem alterar o `pom.xml` | Não | ✅ feito |
| `check` | Verifica um projeto e produz um diagnóstico (compilação, testes, estilo, más práticas, cobertura) | Não | ✅ feito |
| `fix` | Corrige os erros simples num branch à parte e avisa dos mais complexos | Sim | ✅ feito |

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

### Instalar o comando `harness`

Dentro da pasta do repositório, a harness corre-se com `./bin/harness`. O `./` é preciso
porque o terminal só procura comandos nas pastas da variável `PATH`, e a pasta atual não
está lá (por segurança). Para escrever só `harness`, em qualquer pasta, corre-se **uma vez**
por PC:

```bash
./install.sh
```

Cria um atalho `~/.local/bin/harness` para o `bin/harness` deste repositório (por isso um
`git pull` atualiza logo o comando) e, se `~/.local/bin` não estiver no `PATH`,
acrescenta-a ao `~/.bashrc`. Não precisa de `sudo`. Depois, num terminal novo:

```bash
harness --version
```

Para desinstalar: `./install.sh --remover`. O `harness doctor` diz se o comando está
instalado. Os exemplos abaixo usam `./bin/harness`, que funciona sempre a partir da raiz
do repositório.

### Criar um projeto novo

```bash
./bin/harness new loja-online --group-id io.github.maria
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

Opções: `./bin/harness new --help` (por exemplo `--destino` para escolher a pasta).

### Validar o projeto

Com Java e Maven instalados:

```bash
cd loja-online
mvn verify
```

Ou na sandbox Docker, sem precisar de Java nem Maven (e sem acesso à rede):

```bash
cd loja-online
docker build -t loja-online .
docker run --rm --network none -u "$(id -u):$(id -g)" -v "$PWD":/app loja-online
```

O `mvn verify` corre, por esta ordem:

1. **Compilação** (`maven-compiler-plugin`)
2. **Testes unitários** com JUnit 5 (`maven-surefire-plugin`)
3. **Cobertura dos testes** com JaCoCo → `target/site/jacoco/`
4. **Estilo** com Checkstyle, segundo as regras de `checkstyle.xml`
5. **Más práticas e código duplicado** com PMD e CPD

Se algum passo falhar, a build falha.

### Preparar um projeto que já existe

```bash
cd o-meu-projeto
/caminho/para/Projeto_PES/bin/harness init
```

Acrescenta só o que falta (`Dockerfile`, `.dockerignore`, `checkstyle.xml`, `AGENTS.md`,
`harness.toml`, `.editorconfig`, `.pre-commit-config.yaml`, `.github/workflows/ci.yml` e
`target/` no `.gitignore`). **Não escreve por cima** de ficheiros que já existem e **não
altera o `pom.xml`**: as ferramentas de qualidade que lá faltem são chamadas pelo `check`
(ver [ADR 0005](docs/adr/0005-projetos-existentes-sem-alterar-o-pom.md)).
Só suporta projetos Maven de um módulo (não Gradle).

### Diagnosticar um projeto

```bash
./bin/harness check examples/buggy-shop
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

Precisa do [Ollama](https://ollama.com) com o modelo descarregado (uma vez):

```bash
ollama pull qwen2.5-coder:7b
```

O projeto tem de ser um repositório Git sem alterações por gravar (o agente trabalha num
branch novo):

```bash
./bin/harness fix loja-online
```

```
A diagnosticar o projeto...
3 ficheiro(s) para corrigir, 2 aviso(s).
[1] Desconto.java (tentativa 1)...
    rejeitado: introduz '@SuppressWarnings' (desligar regras não é corrigir)
[2] Desconto.java (tentativa 2)...
    corrigido (DescontoTest.descontoExatamenteEm100Euros, UnnecessaryImport, UnusedImports)
...
Problemas: 11 antes → 2 depois (no branch do fix).
Para rever:   git diff main..harness/fix-20261202-164052
Para aceitar: git merge harness/fix-20261202-164052
```

(Saída real com o `buggy-shop`, usando o modelo falso dos testes, que na primeira tentativa
faz "batota" de propósito.)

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

| | Regra "tudo ou nada" | Progresso parcial (atual) |
|---|---|---|
| Problemas | 11 → **9** | 11 → **3** |
| Correções aceites (commits) | 1 | 5 |
| Ficheiros corrigidos | `Relatorio` | `Relatorio`, `Desconto`; `Carrinho` em parte |
| Tentativas rejeitadas pela harness | 4 | 3 (todas: "não compila") |
| Avisos | 9 | 3 |
| Tempo | 18,6 min | 28,8 min |

- Com a regra antiga, o modelo resolvia **metade** do `Desconto.java` em cada tentativa (só o
  import, ou só o `>=`) e as duas eram deitadas fora. Com progresso parcial, as duas partes
  ficam, cada uma no seu commit. Foi esta experiência que levou à mudança (ADR 0006).
- Os 3 problemas que ficam são os esperados: o **checkout** (regra de negócio em 5 classes:
  só aviso, por decisão da triagem), o **código duplicado** (só aviso) e o `import *` do
  `Carrinho`, que o modelo nunca conseguiu trocar por imports explícitos que compilassem
  (as 3 propostas foram rejeitadas pelo `check`).
- A hipótese do modelo para o checkout **estava errada** (culpou o `Stock.retirar`; o erro é
  a ordem no `Checkout`). É por isso que aparece sempre marcada como hipótese.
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

Testes da harness. Além dos testes unitários, incluem testes de integração que geram um
projeto e correm o Maven a sério, no PC e no Docker, sobre o `buggy-shop`, um projeto novo e
um projeto "alheio" (JUnit 4, sem ferramentas no pom). Os que precisam do Maven ou do Docker
são saltados se não estiverem instalados.

```bash
python3 -m unittest discover -s tests -v
```

Em cada push e em cada Pull Request, o GitHub Actions (`.github/workflows/ci.yml`) corre
automaticamente:

- os testes da harness;
- o `mvn verify` do template, guardando os relatórios (JaCoCo, Checkstyle, PMD).

**Entrega contínua** (`.github/workflows/release.yml`): ao fazer push de uma tag `v*`
(`git tag -a v1.0.0 -m "..." && git push origin v1.0.0`), os testes correm e, se passarem,
é criada uma GitHub Release com o pacote da harness (`.zip` e `.tar.gz`) e as notas geradas
a partir dos commits e PRs. Ver [ADR 0007](docs/adr/0007-entrega-continua-e-pre-commit.md).

## Decisões técnicas

As decisões importantes e as alternativas consideradas estão em [`docs/adr/`](docs/adr/):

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
- [ ] **Fase 6** — Documentação final, limitações e entrega

## Como contribuir

- Ninguém faz push diretamente para o `main`.
- Cada funcionalidade é feita num branch próprio (`feat/...`, `fix/...`, `docs/...`).
- Quando está pronta, abre-se um Pull Request e **o outro elemento do grupo revê** antes do
  merge.
- Commits pequenos, cada um com um único propósito, e mensagens no formato `tipo: descrição`
  (`feat`, `fix`, `docs`, `test`, `chore`).
- No fim de cada fase, cria-se uma tag de versão (`v0.1.0`, `v0.2.0`, ...).
- Antes de cada commit, o `mvn verify` tem de passar.
