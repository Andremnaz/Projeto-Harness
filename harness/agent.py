"""Comando fix: o agente corrige o que é seguro e explica o resto.

O ciclo, para cada ficheiro que a triagem mandou corrigir:

    1. a harness pede ao modelo o ficheiro corrigido (o modelo só devolve texto);
    2. a POLÍTICA verifica a proposta (ficheiro permitido, tamanho, texto proibido);
    3. a harness grava-a e corre o CHECK (na sandbox Docker): o juiz é o Maven, não o modelo;
    4. se ficaram MENOS problemas nesse ficheiro e não apareceu NENHUM novo → commit
       (mesmo que só tenha resolvido parte: o que falta é tentado a seguir, já em cima do
       ficheiro melhorado — progresso parcial, ver ADR 0006);
       senão → a alteração é desfeita e tenta-se outra vez (com o motivo da falha);
    5. depois de max_tentativas_por_problema falhadas seguidas, o que falta passa a AVISO.

Os problemas que a triagem mandou só avisar 
nunca são alterados: o relatório junta os factos (teste, mensagem, classes envolvidas) e
uma hipótese do modelo, marcada como hipótese.

Tudo acontece num branch novo (harness/fix-<data>). No fim a harness volta ao branch
original: o código do utilizador não muda até ele rever e fazer merge.
"""

import re
import subprocess
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from harness import diagnose, policy, triage

# Limite de texto de outros ficheiros enviado ao modelo (modelos pequenos têm pouco contexto).
MAX_CONTEXTO = 12000


class ErroFix(Exception):
    """O fix não pode começar (não é um repositório Git, há alterações por gravar...)."""


@dataclass
class Tentativa:
    ficheiro: str
    aceite: bool
    motivo: str = ""          # porque foi rejeitada (vazio se aceite)


@dataclass
class ResultadoFix:
    branch: str
    branch_original: str
    antes: object                                   # Diagnostico inicial
    depois: object = None                           # Diagnostico final (no branch do fix)
    commits: list[tuple[str, str, list]] = field(default_factory=list)  # (hash, ficheiro, regras)
    tentativas: list[Tentativa] = field(default_factory=list)
    avisos: list = field(default_factory=list)      # triage.Aviso (com .hipotese)


# ---------------------------------------------------------------- ciclo principal

def corrigir(pasta, modelo, politica=None, executar=diagnose.executar_local,
             avisar=print, com_hipoteses=True):
    """Corre o fix no projeto e devolve o ResultadoFix."""
    pasta = Path(pasta).resolve()
    politica = politica or policy.carregar(pasta)
    original = _preparar_git(pasta)
    branch = "harness/fix-" + datetime.now().strftime("%Y%m%d-%H%M%S")
    _git(pasta, "switch", "-c", branch)

    try:
        avisar("A diagnosticar o projeto...")
        atual = diagnose.diagnosticar(pasta, executar)
        resultado = ResultadoFix(branch, original, antes=atual)
        tarefas, avisos = triage.triar(atual, politica, pasta)
        avisar(f"{len(tarefas)} ficheiro(s) para corrigir, {len(avisos)} aviso(s).")

        iteracoes = 0
        for tarefa in tarefas:
            falhas = 0               # tentativas falhadas SEGUIDAS neste ficheiro
            motivo_anterior = ""
            while (tarefa.problemas and falhas < politica.max_tentativas_por_problema
                   and iteracoes < politica.max_iteracoes):
                iteracoes += 1
                avisar(f"[{iteracoes}] {_nome(tarefa.ficheiro)} "
                       f"({len(tarefa.problemas)} problema(s))...")
                aceite, motivo, novo_diag, resolvidos = _tentar(
                    pasta, tarefa, atual, modelo, politica, executar, motivo_anterior)
                resultado.tentativas.append(Tentativa(tarefa.ficheiro, aceite, motivo))
                if not aceite:
                    avisar(f"    rejeitado: {motivo}")
                    falhas += 1
                    motivo_anterior = motivo
                    continue

                regras = sorted({p.regra or p.ferramenta for p in resolvidos})
                resultado.commits.append((_commit(pasta, tarefa.ficheiro, regras),
                                          tarefa.ficheiro, regras))
                atual = novo_diag
                # O que falta, com as linhas atualizadas pelo novo diagnóstico.
                chaves = {_chave(p) for p in tarefa.problemas} - {_chave(p) for p in resolvidos}
                tarefa.problemas = [p for p in atual.problemas if _chave(p) in chaves]
                falhas, motivo_anterior = 0, ""
                if tarefa.problemas:
                    avisar(f"    corrigido em parte ({', '.join(regras)}); "
                           f"falta: {_resumo(tarefa.problemas)}")
                else:
                    avisar(f"    corrigido ({', '.join(regras)})")

            for problema in tarefa.problemas:
                avisos.append(triage.Aviso(
                    problema, "o agente não conseguiu corrigir dentro dos limites",
                    [tarefa.ficheiro]))

        resultado.depois = atual
        resultado.avisos = avisos
        if com_hipoteses:
            # Só para testes a falhar: é aí que uma explicação ajuda (nos avisos de estilo a
            # própria mensagem já diz o que está mal) e cada hipótese custa tempo de modelo.
            for aviso in avisos:
                if aviso.problema.ferramenta == "teste":
                    aviso.hipotese = _hipotese(pasta, aviso, modelo)
        return resultado
    finally:
        # Voltar sempre ao branch original (mesmo com erro): o código do utilizador fica
        # como estava. Se não houve correções, o branch do fix não serve para nada.
        _git(pasta, "checkout", "--", ".", verificar=False)
        _git(pasta, "switch", original)
        if not _git(pasta, "log", "--oneline", f"{original}..{branch}").strip():
            _git(pasta, "branch", "-D", branch, verificar=False)


