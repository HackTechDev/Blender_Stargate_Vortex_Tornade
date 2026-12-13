#!/usr/bin/env bash
# Rendu en toute petite résolution (192x108) pour vérifier vite l'animation.
# Sortie : renders/mini_AAAAMMJJ_HHMMSS/kawoosh.mp4
#
# Les options de render.sh restent utilisables et prennent le dessus :
#   ./render_mini.sh              # toute l'animation
#   ./render_mini.sh -f 10-40     # seulement ces images
#   ./render_mini.sh -r           # reconstruire la scène depuis kawoosh.py avant
#   ./render_mini.sh -p 20        # un peu plus grand (384x216)

set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

exec "$HERE/render.sh" -p 10 -s 4 -o "$HERE/renders/mini_$(date +%Y%m%d_%H%M%S)" "$@"
