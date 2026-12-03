"""Comando check: corre o Maven e junta numa lista todos os problemas do projeto.

Lê o os ficheiros em xml e junta tudo numa lista que fica na memória, o report.py irá 
transformar isso numa resumo

Apaga /target antigo para nenhum relatorio antigo se fazer passar por um novo

O "mvn verify" normal pára no primeiro problema (ex.: um teste a falhar) e as ferramentas
seguintes nunca chegam a correr. Aqui corre-se em "modo diagnóstico":
as falhas de testes, Checkstyle, PMD e CPD não param a build, e no fim a harness lê os
relatórios XML que cada ferramenta deixa em target/:

    compilação  → saída do Maven no terminal (linhas "[ERROR] Ficheiro.java:[linha,col] ...")
    testes      → target/surefire-reports/TEST-*.xml
    Checkstyle  → target/checkstyle-result.xml
    PMD         → target/pmd.xml
    CPD         → target/cpd.xml
    cobertura   → target/site/jacoco/jacoco.xml

Tudo é convertido para uma lista de Problema, igual para todas as ferramentas. É essa lista
que o relatório mostra e que o agente (harness fix) vai receber.

Os caminhos nos relatórios são absolutos e dependem de onde o Maven correu (no PC é
/home/..., no contentor é /app/...). Por isso guardam-se sempre relativos ao projeto,
a partir de "src/".
"""

import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

# Maven em modo diagnóstico: corre tudo até ao fim, mesmo com falhas.
COMANDO_DIAGNOSTICO = [
    "mvn", "-B", "verify",
    "-Dmaven.test.failure.ignore=true",     # testes a falhar não param a build
    "-Dcheckstyle.failOnViolation=false",   # violações de estilo não param a build
    "-Dpmd.failOnViolation=false",          # nem as do PMD
    "-Dcpd.failOnViolation=false",          # nem o código duplicado
]

# Projetos que já existiam podem não ter as ferramentas de qualidade no pom.xml.
# Em vez de alterar o pom do utilizador (ver ADR 0005), o check chama-as diretamente
# pela linha de comandos, com versões FIXAS (as mesmas do template e do Dockerfile).
JACOCO = "org.jacoco:jacoco-maven-plugin:0.8.12"
CHECKSTYLE = "org.apache.maven.plugins:maven-checkstyle-plugin:3.6.0"
PMD = "org.apache.maven.plugins:maven-pmd-plugin:3.26.0"

# Erro de compilação na saída do Maven, ex.:
# [ERROR] /app/src/main/java/x/App.java:[12,9] cannot find symbol
ERRO_COMPILACAO = re.compile(r"^\[ERROR\] (\S+\.java):\[(\d+),\d+\] (.+)$", re.MULTILINE)


@dataclass
class Problema:
    """Um problema encontrado por uma das ferramentas."""

    ferramenta: str            # compilacao | teste | checkstyle | pmd | cpd | maven
    mensagem: str
    ficheiro: str | None = None    # relativo ao projeto, ex.: src/main/java/.../App.java
    linha: int | None = None
    regra: str | None = None       # ex.: NeedBraces, UnusedLocalVariable, nome do teste
    # Outros ficheiros relacionados (ex.: as duas cópias de um bloco duplicado, ou as
    # classes do projeto que aparecem no stack trace de um teste). Usado na triagem.
    envolvidos: list[str] = field(default_factory=list)
    detalhe: str = ""              # ex.: excerto do stack trace


@dataclass
class Cobertura:
    linhas_cobertas: int
    linhas_total: int
    ramos_cobertos: int
    ramos_total: int

    @staticmethod
    def percentagem(cobertos, total):
        return 100.0 if total == 0 else 100.0 * cobertos / total


@dataclass
class Diagnostico:
    """Resultado completo do check."""

    problemas: list[Problema]
    compilou: bool
    testes_total: int = 0
    cobertura: Cobertura | None = None
    saida_maven: str = ""
    # Ferramentas que chegaram a correr (têm relatório). None = todas (útil nos testes).
    # Uma ferramenta que não correu NÃO pode aparecer como "sem problemas".
    verificadas: set[str] | None = None

    @property
    def ok(self):
        return not self.problemas

    def verificou(self, ferramenta):
        return self.verificadas is None or ferramenta in self.verificadas

    def por_ferramenta(self, ferramenta):
        return [p for p in self.problemas if p.ferramenta == ferramenta]


def executar_local(pasta, comando):
    """Corre o comando diretamente no PC (sem sandbox). Devolve (código, saída)."""
    resultado = subprocess.run(comando, cwd=pasta, capture_output=True, text=True)
    return resultado.returncode, resultado.stdout + resultado.stderr


