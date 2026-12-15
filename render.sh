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
#   -S            ajouter la bande sonore à la vidéo (par défaut : vidéo muette)
#   -G            produire aussi un GIF léger (480 px, 12 i/s), pour le README
#   -q            rendu rapide : sans flou de mouvement ni ombres des lampes des arcs
#                 (environ 40 % plus rapide sur une image chargée)
#   -c            reprendre un rendu interrompu, avec ses réglages d'origine :
#                 le plus récent de renders/, ou celui donné par -o
#   -i            rendre le kawoosh incrusté dans la vidéo filmée (incrustation.blend, voir suivi.sh)
#   -h            aide
#
# Les images déjà présentes dans le dossier de sortie ne sont jamais recalculées.
#
# Exemples :
#   ./render.sh -p 40 -s 16 -f 1-44          # aperçu rapide
#   ./render.sh -r -e cycles -s 128          # rendu final en Cycles
#   ./render.sh -c                           # reprendre le dernier rendu après une coupure
#   ./render_mini.sh -p 25 -G                # GIF d'aperçu pour le README
#   ./render.sh -i -S                        # kawoosh incrusté dans la vidéo filmée, avec le son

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
RESUME=0
GIF=0
SOUND=0
FAST=0
INCRUST=0

usage() { sed -n '2,29p' "$0" | sed 's/^# \{0,1\}//'; exit "${1:-0}"; }

while getopts "p:s:e:f:o:g:rncGSqih" opt; do
  case $opt in
    p) PCT=$OPTARG ;;
    s) SAMPLES=$OPTARG ;;
    e) ENGINE=$OPTARG ;;
    f) FRAMES=$OPTARG ;;
    o) OUT=$OPTARG ;;
    g) GPU=${OPTARG^^} ;;
    r) REBUILD=1 ;;
    n) ENCODE=0 ;;
    c) RESUME=1 ;;
    G) GIF=1 ;;
    S) SOUND=1 ;;
    q) FAST=1 ;;
    i) INCRUST=1 ;;
    h) usage 0 ;;
    *) usage 1 ;;
  esac
done

