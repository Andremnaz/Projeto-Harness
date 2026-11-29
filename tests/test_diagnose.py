"""Testes do diagnóstico (harness/diagnose.py).

COMO FUNCIONAM
    O diagnose faz duas coisas: corre o Maven e lê os relatórios XML que ele deixa em
    target/. Para testar a LEITURA sem depender do Maven (lento, precisa de Java), usam-se
    relatórios reais guardados em tests/fixtures/buggy-shop/target/. 

    Para testar a EXECUÇÃO sem correr o Maven, passa-se ao diagnosticar() um executor
    falso: em vez de correr o mvn, copia os relatórios de exemplo para
    target/ e regista o comando que lhe pediram.

    Por fim, um teste de integração corre o Maven a sério numa cópia do buggy-shop.
    É saltado se o Maven não estiver instalado.

O QUE SE ESPERA DO BUGGY-SHOP (ver examples/ERROS.md)
    9 testes, 2 falhas; 4 violações Checkstyle; 4 PMD; 1 duplicação CPD → 11 problemas.
"""

import shutil
import tempfile
import unittest
from pathlib import Path

from harness import diagnose

RAIZ = Path(__file__).resolve().parent.parent
FIXTURE = RAIZ / "tests" / "fixtures" / "buggy-shop"
BUGGY_SHOP = RAIZ / "examples" / "buggy-shop"
PACKAGE = "src/main/java/pt/ulisboa/fc/pes/buggyshop"


class TestLerRelatorios(unittest.TestCase):
    """Leitura dos relatórios reais do buggy-shop."""

    @classmethod
    def setUpClass(cls):
        # setUpClass corre UMA vez para a classe toda (ler os XML não altera nada).
        cls.d = diagnose.ler_relatorios(FIXTURE)

    def test_numero_de_problemas_por_ferramenta(self):
        contagem = {f: len(self.d.por_ferramenta(f))
                    for f in ["compilacao", "teste", "checkstyle", "pmd", "cpd"]}
        self.assertEqual({"compilacao": 0, "teste": 2, "checkstyle": 4, "pmd": 4, "cpd": 1},
                         contagem)

    def test_compilou_e_contou_os_testes(self):
        self.assertTrue(self.d.compilou)
        self.assertEqual(9, self.d.testes_total)
        self.assertFalse(self.d.ok)

    def test_teste_falhado_tem_ficheiro_linha_e_mensagem(self):
        falha = next(p for p in self.d.por_ferramenta("teste")
                     if p.regra == "DescontoTest.descontoExatamenteEm100Euros")
        self.assertEqual("src/test/java/pt/ulisboa/fc/pes/buggyshop/DescontoTest.java",
                         falha.ficheiro)
        self.assertEqual(16, falha.linha)
        self.assertIn("expected: <9000> but was: <10000>", falha.mensagem)
        self.assertIn("AssertionFailedError", falha.detalhe)

    def test_caminhos_ficam_relativos_ao_projeto(self):
        for problema in self.d.problemas:
            with self.subTest(problema=problema.regra):
                self.assertTrue(problema.ficheiro.startswith("src/"), problema.ficheiro)

    def test_regras_do_checkstyle_sem_prefixo_nem_check(self):
        regras = sorted(p.regra for p in self.d.por_ferramenta("checkstyle"))
        self.assertEqual(["AvoidStarImport", "MethodName", "NeedBraces", "UnusedImports"],
                         regras)

    def test_pmd_com_linha_e_regra(self):
        variavel = next(p for p in self.d.por_ferramenta("pmd")
                        if p.regra == "UnusedLocalVariable")
        self.assertEqual(f"{PACKAGE}/Carrinho.java", variavel.ficheiro)
        self.assertEqual(24, variavel.linha)
        self.assertIn("numeroDeItens", variavel.mensagem)

    def test_cpd_indica_os_ficheiros_envolvidos(self):
        duplicado = self.d.por_ferramenta("cpd")[0]
        self.assertEqual([f"{PACKAGE}/Relatorio.java"], duplicado.envolvidos)
        self.assertIn("15 linhas duplicadas", duplicado.mensagem)

    def test_cobertura(self):
        c = self.d.cobertura
        self.assertEqual((39, 64), (c.linhas_cobertas, c.linhas_total))
        self.assertEqual((9, 24), (c.ramos_cobertos, c.ramos_total))


