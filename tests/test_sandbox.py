"""Testes da sandbox Docker (harness/sandbox.py).

COMO FUNCIONAM
    A maior parte dos testes não precisa do Docker: verificam o NOME da imagem (que tem de
    mudar quando o pom.xml muda) e o COMANDO docker que seria corrido (que tem de ter
    sempre as opções de segurança). São estas as garantias que importam.

    Os testes de integração constroem a imagem e correm o diagnóstico lá dentro, sem rede,
    nos dois extremos:
      - o buggy-shop, um projeto COM erros (tem de encontrar os 11 problemas plantados);
      - um projeto acabado de criar com "harness new", SEM erros (tem de dar 0 problemas).
    Só correm se o Docker estiver disponível. Na primeira vez cada um demora 1-2 minutos
    (descarrega a imagem base e os plugins); depois a imagem é reaproveitada.
"""

import shutil
import tempfile
import unittest
from pathlib import Path

from harness import diagnose, sandbox, scaffold

RAIZ = Path(__file__).resolve().parent.parent
BUGGY_SHOP = RAIZ / "examples" / "buggy-shop"


class TestNomeImagem(unittest.TestCase):
    # Verifica o nome que a harness dá à imagem
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.pasta = Path(self._tmp.name) / "Loja Online"
        self.pasta.mkdir()
        for nome in sandbox.FICHEIROS_DA_IMAGEM:
            (self.pasta / nome).write_text(f"conteudo de {nome}")

    def tearDown(self):
        self._tmp.cleanup()

    def test_nome_valido_para_o_docker(self):
        # Maiúsculas e espaços não são permitidos em nomes de imagens.
        self.assertRegex(sandbox.nome_imagem(self.pasta), r"^harness-loja-online:[0-9a-f]{12}$")

    def test_mesmo_conteudo_mesma_imagem(self):
        self.assertEqual(sandbox.nome_imagem(self.pasta), sandbox.nome_imagem(self.pasta))

    def test_mudar_o_pom_muda_a_imagem(self):
        antes = sandbox.nome_imagem(self.pasta)
        (self.pasta / "pom.xml").write_text("outro pom")
        self.assertNotEqual(antes, sandbox.nome_imagem(self.pasta))

    def test_mudar_o_codigo_nao_muda_a_imagem(self):
        antes = sandbox.nome_imagem(self.pasta)
        (self.pasta / "src").mkdir()
        (self.pasta / "src" / "A.java").write_text("class A {}")
        self.assertEqual(antes, sandbox.nome_imagem(self.pasta))


class TestComandoDocker(unittest.TestCase):
    """O comando tem de levar SEMPRE as opções de segurança."""
    # Verifica o comando que tinha que ser corrido, se este for alterado a CI dá erro
    def setUp(self):
        self.cmd = sandbox.comando_docker("/tmp/proj", "harness-x:1", ["mvn", "-B", "verify"])

    def test_opcoes_de_seguranca(self):
        self.assertEqual(["docker", "run", "--rm"], self.cmd[:3])
        indice = self.cmd.index("--network")
        self.assertEqual("none", self.cmd[indice + 1])
        self.assertIn("-u", self.cmd)

    def test_so_monta_a_pasta_do_projeto(self):
        volume = self.cmd[self.cmd.index("-v") + 1]
        self.assertEqual(f"{Path('/tmp/proj').resolve()}:/app", volume)

    def test_maven_corre_offline(self):
        self.assertEqual(["harness-x:1", "mvn", "-o", "-B", "verify"], self.cmd[-5:])

    def test_nao_repete_o_offline(self):
        cmd = sandbox.comando_docker("/tmp/proj", "img", ["mvn", "-o", "verify"])
        self.assertEqual(1, cmd.count("-o"))


class TestSemDockerfile(unittest.TestCase):
    # Dá um erro concreto e percetível quando o projeto não tem Dockerfile
    def test_erro_claro(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(sandbox.ErroSandbox) as contexto:
                sandbox.garantir_imagem(tmp)
        self.assertIn("--sem-docker", str(contexto.exception))


@unittest.skipUnless(sandbox.docker_disponivel(), "Docker não disponível")
class TestIntegracaoDocker(unittest.TestCase):
    # Testa a criação da sandbox e o diagnóstico dentro dela
    def test_diagnostico_do_buggy_shop_dentro_do_contentor(self):
        with tempfile.TemporaryDirectory() as tmp:
            copia = Path(tmp) / "buggy-shop"
            shutil.copytree(BUGGY_SHOP, copia, ignore=shutil.ignore_patterns("target"))
            d = diagnose.diagnosticar(
                copia, executar=lambda p, c: sandbox.executar_docker(p, c, avisar=lambda m: None))
            # Os ficheiros criados no contentor pertencem ao utilizador (não ao root),
            # por isso a pasta temporária consegue ser apagada no fim.
            self.assertTrue((copia / "target" / "pmd.xml").is_file())
        self.assertEqual(11, len(d.problemas), d.saida_maven[-2000:])
        self.assertEqual(9, d.testes_total)

    def test_projeto_acabado_de_criar_nao_tem_problemas(self):
        # O percurso de um utilizador novo: harness new → harness check (no Docker).
        with tempfile.TemporaryDirectory() as tmp:
            projeto = scaffold.criar_projeto("projeto-novo", "pt.exemplo", tmp,
                                             iniciar_git=False)
            d = diagnose.diagnosticar(
                projeto, executar=lambda p, c: sandbox.executar_docker(p, c, avisar=lambda m: None))
        self.assertTrue(d.ok, [(p.ferramenta, p.mensagem) for p in d.problemas])
        self.assertTrue(d.compilou)
        self.assertEqual(4, d.testes_total)


if __name__ == "__main__":
    unittest.main()
