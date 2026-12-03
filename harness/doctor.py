"""Comando doctor: verifica se o PC tem o que a harness precisa e diz como instalar o que falta.

O "git clone" traz o código e a configuração, mas não as ferramentas do sistema (Python,
Git, Docker, Ollama e o modelo), tal como o pom.xml traz a lista de bibliotecas mas não as
bibliotecas. Este comando é o primeiro a correr num PC novo: diz o que está instalado, o
que falta, como instalar, e que comandos da harness já se podem usar.

Cada verificação devolve um Resultado com o estado:
    ok      está tudo bem
    aviso   falta, mas é opcional (ex.: Java/Maven locais, se houver Docker)
    falta   falta e impede algum comando
"""

import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from harness import llm, policy

PYTHON_MINIMO = (3, 11)


@dataclass
class Resultado:
    nome: str
    estado: str           # ok | aviso | falta
    detalhe: str = ""     # ex.: versão encontrada
    sugestao: str = ""    # o que fazer se não estiver ok


def _correr(comando):
    """Corre um comando e devolve (código, saída). Código 127 se o programa não existir."""
    if shutil.which(comando[0]) is None:
        return 127, ""
    try:
        r = subprocess.run(comando, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return 1, ""
    return r.returncode, (r.stdout + r.stderr).strip()


def _versao(texto):
    encontrada = re.search(r"\d+(\.\d+)+", texto)
    return encontrada.group(0) if encontrada else ""


# ---------------------------------------------------------------- verificações

def verificar_python():
    versao = ".".join(map(str, sys.version_info[:3]))
    if sys.version_info[:2] >= PYTHON_MINIMO:
        return Resultado("Python", "ok", versao)
    return Resultado("Python", "falta", f"{versao} (precisa de ≥ 3.11)",
                     "instale o Python 3.11 ou mais recente")


def verificar_git():
    codigo, saida = _correr(["git", "--version"])
    if codigo == 0:
        return Resultado("Git", "ok", _versao(saida))
    return Resultado("Git", "falta", "não encontrado", "sudo apt install git")


def verificar_docker():
    if shutil.which("docker") is None:
        return Resultado("Docker", "falta", "não encontrado",
                         "sudo apt install docker.io && sudo usermod -aG docker $USER "
                         "(depois termine a sessão e volte a entrar)")
    codigo, saida = _correr(["docker", "info", "--format", "{{.ServerVersion}}"])
    if codigo == 0:
        return Resultado("Docker", "ok", f"{_versao(saida)} (sandbox disponível)")
    if "permission denied" in saida.lower():
        return Resultado("Docker", "falta", "sem permissão para usar o Docker",
                         "sudo usermod -aG docker $USER (depois termine a sessão e volte a entrar)")
    return Resultado("Docker", "falta", "instalado, mas o serviço não está a correr",
                     "sudo systemctl start docker")


def verificar_maven():
    """Java e Maven locais só são precisos para o --sem-docker: por isso é só um aviso."""
    codigo_mvn, saida_mvn = _correr(["mvn", "-v"])
    codigo_java, saida_java = _correr(["java", "-version"])
    if codigo_mvn == 0 and codigo_java == 0:
        java = _versao(saida_java)
        if java and int(java.split(".")[0]) < 21:
            return Resultado("Java/Maven", "aviso", f"Java {java} (os projetos pedem o 21)",
                             "instale o JDK 21 (só para usar --sem-docker)")
        return Resultado("Java/Maven", "ok", f"Java {java}, Maven {_versao(saida_mvn)}")
    return Resultado("Java/Maven", "aviso", "não encontrados (opcional com Docker)",
                     "sudo apt install openjdk-21-jdk maven (só para usar --sem-docker)")


def verificar_comando():
    """O comando "harness" está instalado (dá para o escrever em qualquer pasta)?"""
    caminho = shutil.which("harness")
    if caminho:
        return Resultado("Comando harness", "ok", caminho)
    return Resultado("Comando harness", "aviso", "não instalado (usa-se ./bin/harness)",
                     "./install.sh   (na pasta do repositório; depois: harness ...)")


def verificar_ollama(modelo):
    """Devolve dois resultados: o serviço Ollama e o modelo configurado."""
    cliente = llm.ModeloOllama(modelo)
    instalado = shutil.which("ollama") is not None
    a_correr = cliente.disponivel_servidor()

    if not a_correr:
        if instalado:
            servico = Resultado("Ollama", "falta", "instalado, mas não está a correr",
                                "sudo systemctl start ollama   (ou: ollama serve)")
        else:
            servico = Resultado("Ollama", "falta", "não encontrado",
                                "curl -fsSL https://ollama.com/install.sh | sh")
        return servico, Resultado(f"Modelo {modelo}", "falta", "Ollama indisponível",
                                  f"ollama pull {modelo}   (depois de instalar o Ollama)")

    servico = Resultado("Ollama", "ok", cliente.url)
    if cliente.disponivel():
        return servico, Resultado(f"Modelo {modelo}", "ok", "descarregado")
    return servico, Resultado(f"Modelo {modelo}", "falta", "não descarregado",
                              f"ollama pull {modelo}")


# ---------------------------------------------------------------- resumo

def diagnosticar_sistema(pasta="."):
    """Corre todas as verificações. O modelo é o do harness.toml da pasta (ou o por defeito)."""
    try:
        modelo = policy.carregar(Path(pasta)).modelo
    except (ValueError, OSError):
        modelo = policy.Politica().modelo
    resultados = [verificar_python(), verificar_git(), verificar_comando(), verificar_docker(),
                  verificar_maven()]
    resultados += verificar_ollama(modelo)
    return resultados


def comandos_disponiveis(resultados):
    """Que comandos da harness se podem usar com o que está instalado."""
    ok = {r.nome.split()[0] for r in resultados if r.estado == "ok"}
    base = {"Python", "Git"} <= ok
    maven = "Docker" in ok or "Java/Maven" in ok          # check precisa de um dos dois
    disponiveis = []
    if base:
        disponiveis += ["new", "init"]
    if base and maven:
        disponiveis.append("check")
    if base and maven and {"Ollama", "Modelo"} <= ok:
        disponiveis.append("fix" if "Docker" in ok else "fix --sem-docker")
    return disponiveis


def texto(resultados):
    simbolos = {"ok": "✓", "aviso": "–", "falta": "✗"}
    linhas = ["Verificação do sistema", ""]
    for r in resultados:
        linhas.append(f"{simbolos[r.estado]} {r.nome:<26} {r.detalhe}")
        if r.estado != "ok" and r.sugestao:
            linhas.append(f"    → {r.sugestao}")
    disponiveis = comandos_disponiveis(resultados)
    linhas += ["", "Pode usar: " + (", ".join(disponiveis) if disponiveis else "nenhum comando")]
    if "fix" not in disponiveis and "fix --sem-docker" not in disponiveis:
        linhas.append("Para usar o fix: resolva os ✗ acima.")
    return "\n".join(linhas)
