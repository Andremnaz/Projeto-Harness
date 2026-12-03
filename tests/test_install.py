"""Testes do install.sh (instalar o comando "harness") e do bin/harness através de um atalho.

O install.sh nunca é testado no ~/.bashrc verdadeiro: as variáveis HARNESS_BIN_DIR e
HARNESS_BASHRC apontam para uma pasta temporária, e o PATH do teste não inclui essa pasta
(como num PC acabado de instalar).
"""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from harness import __version__

RAIZ = Path(__file__).resolve().parent.parent
INSTALL = RAIZ / "install.sh"


class TestInstall(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        tmp = Path(self._tmp.name)
        self.bin = tmp / "bin"
        self.bashrc = tmp / "bashrc"
        self.env = {**os.environ, "HARNESS_BIN_DIR": str(self.bin),
                    "HARNESS_BASHRC": str(self.bashrc),
                    "PATH": "/usr/local/bin:/usr/bin:/bin"}

    def tearDown(self):
        self._tmp.cleanup()

    def instalar(self, *args, env=None):
        return subprocess.run(["bash", str(INSTALL), *args], capture_output=True, text=True,
                              env=env or self.env, check=True).stdout

    def test_cria_atalho_que_funciona_noutra_pasta(self):
        self.instalar()
        atalho = self.bin / "harness"
        self.assertTrue(atalho.is_symlink())
        # O atalho tem de encontrar a harness mesmo a partir de outra pasta (readlink -f).
        saida = subprocess.run([str(atalho), "--version"], capture_output=True, text=True,
                               cwd=tempfile.gettempdir(), check=True).stdout
        self.assertIn(__version__, saida)

    def test_acrescenta_ao_bashrc_uma_so_vez(self):
        self.instalar()
        self.instalar()
        texto = self.bashrc.read_text()
        self.assertEqual(1, texto.count(f'export PATH="{self.bin}:$PATH"'))

    def test_nao_mexe_no_bashrc_se_ja_esta_no_path(self):
        env = {**self.env, "PATH": f"{self.bin}:/usr/bin:/bin"}
        saida = self.instalar(env=env)
        self.assertIn("já está no PATH", saida)
        self.assertFalse(self.bashrc.exists())

    def test_nao_escreve_por_cima_de_outro_programa(self):
        self.bin.mkdir()
        (self.bin / "harness").write_text("outro programa")
        r = subprocess.run(["bash", str(INSTALL)], capture_output=True, text=True,
                           env=self.env)
        self.assertNotEqual(0, r.returncode)
        self.assertEqual("outro programa", (self.bin / "harness").read_text())

    def test_remover(self):
        self.instalar()
        self.instalar("--remover")
        self.assertFalse((self.bin / "harness").exists())


if __name__ == "__main__":
    unittest.main()
