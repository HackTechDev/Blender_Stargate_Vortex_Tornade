#!/usr/bin/env bash
# Suivi de caméra d'une vidéo filmée, puis incrustation du kawoosh dans la maquette de Porte.
#
# Usage : ./suivi.sh VIDEO.mp4 [PREMIÈRE_IMAGE]
#   PREMIÈRE_IMAGE : image de la vidéo où commence l'incrustation (défaut : 180)
#
# Produit incrustation.blend, à rendre avec ./render.sh -i (ou ./render_mini.sh -i).
# Tout reste dans renders/suivi/, ignoré par Git. Compter 8 à 10 minutes pour 36 s de vidéo.

set -euo pipefail
BLENDER="${BLENDER:-/home/util01/GRAPH3D/blender-5.2.1-linux-x64/blender}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
[[ $# -ge 1 && -f "$1" ]] || { sed -n '2,9p' "$0" | sed 's/^# \{0,1\}//'; exit 1; }
D="$HERE/renders/suivi"
run() {   # filtre les messages de Blender, garde son code de sortie
  "$BLENDER" -b "$@" 2>&1 | grep --line-buffered -E "^(SUIVI|CAMÉRA|PORTE|INCRUSTATION)|Error|Traceback|insuffisante|mal placée"
  return "${PIPESTATUS[0]}"
}

echo ">> 1/4 Extraction des images"
rm -rf "$D/images"; mkdir -p "$D/images"
ffmpeg -y -loglevel error -i "$1" -fps_mode passthrough -q:v 2 -start_number 1 "$D/images/v_%04d.jpg"
echo ">> 2/4 Suivi des points"
run --factory-startup --python-exit-code 1 --python "$HERE/suivi/1_pistes.py" -- "$D/images" "$D/pistes.blend"
echo ">> 3/4 Reconstruction de la caméra et de la Porte"
run "$D/pistes.blend" --python-exit-code 1 --python "$HERE/suivi/2_camera.py" -- "$D/camera.blend"
run "$D/camera.blend" --python-exit-code 1 --python "$HERE/suivi/3_porte.py" -- "$D/camera.json"
echo ">> 4/4 Construction de la scène"
run --python-exit-code 1 --python "$HERE/incrustation.py" -- "${2:-180}"
