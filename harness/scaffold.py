"""Comando new: cria um projeto Java/Maven novo a partir do template.

O template é um projeto Maven REAL, que compila e passa no
"mvn verify" sozinho. Em vez de marcadores como {{group_id}}, a harness conhece os
valores usados no template e substitui-os pelos do projeto novo.

Passos:
    1. validar o nome e o groupId
    2. copiar templates/java-maven (sem target/ nem lixo)
    3. trocar groupId e artifactId no pom.xml
    4. trocar o package nos ficheiros .java
    5. mover as pastas do package para o caminho novo
    6. git init + primeiro commit
"""

import re
import shutil
import subprocess
from pathlib import Path

# Pasta do template: <raiz do repositório>/templates/java-maven
# (__file__ é este ficheiro; .parent é harness/; .parent.parent é a raiz).
TEMPLATE_JAVA_MAVEN = Path(__file__).resolve().parent.parent / "templates" / "java-maven"

# Valores usados no template, que são trocados pelos do projeto novo.
GROUP_ID_TEMPLATE = "pt.ulisboa.fc.pes.grupocanja"
ARTIFACT_ID_TEMPLATE = "exemplo"
PACKAGE_TEMPLATE = "pt.ulisboa.fc.pes.grupocanja"

# Pastas e ficheiros que nunca são copiados: resultados de builds e metadados.
IGNORAR = shutil.ignore_patterns("target", ".git", "__pycache__", "*.pyc")

# nome: minúsculas, números e hífenes, a começar por letra (ex.: loja-online).
NOME_VALIDO = re.compile(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")
# groupId: palavras separadas por pontos, cada uma a começar por letra (ex.: io.github.maria).
GROUP_ID_VALIDO = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*$")


class ErroScaffold(Exception):
    """Erro de utilização (nome inválido, pasta já existe...). O cli mostra a mensagem."""


def calcular_package(nome, group_id):
    """groupId + nome sem hífenes: ("loja-online", "io.github.maria") → io.github.maria.lojaonline.

    Os hífenes saem porque não são válidos em nomes de packages Java.
    """
    return f"{group_id}.{nome.replace('-', '')}"


def criar_projeto(nome, group_id, destino=".", template=TEMPLATE_JAVA_MAVEN, iniciar_git=True):
    """Cria o projeto em <destino>/<nome> e devolve o caminho da pasta criada."""
    # 1. Validar ANTES de escrever qualquer coisa no disco.
    if not NOME_VALIDO.match(nome):
        raise ErroScaffold(
            f"nome inválido: '{nome}'. Use minúsculas, números e hífenes (ex.: loja-online)."
        )
    if not GROUP_ID_VALIDO.match(group_id):
        raise ErroScaffold(
            f"groupId inválido: '{group_id}'. Use palavras separadas por pontos "
            "(ex.: io.github.maria)."
        )
    pasta = Path(destino).resolve() / nome
    if pasta.exists():
        # Nunca escrever por cima do trabalho de alguém.
        raise ErroScaffold(f"a pasta '{pasta}' já existe.")
    if not template.is_dir():
        raise ErroScaffold(f"template não encontrado em '{template}'.")

    package = calcular_package(nome, group_id)

    # 2. Copiar o template.
    shutil.copytree(template, pasta, ignore=IGNORAR)

    # 3. pom.xml: troca só as tags do próprio projeto. As dos plugins (que também têm
    #    <groupId> e <artifactId>) ficam intactas, porque têm outros valores.
    _substituir(pasta / "pom.xml", {
        f"<groupId>{GROUP_ID_TEMPLATE}</groupId>": f"<groupId>{group_id}</groupId>",
        f"<artifactId>{ARTIFACT_ID_TEMPLATE}</artifactId>": f"<artifactId>{nome}</artifactId>",
    })

    # 4. Ficheiros .java: linhas "package ..." e "import ..." com o package antigo.
    for ficheiro in pasta.rglob("*.java"):
        _substituir(ficheiro, {PACKAGE_TEMPLATE: package})

    # 5. Mover as pastas do package (em src/main/java e em src/test/java).
    for base in (pasta / "src" / "main" / "java", pasta / "src" / "test" / "java"):
        _mover_package(base, PACKAGE_TEMPLATE, package)

    # 6. Git.
    if iniciar_git:
        _iniciar_git(pasta)

    return pasta


def _substituir(ficheiro, trocas):
    """Aplica cada troca {texto antigo: texto novo} ao conteúdo do ficheiro."""
    texto = ficheiro.read_text(encoding="utf-8")
    for antigo, novo in trocas.items():
        texto = texto.replace(antigo, novo)
    ficheiro.write_text(texto, encoding="utf-8")


def _mover_package(base, package_antigo, package_novo):
    """Move base/pt/ulisboa/... para base/io/github/... e apaga as pastas antigas vazias."""
    antiga = base.joinpath(*package_antigo.split("."))
    if not antiga.is_dir():
        return
    nova = base.joinpath(*package_novo.split("."))
    nova.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(antiga), str(nova))

    # Apagar as pastas que ficaram vazias (ex.: pt/ulisboa/fc/pes/), de dentro para fora.
    pasta = antiga.parent
    while pasta != base and pasta.is_dir() and not any(pasta.iterdir()):
        pasta.rmdir()
        pasta = pasta.parent


def _iniciar_git(pasta):
    """git init + primeiro commit, para o projeto nascer já com histórico."""
    if shutil.which("git") is None:
        raise ErroScaffold("o git não está instalado; o projeto foi criado mas sem repositório.")

    def git(*args):
        subprocess.run(["git", *args], cwd=pasta, check=True, capture_output=True, text=True)

    git("init", "-b", "main")
    git("add", ".")
    # Se a pessoa não tiver nome/email configurados no git, o commit falharia.
    # Nesse caso usa-se uma identidade genérica só para este commit.
    identidade = []
    configurado = subprocess.run(["git", "config", "user.email"], cwd=pasta,
                                 capture_output=True, text=True)
    if not configurado.stdout.strip():
        identidade = ["-c", "user.name=harness", "-c", "user.email=harness@localhost"]
    git(*identidade, "commit", "-m", "chore: projeto gerado pela harness")
