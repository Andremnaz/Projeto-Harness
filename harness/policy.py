"""Limites do agente: lê o harness.toml do projeto e verifica cada alteração proposta.

É aqui que "os limites que o programador impõe" passam a ser REGRAS do código, e não
pedidos ao modelo. Antes de qualquer alteração do agente tocar no projeto, a harness
chama validar(); se a lista de motivos não vier vazia, a alteração é rejeitada.

Verifica:
    - o ficheiro está em pode_editar e não está em proibido (ex.: os testes);
    - a alteração não muda mais do que max_linhas_alteradas linhas;
    - a alteração não introduz texto_proibido (ex.: @SuppressWarnings para calar regras).
"""

import difflib
import fnmatch
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

NOME_FICHEIRO = "harness.toml"


@dataclass
class Politica:
    """Valores por defeito = os do harness.toml do template (usados se o ficheiro faltar)."""

    modelo: str = "qwen2.5-coder:7b"
    max_iteracoes: int = 10
    max_tentativas_por_problema: int = 2
    pode_editar: list[str] = field(default_factory=lambda: ["src/main/java/**"])
    proibido: list[str] = field(default_factory=lambda: [
        "src/test/**", "pom.xml", "checkstyle.xml", "Dockerfile", ".github/**",
        "harness.toml", "AGENTS.md"])
    max_linhas_alteradas: int = 30
    texto_proibido: list[str] = field(default_factory=lambda: [
        "@SuppressWarnings", "CHECKSTYLE:OFF", "NOPMD", "@Disabled", "@Ignore"])
    auto_corrigir: list[str] = field(default_factory=lambda: [
        "compilacao", "checkstyle", "pmd", "teste"])
    so_avisar: list[str] = field(default_factory=lambda: ["cpd", "maven"])
    max_classes_envolvidas: int = 2

    def pode_alterar(self, ficheiro):
        """True se o caminho (relativo ao projeto) pode ser alterado pelo agente."""
        caminho = ficheiro.replace("\\", "/")
        if any(fnmatch.fnmatchcase(caminho, padrao) for padrao in self.proibido):
            return False
        return any(fnmatch.fnmatchcase(caminho, padrao) for padrao in self.pode_editar)


def carregar(pasta):
    """Lê <pasta>/harness.toml. Sem ficheiro, usa os valores por defeito."""
    caminho = Path(pasta) / NOME_FICHEIRO
    if not caminho.is_file():
        return Politica()
    with open(caminho, "rb") as f:          # o tomllib exige o ficheiro em modo binário
        dados = tomllib.load(f)
    valores = {}
    for seccao in ("agente", "limites", "triagem"):
        valores.update(dados.get(seccao, {}))
    conhecidos = Politica.__dataclass_fields__
    desconhecidos = sorted(set(valores) - set(conhecidos))
    if desconhecidos:
        # Um erro de escrita no ficheiro não pode desligar um limite em silêncio.
        raise ValueError(f"{NOME_FICHEIRO}: opções desconhecidas: {', '.join(desconhecidos)}")
    return Politica(**valores)


def linhas_alteradas(original, novo):
    """Número de linhas acrescentadas + removidas entre dois textos."""
    diferencas = difflib.unified_diff(original.splitlines(), novo.splitlines(), lineterm="")
    return sum(1 for linha in diferencas
               if linha[:1] in "+-" and not linha.startswith(("+++", "---")))


def validar(politica, ficheiro, original, novo):
    """Devolve a lista de motivos para REJEITAR a alteração (vazia = aceite)."""
    motivos = []
    if not politica.pode_alterar(ficheiro):
        motivos.append(f"o agente não pode alterar '{ficheiro}'")
    alteradas = linhas_alteradas(original, novo)
    if alteradas == 0:
        motivos.append("a alteração não muda nada")
    elif alteradas > politica.max_linhas_alteradas:
        motivos.append(f"altera {alteradas} linhas (máximo: {politica.max_linhas_alteradas})")
    for texto in politica.texto_proibido:
        if novo.count(texto) > original.count(texto):
            motivos.append(f"introduz '{texto}' (desligar regras não é corrigir)")
    return motivos
