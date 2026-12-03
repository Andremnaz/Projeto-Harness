"""Triagem: para cada problema do check, decide se o agente CORRIGE ou só AVISA.

É a ideia central do projeto: "o agente corrige o que é seguro e explica o resto".
A decisão é feita por regras simples e determinísticas (não pelo modelo), para ser
previsível e explicável. Um problema vai para AVISO quando:

    - a ferramenta está em so_avisar (ex.: código duplicado pede um refactoring);
    - o ficheiro a alterar está protegido pela política (ex.: um problema num teste);
    - não se sabe que ficheiro alterar;
    - é um teste a falhar que usa mais classes do projeto do que max_classes_envolvidas
      (sinal de uma regra de negócio que atravessa várias classes).

Os problemas a corrigir são agrupados por ficheiro: o agente trata um ficheiro de cada
vez, com todos os problemas desse ficheiro (ex.: dois avisos de estilo em Carrinho.java).
"""

import re
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Tarefa:
    """Trabalho para o agente: um ficheiro e os problemas a resolver nele."""

    ficheiro: str                    # relativo ao projeto
    problemas: list = field(default_factory=list)


@dataclass
class Aviso:
    """Problema que o agente não vai tentar corrigir, e porquê."""

    problema: object
    motivo: str
    envolvidos: list[str] = field(default_factory=list)
    hipotese: str = ""      # explicação provável dada pelo modelo (só no fix)


def triar(diagnostico, politica, pasta):
    """Devolve (tarefas, avisos) para os problemas do diagnóstico."""
    pasta = Path(pasta)
    classes = _classes_do_projeto(pasta)
    por_ficheiro, avisos = {}, []

    for problema in diagnostico.problemas:
        alvo, envolvidos, motivo = _alvo(problema, politica, pasta, classes)
        if motivo:
            avisos.append(Aviso(problema, motivo, envolvidos))
        else:
            por_ficheiro.setdefault(alvo, []).append(problema)

    tarefas = [Tarefa(ficheiro, problemas) for ficheiro, problemas in por_ficheiro.items()]
    return tarefas, avisos


def _alvo(problema, politica, pasta, classes):
    """(ficheiro a alterar, ficheiros envolvidos, motivo para avisar ou None)."""
    if problema.ferramenta in politica.so_avisar:
        return None, problema.envolvidos, f"'{problema.ferramenta}' está em so_avisar"
    if problema.ferramenta not in politica.auto_corrigir:
        return None, problema.envolvidos, f"'{problema.ferramenta}' não está em auto_corrigir"
    if not problema.ficheiro:
        return None, [], "não se sabe que ficheiro alterar"

    if problema.ferramenta == "teste":
        return _alvo_de_teste(problema, politica, pasta, classes)

    if not politica.pode_alterar(problema.ficheiro):
        return None, [problema.ficheiro], f"'{problema.ficheiro}' está protegido pela política"
    return problema.ficheiro, [problema.ficheiro], None


def _alvo_de_teste(problema, politica, pasta, classes):
    """Um teste falhou: o erro está no código testado, que é o que o agente pode mudar."""
    teste = pasta / problema.ficheiro
    texto = teste.read_text(encoding="utf-8") if teste.is_file() else ""
    nome_teste = Path(problema.ficheiro).stem
    # Classes do projeto que o teste usa (palavras do teste que são nomes de classes).
    usadas = sorted(nome for nome in classes
                    if nome != nome_teste and re.search(rf"\b{nome}\b", texto))
    envolvidos = [classes[nome] for nome in usadas]

    if len(usadas) > politica.max_classes_envolvidas:
        return None, envolvidos, (f"o teste usa {len(usadas)} classes do projeto "
                                  f"({', '.join(usadas)}): provável regra de negócio que "
                                  "atravessa várias classes")
    # Convenção: DescontoTest testa Desconto.
    testada = nome_teste.removesuffix("Test")
    alvo = classes.get(testada) or (envolvidos[0] if len(envolvidos) == 1 else None)
    if alvo is None:
        return None, envolvidos, "não é claro que classe o teste está a testar"
    if not politica.pode_alterar(alvo):
        return None, envolvidos, f"'{alvo}' está protegido pela política"
    return alvo, envolvidos, None


def _classes_do_projeto(pasta):
    """{nome da classe: caminho relativo} para os .java de src/main/java."""
    base = pasta / "src" / "main" / "java"
    if not base.is_dir():
        return {}
    return {f.stem: f.relative_to(pasta).as_posix() for f in sorted(base.rglob("*.java"))}
