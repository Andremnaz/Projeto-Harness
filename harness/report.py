"""Mostra o resultado do check: um resumo no terminal e um relatório completo em Markdown.

O relatório é gravado em <projeto>/target/harness-report.md. Fica em target/ porque é um
ficheiro gerado (como os relatórios do Maven): o .gitignore já o ignora e é substituído
em cada execução.
"""

from pathlib import Path

from harness import __version__

# Ordem e nome de cada ferramenta no relatório.
SECCOES = [
    ("compilacao", "Compilação"),
    ("teste", "Testes"),
    ("checkstyle", "Checkstyle"),
    ("pmd", "PMD"),
    ("cpd", "Duplicação (CPD)"),
    ("maven", "Maven"),
]

def resumo_terminal(diagnostico, nome):
    """Texto para o terminal: uma linha por ferramenta e, por baixo, todos os seus problemas.

    No terminal cada problema ocupa uma linha (ficheiro:linha, regra, mensagem); os
    pormenores (stack traces, ficheiros envolvidos) ficam só no relatório .md.
    """
    linhas = [f"Diagnóstico de {nome}", ""]
    for chave, titulo in SECCOES:
        problemas = diagnostico.por_ferramenta(chave)
        estado = _estado(diagnostico, chave, problemas)
        if estado is None:
            continue
        linhas.append(f"{_simbolo(problemas, estado)} {titulo:<17} {estado}")
        for p in problemas:
            linhas.append(f"    {_local(p):<28} {_regra(p)}{_primeira_linha(p.mensagem)}")
    if diagnostico.cobertura:
        linhas.append(f"  {'Cobertura':<17} {_cobertura(diagnostico.cobertura)}")
    linhas.append("")
    total = len(diagnostico.problemas)
    linhas.append("Sem problemas." if total == 0 else f"{total} problema(s) encontrado(s).")
    return "\n".join(linhas)


def markdown(diagnostico, nome):
    """Relatório completo em Markdown, com todos os problemas e pormenores."""
    md = [f"# Diagnóstico de `{nome}`", "",
          f"Gerado por `harness check` (harness {__version__}).", "",
          "## Resumo", "",
          "| Ferramenta | Resultado |", "|---|---|"]
    for chave, titulo in SECCOES:
        estado = _estado(diagnostico, chave, diagnostico.por_ferramenta(chave))
        if estado is not None:
            md.append(f"| {titulo} | {estado} |")
    if diagnostico.cobertura:
        md.append(f"| Cobertura | {_cobertura(diagnostico.cobertura)} |")
    md.append("")

    for chave, titulo in SECCOES:
        problemas = diagnostico.por_ferramenta(chave)
        if not problemas:
            continue
        md += [f"## {titulo}", "", "| Local | Regra | Mensagem |", "|---|---|---|"]
        for p in problemas:
            md.append(f"| `{_local(p)}` | {p.regra or ''} | {_celula(p.mensagem)} |")
        md.append("")
        # Pormenores (stack trace dos testes, ficheiros envolvidos), quando existem.
        for p in problemas:
            if p.detalhe or p.envolvidos:
                md.append(f"### {p.regra or _local(p)}")
                md.append("")
                if p.envolvidos:
                    md.append("Ficheiros envolvidos: "
                              + ", ".join(f"`{f}`" for f in p.envolvidos))
                    md.append("")
                if p.detalhe:
                    md += ["```", p.detalhe, "```", ""]
    if diagnostico.ok:
        md += ["Sem problemas.", ""]
    return "\n".join(md)


def escrever(diagnostico, pasta, nome=None):
    """Grava o relatório em <pasta>/target/harness-report.md e devolve o caminho."""
    pasta = Path(pasta)
    destino = pasta / "target" / "harness-report.md"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(markdown(diagnostico, nome or pasta.resolve().name), encoding="utf-8")
    return destino


# ---------------------------------------------------------------- auxiliares

def _estado(diagnostico, chave, problemas):
    """Texto do resultado de uma ferramenta, ou None se não deve aparecer."""
    if chave == "maven":
        return f"{len(problemas)} erro(s)" if problemas else None
    if chave == "compilacao":
        return "sem erros" if diagnostico.compilou else f"{len(problemas)} erro(s)"
    if not diagnostico.compilou:
        # Sem compilar, o Maven não chega a correr os testes nem as análises.
        return "não correu (a compilação falhou)"
    if not diagnostico.verificou(chave):
        # Sem relatório, não se pode dizer "sem problemas": simplesmente não se verificou
        # (ex.: projeto existente sem checkstyle.xml; correr "harness init").
        return "não verificado"
    if chave == "teste":
        if diagnostico.testes_total == 0:
            return "nenhum teste encontrado"
        return (f"{len(problemas)} de {diagnostico.testes_total} falharam" if problemas
                else f"{diagnostico.testes_total} passaram")
    return f"{len(problemas)} problema(s)" if problemas else "sem problemas"


_SEM_RESULTADO = ("não verificado", "nenhum teste encontrado")


def _simbolo(problemas, estado):
    """✗ há problemas ou não correu; – não verificado; ✓ verificado e sem problemas."""
    if problemas or estado.startswith("não correu"):
        return "✗"
    if estado in _SEM_RESULTADO:
        return "–"
    return "✓"


