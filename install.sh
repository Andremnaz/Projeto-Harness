#!/usr/bin/env bash
# Instala o comando "harness", para se poder escrever só "harness ..." em qualquer pasta
# (em vez de ./bin/harness dentro do repositório). Corre-se UMA vez por PC:
#
#     ./install.sh            instalar
#     ./install.sh --remover  desinstalar
#
# O que faz (sem sudo, só em pastas do próprio utilizador):
#   1. cria um atalho (link simbólico) ~/.local/bin/harness → bin/harness deste repositório;
#      como é um atalho, um "git pull" atualiza logo o comando;
#   2. se ~/.local/bin não estiver no PATH (a lista de pastas onde o terminal procura
#      comandos), acrescenta-a ao ~/.bashrc, uma só vez.
#
# Variáveis (usadas nos testes): HARNESS_BIN_DIR (pasta do atalho), HARNESS_BASHRC.
set -euo pipefail

REPO="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
DESTINO="${HARNESS_BIN_DIR:-$HOME/.local/bin}"
BASHRC="${HARNESS_BASHRC:-$HOME/.bashrc}"
ATALHO="$DESTINO/harness"

if [ "${1:-}" = "--remover" ]; then
    if [ -L "$ATALHO" ]; then
        rm "$ATALHO"
        echo "Removido: $ATALHO"
    else
        echo "Nada a remover ($ATALHO não existe)."
    fi
    exit 0
fi

if ! command -v python3 >/dev/null 2>&1; then
    echo "erro: é preciso o python3 (≥ 3.11)." >&2
    exit 1
fi

mkdir -p "$DESTINO"
if [ -e "$ATALHO" ] && [ ! -L "$ATALHO" ]; then
    echo "erro: $ATALHO já existe e não é um atalho da harness; não foi alterado." >&2
    exit 1
fi
ln -sfn "$REPO/bin/harness" "$ATALHO"
echo "Atalho criado: $ATALHO → $REPO/bin/harness"

case ":$PATH:" in
    *":$DESTINO:"*)
        echo "$DESTINO já está no PATH."
        ;;
    *)
        LINHA="export PATH=\"$DESTINO:\$PATH\""
        if [ -f "$BASHRC" ] && grep -qxF "$LINHA" "$BASHRC"; then
            echo "O $BASHRC já acrescenta $DESTINO ao PATH."
        else
            printf '\n# harness: comandos instalados em %s\n%s\n' "$DESTINO" "$LINHA" >> "$BASHRC"
            echo "Acrescentado ao $BASHRC: $LINHA"
        fi
        echo "Abra um terminal novo (ou corra: source $BASHRC) para o comando ficar disponível."
        ;;
esac

echo
"$ATALHO" --version
echo "Próximo passo: harness doctor"