class TestCasosEspeciais(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.pasta = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_erros_de_compilacao_lidos_da_saida_do_maven(self):
        saida = (
            "[INFO] Compiling 7 source files\n"
            "[ERROR] COMPILATION ERROR : \n"
            "[ERROR] /app/src/main/java/x/App.java:[12,9] cannot find symbol\n"
            "[ERROR] /app/src/main/java/x/Loja.java:[3,1] class, interface expected\n"
            "[INFO] BUILD FAILURE\n"
            # o Maven repete os erros no resumo final: não podem aparecer duas vezes
            "[ERROR] /app/src/main/java/x/App.java:[12,9] cannot find symbol\n"
        )
        d = diagnose.ler_relatorios(self.pasta, saida, codigo_maven=1)
        self.assertFalse(d.compilou)
        self.assertEqual(2, len(d.problemas))
        primeiro = d.problemas[0]
        self.assertEqual(("compilacao", "src/main/java/x/App.java", 12),
                         (primeiro.ferramenta, primeiro.ficheiro, primeiro.linha))
        self.assertEqual("cannot find symbol", primeiro.mensagem)

    def test_linhas_do_checkstyle_no_terminal_nao_sao_erros_de_compilacao(self):
        # Bug encontrado pelo teste de integração: o Checkstyle escreve no terminal
        # linhas com o mesmo formato dos erros de compilação.
        saida = ("[ERROR] src/main/java/x/Carrinho.java:[3,17] (imports) AvoidStarImport: ...\n"
                 "[INFO] BUILD SUCCESS\n")
        d = diagnose.ler_relatorios(self.pasta, saida, 0)
        self.assertTrue(d.compilou)
        self.assertEqual([], d.por_ferramenta("compilacao"))

    def test_projeto_sem_relatorios_nem_erros_esta_ok(self):
        d = diagnose.ler_relatorios(self.pasta, "[INFO] BUILD SUCCESS", 0)
        self.assertTrue(d.ok)
        self.assertIsNone(d.cobertura)

    def test_falha_do_maven_sem_explicacao_nao_e_escondida(self):
        saida = "[ERROR] Could not resolve dependencies for project x\n"
        d = diagnose.ler_relatorios(self.pasta, saida, codigo_maven=1)
        self.assertEqual(["maven"], [p.ferramenta for p in d.problemas])
        self.assertIn("Could not resolve dependencies", d.problemas[0].mensagem)

    def test_sem_pom_da_erro(self):
        with self.assertRaises(FileNotFoundError):
            diagnose.diagnosticar(self.pasta)


class TestDiagnosticarComExecutorFalso(unittest.TestCase):
    """diagnosticar() sem correr o Maven: o executor é um stub."""

    def test_corre_em_modo_diagnostico_e_le_os_relatorios(self):
        with tempfile.TemporaryDirectory() as tmp:
            projeto = Path(tmp)
            (projeto / "pom.xml").write_text("<project/>")
            # Relatório antigo: tem de ser apagado antes de correr.
            (projeto / "target").mkdir()
            (projeto / "target" / "lixo-antigo.xml").write_text("x")
            comandos = []

            def maven_falso(pasta, comando):
                comandos.append(comando)
                self.assertFalse((pasta / "target" / "lixo-antigo.xml").exists())
                shutil.copytree(FIXTURE / "target", pasta / "target")
                return 0, "[INFO] BUILD SUCCESS"

            d = diagnose.diagnosticar(projeto, executar=maven_falso)

        self.assertEqual([diagnose.COMANDO_DIAGNOSTICO], comandos)
        self.assertIn("-Dmaven.test.failure.ignore=true", comandos[0])
        self.assertEqual(11, len(d.problemas))


@unittest.skipIf(shutil.which("mvn") is None, "Maven não instalado")
class TestIntegracaoBuggyShop(unittest.TestCase):
    """Corre o Maven a sério numa cópia do buggy-shop (o original não é tocado)."""

    def test_encontra_os_11_problemas_plantados(self):
        with tempfile.TemporaryDirectory() as tmp:
            copia = Path(tmp) / "buggy-shop"
            shutil.copytree(BUGGY_SHOP, copia, ignore=shutil.ignore_patterns("target"))
            d = diagnose.diagnosticar(copia)
        self.assertEqual(11, len(d.problemas), [p.regra for p in d.problemas])
        self.assertEqual(9, d.testes_total)


if __name__ == "__main__":
    unittest.main()
