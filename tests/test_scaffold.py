"""Testes do comando new (harness/scaffold.py e harness/cli.py).

COMO CORRER (a partir da raiz do repositório)
    python3 -m unittest discover -s tests -v

    "discover" procura ficheiros test_*.py dentro de tests/ e corre todos os métodos
    cujo nome começa por "test_". O -v mostra o nome de cada teste e o resultado:
        ok       o teste passou
        FAIL     uma verificação (assert...) não bateu certo; mostra o esperado e o obtido
        ERROR    o teste rebentou com uma exceção inesperada
        skipped  o teste foi saltado (ex.: Maven não instalado)

O QUE ESTÁ A SER TESTADO
    O "harness new" tem de pegar no template e gerar um projeto Java novo, com o nome,
    o groupId e o package certos, Git iniciado, e que compile e passe nos testes.
    Estes testes verificam isso automaticamente, para não ser preciso fazê-lo à mão
    depois de cada alteração (e para a CI o fazer em cada push).
    
        setUp()       corre antes de cada teste: cria uma pasta temporária nova.
        tearDown()    corre depois de cada teste: apaga essa pasta.
                      Assim cada teste começa do zero, os testes não interferem uns com
                      os outros e não fica lixo no disco (isolamento).
        criar()       atalho para gerar o projeto "loja-online" / "io.github.maria"
                      nessa pasta; cada teste pode mudar só o que lhe interessa.

        Os testes estão em três grupos:
        1. Caso normal: gera o projeto e verifica o resultado — pom com as coordenadas
           novas (sem estragar os plugins), classes no package e pastas novas, nenhuma
           sobra do template, target/ não copiado, .gitignore presente, 1 commit Git.
           Para o target/ usa-se um template FALSO (cópia do real com lixo lá dentro),
           porque o template real pode ou não ter target/ conforme alguém correu o mvn.
        2. Erros: nomes e groupIds inválidos, e pasta já existente. Verifica-se que
           dão ErroScaffold (assertRaises) e que a pasta existente fica intacta.
           subTest() testa vários valores num só teste e, se um falhar, diz qual foi.
        3. Build real: corre "mvn verify" no projeto gerado. É o teste mais importante,
           porque prova que o projeto funciona mesmo e não só que os ficheiros "parecem"
           certos. É saltado (skipIf) apenas se o Maven não estiver instalado. Na
           primeira vez numa máquina demora mais, porque o Maven descarrega os plugins.

    TestCalcularPackage — testa a regra groupId + nome sem hífenes.

    TestCli — testa harness/cli.py como se fosse o terminal: chama cli.main([...]) com
        a lista de argumentos (é para isto que main() aceita argv) e verifica o código
        de saída (0 = sucesso, 1 = erro) e as mensagens. redirect_stdout/redirect_stderr
        "apanham" o que seria impresso no terminal para o teste o poder ler.

"""

import contextlib
import io
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from harness import cli, scaffold


