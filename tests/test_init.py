"""Testes do comando init (scaffold.adotar_projeto) e do check em projetos que já existiam.

O projeto de exemplo é tests/fixtures/projeto-existente: um projeto Maven "antigo", que
não foi criado pela harness (JUnit 4, Java 17, nenhuma ferramenta de qualidade no pom,
um .gitignore sem target/). Tem dois erros plantados:
    - CalculadoraTest.divideDoisNumeros falha (dividir() multiplica);
    - Calculadora.java usa "import java.util.*" (Checkstyle AvoidStarImport).

Cada teste trabalha numa CÓPIA, numa pasta temporária: o original nunca é alterado.

Testa-se:
    1. o init acrescenta só o que falta, nunca escreve por cima e não toca no pom.xml;
    2. o init recusa o que não suporta (sem pom, Gradle, vários módulos);
    3. o check encontra os erros deste projeto, primeiro no PC e depois no Docker
       (estes dois só correm se o Maven / o Docker estiverem disponíveis).
"""

import contextlib
import io
import shutil
import tempfile
import unittest
from pathlib import Path

from harness import cli, diagnose, sandbox, scaffold

EXISTENTE = Path(__file__).resolve().parent / "fixtures" / "projeto-existente"


class BaseProjetoExistente(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.pasta = Path(self._tmp.name) / "calculadora"
        shutil.copytree(EXISTENTE, self.pasta, ignore=shutil.ignore_patterns("target"))

    def tearDown(self):
        self._tmp.cleanup()


class TestAdotarProjeto(BaseProjetoExistente):

    def test_acrescenta_os_ficheiros_em_falta(self):
        acrescentados, _ = scaffold.adotar_projeto(self.pasta)
        for nome in scaffold.FICHEIROS_ADOTAR:
            with self.subTest(ficheiro=nome):
                self.assertIn(nome, acrescentados)
                self.assertTrue((self.pasta / nome).is_file())

    def test_nao_altera_o_pom(self):
        antes = (self.pasta / "pom.xml").read_bytes()
        scaffold.adotar_projeto(self.pasta)
        self.assertEqual(antes, (self.pasta / "pom.xml").read_bytes())

    def test_nao_escreve_por_cima_de_ficheiros_do_utilizador(self):
        (self.pasta / "checkstyle.xml").write_text("as minhas regras")
        _, mantidos = scaffold.adotar_projeto(self.pasta)
        self.assertIn("checkstyle.xml", mantidos)
        self.assertEqual("as minhas regras", (self.pasta / "checkstyle.xml").read_text())

    def test_acrescenta_target_ao_gitignore_existente(self):
        scaffold.adotar_projeto(self.pasta)
        texto = (self.pasta / ".gitignore").read_text()
        self.assertIn(".idea/", texto)        # o que o utilizador tinha fica
        self.assertIn("target/", texto)

    def test_correr_duas_vezes_nao_muda_nada(self):
        scaffold.adotar_projeto(self.pasta)
        gitignore = (self.pasta / ".gitignore").read_text()
        acrescentados, _ = scaffold.adotar_projeto(self.pasta)
        self.assertEqual([], acrescentados)
        self.assertEqual(gitignore, (self.pasta / ".gitignore").read_text())

    def test_agents_md_sem_a_frase_das_classes_de_exemplo(self):
        scaffold.adotar_projeto(self.pasta)
        texto = (self.pasta / "AGENTS.md").read_text(encoding="utf-8")
        self.assertNotIn("`App` e `AppTest`", texto)
        self.assertIn("mvn verify", texto)


class TestAdotarRecusa(unittest.TestCase):

    def test_sem_pom(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(scaffold.ErroScaffold, "não parece um projeto Maven"):
                scaffold.adotar_projeto(tmp)

    def test_gradle(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "build.gradle").write_text("plugins {}")
            with self.assertRaisesRegex(scaffold.ErroScaffold, "Gradle"):
                scaffold.adotar_projeto(tmp)

    def test_varios_modulos(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "pom.xml").write_text("<project><modules><module>a</module>"
                                               "</modules></project>")
            with self.assertRaisesRegex(scaffold.ErroScaffold, "vários módulos"):
                scaffold.adotar_projeto(tmp)


class TestComandoInit(BaseProjetoExistente):

    def test_mostra_o_que_acrescentou(self):
        saida = io.StringIO()
        with contextlib.redirect_stdout(saida):
            codigo = cli.main(["init", str(self.pasta)])
        self.assertEqual(0, codigo)
        self.assertIn("+ Dockerfile", saida.getvalue())
        self.assertIn("O pom.xml não foi alterado.", saida.getvalue())


@unittest.skipIf(shutil.which("mvn") is None, "Maven não instalado")
class TestCheckNoProjetoExistente(BaseProjetoExistente):

    def verificar(self, d):
        teste = d.por_ferramenta("teste")
        self.assertEqual(["CalculadoraTest.divideDoisNumeros"], [p.regra for p in teste])
        self.assertEqual(2, d.testes_total)
        self.assertEqual(["AvoidStarImport"], [p.regra for p in d.por_ferramenta("checkstyle")])
        self.assertTrue(d.verificou("pmd"))
        self.assertIsNotNone(d.cobertura)

    def test_antes_do_init_checkstyle_nao_e_verificado(self):
        d = diagnose.diagnosticar(self.pasta)
        self.assertEqual(1, len(d.por_ferramenta("teste")))
        self.assertFalse(d.verificou("checkstyle"))
        self.assertTrue(d.verificou("pmd"))

    def test_depois_do_init_no_pc(self):
        scaffold.adotar_projeto(self.pasta)
        self.verificar(diagnose.diagnosticar(self.pasta))

    @unittest.skipUnless(sandbox.docker_disponivel(), "Docker não disponível")
    def test_depois_do_init_no_docker(self):
        scaffold.adotar_projeto(self.pasta)
        self.verificar(diagnose.diagnosticar(
            self.pasta,
            executar=lambda p, c: sandbox.executar_docker(p, c, avisar=lambda m: None)))


@unittest.skipUnless(sandbox.docker_disponivel(), "Docker não disponível")
class TestProjetoComJacocoNoPom(unittest.TestCase):
    """Issue #6: projeto com o JaCoCo no pom só com prepare-agent (como um guião real).
    Antes, a imagem ficava sem o plugin do .jar e o check parava sem verificar o estilo."""

    def test_check_no_docker_verifica_tudo(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp) / "datas"
            shutil.copytree(EXISTENTE.parent / "projeto-com-jacoco", pasta)
            scaffold.adotar_projeto(pasta)
            d = diagnose.diagnosticar(
                pasta, executar=lambda p, c: sandbox.executar_docker(p, c, avisar=lambda m: None))
        self.assertEqual([], d.por_ferramenta("maven"), d.saida_maven[-2000:])
        self.assertEqual(5, d.testes_total)
        for ferramenta in ["checkstyle", "pmd", "cpd"]:
            with self.subTest(ferramenta=ferramenta):
                self.assertTrue(d.verificou(ferramenta))
        self.assertIsNotNone(d.cobertura)          # o report é acrescentado pelo check
        self.assertTrue(d.ok, [(p.ferramenta, p.mensagem) for p in d.problemas])


if __name__ == "__main__":
    unittest.main()
