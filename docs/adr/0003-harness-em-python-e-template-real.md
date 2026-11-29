# ADR 0003 — Harness em Python e template como projeto real

- **Estado:** aceite
- **Data:** 2026-11-29

## Contexto

Há duas decisões ligadas sobre como a harness em si é construída:

1. **Em que linguagem escrever a harness** (os comandos `new`, `check`, `fix`). O trabalho
   dela é sobretudo "cola": copiar pastas, substituir texto, correr `git`, `mvn` e
   `docker`, ler relatórios XML e falar com o modelo de IA por HTTP.
2. **Como personalizar o template** no `harness new`: o projeto novo precisa de outro
   `groupId`, `artifactId` e package Java.

## Decisão

### 1. Python, só com a biblioteca standard

A harness é escrita em **Python ≥ 3.11 sem dependências externas**: `argparse` (CLI),
`pathlib` e `shutil` (ficheiros), `re` (validação), `subprocess` (git, mvn, docker),
`unittest` (testes). Mais tarde: `xml.etree` (relatórios), `urllib` (Ollama), `tomllib`
(configuração).

O código separa o terminal da lógica: `cli.py` só trata dos argumentos e mensagens;
`scaffold.py` (e depois `check`/`fix`) faz o trabalho e pode ser testado diretamente.

### 2. O template é um projeto Maven real

Em vez de marcadores como `{{group_id}}`, o template usa valores reais
(`pt.ulisboa.fc.pes.grupocanja`, `exemplo`) e **compila sozinho**. O `harness new` conhece
esses valores e substitui-os:

- no `pom.xml`, só as tags `<groupId>` e `<artifactId>` do próprio projeto (as dos plugins
  ficam intactas);
- nos `.java`, o package;
- e move as pastas do package para o caminho novo.

## Alternativas consideradas

| Alternativa | Porque não |
|---|---|
| **Harness em Java/Maven** | Mais coerente com a stack dos projetos, mas mais verbosa para scripting, precisa de compilar antes de correr e não tem HTTP/JSON tão simples. Com o prazo, o Python é mais rápido de escrever. |
| **Template com marcadores** `{{...}}` | Explícito, mas o template deixa de compilar sozinho: só se testaria gerando um projeto. Com valores reais, `mvn verify` corre diretamente no template (e a CI faz isso). |

## Consequências

- **+** Basta ter Python instalado para correr a harness; não há `pip install`.
- **+** O template é testável diretamente (`cd templates/java-maven && mvn verify`), e a CI
  verifica-o em cada push.
- **+** Os testes da harness (`tests/`) correm em segundos e incluem gerar um projeto e
  correr `mvn verify` nele.
- **−** A harness não segue as mesmas ferramentas de qualidade que impõe (Checkstyle/PMD são
  de Java). Mitigação: testes `unittest` e CI; um linter Python (ex.: ruff) fica como
  trabalho futuro.
- **−** A substituição depende de conhecer os valores do template: se alguém mudar o
  `groupId` do template, tem de atualizar as constantes em `scaffold.py`. Os testes
  ("não sobra nenhuma referência ao template") apanham esse esquecimento.
