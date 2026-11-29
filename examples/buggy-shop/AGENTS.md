# Instruções para agentes de IA

Este ficheiro explica a um agente de IA (ou a um programador novo) como trabalhar neste
projeto. Foi gerado pela harness e é lido pelo comando `harness fix`.

## O projeto

- Java 21, gerido com Maven (`pom.xml`).
- Código em `src/main/java`, testes em `src/test/java` (JUnit 5).
- As classes `App` e `AppTest` são **exemplos** gerados pela harness e podem ser substituídas.

## Validar uma alteração

Antes de dizer que uma tarefa está concluída, corre:

```bash
mvn verify
```

ou, dentro da sandbox (sem rede):

```bash
docker run --rm --network none -u "$(id -u):$(id -g)" -v "$PWD":/app <imagem>
```

O `mvn verify` compila, corre os testes, mede a cobertura (JaCoCo) e verifica o estilo
(Checkstyle) e as más práticas (PMD/CPD). **Uma tarefa só está concluída quando termina em
`BUILD SUCCESS`.**

## Regras

1. **Não alteres** `pom.xml`, `checkstyle.xml`, `Dockerfile` nem `.github/`. São a
   configuração do projeto, não código.
2. **Não alteres os testes** (`src/test/`) para os fazer passar. Se um teste falha, corrige
   o código em `src/main/`.
3. **Não desligues regras** de qualidade (por exemplo com `@SuppressWarnings` ou
   comentários `CHECKSTYLE:OFF`).
4. Faz **alterações pequenas**: uma correção de cada vez, num só ficheiro sempre que possível.
5. Trabalha num **branch próprio**, nunca diretamente no `main`. Cada correção é um commit
   com uma mensagem `tipo: descrição` (ex.: `fix: import em falta em App.java`).
6. Se um problema exigir alterar vários ficheiros ou perceber regras de negócio, **não
   tentes adivinhar**: descreve o problema e a tua hipótese, e deixa a decisão a um humano.

## Estilo (resumo do `checkstyle.xml`)

- Indentação com espaços, sem tabs; linhas até 100 caracteres; linha vazia no fim do ficheiro.
- Sem imports não usados nem `import x.*`.
- Nomes: `MinhaClasse`, `meuMetodo`, `minhaVariavel`, `MINHA_CONSTANTE`.
- `if`/`for`/`while` sempre com chavetas; sem blocos vazios.
