# Limitações

O que a harness não faz, o que não foi testado e os compromissos que aceitámos. As decisões
por trás de cada compromisso estão nos [ADRs](adr/).


## Sandbox (Docker)

- Os contentores **partilham o kernel** do sistema: o isolamento é menor do que numa máquina
  virtual. Uma falha de segurança no kernel poderia permitir sair do contentor (ADR 0002).
- A **primeira** construção da imagem de cada projeto precisa de **internet** e demora 1–2
  minutos. Depois disso, tudo corre offline (`--network none`).
- Cada projeto tem a sua imagem (o nome muda quando o `pom.xml`, o `checkstyle.xml` ou o
  `Dockerfile` mudam). As imagens antigas **acumulam-se** e ocupam espaço em disco; limpam-se
  com `docker images "harness-*" -q | xargs -r docker rmi`.
- As dependências são descarregadas num **mini-projeto** com o `pom.xml` do projeto. Uma
  dependência que só seja resolvida em tempo de execução (por um plugin pouco comum) pode
  faltar offline; o aquecimento mostra um `AVISO` no `docker build` e o `check` mostra o
  erro do Maven.

## 4. `harness check`

- Se a **compilação falhar**, o Maven não chega a correr os testes nem as análises (não há
  código compilado). O relatório diz "não correu (a compilação falhou)".
- Em projetos existentes sem o Checkstyle no pom, o Checkstyle é chamado pela linha de
  comandos e usa o **motor que vem com o plugin** (mais antigo do que o do template), que
  pode não reconhecer sintaxe Java muito recente.
- No terminal aparecem **todos** os problemas. Num projeto grande, com centenas de
  violações, a lista fica muito comprida (o relatório completo está em
  `target/harness-report.md`).

## 5. `harness fix` (o agente)

- **Modelo pequeno e local.** O `qwen2.5-coder:7b` corrige menos do que um modelo de topo.
  No `buggy-shop` resolveu 8 dos 11 problemas; o `import java.util.*` do `Carrinho` nunca
  foi corrigido sem partir a compilação (ver "Resultados com o modelo real" no README).
- **Lento e pesado sem GPU.** No nosso PC (sem GPU), o `fix` do `buggy-shop` demorou cerca
  de 29 minutos e usou o processador a 100% (calor, ruído, bateria). O modelo
  `qwen2.5-coder:3b` é mais leve. Também se pode usar o Ollama de outra máquina com
  `OLLAMA_HOST` (mas aí o código sai do PC).
- **Não é determinístico entre máquinas.** Mesmo com `temperature: 0`, o mesmo modelo pode
  responder de forma diferente noutro processador. Não afeta a segurança: quem decide se uma
  correção é aceite é o `check`, que é reproduzível.
- **As hipóteses podem estar erradas.** No teste real, a hipótese para o checkout culpou o
  `Stock.retirar`, quando o erro é a ordem das operações no `Checkout`. Por isso aparecem
  sempre marcadas como hipótese.
- **Triagem por heurística.** Um teste a falhar que use mais de `max_classes_envolvidas`
  classes passa a aviso. Pode avisar um caso simples ou tentar um caso difícil (neste
  último, o `check` rejeita a correção se ela não resolver).
- **Um ficheiro de cada vez.** Uma correção que exija alterar dois ficheiros (ex.: mudar o
  nome de um método usado noutra classe) é rejeitada, porque o outro ficheiro continua a
  não compilar.
- O modelo recebe o **ficheiro inteiro**. Ficheiros muito grandes podem não caber no
  contexto do modelo.
- O `fix` exige um **repositório Git sem alterações por gravar**, e com progresso parcial
  pode fazer vários commits pequenos para o mesmo ficheiro.

## 6. `harness init`

- **Não atualiza ficheiros que já existem.** Um projeto que passou pelo `init` não recebe as
  melhorias feitas depois no template (ex.: a correção do Dockerfile do issue #6). É preciso
  apagar o ficheiro e voltar a correr o `init`.
- **Não altera o `pom.xml`** (de propósito, ADR 0005). Por isso o `mvn verify` "normal" do
  utilizador, e a CI do projeto, não correm as ferramentas de qualidade que faltem no pom:
  só o `harness check` e o pre-commit as correm.

## 7. Entrega contínua

- A release automática da harness só corre se a **tag for criada depois** de o commit com o
  `release.yml` estar no `main` (as tags `v0.5.0` e `v0.6.0` foram criadas antes disso e não
  têm release).
- O `ci.yml` dos **projetos gerados** (incluindo a publicação do `.jar` por tag) foi
  validado como YAML e por testes, mas **não foi executado num repositório real** no GitHub.

## 8. A própria harness

- A harness exige qualidade aos projetos (Checkstyle, PMD), mas o seu código Python **não
  tem linter** (ex.: ruff). A qualidade é garantida pelos testes e pela CI (ADR 0003).
- Os testes de integração (Maven e Docker reais) tornam a CI lenta: 5–7 minutos por
  execução, porque as imagens são construídas de raiz em cada máquina do GitHub.
- A **proteção do branch `main`** (obrigar a PR) não está ativa: num repositório privado de
  uma conta gratuita, o GitHub não a aplica. A regra "nada vai diretamente para o `main`" é
  cumprida por acordo.

## Problemas encontrados durante o desenvolvimento

Registamos aqui o que correu mal, porque também mostra porque é que certas regras existem.

| Problema | Como foi encontrado | O que fizemos |
|---|---|---|
| O Checkstyle escreve no terminal linhas iguais às dos erros de compilação, e eram contadas duas vezes (15 em vez de 11 problemas) | Teste de integração com o Maven real | Só se procuram erros de compilação quando o Maven diz `COMPILATION ERROR`; teste para o caso |
| O Dockerfile corria os testes do projeto: em projetos com erros, a imagem nem se construía | Ao ligar o `check` à sandbox | A imagem passou a ter só as ferramentas, e o código entra com `-v` |
| Uma ferramenta sem relatório aparecia como "✓ sem problemas" | Ao pensar em projetos existentes | Estado "– não verificado" |
| Regra "tudo ou nada" no `fix`: com o modelo real, 11 → 9 problemas | Teste com o `qwen2.5-coder:7b` | Progresso parcial: 11 → 3 (ADR 0006) |
| Dois agentes JaCoCo rebentavam a JVM dos testes num projeto de um guião ([issue #6](https://github.com/Andremnaz/Projeto-Harness/issues/6)) | `harness init` num projeto real da cadeira | Aquecimento em passos independentes; teste de integração |