def diagnosticar(pasta, executar=executar_local):
    """Corre o Maven em modo diagnóstico na pasta e devolve o Diagnostico.

    executar é a função que corre o comando: executar_local (no PC) ou a da sandbox
    (no contentor Docker). Assim o diagnóstico não depende de onde corre.
    """
    pasta = Path(pasta)
    if not (pasta / "pom.xml").is_file():
        raise FileNotFoundError(f"não há pom.xml em '{pasta}'")

    # Apagar relatórios antigos: sem isto, um relatório de uma execução anterior podia
    # aparecer como se fosse desta (ex.: testes que já não existem).
    shutil.rmtree(pasta / "target", ignore_errors=True)

    codigo, saida = executar(pasta, comando_diagnostico(pasta))
    return ler_relatorios(pasta, saida, codigo)


def comando_diagnostico(pasta):
    """O comando Maven para esta pasta.

    Num projeto criado pela harness, o pom.xml já liga todas as ferramentas à fase verify
    e basta COMANDO_DIAGNOSTICO. Num projeto que já existia, as que faltam no pom são
    acrescentadas como goals explícitos (ex.: maven-pmd-plugin:3.26.0:check), sem tocar
    no pom.xml.
    """
    pasta = Path(pasta)
    pom = (pasta / "pom.xml").read_text(encoding="utf-8")
    antes, depois = [], []

    if "jacoco-maven-plugin" not in pom:
        # prepare-agent tem de correr ANTES dos testes, e report depois.
        antes.append(f"{JACOCO}:prepare-agent")
        depois.append(f"{JACOCO}:report")
    elif "<goal>report</goal>" not in pom:
        # O pom já mede a cobertura (prepare-agent) mas não gera o relatório: só se
        # acrescenta o report. Nunca um segundo prepare-agent: dois agentes de cobertura
        # na mesma JVM rebentam os testes (issue #6).
        depois.append(f"{JACOCO}:report")
    if "maven-checkstyle-plugin" not in pom and (pasta / "checkstyle.xml").is_file():
        # Sem checkstyle.xml não há regras para aplicar ("harness init" copia-o).
        depois += [f"{CHECKSTYLE}:check",
                   "-Dcheckstyle.config.location=checkstyle.xml",
                   "-Dcheckstyle.includeTestSourceDirectory=true",
                   "-Dcheckstyle.consoleOutput=true",
                   "-Dcheckstyle.violationSeverity=warning"]
    if "maven-pmd-plugin" not in pom:
        depois += [f"{PMD}:check", f"{PMD}:cpd-check"]

    mvn, batch, verify, *opcoes = COMANDO_DIAGNOSTICO
    return [mvn, batch, *antes, verify, *depois, *opcoes]


def ler_relatorios(pasta, saida_maven="", codigo_maven=0):
    """Lê os relatórios em pasta/target e a saída do Maven, e monta o Diagnostico."""
    pasta = Path(pasta)
    target = pasta / "target"

    problemas = _erros_compilacao(saida_maven)
    compilou = not problemas

    testes_total, falhas = _ler_surefire(target / "surefire-reports")
    problemas += falhas
    problemas += _ler_checkstyle(target / "checkstyle-result.xml")
    problemas += _ler_pmd(target / "pmd.xml")
    problemas += _ler_cpd(target / "cpd.xml")

    # O Maven falhou mas não se percebeu porquê (ex.: dependência que não descarrega):
    # não esconder isso; mostrar o fim da saída.
    if codigo_maven != 0 and not problemas:
        erros = [linha for linha in saida_maven.splitlines() if linha.startswith("[ERROR]")]
        problemas.append(Problema("maven", "\n".join(erros[:15]) or "o Maven falhou"))

    # Uma ferramenta só conta como verificada se deixou o seu relatório.
    relatorios = {"checkstyle": target / "checkstyle-result.xml",
                  "pmd": target / "pmd.xml",
                  "cpd": target / "cpd.xml"}
    verificadas = {"compilacao"} | {f for f, r in relatorios.items() if r.is_file()}
    if compilou:
        verificadas.add("teste")

    return Diagnostico(
        problemas=problemas,
        compilou=compilou,
        testes_total=testes_total,
        cobertura=_ler_jacoco(target / "site" / "jacoco" / "jacoco.xml"),
        saida_maven=saida_maven,
        verificadas=verificadas,
    )


# ---------------------------------------------------------------- leitores de relatórios

def _relativo(caminho):
    """/home/.../projeto/src/main/java/X.java ou /app/src/... → src/main/java/X.java"""
    caminho = caminho.replace("\\", "/")
    posicao = caminho.find("/src/")
    return caminho[posicao + 1:] if posicao >= 0 else caminho


def _sem_namespace(raiz):
    """O PMD e o CPD usam namespaces XML ({http://...}file). Tirá-los simplifica a leitura."""
    for elemento in raiz.iter():
        if "}" in elemento.tag:
            elemento.tag = elemento.tag.split("}", 1)[1]
    return raiz


def _ler_xml(caminho):
    if not caminho.is_file():
        return None
    return _sem_namespace(ET.parse(caminho).getroot())


