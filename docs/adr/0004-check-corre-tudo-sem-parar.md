# ADR 0004 — O check corre todas as ferramentas, sem parar no primeiro erro

- **Estado:** aceite
- **Data:** 2026-11-29

## Contexto

O `mvn verify` normal pára no primeiro problema: se um teste falha, o Checkstyle, o PMD e
o CPD nunca chegam a correr. Isso é o comportamento certo para uma build (um commit com
problemas tem de falhar), mas é mau para um diagnóstico: o programador, e sobretudo o
agente do `harness fix`, veriam um erro de cada vez e precisariam de várias voltas só para
descobrir tudo o que está mal.

Além disso, cada ferramenta escreve o resultado num formato diferente (XML do surefire,
Checkstyle, PMD, CPD, JaCoCo, e a saída do terminal para a compilação).

## Decisão

O `harness check` corre o Maven em **modo diagnóstico**:

```bash
mvn -B verify -Dmaven.test.failure.ignore=true -Dcheckstyle.failOnViolation=false \
    -Dpmd.failOnViolation=false -Dcpd.failOnViolation=false
```

- As falhas deixam de parar a build; o Maven corre tudo e deixa todos os relatórios em
  `target/`.
- O `harness/diagnose.py` lê esses relatórios e converte-os numa **lista única de
  problemas** (ferramenta, ficheiro, linha, regra, mensagem), com caminhos relativos ao
  projeto. É o veredicto da harness, e não o código de saída do Maven, que decide se há
  problemas.
- Para isto funcionar, o `pom.xml` do template **não** escreve
  `<failOnViolation>true</failOnViolation>` no Checkstyle: a configuração no pom ganha à
  linha de comandos, e `true` já é o valor por defeito.
- Antes de correr, o `target/` é apagado, para nenhum relatório antigo se fazer passar
  por novo.
- Uma ferramenta só conta como verificada se deixou o seu relatório: sem relatório, o
  resultado é "não verificado", nunca "sem problemas".

## Alternativas consideradas

| Alternativa | Porque não |
|---|---|
| **Usar o `mvn verify` normal** | Um erro de cada vez; o agente precisaria de várias voltas só para ver o que está mal. |
| **Correr cada ferramenta à parte** (`mvn checkstyle:check`, `mvn pmd:check`, ...) | Várias execuções do Maven (mais lento) e mais casos a tratar. Com as opções `-D`, basta uma. |
| **Ler só a saída do terminal** | Formato pensado para humanos e diferente em cada ferramenta (e até na língua do sistema). Os XML são estáveis e completos. |

## Consequências

- **+** Todos os problemas aparecem de uma vez, num formato único que o relatório e o
  agente usam.
- **+** O `mvn verify` normal continua igual: um commit com problemas continua a falhar
  (na CI e no pre-commit).
- **+** Testável sem o Maven: os testes usam relatórios XML reais guardados em
  `tests/fixtures/`.
- **−** Se a **compilação** falhar, nem assim os testes e as análises correm (não há código
  compilado). O relatório diz "não correu (a compilação falhou)".
- **−** Depende dos nomes das propriedades dos plugins (`checkstyle.failOnViolation`,
  etc.). Se um plugin mudar, o teste de integração com o `buggy-shop` apanha.