def _local(problema):
    """src/main/java/pt/.../Carrinho.java + 13 → Carrinho.java:13"""
    if not problema.ficheiro:
        return "-"
    nome = problema.ficheiro.rsplit("/", 1)[-1]
    return f"{nome}:{problema.linha}" if problema.linha else nome


def _regra(problema):
    return f"[{problema.regra}] " if problema.regra and problema.ferramenta != "teste" else ""


def _primeira_linha(texto, maximo=90):
    linha = texto.strip().splitlines()[0] if texto.strip() else ""
    return linha if len(linha) <= maximo else linha[:maximo - 1] + "…"


def _celula(texto):
    """Texto seguro para uma célula de tabela Markdown (sem | nem quebras de linha)."""
    return texto.replace("|", "\\|").replace("\n", " ").strip()


def _cobertura(c):
    linhas = c.percentagem(c.linhas_cobertas, c.linhas_total)
    ramos = c.percentagem(c.ramos_cobertos, c.ramos_total)
    return (f"linhas {linhas:.0f}% ({c.linhas_cobertas}/{c.linhas_total}), "
            f"ramos {ramos:.0f}% ({c.ramos_cobertos}/{c.ramos_total})")


# ---------------------------------------------------------------- relatório do fix

def resumo_fix(resultado):
    """Texto para o terminal no fim do harness fix."""
    linhas = ["", "Resultado do fix", ""]
    if resultado.commits:
        linhas.append(f"✓ {len(resultado.commits)} correção(ões) no branch {resultado.branch}:")
        for commit, ficheiro, regras in resultado.commits:
            linhas.append(f"    {commit}  {_local_ficheiro(ficheiro):<20} {', '.join(regras)}")
    else:
        linhas.append("  Nenhuma correção aceite (nada foi alterado).")
    rejeitadas = [t for t in resultado.tentativas if not t.aceite]
    if rejeitadas:
        linhas.append(f"✗ {len(rejeitadas)} tentativa(s) rejeitada(s) pela harness")
    if resultado.avisos:
        linhas.append(f"! {len(resultado.avisos)} aviso(s) para um humano:")
        for aviso in resultado.avisos:
            linhas.append(f"    {_local(aviso.problema):<28} {aviso.motivo}")
    antes, depois = len(resultado.antes.problemas), len(resultado.depois.problemas)
    linhas += ["", f"Problemas: {antes} antes → {depois} depois (no branch do fix)."]
    if resultado.commits:
        linhas += ["Para rever:   git diff "
                   f"{resultado.branch_original}..{resultado.branch}",
                   f"Para aceitar: git merge {resultado.branch}"]
    return "\n".join(linhas)


def markdown_fix(resultado, nome):
    """Relatório completo do fix: correções, tentativas rejeitadas e avisos."""
    md = [f"# Fix de `{nome}`", "",
          f"Gerado por `harness fix` (harness {__version__}). Branch: `{resultado.branch}` "
          f"(a partir de `{resultado.branch_original}`).", "",
          f"Problemas: **{len(resultado.antes.problemas)} antes → "
          f"{len(resultado.depois.problemas)} depois**.", "",
          "## Correções aceites", ""]
    if resultado.commits:
        md += ["| Commit | Ficheiro | Problemas resolvidos |", "|---|---|---|"]
        for commit, ficheiro, regras in resultado.commits:
            md.append(f"| `{commit}` | `{ficheiro}` | {', '.join(regras)} |")
    else:
        md.append("Nenhuma.")
    md += ["", "Cada correção foi verificada pelo `check` (na sandbox) antes do commit: os "
           "problemas desapareceram e não apareceram outros.", ""]

    rejeitadas = [t for t in resultado.tentativas if not t.aceite]
    if rejeitadas:
        md += ["## Tentativas rejeitadas pela harness", "",
               "| Ficheiro | Motivo |", "|---|---|"]
        md += [f"| `{t.ficheiro}` | {_celula(t.motivo)} |" for t in rejeitadas]
        md.append("")

    md += ["## Avisos (para um humano decidir)", ""]
    if not resultado.avisos:
        md.append("Nenhum.")
    for aviso in resultado.avisos:
        p = aviso.problema
        md += [f"### {p.regra or p.ferramenta} — `{_local(p)}`", "",
               f"- **Porque não foi corrigido:** {aviso.motivo}",
               f"- **Mensagem:** {_celula(p.mensagem)}"]
        if aviso.envolvidos:
            md.append("- **Ficheiros envolvidos:** "
                      + ", ".join(f"`{f}`" for f in aviso.envolvidos))
        if getattr(aviso, "hipotese", ""):
            md += ["", "> **Hipótese do modelo** (pode estar errada; confirme antes de agir):",
                   ">", "> " + aviso.hipotese.replace("\n", "\n> ")]
        if p.detalhe:
            md += ["", "```", p.detalhe, "```"]
        md.append("")
    return "\n".join(md)


def escrever_fix(resultado, pasta, nome=None):
    """Grava o relatório do fix em <pasta>/target/harness-fix.md e devolve o caminho."""
    pasta = Path(pasta)
    destino = pasta / "target" / "harness-fix.md"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(markdown_fix(resultado, nome or pasta.resolve().name), encoding="utf-8")
    return destino


def _local_ficheiro(ficheiro):
    return ficheiro.rsplit("/", 1)[-1]
