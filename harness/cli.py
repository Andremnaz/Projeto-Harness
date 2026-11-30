"""Interface de linha de comandos da harness.

Este módulo só trata do terminal: lê os argumentos, chama o módulo que faz o trabalho
e mostra mensagens. A lógica fica noutros módulos
para poder ser testada sem simular o terminal.
"""

import argparse
import sys
from pathlib import Path

from harness import __version__, diagnose, report, sandbox, scaffold

# groupId usado quando a pessoa não indica --group-id.
GROUP_ID_POR_DEFEITO = "pt.ulisboa.fc"


def construir_parser():
    """Define os comandos e opções que a harness aceita (o --help é gerado daqui)."""
    parser = argparse.ArgumentParser(
        prog="harness",
        description="Cria e mantém projetos Java/Maven com um agente de IA local.",
    )
    # "harness --version" mostra a versão definida em harness/__init__.py.
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    # Subcomandos: "harness new ...", e mais tarde "harness check ..." e "harness fix ...".
    # required=True: correr "harness" sem comando dá erro e mostra a ajuda.
    sub = parser.add_subparsers(dest="comando", required=True, metavar="comando")

    # ---- harness new ----
    p_new = sub.add_parser("new", help="cria um projeto Java/Maven novo a partir do template")
    # Sem "--": argumento posicional e obrigatório (harness new loja-online).
    p_new.add_argument("nome", help="nome do projeto, ex.: loja-online")
    # Com "--": opcional. No código lê-se args.group_id (o hífen passa a "_").
    p_new.add_argument(
        "--group-id",
        default=GROUP_ID_POR_DEFEITO,
        help=f"organização, com o domínio ao contrário (por defeito: {GROUP_ID_POR_DEFEITO})",
    )
    p_new.add_argument(
        "--destino",
        default=".",
        help="pasta onde o projeto é criado (por defeito: a pasta atual)",
    )

    # ---- harness init ----
    p_init = sub.add_parser("init", help="prepara um projeto Maven que já existe "
                                         "(sandbox, regras, AGENTS.md) sem alterar o pom.xml")
    p_init.add_argument("pasta", nargs="?", default=".",
                        help="pasta do projeto (por defeito: a pasta atual)")

    # ---- harness check ----
    p_check = sub.add_parser("check", help="diagnostica um projeto (compilação, testes, "
                                           "estilo, más práticas, cobertura)")
    # nargs="?": o argumento é opcional; sem ele, usa a pasta atual.
    p_check.add_argument("pasta", nargs="?", default=".",
                         help="pasta do projeto (por defeito: a pasta atual)")
    # action="store_true": é uma opção sem valor; se aparecer, args.sem_docker = True.
    p_check.add_argument("--sem-docker", action="store_true",
                         help="corre o Maven diretamente no PC, sem a sandbox Docker")

    return parser


def main(argv=None):
    """Ponto de entrada. Devolve o código de saída (0 = sucesso).

    argv=None lê os argumentos do terminal; os testes podem passar uma lista,
    ex.: main(["new", "teste"]).
    """
    args = construir_parser().parse_args(argv)

    if args.comando == "new":
        return _comando_new(args)
    if args.comando == "init":
        return _comando_init(args)
    if args.comando == "check":
        return _comando_check(args)

    return 1


def _comando_new(args):
    """harness new: chama o scaffold e traduz o resultado para mensagens no terminal."""
    try:
        pasta = scaffold.criar_projeto(args.nome, args.group_id, args.destino)
    except scaffold.ErroScaffold as erro:
        # Erros de utilização: mensagem curta, sem "traceback" do Python.
        print(f"erro: {erro}", file=sys.stderr)
        return 1

    print(f"Projeto criado em {pasta}")
    print(f"  package: {scaffold.calcular_package(args.nome, args.group_id)}")
    print("Próximos passos:")
    print(f"  cd {pasta}")
    print("  mvn verify")
    return 0


def _comando_check(args):
    """harness check: diagnostica o projeto, mostra o resumo e grava o relatório.

    Código de saída: 0 sem problemas, 1 com problemas (como o mvn), para scripts e CI.
    """
    pasta = Path(args.pasta)
    executar, onde = _escolher_executor(args.sem_docker)
    try:
        resultado = diagnose.diagnosticar(pasta, executar=executar)
    except (FileNotFoundError, sandbox.ErroSandbox) as erro:
        print(f"erro: {erro}", file=sys.stderr)
        return 1

    nome = pasta.resolve().name
    print(f"({onde})")
    print(report.resumo_terminal(resultado, nome))
    print(f"Relatório completo: {report.escrever(resultado, pasta, nome)}")
    return 0 if resultado.ok else 1


def _escolher_executor(sem_docker):
    """Decide onde corre o Maven: na sandbox Docker (por defeito) ou diretamente no PC.

    Se o Docker não estiver disponível, o check continua sem sandbox mas avisa: para um
    diagnóstico (que só lê o projeto) é aceitável. O fix, que altera código, vai exigir
    a sandbox.
    """
    if sem_docker:
        return diagnose.executar_local, "sem sandbox: Maven no PC"
    if not sandbox.docker_disponivel():
        print("aviso: o Docker não está disponível; a correr sem sandbox (Maven no PC).",
              file=sys.stderr)
        return diagnose.executar_local, "sem sandbox: Maven no PC"

    def executar(pasta, comando):
        return sandbox.executar_docker(pasta, comando,
                                       avisar=lambda m: print(m, file=sys.stderr))
    return executar, "na sandbox Docker, sem rede"


def _comando_init(args):
    """harness init: adota um projeto existente e diz o que foi acrescentado."""
    try:
        acrescentados, mantidos = scaffold.adotar_projeto(args.pasta)
    except scaffold.ErroScaffold as erro:
        print(f"erro: {erro}", file=sys.stderr)
        return 1

    pasta = Path(args.pasta).resolve()
    print(f"Projeto preparado: {pasta}")
    for nome in acrescentados:
        print(f"  + {nome}")
    for nome in mantidos:
        print(f"  = {nome} (já existia, não foi alterado)")
    print("O pom.xml não foi alterado.")
    print("Próximos passos:")
    print(f"  harness check {args.pasta}")
    print("  git add . && git commit   (quando estiver satisfeito com as alterações)")
    return 0
