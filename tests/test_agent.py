"""Testes do agente (harness/agent.py) e do cliente do modelo (harness/llm.py).

O modelo verdadeiro (Ollama) é lento e não é determinístico, por isso os testes usam um
MODELO FALSO: uma lista de respostas pré-definidas. Assim testa-se o que é da
harness, que é o que importa:
    - extrair o código da resposta do modelo;
    - REJEITAR propostas que violem os limites (ex.: @SuppressWarnings);
    - só aceitar uma correção se o check (o Maven) confirmar que resolveu sem estragar;
    - trabalhar num branch e deixar o branch original intacto;
    - passar a aviso o que não se consegue (ou não se deve) corrigir.

O teste de ponta a ponta corre o Maven a sério numa cópia do buggy-shop (com git init).
"""

import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from harness import agent, diagnose, llm, triage
from harness.diagnose import Diagnostico, Problema

RAIZ = Path(__file__).resolve().parent.parent
BUGGY_SHOP = RAIZ / "examples" / "buggy-shop"


# ---------------------------------------------------------------- modelo falso "esperto"

def _ficheiro_e_codigo(prompt):
    nome = re.search(r"Current content of `([^`]+)`", prompt).group(1)
    return nome, prompt.rsplit("```java\n", 1)[1].rsplit("```", 1)[0]


def corrige_como_um_humano(prompt):
    """Devolve as correções certas para o buggy-shop (o que um bom modelo faria)."""
    nome, c = _ficheiro_e_codigo(prompt)
    if nome.endswith("Desconto.java"):
        c = c.replace("import java.util.List;\n\n", "").replace(
            "totalCentimos > LIMIAR_CENTIMOS", "totalCentimos >= LIMIAR_CENTIMOS")
    elif nome.endswith("Carrinho.java"):
        c = c.replace("import java.util.*;", "import java.util.Collections;\n"
                      "import java.util.LinkedHashMap;\nimport java.util.Map;")
        c = c.replace("        if (quantidade <= 0)\n            throw new IllegalArgumentException("
                      "\"quantidade tem de ser positiva\");\n",
                      "        if (quantidade <= 0) {\n            throw new IllegalArgumentException("
                      "\"quantidade tem de ser positiva\");\n        }\n")
        c = c.replace("        int numeroDeItens = 0;\n", "")
    elif nome.endswith("Relatorio.java"):
        c = c.replace("Total_Centimos", "totalCentimos")
    return "Here is the fixed file:\n```java\n" + c + "```\n"


def faz_batota(prompt):
    """Tenta "calar" as regras em vez de corrigir: a política tem de rejeitar."""
    _, c = _ficheiro_e_codigo(prompt)
    return "```java\n" + c.replace("public", '@SuppressWarnings("all")\npublic', 1) + "```"


def estraga_o_codigo(prompt):
    """Devolve código que não compila: o check tem de rejeitar e a harness desfazer."""
    _, c = _ficheiro_e_codigo(prompt)
    return "```java\n" + c.replace("return", "retrun", 1) + "```"


def so_o_import_do_desconto(prompt):
    """Como o modelo real fez: tira o import mas esquece o >= (resolve só parte)."""
    nome, c = _ficheiro_e_codigo(prompt)
    return "```java\n" + c.replace("import java.util.List;\n\n", "") + "```"


def so_o_maior_ou_igual_do_desconto(prompt):
    _, c = _ficheiro_e_codigo(prompt)
    return "```java\n" + c.replace("totalCentimos > LIMIAR", "totalCentimos >= LIMIAR") + "```"


def hipotese(_prompt):
    return "Hipótese: o stock é retirado antes de o pagamento ser confirmado."


# ---------------------------------------------------------------- unitários

class TestExtrairCodigo(unittest.TestCase):

    def test_bloco_java(self):
        resposta = "Aqui está:\n```java\npublic class A {\n}\n```\nEspero que ajude."
        self.assertEqual("public class A {\n}\n", agent.extrair_codigo(resposta))

    def test_varios_blocos_usa_o_maior(self):
        resposta = "```java\nclass X {}\n```\ne\n```java\npublic class A {\n    int x;\n}\n```"
        self.assertIn("int x;", agent.extrair_codigo(resposta))

    def test_sem_bloco_mas_so_codigo(self):
        self.assertEqual("package a;\n\nclass A {}\n",
                         agent.extrair_codigo("package a;\n\nclass A {}"))

    def test_resposta_sem_codigo(self):
        self.assertIsNone(agent.extrair_codigo("Não consigo corrigir isto."))


