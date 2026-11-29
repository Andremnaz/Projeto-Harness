# Erros no `buggy-shop`

O `buggy-shop` é uma pequena loja (produtos, carrinho, desconto, stock, pagamento) com
**erros de propósito**. Serve para:

- demonstrar o `harness check` (tem de encontrar todos);
- avaliar o `harness fix` (quantos corrige sozinho, quantos deixa como aviso);
- testes de integração da harness.

Foi criado com o próprio `harness new` (sem Git, por estar dentro deste repositório).

> Esta lista fica **fora** da pasta `buggy-shop/` de propósito para o agente apenas ver a pasta do projeto, por isso não pode "copiar as respostas".

## Os erros

| # | Ferramenta | Ficheiro | Erro | Dificuldade |
|---|---|---|---|---|
| 1 | Checkstyle (AvoidStarImport) | `Carrinho.java:3` | `import java.util.*` | fácil |
| 2 | Checkstyle (NeedBraces) + PMD (ControlStatementBraces) | `Carrinho.java:13` | `if` sem chavetas | fácil |
| 3 | PMD (UnusedLocalVariable) | `Carrinho.java:24` | variável `numeroDeItens` nunca usada | fácil |
| 4 | Checkstyle (UnusedImports) + PMD (UnnecessaryImport) | `Desconto.java:3` | `import java.util.List` não usado | fácil |
| 5 | Checkstyle (MethodName) + PMD (MethodNamingConventions) | `Relatorio.java:41` | método `Total_Centimos` fora da convenção | fácil (mas mudar o nome obriga a mudar quem o chama) |
| 6 | CPD | `Relatorio.java` | `resumoDiario` e `resumoSemanal` têm 15 linhas iguais | médio (refactoring para um método comum) |
| 7 | Teste `DescontoTest.descontoExatamenteEm100Euros` | `Desconto.java` | `>` em vez de `>=`: em exatamente 100 € não há desconto | médio (bug local, um ficheiro) |
| 8 | Teste `CheckoutTest.compraRecusadaNaoAlteraStock` | `Checkout.java` (+ `Stock`, `Pagamento`) | o stock é retirado **antes** de o pagamento ser confirmado; uma compra recusada deixa o stock errado | **difícil** (regra de negócio, várias classes) |

Alguns erros são apanhados por mais do que uma ferramenta (ex.: o 2, o 4 e o 5 aparecem no
Checkstyle e no PMD). O `check` deve mostrá-los todos; o `fix` deve tratá-los como um só.

## Resultado esperado

```bash
cd examples/buggy-shop
mvn verify          # falha logo nos testes (2 de 9)
```

Em modo diagnóstico (o que o `harness check` vai usar), todas as ferramentas correm:

```bash
mvn verify -Dmaven.test.failure.ignore=true -Dcheckstyle.failOnViolation=false \
    -Dpmd.failOnViolation=false -Dcpd.failOnViolation=false
```

- Testes: 9, falhas: 2
- Checkstyle: 4 violações
- PMD: 4 violações
- CPD: 1 duplicação

## O que se espera do `harness fix`

- **Corrigir sozinho:** 1, 2, 3, 4, 7 (um ficheiro, alteração pequena, testes confirmam).
- **Talvez:** 5 e 6 (alteração maior; depende dos limites do `harness.yaml`).
- **Só avisar:** 8 (envolve várias classes e uma regra de negócio: "uma compra recusada não
  altera o stock"). O aviso deve dizer que teste falhou, que classes estão envolvidas e
  uma hipótese.