def _tentar(pasta, tarefa, atual, modelo, politica, executar, motivo_anterior):
    """Uma tentativa de corrigir um ficheiro.

    Devolve (aceite, motivo da rejeição, novo diagnóstico, problemas resolvidos).
    """
    caminho = pasta / tarefa.ficheiro
    original = caminho.read_text(encoding="utf-8")
    resposta = modelo.perguntar(construir_prompt(pasta, tarefa, original, motivo_anterior))
    novo = extrair_codigo(resposta)
    if novo is None:
        return False, "a resposta do modelo não tinha o ficheiro em código Java", None, []

    motivos = policy.validar(politica, tarefa.ficheiro, original, novo)
    if motivos:
        return False, "; ".join(motivos), None, []

    caminho.write_text(novo, encoding="utf-8")
    novo_diag = diagnose.diagnosticar(pasta, executar)
    resolvidos, motivo = _avaliar(atual, novo_diag, tarefa)
    if motivo:
        caminho.write_text(original, encoding="utf-8")    # desfazer
        return False, motivo, None, []
    return True, "", novo_diag, resolvidos


def _avaliar(antes, depois, tarefa):
    """Compara o check antes e depois da alteração. Devolve (resolvidos, motivo).

    Aceite (motivo None) se compila, resolveu PELO MENOS UM problema da tarefa e não
    apareceu NENHUM problema novo. Pode ficar parte por resolver (progresso parcial).
    As linhas mudam com as alterações, por isso os problemas comparam-se sem a linha.
    """
    if not depois.compilou:
        return [], "a alteração não compila: " + _resumo(depois.por_ferramenta("compilacao"))
    chaves_antes = {_chave(p) for p in antes.problemas}
    novos = [p for p in depois.problemas if _chave(p) not in chaves_antes]
    if novos:
        return [], "criou problemas novos: " + _resumo(novos)
    chaves_depois = {_chave(p) for p in depois.problemas}
    resolvidos = [p for p in tarefa.problemas if _chave(p) not in chaves_depois]
    if not resolvidos:
        return [], "não resolveu nenhum problema: " + _resumo(tarefa.problemas)
    return resolvidos, None


def _chave(problema):
    return (problema.ferramenta, problema.ficheiro, problema.regra)


def _resumo(problemas):
    return ", ".join(f"{p.regra or p.ferramenta} ({_nome(p.ficheiro or '')})"
                     for p in problemas[:4])


# ---------------------------------------------------------------- conversa com o modelo