# --- reprise : dossier et réglages du rendu interrompu ----------------------
if (( RESUME )); then
  (( REBUILD )) && { echo "-c et -r sont incompatibles : la scène changerait en cours de rendu" >&2; exit 1; }
  if [[ -z "$OUT" ]]; then
    for d in $(ls -td "$HERE"/renders/*/ 2>/dev/null); do
      [[ -f "$d/reglages.env" ]] && { OUT=${d%/}; break; }
    done
  fi
  [[ -n "$OUT" && -f "$OUT/reglages.env" ]] || { echo "Aucun rendu à reprendre (reglages.env introuvable)" >&2; exit 1; }
  # shellcheck source=/dev/null
  source "$OUT/reglages.env"
  # la dernière image écrite a pu être coupée en plein enregistrement : on la refait
  LAST=$(ls -t "$OUT"/frames/f_*.png 2>/dev/null | head -n 1 || true)
  [[ -n "$LAST" ]] && rm -f "$LAST"
  echo ">> Reprise de $OUT"
fi

if (( INCRUST )); then
  BLEND="$HERE/incrustation.blend"; SCRIPT="$HERE/incrustation.py"
  export KAWOOSH_FPS=30 KAWOOSH_T_FORM=45      # même minutage que incrustation.py, pour sound.py
  [[ -f "$HERE/renders/suivi/camera.json" ]] || { echo "Vidéo pas encore suivie : lancer ./suivi.sh VIDEO.mp4" >&2; exit 1; }
fi

# --- vérifications ---------------------------------------------------------
[[ -x "$BLENDER" ]] || { echo "Blender introuvable : $BLENDER" >&2; exit 1; }
[[ "$ENGINE" == eevee || "$ENGINE" == cycles ]] || { echo "Moteur inconnu : $ENGINE (eevee|cycles)" >&2; exit 1; }
[[ "$PCT" =~ ^[0-9]+$ && "$SAMPLES" =~ ^[0-9]+$ ]] || { echo "-p et -s attendent des entiers" >&2; exit 1; }
if (( ENCODE || GIF )) && ! command -v ffmpeg >/dev/null; then
  echo "ffmpeg absent : les images seront rendues mais ni la vidéo ni le GIF ne seront produits." >&2
  ENCODE=0; GIF=0
fi

OUT="${OUT:-$HERE/renders/$(date +%Y%m%d_%H%M%S)}"
mkdir -p "$OUT/frames"
LOG="$OUT/render.log"

# --- (re)construction de la scène -------------------------------------------
if (( REBUILD )) || [[ ! -f "$BLEND" ]]; then
  echo ">> Construction de la scène depuis $(basename "$SCRIPT")"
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
# réglages du rendu, pour pouvoir le reprendre avec -c
printf 'PCT=%s\nSAMPLES=%s\nENGINE=%s\nFRAMES=%s\nGPU=%s\nFAST=%s\nINCRUST=%s\n' "$PCT" "$SAMPLES" "$ENGINE" "$FRAMES" "$GPU" "$FAST" "$INCRUST" >"$OUT/reglages.env"

# --- rendu ------------------------------------------------------------------
TOTAL=$(( END - START + 1 ))
DONE=0
for (( f = START; f <= END; f++ )); do
  [[ -f "$OUT/frames/$(printf 'f_%04d.png' "$f")" ]] && DONE=$(( DONE + 1 ))
done
echo ">> Rendu $ENGINE, $PCT %, $SAMPLES échantillons, images $START-$END ($TOTAL)$( (( FAST )) && echo ', rapide')"
(( DONE )) && echo ">> $DONE images déjà rendues, conservées"
echo ">> Sortie : $OUT"

SETUP=$(cat <<EOF
import bpy
s = bpy.context.scene
s.frame_start, s.frame_end = $START, $END
s.render.resolution_percentage = $PCT
s.render.image_settings.file_format = 'PNG'
s.render.filepath = r'$OUT/frames/f_'
s.render.use_overwrite = False       # ne pas recalculer les images déjà présentes
s.render.use_placeholder = False
if $FAST:
    # rendu rapide : les deux postes les plus coûteux d'après les mesures
    s.render.use_motion_blur = False
    for name in ('ArcLight1', 'ArcLight2'):
        if name in bpy.data.objects:
            bpy.data.objects[name].data.use_shadow = False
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
now_ms() { local t=${EPOCHREALTIME/[.,]/}; echo $(( t / 1000 )); }
duration() {   # secondes -> « 1 h 05 min », « 8 min 12 s » ou « 40 s »
  local s=$1
  if (( s >= 3600 )); then printf '%d h %02d min' $(( s / 3600 )) $(( s % 3600 / 60 ))
  elif (( s >= 60 )); then printf '%d min %02d s' $(( s / 60 )) $(( s % 60 ))
  else printf '%d s' "$s"; fi
}
progress() {
  # temps par image mesuré entre deux enregistrements (le chargement de la scène n'est pas compté)
  local n=$DONE k=0 line first=0 per left
  while IFS= read -r line; do
    if [[ "$line" == *"Saved:"* ]]; then
      n=$(( n + 1 )); k=$(( k + 1 ))
      if (( k == 1 )); then
        first=$(now_ms)
        per=$(( SECONDS * 1000 ))
      else
        per=$(( ( $(now_ms) - first ) / ( k - 1 ) ))
      fi
      left=$(( per * ( TOTAL - n ) / 1000 ))
      printf '\r\033[K   image %d/%d  %d,%d s/image  reste %s  fin vers %s' "$n" "$TOTAL" \
        $(( per / 1000 )) $(( per % 1000 / 100 )) "$(duration "$left")" "$(date -d "+$left seconds" +%H:%M)"
    fi
  done
  echo
}
if ! "$BLENDER" -b "$BLEND" --python-expr "$SETUP" -a 2>&1 | tee "$LOG" | progress; then
  echo "Échec du rendu, voir $LOG" >&2; exit 1
fi

COUNT=$(find "$OUT/frames" -name 'f_*.png' | wc -l)
(( COUNT == TOTAL )) || { echo "Seulement $COUNT/$TOTAL images rendues, voir $LOG" >&2; exit 1; }
echo ">> $COUNT images prêtes, rendu en $(duration "$SECONDS")"

# --- encodage ---------------------------------------------------------------
if (( ENCODE || GIF )); then
  FPS=$("$BLENDER" -b "$BLEND" --python-expr "import bpy; print('FPS=%d' % bpy.context.scene.render.fps)" 2>/dev/null \
        | sed -n 's/^FPS=//p')
  FPS=${FPS:-24}
fi
if (( ENCODE )); then
  AUDIO=()
  if (( SOUND )); then
    # bande sonore synthétisée, calée sur les mêmes images (voir sound.py)
    if "$BLENDER" -b "$BLEND" --python-exit-code 1 --python "$HERE/sound.py" -- "$OUT/kawoosh.wav" "$START" "$END" \
         >"$OUT/sound.log" 2>&1; then
      AUDIO=(-i "$OUT/kawoosh.wav" -c:a aac -b:a 192k -shortest)
      echo ">> Son : $OUT/kawoosh.wav"
    else
      echo "Échec de la bande sonore, voir $OUT/sound.log : vidéo sans son" >&2
    fi
  fi
  ffmpeg -y -loglevel error -framerate "$FPS" -start_number "$START" -i "$OUT/frames/f_%04d.png" \
    "${AUDIO[@]}" -c:v libx264 -crf 18 -pix_fmt yuv420p -vf "scale=trunc(iw/2)*2:trunc(ih/2)*2" "$OUT/kawoosh.mp4"
  echo ">> Vidéo : $OUT/kawoosh.mp4"
fi
if (( GIF )); then
  # palette calculée sur l'animation entière : couleurs fidèles, fichier léger
  ffmpeg -y -loglevel error -framerate "$FPS" -start_number "$START" -i "$OUT/frames/f_%04d.png" \
    -filter_complex "fps=12,scale='min(480,iw)':-2:flags=lanczos,split[a][b];[a]palettegen=max_colors=128:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle" \
    "$OUT/kawoosh.gif"
  echo ">> GIF : $OUT/kawoosh.gif ($(du -h "$OUT/kawoosh.gif" | cut -f1))"
fi