class TestAvaliar(unittest.TestCase):
    """Aceita-se se compila, resolveu PELO MENOS UM problema e não apareceu nenhum novo
    (progresso parcial). _avaliar devolve (resolvidos, motivo da rejeição ou None)."""

    def setUp(self):
        self.alvo = Problema("checkstyle", "m", "src/main/A.java", 3, "NeedBraces")
        self.alvo2 = Problema("pmd", "m", "src/main/A.java", 8, "UnusedLocalVariable")
        self.outro = Problema("pmd", "m", "src/main/B.java", 9, "UnusedLocalVariable")
        self.antes = Diagnostico([self.alvo, self.alvo2, self.outro], compilou=True)
        self.tarefa = triage.Tarefa("src/main/A.java", [self.alvo, self.alvo2])

    def test_resolveu_tudo(self):
        resolvidos, motivo = agent._avaliar(self.antes, Diagnostico([self.outro], compilou=True),
                                            self.tarefa)
        self.assertIsNone(motivo)
        self.assertEqual([self.alvo, self.alvo2], resolvidos)

    def test_resolveu_parte_e_aceite(self):
        depois = Diagnostico([self.alvo2, self.outro], compilou=True)
        resolvidos, motivo = agent._avaliar(self.antes, depois, self.tarefa)
        self.assertIsNone(motivo)
        self.assertEqual([self.alvo], resolvidos)

    def test_nao_resolveu_nenhum(self):
        resolvidos, motivo = agent._avaliar(self.antes, self.antes, self.tarefa)
        self.assertEqual([], resolvidos)
        self.assertIn("não resolveu nenhum", motivo)

    def test_criou_problemas_novos_mesmo_resolvendo_outros(self):
        novo = Problema("teste", "falhou", "src/test/ATest.java", 5, "ATest.x")
        depois = Diagnostico([self.outro, novo], compilou=True)
        _, motivo = agent._avaliar(self.antes, depois, self.tarefa)
        self.assertIn("criou problemas novos", motivo)

    def test_nao_compila(self):
        depois = Diagnostico([Problema("compilacao", "erro", "src/main/A.java", 1)],
                             compilou=False)
        _, motivo = agent._avaliar(self.antes, depois, self.tarefa)
        self.assertIn("não compila", motivo)

    def test_mudar_de_linha_nao_conta_como_problema_novo(self):
        mudou_de_linha = Problema("pmd", "m", "src/main/B.java", 7, "UnusedLocalVariable")
        _, motivo = agent._avaliar(self.antes, Diagnostico([mudou_de_linha], compilou=True),
                                   self.tarefa)
        self.assertIsNone(motivo)


class TestPrompt(unittest.TestCase):

    def test_inclui_problemas_regras_teste_e_ficheiro(self):
        p = Problema("teste", "expected: <9000> but was: <10000>",
                     "src/test/java/pt/ulisboa/fc/pes/buggyshop/DescontoTest.java", 16,
                     "DescontoTest.descontoExatamenteEm100Euros")
        tarefa = triage.Tarefa("src/main/java/pt/ulisboa/fc/pes/buggyshop/Desconto.java", [p])
        prompt = agent.construir_prompt(BUGGY_SHOP, tarefa, "CONTEUDO", "não compilou")
        self.assertIn("expected: <9000> but was: <10000>", prompt)
        self.assertIn("void descontoExatamenteEm100Euros", prompt)   # o código do teste
        self.assertIn("Tests are correct and cannot be changed", prompt)
        self.assertIn("previous attempt was rejected: não compilou", prompt)
        self.assertTrue(prompt.rstrip().endswith("CONTEUDO\n```"))


class TestModeloOllama(unittest.TestCase):

    def test_ollama_desligado_nao_esta_disponivel(self):
        self.assertFalse(llm.ModeloOllama("x", url="http://127.0.0.1:9").disponivel())

    def test_erro_claro_quando_nao_responde(self):
        with self.assertRaisesRegex(llm.ErroModelo, "ollama run x"):
            llm.ModeloOllama("x", url="http://127.0.0.1:9", timeout=2).perguntar("olá")


# ---------------------------------------------------------------- ponta a ponta

