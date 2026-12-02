"""Testes dos limites do agente (harness/policy.py) e da triagem (harness/triage.py).

São as regras que tornam seguro usar um modelo de IA: não dependem do modelo, por isso
testam-se sem ele. A triagem usa os relatórios reais do buggy-shop (tests/fixtures) e o
código do examples/buggy-shop, e tem de chegar à decisão descrita em examples/ERROS.md.
"""

import tempfile
import unittest
from pathlib import Path

from harness import diagnose, policy, triage
from harness.diagnose import Diagnostico, Problema

RAIZ = Path(__file__).resolve().parent.parent
BUGGY_SHOP = RAIZ / "examples" / "buggy-shop"
FIXTURE = RAIZ / "tests" / "fixtures" / "buggy-shop"
MAIN = "src/main/java/pt/ulisboa/fc/pes/buggyshop"


class TestCarregar(unittest.TestCase):

    def test_harness_toml_do_template(self):
        p = policy.carregar(RAIZ / "templates" / "java-maven")
        self.assertEqual("qwen2.5-coder:7b", p.modelo)
        self.assertIn("src/test/**", p.proibido)
        self.assertEqual(2, p.max_classes_envolvidas)

    def test_sem_ficheiro_usa_os_valores_por_defeito(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(policy.Politica(), policy.carregar(tmp))

    def test_opcao_desconhecida_e_erro(self):
        # Um erro de escrita (ex.: "max_linha_alteradas") não pode desligar um limite.
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "harness.toml").write_text("[limites]\nmax_linha_alteradas = 5\n")
            with self.assertRaisesRegex(ValueError, "max_linha_alteradas"):
                policy.carregar(tmp)


class TestValidar(unittest.TestCase):

    def setUp(self):
        self.p = policy.Politica()
        self.original = "class A {\n    int x;\n}\n"

    def test_alteracao_pequena_no_codigo_e_aceite(self):
        novo = "class A {\n    int y;\n}\n"
        self.assertEqual([], policy.validar(self.p, f"{MAIN}/A.java", self.original, novo))

    def test_nao_pode_alterar_testes_nem_configuracao(self):
        for ficheiro in ["src/test/java/ATest.java", "pom.xml", "checkstyle.xml",
                         "harness.toml", ".github/workflows/ci.yml", "README.md"]:
            with self.subTest(ficheiro=ficheiro):
                motivos = policy.validar(self.p, ficheiro, "a", "b")
                self.assertTrue(any("não pode alterar" in m for m in motivos))

    def test_alteracao_grande_demais(self):
        novo = self.original + "".join(f"// linha {i}\n" for i in range(40))
        motivos = policy.validar(self.p, f"{MAIN}/A.java", self.original, novo)
        self.assertTrue(any("máximo: 30" in m for m in motivos))

    def test_desligar_regras_nao_e_corrigir(self):
        for texto in ["@SuppressWarnings(\"all\")\n", "// CHECKSTYLE:OFF\n", "// NOPMD\n"]:
            with self.subTest(texto=texto):
                motivos = policy.validar(self.p, f"{MAIN}/A.java", self.original,
                                         texto + self.original)
                self.assertTrue(any("desligar regras" in m for m in motivos))

    def test_alteracao_vazia_e_rejeitada(self):
        motivos = policy.validar(self.p, f"{MAIN}/A.java", self.original, self.original)
        self.assertIn("a alteração não muda nada", motivos)


class TestTriagemBuggyShop(unittest.TestCase):
    """A triagem do buggy-shop tem de bater certo com examples/ERROS.md."""

    @classmethod
    def setUpClass(cls):
        d = diagnose.ler_relatorios(FIXTURE)
        cls.tarefas, cls.avisos = triage.triar(d, policy.Politica(), BUGGY_SHOP)

    def test_corrige_tres_ficheiros(self):
        self.assertEqual({"Carrinho.java", "Desconto.java", "Relatorio.java"},
                         {Path(t.ficheiro).name for t in self.tarefas})

    def test_teste_do_desconto_corrige_a_classe_desconto(self):
        desconto = next(t for t in self.tarefas if t.ficheiro.endswith("Desconto.java"))
        self.assertIn("DescontoTest.descontoExatamenteEm100Euros",
                      [p.regra for p in desconto.problemas])

    def test_problemas_do_mesmo_ficheiro_vao_juntos(self):
        carrinho = next(t for t in self.tarefas if t.ficheiro.endswith("Carrinho.java"))
        self.assertEqual(4, len(carrinho.problemas))

    def test_checkout_so_avisa_porque_envolve_varias_classes(self):
        aviso = next(a for a in self.avisos
                     if a.problema.regra == "CheckoutTest.compraRecusadaNaoAlteraStock")
        self.assertIn("5 classes", aviso.motivo)
        self.assertIn(f"{MAIN}/Stock.java", aviso.envolvidos)

    def test_codigo_duplicado_so_avisa(self):
        self.assertIn("cpd", [a.problema.ferramenta for a in self.avisos])


class TestTriagemCasos(unittest.TestCase):

    def test_problema_de_estilo_num_teste_so_avisa(self):
        d = Diagnostico([Problema("checkstyle", "x", "src/test/java/ATest.java", 1, "R")],
                        compilou=True)
        with tempfile.TemporaryDirectory() as tmp:
            tarefas, avisos = triage.triar(d, policy.Politica(), tmp)
        self.assertEqual([], tarefas)
        self.assertIn("protegido", avisos[0].motivo)

    def test_problema_sem_ficheiro_so_avisa(self):
        d = Diagnostico([Problema("compilacao", "x")], compilou=False)
        with tempfile.TemporaryDirectory() as tmp:
            _, avisos = triage.triar(d, policy.Politica(), tmp)
        self.assertIn("não se sabe", avisos[0].motivo)


if __name__ == "__main__":
    unittest.main()
