#!/bin/sh
# duas areas por vez; retoma o que ja foi baixado. Uso: sh baixar_todas.sh PYTHON PASTA
printf '%s\n' A1 B1 A2 B2 B3 | xargs -P 2 -I{} sh -c '"$0" baixar.py {} "$1" 2>&1 | tail -4' "$1" "$2"
