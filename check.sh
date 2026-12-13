#!/usr/bin/env bash
# Vérifie kawoosh.blend sans rendu : durée, longueur de la tornade, cadrage, caméra,
# battements, arcs, aspiration, horizon, lueur. Code de sortie 1 en cas d'échec.
#   ./check.sh        # vérifier la scène actuelle
#   ./check.sh -r     # la reconstruire d'abord depuis kawoosh.py
set -euo pipefail
BLENDER="${BLENDER:-/home/util01/GRAPH3D/blender-5.2.1-linux-x64/blender}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ "${1:-}" == -r || ! -f "$HERE/kawoosh.blend" ]]; then
  echo ">> Construction de la scène"
  "$BLENDER" -b --python "$HERE/kawoosh.py" >/dev/null 2>&1 || { echo "Échec de la construction" >&2; exit 1; }
fi
echo ">> Vérifications (de 30 s à 3 min selon la durée de l'animation)"
"$BLENDER" -b "$HERE/kawoosh.blend" --python-exit-code 1 --python "$HERE/check.py" 2>&1 \
  | sed -n '/^\(OK\|ÉCHEC\|[0-9]*\/[0-9]* vérif\|Traceback\|  File\|[A-Za-z]*Error\)/p'
exit "${PIPESTATUS[0]}"
