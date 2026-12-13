#!/usr/bin/env bash
# Rendu en toute petite résolution (192x108) pour vérifier vite l'animation.
# Rendu rapide (-q) : sans flou de mouvement ni ombres des lampes des arcs.
# Sortie : renders/mini_AAAAMMJJ_HHMMSS/kawoosh.mp4
#
# Les options de render.sh restent utilisables et prennent le dessus :
#   ./render_mini.sh              # toute l'animation
#   ./render_mini.sh -f 10-40     # seulement ces images
#   ./render_mini.sh -r           # reconstruire la scène depuis kawoosh.py avant
#   ./render_mini.sh -p 20        # un peu plus grand (384x216)
#   ./render_mini.sh -c           # reprendre le dernier rendu interrompu

set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# reprise : les réglages viennent du rendu interrompu
for a in "$@"; do
  [[ "$a" == -c ]] && exec "$HERE/render.sh" "$@"
done

exec "$HERE/render.sh" -p 10 -s 4 -q -o "$HERE/renders/mini_$(date +%Y%m%d_%H%M%S)" "$@"
