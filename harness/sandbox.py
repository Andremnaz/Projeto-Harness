"""Sandbox: corre comandos do projeto dentro de um contentor Docker.
Corre automáticamente a para abrir o docker de forma automatica sem ter que escrever
o código maior.
A harness usa este módulo para que ninguém (pessoa ou agente) tenha de se lembrar dos
comandos docker nem das opções de segurança. Elas ficam escritas aqui, num só sítio:

    --rm               o contentor é apagado no fim
    --network none     sem internet: não descarrega nada nem envia o código para fora
    -u <uid>:<gid>     corre como o utilizador atual, não como root
    -v <projeto>:/app  o contentor só vê a pasta do projeto

A imagem é construída a partir do Dockerfile do próprio projeto. O nome da imagem inclui
um resumo (hash) do Dockerfile, do pom.xml e do checkstyle.xml: enquanto esses ficheiros
não mudarem, a imagem é reaproveitada; se mudarem, é construída outra vez.
"""

import hashlib
import os
import re
import shutil
import subprocess
from pathlib import Path

# Ficheiros que definem o conteúdo da imagem (se mudarem, a imagem tem de ser refeita).
FICHEIROS_DA_IMAGEM = ["Dockerfile", "pom.xml", "checkstyle.xml"]


class ErroSandbox(Exception):
    """Não foi possível usar o Docker (não instalado, sem Dockerfile, build falhou...)."""


def docker_disponivel():
    """True se o comando docker existe e o serviço do Docker está a correr."""
    if shutil.which("docker") is None:
        return False
    resultado = subprocess.run(["docker", "info"], capture_output=True, text=True)
    return resultado.returncode == 0


def nome_imagem(pasta):
    """harness-<projeto>:<hash>, ex.: harness-buggy-shop:3fa2c91b07de"""
    pasta = Path(pasta).resolve()
    resumo = hashlib.sha256()
    for nome in FICHEIROS_DA_IMAGEM:
        ficheiro = pasta / nome
        if ficheiro.is_file():
            resumo.update(nome.encode())
            resumo.update(ficheiro.read_bytes())
    # Nomes de imagens Docker: só minúsculas, números, ".", "_" e "-".
    projeto = re.sub(r"[^a-z0-9._-]", "-", pasta.name.lower()) or "projeto"
    return f"harness-{projeto}:{resumo.hexdigest()[:12]}"


def garantir_imagem(pasta, avisar=print):
    """Constrói a imagem do projeto se ainda não existir. Devolve o nome da imagem."""
    pasta = Path(pasta).resolve()
    if not (pasta / "Dockerfile").is_file():
        raise ErroSandbox(f"o projeto não tem Dockerfile ('{pasta}'). "
                          "Use --sem-docker para correr sem sandbox.")
    imagem = nome_imagem(pasta)
    existe = subprocess.run(["docker", "image", "inspect", imagem], capture_output=True)
    if existe.returncode == 0:
        return imagem

    avisar(f"A construir a imagem {imagem} (só acontece da primeira vez ou quando o "
           "pom.xml muda; precisa de internet)...")
    construcao = subprocess.run(["docker", "build", "-q", "-t", imagem, str(pasta)],
                                capture_output=True, text=True)
    if construcao.returncode != 0:
        ultimas = "\n".join((construcao.stdout + construcao.stderr).splitlines()[-15:])
        raise ErroSandbox(f"o docker build falhou:\n{ultimas}")
    return imagem


def comando_docker(pasta, imagem, comando):
    """Monta o comando docker run completo (separado para poder ser testado)."""
    pasta = Path(pasta).resolve()
    docker = ["docker", "run", "--rm", "--network", "none"]
    # Em Linux/macOS corre como o utilizador atual; no Windows não existe getuid.
    if hasattr(os, "getuid"):
        docker += ["-u", f"{os.getuid()}:{os.getgid()}"]
    docker += ["-v", f"{pasta}:/app", imagem]

    # Sem rede, o Maven tem de trabalhar offline (-o): tudo o que precisa está na imagem.
    if comando and comando[0] == "mvn" and "-o" not in comando:
        comando = [comando[0], "-o", *comando[1:]]
    return docker + list(comando)


def executar_docker(pasta, comando, avisar=print):
    """Corre o comando dentro do contentor. Mesma interface que diagnose.executar_local:
    recebe (pasta, comando) e devolve (código de saída, saída)."""
    imagem = garantir_imagem(pasta, avisar)
    resultado = subprocess.run(comando_docker(pasta, imagem, comando),
                               capture_output=True, text=True)
    return resultado.returncode, resultado.stdout + resultado.stderr