def construir_prompt(pasta, tarefa, conteudo, motivo_anterior=""):
    """Prompt para corrigir um ficheiro. Em inglês: os modelos de código pequenos seguem
    instruções em inglês com mais fiabilidade."""
    linhas = [
        "You are fixing a Java 21 Maven project. Fix ONLY the problems listed below in the "
        f"file `{tarefa.ficheiro}`.",
        "",
        "Rules:",
        "- Return the COMPLETE corrected file in ONE ```java code block, and nothing else.",
        "- Change as little as possible. Keep everything else exactly the same.",
        "- Do not add @SuppressWarnings, CHECKSTYLE:OFF or NOPMD. Do not remove features.",
        "- Tests are correct and cannot be changed: fix the code so the tests pass.",
        "- If you rename a method, keep the code compiling.",
        "",
        "Problems:",
    ]
    testes = []
    for p in tarefa.problemas:
        local = f"line {p.linha}" if p.linha else "file"
        linhas.append(f"- [{p.ferramenta} {p.regra or ''}] {local}: {p.mensagem}")
        if p.ferramenta == "teste":
            testes.append(p)
    for p in testes:
        teste = pasta / p.ficheiro
        if teste.is_file():
            linhas += ["", f"The failing test is in `{p.ficheiro}`:", "```java",
                       teste.read_text(encoding="utf-8")[:MAX_CONTEXTO], "```"]
    if motivo_anterior:
        linhas += ["", f"Your previous attempt was rejected: {motivo_anterior}. Try again."]
    linhas += ["", f"Current content of `{tarefa.ficheiro}`:", "```java", conteudo, "```"]
    return "\n".join(linhas)


def extrair_codigo(resposta):
    """O conteúdo do (maior) bloco ```java da resposta, ou None se não houver código."""
    blocos = re.findall(r"```(?:java)?[ \t]*\n(.*?)```", resposta, re.DOTALL)
    if blocos:
        codigo = max(blocos, key=len)
    elif resposta.lstrip().startswith(("package ", "import ", "public ", "/*", "//")):
        codigo = resposta                    # o modelo esqueceu-se do bloco
    else:
        return None
    codigo = codigo.strip("\n") + "\n"
    return codigo if ("class " in codigo or "interface " in codigo) else None


def _hipotese(pasta, aviso, modelo):
    """Pede ao modelo uma explicação provável (sem código). Nunca altera nada."""
    p = aviso.problema
    ficheiros = [p.ficheiro] + [f for f in aviso.envolvidos if f != p.ficheiro]
    partes = [
        "A Java project has a problem that will be reviewed by a human. Explain the most "
        "likely cause in at most 3 short sentences, in Portuguese (Portugal). Do not write "
        "code. Start with 'Hipótese:'.",
        "",
        f"Problem: [{p.ferramenta} {p.regra or ''}] {p.mensagem}",
    ]
    tamanho = 0
    for relativo in ficheiros:
        caminho = pasta / relativo if relativo else None
        if caminho and caminho.is_file() and tamanho < MAX_CONTEXTO:
            texto = caminho.read_text(encoding="utf-8")
            tamanho += len(texto)
            partes += ["", f"`{relativo}`:", "```java", texto, "```"]
    erro = "o modelo não deu resposta"
    for _ in range(2):              # o Ollama às vezes falha (HTTP 500, resposta vazia): 2 vezes
        try:
            resposta = modelo.perguntar("\n".join(partes)).strip()
        except Exception as e:      # a hipótese é um extra: se falhar, o aviso continua
            erro = e
            continue
        if resposta:
            return resposta
    return f"(sem hipótese: {erro})"


# ---------------------------------------------------------------- Git

def _git(pasta, *args, verificar=True):
    resultado = subprocess.run(["git", *args], cwd=pasta, capture_output=True, text=True)
    if verificar and resultado.returncode != 0:
        raise ErroFix(f"git {' '.join(args)} falhou: {resultado.stderr.strip()}")
    return resultado.stdout


def _preparar_git(pasta):
    """Confirma que é um repositório limpo e devolve o branch atual."""
    if _git(pasta, "rev-parse", "--is-inside-work-tree", verificar=False).strip() != "true":
        raise ErroFix(f"'{pasta}' não é um repositório Git (o fix trabalha num branch).")
    if _git(pasta, "status", "--porcelain").strip():
        raise ErroFix("há alterações por gravar; faça commit (ou stash) antes do fix.")
    branch = _git(pasta, "branch", "--show-current").strip()
    if not branch:
        raise ErroFix("não está em nenhum branch (HEAD destacado).")
    return branch


def _commit(pasta, ficheiro, regras):
    """Commit de uma correção. Devolve o hash curto."""
    _git(pasta, "add", ficheiro)
    identidade = []
    if not _git(pasta, "config", "user.email", verificar=False).strip():
        identidade = ["-c", "user.name=harness", "-c", "user.email=harness@localhost"]
    mensagem = f"fix: {', '.join(regras)} em {_nome(ficheiro)} (harness fix)"
    _git(pasta, *identidade, "commit", "-m", mensagem)
    return _git(pasta, "rev-parse", "--short", "HEAD").strip()


def _nome(ficheiro):
    return ficheiro.rsplit("/", 1)[-1]
