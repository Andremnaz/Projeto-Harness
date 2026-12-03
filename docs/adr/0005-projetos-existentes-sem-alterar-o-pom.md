# ADR 0005 — Suportar projetos existentes sem alterar o pom.xml do utilizador

- **Estado:** aceite
- **Data:** 2026-11-30

## Contexto

A harness tem de servir projetos **novos** (`harness new`) e projetos que **já existem**
(por exemplo, um trabalho de outra cadeira, inacabado). Um projeto existente:

- não tem `Dockerfile`, por isso não há sandbox;
- muitas vezes não tem Checkstyle, PMD nem JaCoCo no `pom.xml`, e esses relatórios nunca
  são gerados;
- pode usar outra versão de Java, JUnit 4 em vez de 5, e dependências próprias.

Antes desta decisão, o `check` mostrava "✓ sem problemas" para as ferramentas que nem
sequer tinham corrido, o que era enganador.

## Decisão

1. **Comando `harness init`**: acrescenta ao projeto só o que falta (`Dockerfile`,
   `.dockerignore`, `checkstyle.xml`, `AGENTS.md`, e `target/` no `.gitignore`).
   **Nunca escreve por cima** de ficheiros do utilizador e **não altera o `pom.xml`**.
   Correr duas vezes não muda nada.
2. **O `check` chama as ferramentas em falta pela linha de comandos**, com versões fixas
   (ex.: `org.apache.maven.plugins:maven-pmd-plugin:3.26.0:check`), em vez de as exigir no
   pom. Num projeto criado pela harness, o pom já as tem e o comando não muda.
3. **O Dockerfile aquece a cache com o pom do projeto** (as dependências dele, e o teste
   vazio escrito para JUnit 5 ou JUnit 4), e descarrega as mesmas ferramentas com as
   mesmas versões. Um teste garante que as versões são iguais no `diagnose.py`, no pom do
   template e no Dockerfile.
4. **"Não verificado" em vez de ✓**: uma ferramenta sem relatório nunca aparece como "sem
   problemas".
5. **Fora do âmbito**, com mensagem clara: projetos Gradle e projetos Maven com vários
   módulos.

## Alternativas consideradas

| Alternativa | Porque não |
|---|---|
| **O `init` acrescenta os plugins ao `pom.xml`** | Editar o XML de um pom que não conhecemos é arriscado (formatação, configurações existentes, conflitos de versões) e altera um ficheiro central do utilizador sem ele pedir. |
| **Mostrar o excerto de pom para o utilizador copiar** | Simples, mas obriga a um passo manual e o `check` não funcionaria até ele o fazer. |
| **Só suportar projetos criados com `harness new`** | Deixaria de fora metade do objetivo do projeto ("projetos novos ou inacabados"). |

## Consequências

- **+** O `check` funciona em qualquer projeto Maven de um módulo, mesmo antes do `init`
  (sem Checkstyle, que precisa do `checkstyle.xml`, e sem sandbox).
- **+** Os ficheiros do utilizador ficam como estavam; o que a harness acrescenta é visível
  e fica para ele decidir se faz commit.
- **+** Testado com um projeto "alheio" (`tests/fixtures/projeto-existente`: JUnit 4,
  Java 17, sem ferramentas no pom), no PC e no Docker.
- **−** O `mvn verify` "normal" do utilizador continua sem as verificações de qualidade:
  só o `harness check` as corre. Quem quiser tê-las sempre tem de as pôr no pom.
- **−** O Checkstyle chamado pela linha de comandos usa o motor que vem com o plugin
  (mais antigo do que o do template), que pode não perceber sintaxe Java muito recente.
- **−** Combinar as ferramentas do pom com as da harness tem armadilhas. Exemplo real
  (issue #6, encontrado ao testar um projeto de um guião): com o JaCoCo já no pom, o
  aquecimento da imagem juntava um segundo agente de cobertura, a JVM dos testes rebentava
  e a imagem ficava sem o plugin do `.jar`. Corrigido com um aquecimento em passos
  independentes e com a regra "nunca dois `prepare-agent`"; há um teste de integração
  para este caso (`tests/fixtures/projeto-com-jacoco`).
- **−** Projetos com configurações invulgares (ex.: `argLine` do surefire sem `@{argLine}`)
  podem ficar sem cobertura. Gradle e vários módulos não são suportados.
