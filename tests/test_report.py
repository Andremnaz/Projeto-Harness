"""Testes do relatório (harness/report.py) e do comando check (harness/cli.py).

O relatório é testado com o diagnóstico dos relatórios de exemplo do buggy-shop
(tests/fixtures) e com diagnósticos montados à mão para casos especiais.

O comando check é testado sem correr o Maven: unittest.mock.patch substitui
temporariamente diagnose.diagnosticar por uma função que devolve um diagnóstico pronto
(um mock, t5). Assim testa-se só o que o cli faz: mostrar, gravar e devolver o código.
"""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from harness import cli, diagnose, report
from harness.diagnose import Diagnostico, Problema

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "buggy-shop"


def diagnostico_buggy_shop():
    return diagnose.ler_relatorios(FIXTURE)


class TestResumoTerminal(unittest.TestCase):

    def test_buggy_shop(self):
        texto = report.resumo_terminal(diagnostico_buggy_shop(), "buggy-shop")
        self.assertIn("Diagnóstico de buggy-shop", texto)
        self.assertIn("✓ Compilação", texto)
        self.assertIn("2 de 9 falharam", texto)
        self.assertIn("DescontoTest.java:16", texto)
        self.assertIn("[NeedBraces]", texto)
        self.assertIn("linhas 61% (39/64)", texto)
        self.assertIn("11 problema(s) encontrado(s).", texto)

    def test_projeto_sem_problemas(self):
        texto = report.resumo_terminal(Diagnostico([], compilou=True, testes_total=4), "ok")
        self.assertIn("✓ Testes", texto)
        self.assertIn("4 passaram", texto)
        self.assertIn("Sem problemas.", texto)
        self.assertNotIn("✗", texto)

    def test_compilacao_falhada_avisa_que_o_resto_nao_correu(self):
        d = Diagnostico([Problema("compilacao", "';' expected", "src/main/java/A.java", 3)],
                        compilou=False)
        texto = report.resumo_terminal(d, "x")
        self.assertIn("✗ Compilação", texto)
        self.assertIn("A.java:3", texto)
        self.assertIn("não correu (a compilação falhou)", texto)

    def test_mostra_todos_os_problemas(self):
        problemas = [Problema("pmd", f"problema {i}", "src/A.java", i, "Regra")
                     for i in range(1, 21)]
        texto = report.resumo_terminal(Diagnostico(problemas, compilou=True), "x")
        for i in range(1, 21):
            with self.subTest(linha=i):
                self.assertIn(f"A.java:{i} ", texto)
        self.assertIn("20 problema(s) encontrado(s).", texto)


class TestMarkdown(unittest.TestCase):

    def test_tem_resumo_e_seccao_por_ferramenta(self):
        md = report.markdown(diagnostico_buggy_shop(), "buggy-shop")
        for titulo in ["## Resumo", "## Testes", "## Checkstyle", "## PMD",
                       "## Duplicação (CPD)"]:
            with self.subTest(titulo=titulo):
                self.assertIn(titulo, md)

    def test_inclui_stack_trace_dos_testes(self):
        md = report.markdown(diagnostico_buggy_shop(), "buggy-shop")
        self.assertIn("### DescontoTest.descontoExatamenteEm100Euros", md)
        self.assertIn("AssertionFailedError", md)

    def test_barras_na_mensagem_nao_partem_a_tabela(self):
        d = Diagnostico([Problema("pmd", "a | b\nc", "src/A.java", 1, "R")], compilou=True)
        md = report.markdown(d, "x")
        self.assertIn("a \\| b c", md)

    def test_escrever_grava_em_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            caminho = report.escrever(diagnostico_buggy_shop(), tmp, "buggy-shop")
            self.assertEqual(Path(tmp) / "target" / "harness-report.md", caminho)
            self.assertIn("# Diagnóstico de `buggy-shop`", caminho.read_text(encoding="utf-8"))


class TestComandoCheck(unittest.TestCase):

    def correr(self, *argumentos):
        saida, erros = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(saida), contextlib.redirect_stderr(erros):
            codigo = cli.main(list(argumentos))
        return codigo, saida.getvalue(), erros.getvalue()

    def test_com_problemas_devolve_1_e_grava_relatorio(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(diagnose, "diagnosticar",
                                   return_value=diagnostico_buggy_shop()) as falso:
                codigo, saida, _ = self.correr("check", tmp, "--sem-docker")
            falso.assert_called_once_with(Path(tmp), executar=diagnose.executar_local)
            self.assertTrue((Path(tmp) / "target" / "harness-report.md").is_file())
        self.assertEqual(1, codigo)
        self.assertIn("11 problema(s)", saida)
        self.assertIn("Relatório completo:", saida)

    def test_sem_problemas_devolve_0(self):
        with tempfile.TemporaryDirectory() as tmp:
            limpo = Diagnostico([], compilou=True, testes_total=4)
            with mock.patch.object(diagnose, "diagnosticar", return_value=limpo):
                codigo, saida, _ = self.correr("check", tmp, "--sem-docker")
        self.assertEqual(0, codigo)
        self.assertIn("Sem problemas.", saida)

    def test_pasta_sem_pom_da_erro_sem_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            codigo, _, erros = self.correr("check", tmp, "--sem-docker")
        self.assertEqual(1, codigo)
        self.assertIn("não há pom.xml", erros)


if __name__ == "__main__":
    unittest.main()
