#!/usr/bin/env bash
# Rendu automatisé de l'animation du kawoosh.
#
# Usage : ./render.sh [options]
#   -p POURCENT   résolution en % de 1920x1080        (défaut : 100)
#   -s SAMPLES    échantillons de rendu                (défaut : 64)
#   -e MOTEUR     eevee | cycles                       (défaut : eevee)
#   -f DÉBUT-FIN  plage d'images                       (défaut : celle de la scène)
#   -o DOSSIER    dossier de sortie                    (défaut : renders/AAAAMMJJ_HHMMSS)
#   -g TYPE       Cycles sur GPU : OPTIX | CUDA | HIP  (défaut : CPU)
#   -r            reconstruire la scène depuis kawoosh.py avant le rendu
#   -n            ne pas encoder la vidéo MP4
#   -h            aide
#
# Exemples :
#   ./render.sh -p 40 -s 16 -f 1-44          # aperçu rapide
#   ./render.sh -r -e cycles -s 128          # rendu final en Cycles

set -euo pipefail

BLENDER="${BLENDER:-/home/util01/GRAPH3D/blender-5.2.1-linux-x64/blender}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BLEND="$HERE/kawoosh.blend"
SCRIPT="$HERE/kawoosh.py"

PCT=100
SAMPLES=64
ENGINE=eevee
FRAMES=""
OUT=""
REBUILD=0
ENCODE=1
GPU=""

usage() { sed -n '2,18p' "$0" | sed 's/^# \{0,1\}//'; exit "${1:-0}"; }

while getopts "p:s:e:f:o:g:rnh" opt; do
  case $opt in
    p) PCT=$OPTARG ;;
    s) SAMPLES=$OPTARG ;;
    e) ENGINE=$OPTARG ;;
    f) FRAMES=$OPTARG ;;
    o) OUT=$OPTARG ;;
    g) GPU=${OPTARG^^} ;;
    r) REBUILD=1 ;;
    n) ENCODE=0 ;;
    h) usage 0 ;;
    *) usage 1 ;;
  esac
done

# --- vérifications ---------------------------------------------------------
[[ -x "$BLENDER" ]] || { echo "Blender introuvable : $BLENDER" >&2; exit 1; }
[[ "$ENGINE" == eevee || "$ENGINE" == cycles ]] || { echo "Moteur inconnu : $ENGINE (eevee|cycles)" >&2; exit 1; }
[[ "$PCT" =~ ^[0-9]+$ && "$SAMPLES" =~ ^[0-9]+$ ]] || { echo "-p et -s attendent des entiers" >&2; exit 1; }
if (( ENCODE )) && ! command -v ffmpeg >/dev/null; then
  echo "ffmpeg absent : les images seront rendues mais pas encodées en MP4." >&2
  ENCODE=0
fi

OUT="${OUT:-$HERE/renders/$(date +%Y%m%d_%H%M%S)}"
mkdir -p "$OUT/frames"
LOG="$OUT/render.log"

# --- (re)construction de la scène -------------------------------------------
if (( REBUILD )) || [[ ! -f "$BLEND" ]]; then
  echo ">> Construction de la scène depuis kawoosh.py"
  "$BLENDER" -b --python "$SCRIPT" >"$OUT/build.log" 2>&1 \
    || { echo "Échec de la construction, voir $OUT/build.log" >&2; exit 1; }
fi

# --- plage d'images ---------------------------------------------------------
if [[ -z "$FRAMES" ]]; then
  FRAMES=$("$BLENDER" -b "$BLEND" --python-expr \
    "import bpy; s=bpy.context.scene; print('RANGE=%d-%d' % (s.frame_start, s.frame_end))" 2>/dev/null \
    | sed -n 's/^RANGE=//p')
fi
[[ "$FRAMES" =~ ^([0-9]+)-([0-9]+)$ ]] || { echo "Plage invalide : '$FRAMES' (ex. 1-72)" >&2; exit 1; }
START=${BASH_REMATCH[1]}; END=${BASH_REMATCH[2]}
(( START <= END )) || { echo "Plage invalide : $FRAMES" >&2; exit 1; }

# --- rendu ------------------------------------------------------------------
TOTAL=$(( END - START + 1 ))
echo ">> Rendu $ENGINE, $PCT %, $SAMPLES échantillons, images $START-$END ($TOTAL)"
echo ">> Sortie : $OUT"

SETUP=$(cat <<EOF
import bpy
s = bpy.context.scene
s.frame_start, s.frame_end = $START, $END
s.render.resolution_percentage = $PCT
s.render.image_settings.file_format = 'PNG'
s.render.filepath = r'$OUT/frames/f_'
if '$ENGINE' == 'cycles':
    s.render.engine = 'CYCLES'
    s.cycles.samples = $SAMPLES
    s.cycles.use_denoising = True
    s.cycles.device = 'CPU'
    gpu = '$GPU'
    if gpu:
        # sonder un seul type : le sondage oneAPI fait planter Blender sur les iGPU Intel
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = gpu
        prefs.get_devices_for_type(gpu)
        devs = [d for d in prefs.devices if d.type == gpu]
        if devs:
            for d in devs:
                d.use = True
            s.cycles.device = 'GPU'
            print('Cycles GPU :', gpu, [d.name for d in devs])
        else:
            print('Aucun GPU', gpu, 'trouvé : rendu CPU')
else:
    s.eevee.taa_render_samples = $SAMPLES
EOF
)

SECONDS=0
progress() {
  local n=0 line
  while IFS= read -r line; do
    if [[ "$line" == *"Saved:"* ]]; then
      n=$(( n + 1 ))
      printf '\r   image %d/%d  (%ds)' "$n" "$TOTAL" "$SECONDS"
    fi
  done
  echo
}
if ! "$BLENDER" -b "$BLEND" --python-expr "$SETUP" -a 2>&1 | tee "$LOG" | progress; then
  echo "Échec du rendu, voir $LOG" >&2; exit 1
fi

COUNT=$(find "$OUT/frames" -name 'f_*.png' | wc -l)
(( COUNT == TOTAL )) || { echo "Seulement $COUNT/$TOTAL images rendues, voir $LOG" >&2; exit 1; }
echo ">> $COUNT images rendues en ${SECONDS}s"

# --- encodage ---------------------------------------------------------------
if (( ENCODE )); then
  FPS=$("$BLENDER" -b "$BLEND" --python-expr "import bpy; print('FPS=%d' % bpy.context.scene.render.fps)" 2>/dev/null \
        | sed -n 's/^FPS=//p')
  FPS=${FPS:-24}
  ffmpeg -y -loglevel error -framerate "$FPS" -start_number "$START" -i "$OUT/frames/f_%04d.png" \
    -c:v libx264 -crf 18 -pix_fmt yuv420p -vf "scale=trunc(iw/2)*2:trunc(ih/2)*2" "$OUT/kawoosh.mp4"
  echo ">> Vidéo : $OUT/kawoosh.mp4"
fi