def _erros_compilacao(saida):
    # O Checkstyle também escreve no terminal linhas "[ERROR] X.java:[3,17] ..." com o
    # mesmo formato. Só são erros de compilação se o Maven disse "COMPILATION ERROR".
    if "COMPILATION ERROR" not in saida:
        return []
    vistos, problemas = set(), []
    for ficheiro, linha, mensagem in ERRO_COMPILACAO.findall(saida):
        chave = (ficheiro, linha, mensagem)
        if chave in vistos:          # o Maven repete os erros no resumo final
            continue
        vistos.add(chave)
        problemas.append(Problema("compilacao", mensagem.strip(), _relativo(ficheiro),
                                  int(linha)))
    return problemas


def _ler_surefire(pasta_relatorios):
    """Devolve (número de testes, lista de Problema para cada teste que falhou)."""
    total, problemas = 0, []
    for relatorio in sorted(pasta_relatorios.glob("TEST-*.xml")):
        raiz = ET.parse(relatorio).getroot()
        for caso in raiz.iter("testcase"):
            total += 1
            falha = caso.find("failure")
            if falha is None:
                falha = caso.find("error")       # exceção inesperada no teste
            if falha is None:
                continue
            classe = caso.get("classname", "")
            nome = caso.get("name", "")
            stack = falha.text or ""
            simples = classe.rsplit(".", 1)[-1]
            ficheiro = "src/test/java/" + classe.replace(".", "/") + ".java"
            problemas.append(Problema(
                ferramenta="teste",
                mensagem=falha.get("message") or falha.get("type", "falhou"),
                ficheiro=ficheiro,
                linha=_linha_no_stack(stack, simples),
                regra=f"{simples}.{nome}",
                envolvidos=_classes_do_projeto(stack, classe),
                detalhe="\n".join(stack.splitlines()[:8]),
            ))
    return total, problemas


def _linha_no_stack(stack, classe_simples):
    """Linha do teste onde a verificação falhou: '(DescontoTest.java:16)' → 16."""
    encontrado = re.search(rf"\({re.escape(classe_simples)}\.java:(\d+)\)", stack)
    return int(encontrado.group(1)) if encontrado else None


def _classes_do_projeto(stack, classe_teste):
    """Classes do mesmo package que aparecem no stack trace (sem ser o próprio teste)."""
    package = classe_teste.rsplit(".", 1)[0]
    encontradas = []
    for classe in re.findall(rf"at ({re.escape(package)}\.\w+)\.", stack):
        caminho = "src/main/java/" + classe.replace(".", "/") + ".java"
        if classe != classe_teste and caminho not in encontradas:
            encontradas.append(caminho)
    return encontradas


def _ler_checkstyle(caminho):
    raiz = _ler_xml(caminho)
    if raiz is None:
        return []
    problemas = []
    for ficheiro in raiz.iter("file"):
        for erro in ficheiro.iter("error"):
            # source="com.puppycrawl...blocks.NeedBracesCheck" → NeedBraces
            regra = erro.get("source", "").rsplit(".", 1)[-1].removesuffix("Check")
            problemas.append(Problema("checkstyle", erro.get("message", ""),
                                      _relativo(ficheiro.get("name", "")),
                                      int(erro.get("line", 0)) or None, regra))
    return problemas


def _ler_pmd(caminho):
    raiz = _ler_xml(caminho)
    if raiz is None:
        return []
    problemas = []
    for ficheiro in raiz.iter("file"):
        for violacao in ficheiro.iter("violation"):
            problemas.append(Problema("pmd", (violacao.text or "").strip(),
                                      _relativo(ficheiro.get("name", "")),
                                      int(violacao.get("beginline", 0)) or None,
                                      violacao.get("rule")))
    return problemas


def _ler_cpd(caminho):
    raiz = _ler_xml(caminho)
    if raiz is None:
        return []
    problemas = []
    for duplicado in raiz.iter("duplication"):
        locais = [(_relativo(f.get("path", "")), int(f.get("line", 0)))
                  for f in duplicado.iter("file")]
        if not locais:
            continue
        # Na mensagem basta o nome do ficheiro; o caminho completo fica em "envolvidos".
        descricao = ", ".join(f"{ficheiro.rsplit('/', 1)[-1]}:{linha}"
                              for ficheiro, linha in locais)
        problemas.append(Problema(
            "cpd",
            f"{duplicado.get('lines')} linhas duplicadas em {descricao}",
            locais[0][0], locais[0][1], "CodigoDuplicado",
            envolvidos=sorted({ficheiro for ficheiro, _ in locais}),
        ))
    return problemas


def _ler_jacoco(caminho):
    raiz = _ler_xml(caminho)
    if raiz is None:
        return None
    contadores = {c.get("type"): c for c in raiz.findall("counter")}

    def valores(tipo):
        c = contadores.get(tipo)
        if c is None:
            return 0, 0
        cobertos, falhados = int(c.get("covered")), int(c.get("missed"))
        return cobertos, cobertos + falhados

    linhas = valores("LINE")
    ramos = valores("BRANCH")
    return Cobertura(linhas[0], linhas[1], ramos[0], ramos[1])
