"""Testes do comando doctor (harness/doctor.py).

O doctor depende do que está instalado no PC, por isso os testes SIMULAM o sistema com
unittest.mock: substituem shutil.which (o programa existe?), doctor._correr (o que o
programa responde) e o cliente do Ollama. Assim testam-se todos os cenários (Docker
parado, Ollama sem modelo, ...) em qualquer máquina, incluindo a CI.
"""

import contextlib
import io
import unittest
from unittest import mock

from harness import cli, doctor
from harness.doctor import Resultado


def sistema(programas, respostas):
    """Patches para simular um PC: programas instalados e o que cada comando responde."""
    def which(nome):
        return f"/usr/bin/{nome}" if nome in programas else None

    def correr(comando):
        if comando[0] not in programas:
            return 127, ""
        return respostas.get(comando[0], (0, ""))

    return [mock.patch.object(doctor.shutil, "which", side_effect=which),
            mock.patch.object(doctor, "_correr", side_effect=correr)]


class TestVerificacoes(unittest.TestCase):

    def verificar(self, funcao, programas, respostas=None, *args):
        patches = sistema(programas, respostas or {})
        with patches[0], patches[1]:
            return funcao(*args)

    def test_docker_a_correr(self):
        r = self.verificar(doctor.verificar_docker, {"docker"}, {"docker": (0, "29.1.3")})
        self.assertEqual("ok", r.estado)
        self.assertIn("29.1.3", r.detalhe)

    def test_docker_nao_instalado(self):
        r = self.verificar(doctor.verificar_docker, set())
        self.assertEqual("falta", r.estado)
        self.assertIn("apt install docker.io", r.sugestao)

    def test_docker_parado(self):
        r = self.verificar(doctor.verificar_docker, {"docker"},
                           {"docker": (1, "Cannot connect to the Docker daemon")})
        self.assertIn("systemctl start docker", r.sugestao)

    def test_docker_sem_permissao(self):
        r = self.verificar(doctor.verificar_docker, {"docker"},
                           {"docker": (1, "permission denied while trying to connect")})
        self.assertIn("usermod -aG docker", r.sugestao)

    def test_maven_em_falta_e_so_aviso(self):
        r = self.verificar(doctor.verificar_maven, set())
        self.assertEqual("aviso", r.estado)

    def test_java_antigo_e_aviso(self):
        r = self.verificar(doctor.verificar_maven, {"mvn", "java"},
                           {"mvn": (0, "Apache Maven 3.9.9"),
                            "java": (0, 'openjdk version "17.0.2"')})
        self.assertEqual("aviso", r.estado)
        self.assertIn("21", r.detalhe)

    def test_comando_harness_instalado(self):
        r = self.verificar(doctor.verificar_comando, {"harness"})
        self.assertEqual("ok", r.estado)

    def test_comando_harness_em_falta_sugere_o_install(self):
        r = self.verificar(doctor.verificar_comando, set())
        self.assertEqual("aviso", r.estado)
        self.assertIn("./install.sh", r.sugestao)

    def test_python_atual_esta_ok(self):
        # Os próprios testes correm num Python ≥ 3.11 (é requisito da harness).
        self.assertEqual("ok", doctor.verificar_python().estado)


class TestOllama(unittest.TestCase):

    def verificar(self, instalado, servidor, modelo):
        with mock.patch.object(doctor.shutil, "which",
                               side_effect=lambda n: "/usr/bin/ollama" if instalado else None), \
             mock.patch.object(doctor.llm.ModeloOllama, "disponivel_servidor",
                               return_value=servidor), \
             mock.patch.object(doctor.llm.ModeloOllama, "disponivel", return_value=modelo):
            return doctor.verificar_ollama("qwen2.5-coder:7b")

    def test_tudo_pronto(self):
        servico, modelo = self.verificar(True, True, True)
        self.assertEqual(("ok", "ok"), (servico.estado, modelo.estado))

    def test_nao_instalado(self):
        servico, modelo = self.verificar(False, False, False)
        self.assertIn("install.sh", servico.sugestao)
        self.assertEqual("falta", modelo.estado)

    def test_instalado_mas_parado(self):
        servico, _ = self.verificar(True, False, False)
        self.assertIn("systemctl start ollama", servico.sugestao)

    def test_sem_o_modelo(self):
        servico, modelo = self.verificar(True, True, False)
        self.assertEqual("ok", servico.estado)
        self.assertEqual("ollama pull qwen2.5-coder:7b", modelo.sugestao)


class TestComandosDisponiveis(unittest.TestCase):

    def resultados(self, **estados):
        nomes = {"python": "Python", "git": "Git", "docker": "Docker", "maven": "Java/Maven",
                 "ollama": "Ollama", "modelo": "Modelo qwen2.5-coder:7b"}
        return [Resultado(nomes[chave], estado) for chave, estado in estados.items()]

    def test_tudo_instalado(self):
        r = self.resultados(python="ok", git="ok", docker="ok", maven="ok",
                            ollama="ok", modelo="ok")
        self.assertEqual(["new", "init", "check", "fix"], doctor.comandos_disponiveis(r))

    def test_sem_ollama_nao_ha_fix(self):
        r = self.resultados(python="ok", git="ok", docker="ok", maven="aviso",
                            ollama="falta", modelo="falta")
        self.assertEqual(["new", "init", "check"], doctor.comandos_disponiveis(r))

    def test_sem_docker_o_check_usa_o_maven_local(self):
        r = self.resultados(python="ok", git="ok", docker="falta", maven="ok",
                            ollama="ok", modelo="ok")
        self.assertEqual(["new", "init", "check", "fix --sem-docker"],
                         doctor.comandos_disponiveis(r))

    def test_sem_docker_nem_maven_nao_ha_check(self):
        r = self.resultados(python="ok", git="ok", docker="falta", maven="aviso",
                            ollama="falta", modelo="falta")
        self.assertEqual(["new", "init"], doctor.comandos_disponiveis(r))

    def test_texto_mostra_a_sugestao_do_que_falta(self):
        r = [Resultado("Ollama", "falta", "não encontrado", "curl ... | sh")]
        self.assertIn("→ curl ... | sh", doctor.texto(r))


class TestComandoDoctor(unittest.TestCase):

    def correr(self, resultados):
        saida = io.StringIO()
        with mock.patch.object(doctor, "diagnosticar_sistema", return_value=resultados), \
             contextlib.redirect_stdout(saida):
            return cli.main(["doctor"]), saida.getvalue()

    def test_codigo_0_quando_o_check_funciona(self):
        r = [Resultado("Python", "ok"), Resultado("Git", "ok"), Resultado("Docker", "ok")]
        codigo, saida = self.correr(r)
        self.assertEqual(0, codigo)
        self.assertIn("Pode usar: new, init, check", saida)

    def test_codigo_1_quando_falta_o_essencial(self):
        codigo, _ = self.correr([Resultado("Python", "ok"), Resultado("Git", "falta")])
        self.assertEqual(1, codigo)


if __name__ == "__main__":
    unittest.main()
