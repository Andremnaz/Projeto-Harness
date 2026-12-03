# ADR 0006 — O agente: modelo local, limites impostos pela harness, corrigir o seguro e avisar o resto

- **Estado:** aceite
- **Data:** 2026-12-02

## Contexto

O enunciado pede que a harness apoie um agente de desenvolvimento. Um agente de IA escreve
código depressa, mas pode errar, "inventar", ou fazer batota (por exemplo, mudar os testes
ou desligar as regras de estilo para a build passar). Também queríamos que funcionasse sem
contas nem custos e sem enviar o código para fora da máquina.

## Decisão

1. **Modelo aberto local (Ollama), agente próprio.** O `harness fix` fala com o Ollama por
   HTTP (`harness/llm.py`). Não usamos Claude Code, Codex, etc.: o ciclo do agente é código
   nosso (`harness/agent.py`). O modelo **só devolve texto** (o ficheiro corrigido): nunca
   corre comandos nem mexe em ficheiros.
2. **Os limites são impostos pela harness, não pedidos ao modelo.** Estão no
   `harness.toml` de cada projeto e são verificados por `harness/policy.py` antes de
   qualquer alteração tocar no projeto: que ficheiros pode alterar (nunca os testes nem a
   configuração), máximo de linhas por correção, texto proibido (`@SuppressWarnings`,
   `CHECKSTYLE:OFF`, ...). Formato TOML porque o Python lê-o sem dependências (`tomllib`).
3. **O juiz é o `check`, não o modelo.** Cada proposta aceite pela política é gravada e o
   projeto é verificado outra vez (na sandbox Docker). Há commit se compila, ficaram
   **menos** problemas nesse ficheiro **e não apareceu nenhum novo** (progresso parcial: o
   que falta é tentado a seguir, em cima do ficheiro melhorado). Senão, a alteração é
   desfeita e tenta-se de novo com o motivo da falha; ao fim de
   `max_tentativas_por_problema` falhas seguidas, o que falta passa a aviso.

   *Revisto a 2026-12-03 com dados reais.* A primeira versão exigia que **todos** os
   problemas do ficheiro ficassem resolvidos numa só resposta. Com o `qwen2.5-coder:7b`, o
   modelo resolvia metade de cada vez e tudo era deitado fora (11 → 9 problemas). Com
   progresso parcial, no mesmo projeto: 11 → 3 (ver README, "Resultados com o modelo real").
   A segurança é a mesma: continua a ser obrigatório compilar e não criar problemas novos.
4. **Triagem determinística: corrigir o seguro, avisar o resto** (`harness/triage.py`).
   Passam a aviso: ferramentas em `so_avisar` (ex.: código duplicado), ficheiros
   protegidos, e testes a falhar que usam mais de `max_classes_envolvidas` classes do
   projeto (sinal de regra de negócio entre várias classes). Os avisos levam os factos
   (teste, mensagem, ficheiros) e uma **hipótese do modelo, marcada como hipótese**.
5. **Tudo num branch.** As correções ficam em `harness/fix-<data>`, um commit cada. No fim
   a harness volta ao branch original: o código do utilizador só muda quando ele rever e
   fizer merge.
6. **O fix exige a sandbox por defeito**: o código proposto pelo modelo é executado pelo
   Maven nos testes. Sem Docker, só com `--sem-docker` explícito.

## Alternativas consideradas

| Alternativa | Porque não |
|---|---|
| **Claude Code / Codex / OpenAI** | Melhores modelos, mas exigem conta e chave, custam dinheiro, o código sai da máquina e o professor não conseguiria avaliar sem conta. |
| **Agente pronto (Aider, OpenCode) com Ollama** | Funcionaria, mas os limites ficariam nas mãos da ferramenta; com um ciclo nosso, cada regra é código nosso, testado e explicável. |
| **Deixar o modelo decidir o que é difícil** | Imprevisível e impossível de testar. Regras simples na harness dão sempre a mesma decisão. |
| **Pedir ao modelo que respeite as regras (só no prompt)** | Um modelo pode ignorar instruções. As regras no prompt ajudam, mas quem as garante é a `policy.py` e o `check`. |
| **YAML para a configuração** | Precisaria do PyYAML (dependência). O TOML lê-se com a biblioteca standard. |

## Consequências

- **+** Com estes limites, até um modelo fraco é seguro: no pior caso não corrige nada,
  mas nunca aceita uma alteração que parta o projeto ou que faça batota.
- **+** Testável sem o Ollama: os testes usam um modelo falso (stub) com respostas fixas,
  incluindo uma que tenta batota (rejeitada) e uma que não compila (desfeita).
- **+** Sem contas, custos ou envio de código para fora da máquina.
- **−** Um modelo pequeno, em CPU, é lento (pode demorar minutos por correção) e corrige
  menos do que um modelo de topo.
- **−** A triagem por número de classes é uma heurística: pode avisar um caso simples ou
  tentar um caso difícil. Neste último, o `check` rejeita a correção se ela não resolver.
- **−** A hipótese dos avisos pode estar errada; por isso aparece sempre marcada como tal.
  No teste real, a hipótese para o checkout estava de facto errada.
- **−** Progresso parcial pode gerar vários commits pequenos para o mesmo ficheiro (o que,
  em Git, é boa prática: um commit por propósito).
