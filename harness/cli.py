"""Interface de linha de comandos da harness.

Este módulo só trata do terminal: lê os argumentos, chama o módulo que faz o trabalho
e mostra mensagens. A lógica fica noutros módulos
para poder ser testada sem simular o terminal.
"""

import argparse
import sys

from harness import __version__, scaffold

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

    return parser


def main(argv=None):
    """Ponto de entrada. Devolve o código de saída (0 = sucesso).

    argv=None lê os argumentos do terminal; os testes podem passar uma lista,
    ex.: main(["new", "teste"]).
    """
    args = construir_parser().parse_args(argv)

    if args.comando == "new":
        return _comando_new(args)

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