def _projeto_git(destino):
    """Cópia do buggy-shop com um repositório Git próprio (o fix trabalha em branches)."""
    pasta = Path(destino) / "loja"
    shutil.copytree(BUGGY_SHOP, pasta, ignore=shutil.ignore_patterns("target"))
    for comando in (["git", "init", "-q", "-b", "main"], ["git", "add", "."],
                    ["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
        subprocess.run(comando, cwd=pasta, check=True)
    return pasta


def _git(pasta, *args):
    return subprocess.run(["git", *args], cwd=pasta, capture_output=True, text=True,
                          check=True).stdout


class TestRecusa(unittest.TestCase):

    def test_pasta_sem_git(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(agent.ErroFix, "não é um repositório Git"):
                agent.corrigir(tmp, llm.ModeloFalso([]))

    def test_alteracoes_por_gravar(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = _projeto_git(tmp)
            (pasta / "pom.xml").write_text("alterado")
            with self.assertRaisesRegex(agent.ErroFix, "alterações por gravar"):
                agent.corrigir(pasta, llm.ModeloFalso([]))


@unittest.skipIf(shutil.which("mvn") is None, "Maven não instalado")
class TestFixBuggyShop(unittest.TestCase):
    """O ciclo completo, com o Maven real e o modelo falso."""

    def test_corrige_o_seguro_rejeita_batota_e_avisa_o_resto(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = _projeto_git(tmp)
            main_antes = _git(pasta, "rev-parse", "main")
            modelo = llm.ModeloFalso([faz_batota] + [corrige_como_um_humano] * 3
                                     + [hipotese] * 2)
            r = agent.corrigir(pasta, modelo, executar=diagnose.executar_local,
                               avisar=lambda m: None)

            # 3 correções, cada uma num commit, no branch do fix.
            self.assertEqual({"Desconto.java", "Carrinho.java", "Relatorio.java"},
                             {Path(f).name for _, f, _ in r.commits})
            self.assertEqual(3, len(_git(pasta, "log", "--oneline",
                                         f"main..{r.branch}").splitlines()))
            # A batota foi rejeitada pela política (não chegou a ser gravada).
            self.assertIn("@SuppressWarnings", r.tentativas[0].motivo)
            # O main e a pasta ficaram como estavam; voltou-se ao branch original.
            self.assertEqual(main_antes, _git(pasta, "rev-parse", "main"))
            self.assertEqual("main", _git(pasta, "branch", "--show-current").strip())
            self.assertEqual("", _git(pasta, "status", "--porcelain"))
            # 11 → 2: ficam o checkout (regra de negócio) e o código duplicado, como avisos.
            self.assertEqual(11, len(r.antes.problemas))
            self.assertEqual(2, len(r.depois.problemas))
            self.assertEqual({"teste", "cpd"}, {a.problema.ferramenta for a in r.avisos})
            # Hipótese só para o teste a falhar (no código duplicado a mensagem já chega).
            hipoteses = {a.problema.ferramenta: a.hipotese for a in r.avisos}
            self.assertTrue(hipoteses["teste"].startswith("Hipótese"))
            self.assertEqual("", hipoteses["cpd"])

    def test_progresso_parcial_e_aceite_e_o_resto_tentado_a_seguir(self):
        # Reproduz o que o qwen2.5-coder:7b fez no Desconto.java: em cada resposta resolve
        # só parte. Com progresso parcial, as duas partes ficam (dois commits).
        with tempfile.TemporaryDirectory() as tmp:
            pasta = _projeto_git(tmp)
            from harness import policy
            politica = policy.Politica(max_iteracoes=2)    # só o primeiro ficheiro (Desconto)
            modelo = llm.ModeloFalso([so_o_import_do_desconto, so_o_maior_ou_igual_do_desconto])
            r = agent.corrigir(pasta, modelo, politica, executar=diagnose.executar_local,
                               avisar=lambda m: None, com_hipoteses=False)
            self.assertEqual(2, len(r.commits))
            self.assertTrue(all(f.endswith("Desconto.java") for _, f, _ in r.commits))
            self.assertEqual(["UnnecessaryImport", "UnusedImports"], r.commits[0][2])
            self.assertEqual(["DescontoTest.descontoExatamenteEm100Euros"], r.commits[1][2])
            # O segundo prompt já só pede o que faltava.
            self.assertNotIn("UnusedImports", modelo.prompts[1])
            self.assertEqual(11 - 3, len(r.depois.problemas))

    def test_codigo_que_nao_compila_e_desfeito_e_passa_a_aviso(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = _projeto_git(tmp)
            # Só 1 tarefa e 1 tentativa, para o teste ser rápido.
            from harness import policy
            politica = policy.Politica(max_iteracoes=1, max_tentativas_por_problema=1)
            r = agent.corrigir(pasta, llm.ModeloFalso([estraga_o_codigo]), politica,
                               executar=diagnose.executar_local, avisar=lambda m: None,
                               com_hipoteses=False)
            self.assertEqual([], r.commits)
            self.assertIn("não compila", r.tentativas[0].motivo)
            self.assertTrue(any("não conseguiu corrigir" in a.motivo for a in r.avisos))
            # Sem correções, o branch do fix é apagado e nada mudou.
            self.assertNotIn("harness/fix", _git(pasta, "branch"))
            self.assertEqual("", _git(pasta, "status", "--porcelain"))


if __name__ == "__main__":
    unittest.main()
