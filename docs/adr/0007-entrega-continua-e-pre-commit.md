# ADR 0007 — Entrega contínua por tags e pre-commit nos projetos gerados

- **Estado:** aceite
- **Data:** 2026-12-03

## Contexto

O enunciado pede integração contínua e, "quando aplicável", entrega/deployment contínuo
(t4), e as teóricas (t5) falam de EditorConfig e de hooks de pre-commit. Até aqui:

- a harness tinha CI, mas nenhuma forma automática de publicar versões;
- os projetos criados pela harness não tinham CI nenhuma (o `ci.yml` só existia no
  repositório da harness), nem `.editorconfig`, nem pre-commit.

A harness não é um serviço web, por isso não há servidor onde fazer "deploy": para uma
ferramenta, entregar é publicar uma versão que se possa descarregar.

## Decisão

1. **Harness: release automática por tag** (`.github/workflows/release.yml`). Ao fazer push
   de uma tag `v*`, corre os testes todos e, só se passarem, cria a GitHub Release com o
   pacote (`git archive` da tag, em `.zip` e `.tar.gz`) e notas geradas a partir dos
   commits e PRs desde a versão anterior.
2. **Projetos gerados: CI/CD de origem** (`templates/java-maven/.github/workflows/ci.yml`).
   Em cada push e PR corre `mvn verify`; em cada tag `v*`, se a verificação passou, publica
   o `.jar` numa GitHub Release do projeto.
3. **Projetos gerados: `.editorconfig` e `.pre-commit-config.yaml`.** O pre-commit faz
   verificações rápidas (espaços no fim das linhas, fim de ficheiro, YAML/XML válidos,
   conflitos esquecidos, ficheiros grandes) e o Checkstyle com as regras do projeto. O
   `harness new` instala os hooks se o pre-commit existir no PC.
4. **Os testes não correm no pre-commit**, de propósito: às vezes é útil fazer commit de um
   teste que mostra um bug (discussão da t5). Correm no `mvn verify` e na CI.
5. O `harness init` oferece estes ficheiros também aos projetos existentes (só se faltarem).

## Alternativas consideradas

| Alternativa | Porque não |
|---|---|
| **Deploy num servidor** (Heroku, Render...) | Não se aplica: nem a harness nem o template são serviços web. |
| **Publicar no PyPI** (`pip install`) | Exige conta e empacotamento Python; desproporcionado para o âmbito. |
| **Publicar a imagem Docker no GitHub Container Registry** | Útil, mas mais complexo (permissões, versões das imagens por projeto). Fica como trabalho futuro. |
| **Correr os testes no pre-commit** | Torna cada commit lento e impede commits de testes que mostram bugs. |
| **Actions de terceiros para criar releases** | O `gh` já vem nos runners do GitHub; menos dependências externas. |

## Consequências

- **+** Criar uma tag passa a publicar uma versão testada, sem passos manuais (as tags das
  fases já faziam parte do processo).
- **+** Qualquer projeto criado com a harness nasce com CI, CD, EditorConfig e pre-commit.
- **+** Um commit com uma violação de estilo é bloqueado antes de sair do PC (testado: um
  `import java.util.*` impede o commit).
- **−** A release corre os testes todos antes de publicar (vários minutos, por causa dos
  testes com Docker).
- **−** Os hooks do pre-commit são descarregados da internet no primeiro uso.
- **−** Em projetos existentes sem as ferramentas no pom, o `mvn verify` da CI só corre os
  testes (o Checkstyle continua a correr no pre-commit e no `harness check`).