class TestCriarProjeto(unittest.TestCase):
    """Cada teste gera um projeto numa pasta temporária que é apagada no fim."""

    def setUp(self):
        # TemporaryDirectory cria uma pasta nova para cada teste (isolamento).
        self._tmp = tempfile.TemporaryDirectory()
        self.destino = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def criar(self, nome="loja-online", group_id="io.github.maria", **kwargs):
        return scaffold.criar_projeto(nome, group_id, self.destino, **kwargs)

    # ---------- caso normal ----------

    def test_cria_pasta_com_o_nome_do_projeto(self):
        pasta = self.criar()
        self.assertEqual(self.destino / "loja-online", pasta)
        self.assertTrue((pasta / "pom.xml").is_file())

    def test_pom_tem_group_id_e_artifact_id_novos(self):
        pom = (self.criar() / "pom.xml").read_text(encoding="utf-8")
        self.assertIn("<groupId>io.github.maria</groupId>", pom)
        self.assertIn("<artifactId>loja-online</artifactId>", pom)

    def test_plugins_do_pom_nao_sao_alterados(self):
        pom = (self.criar() / "pom.xml").read_text(encoding="utf-8")
        self.assertIn("<artifactId>maven-checkstyle-plugin</artifactId>", pom)
        self.assertIn("<groupId>org.junit.jupiter</groupId>", pom)

    def test_classes_ficam_no_package_novo(self):
        pasta = self.criar()
        app = pasta / "src/main/java/io/github/maria/lojaonline/App.java"
        teste = pasta / "src/test/java/io/github/maria/lojaonline/AppTest.java"
        self.assertTrue(app.is_file())
        self.assertTrue(teste.is_file())
        self.assertIn("package io.github.maria.lojaonline;", app.read_text(encoding="utf-8"))

    def test_pastas_antigas_do_package_sao_apagadas(self):
        pasta = self.criar()
        self.assertFalse((pasta / "src/main/java/pt").exists())
        self.assertFalse((pasta / "src/test/java/pt").exists())

    def test_nao_sobra_nenhuma_referencia_ao_template(self):
        pasta = self.criar()
        for ficheiro in pasta.rglob("*"):
            if ficheiro.is_file() and ".git" not in ficheiro.parts:
                texto = ficheiro.read_text(encoding="utf-8")
                self.assertNotIn(scaffold.PACKAGE_TEMPLATE, texto, ficheiro)
                self.assertNotIn(f"<artifactId>{scaffold.ARTIFACT_ID_TEMPLATE}<", texto)

    def test_nao_copia_target(self):
        # Template falso, cópia do real com uma pasta target/ "suja" lá dentro.
        template = self.destino / "template"
        shutil.copytree(scaffold.TEMPLATE_JAVA_MAVEN, template, ignore=scaffold.IGNORAR)
        (template / "target").mkdir()
        (template / "target" / "lixo.class").write_text("x")
        pasta = self.criar(template=template)
        self.assertFalse((pasta / "target").exists())

    def test_inclui_ficheiros_de_configuracao(self):
        pasta = self.criar()
        for nome in [".gitignore", "Dockerfile", ".dockerignore", "AGENTS.md", "harness.toml",
                     ".editorconfig", ".pre-commit-config.yaml", ".github/workflows/ci.yml"]:
            with self.subTest(ficheiro=nome):
                self.assertTrue((pasta / nome).is_file())

    def test_ci_do_projeto_verifica_e_publica_release_nas_tags(self):
        ci = (self.criar() / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        self.assertIn("mvn -B verify", ci)                       # CI: em cada push/PR
        self.assertIn('tags: ["v*"]', ci)                        # CD: em cada tag v*
        self.assertIn("needs: verificar", ci)                    # só publica se passou
        self.assertIn("gh release create", ci)

    @unittest.skipIf(shutil.which("pre-commit") is None, "pre-commit não instalado")
    def test_hooks_do_pre_commit_ficam_instalados(self):
        pasta = self.criar()
        self.assertTrue((pasta / ".git" / "hooks" / "pre-commit").is_file())

    def test_git_iniciado_com_um_commit(self):
        pasta = self.criar()
        log = subprocess.run(["git", "log", "--oneline"], cwd=pasta,
                             capture_output=True, text=True, check=True).stdout
        self.assertEqual(1, len(log.splitlines()))

    def test_sem_git_quando_pedido(self):
        self.assertFalse((self.criar(iniciar_git=False) / ".git").exists())

    # ---------- erros ----------

    def test_nome_invalido(self):
        for nome in ["Loja", "loja online", "3loja", "loja-", "loja_online", ""]:
            with self.subTest(nome=nome):
                with self.assertRaises(scaffold.ErroScaffold):
                    self.criar(nome=nome)

    def test_group_id_invalido(self):
        for group_id in ["1abc", "io..github", "io.github.", "Io.Github", "io-github"]:
            with self.subTest(group_id=group_id):
                with self.assertRaises(scaffold.ErroScaffold):
                    self.criar(group_id=group_id)

    def test_pasta_existente_nao_e_alterada(self):
        existente = self.destino / "loja-online"
        existente.mkdir()
        (existente / "meu.txt").write_text("trabalho importante")
        with self.assertRaises(scaffold.ErroScaffold):
            self.criar()
        # Nada foi escrito por cima.
        self.assertEqual(["meu.txt"], [f.name for f in existente.iterdir()])

    # ---------- build real ----------

    @unittest.skipIf(shutil.which("mvn") is None, "Maven não instalado")
    def test_projeto_gerado_passa_no_mvn_verify(self):
        pasta = self.criar(iniciar_git=False)
        resultado = subprocess.run(["mvn", "-B", "-q", "verify"], cwd=pasta,
                                   capture_output=True, text=True)
        self.assertEqual(0, resultado.returncode, resultado.stdout[-2000:])


class TestCalcularPackage(unittest.TestCase):

    def test_hifenes_saem_do_package(self):
        self.assertEqual("io.github.maria.lojaonline",
                         scaffold.calcular_package("loja-online", "io.github.maria"))


class TestCli(unittest.TestCase):
    """O cli devolve 0 em sucesso e 1 em erro, sem "traceback"."""

    def correr(self, *argumentos):
        saida, erros = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(saida), contextlib.redirect_stderr(erros):
            codigo = cli.main(list(argumentos))
        return codigo, saida.getvalue(), erros.getvalue()

    def test_new_com_sucesso(self):
        with tempfile.TemporaryDirectory() as tmp:
            codigo, saida, _ = self.correr("new", "demo", "--destino", tmp)
            self.assertEqual(0, codigo)
            self.assertIn("Projeto criado", saida)

    def test_new_com_nome_invalido(self):
        with tempfile.TemporaryDirectory() as tmp:
            codigo, _, erros = self.correr("new", "Nome Mau", "--destino", tmp)
            self.assertEqual(1, codigo)
            self.assertIn("nome inválido", erros)


if __name__ == "__main__":
    unittest.main()
