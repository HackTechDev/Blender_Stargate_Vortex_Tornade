"""Suivi de caméra (motion tracking) d'une vidéo, sans interface.

Usage : blender -b --factory-startup --python-exit-code 1 --python suivi/1_pistes.py -- DOSSIER_IMAGES SORTIE.blend

Détecte des points fixes, les suit d'image en image, puis reconstruit le mouvement de la caméra
(focale et distorsion comprises). Enregistre le clip suivi et résolu dans SORTIE.blend.
"""
import os
import sys
import time

import bpy

IMAGES, OUT = sys.argv[sys.argv.index('--') + 1:][:2]
STEP = 15               # images entre deux recherches de nouveaux points
TARGET = 110            # nombre de points suivis en même temps
MIN_GAP = 45            # écart minimal entre deux points (pixels)

files = sorted(f for f in os.listdir(IMAGES) if f.lower().endswith(('.jpg', '.png')))
clip = bpy.data.movieclips.load(os.path.join(os.path.abspath(IMAGES), files[0]))
W, H = clip.size
END = len(files)
scn = bpy.context.scene
scn.frame_start, scn.frame_end = 1, END
tr = clip.tracking
st = tr.settings
st.default_pattern_size, st.default_search_size = 25, 91
st.default_motion_model = 'Affine'
st.default_pattern_match = 'PREV_FRAME'
st.default_correlation_min = 0.85
st.default_margin = 20
st.default_frames_limit = STEP
st.use_default_normalization = True
st.use_default_brute = True

win = bpy.context.window_manager.windows[0]
area = win.screen.areas[0]
area.type = 'CLIP_EDITOR'
area.spaces.active.clip = clip
region = next(r for r in area.regions if r.type == 'WINDOW')


def op(func, **kw):
    with bpy.context.temp_override(window=win, area=area, region=region):
        return func(**kw)


def active(f):
    """Points encore suivis à l'image f : {piste: (x, y) en pixels}."""
    out = {}
    for t in tr.tracks:
        m = t.markers.find_frame(f)
        if m and not m.mute:
            out[t.name] = (m.co[0] * W, m.co[1] * H)
    return out


def remove(names):
    for t in tr.tracks:
        t.select = t.name in names
    if names:
        op(bpy.ops.clip.delete_track)


def detect(f):
    old = active(f)
    if len(old) >= TARGET:
        return
    before = {t.name for t in tr.tracks}
    op(bpy.ops.clip.detect_features, threshold=0.02, min_distance=MIN_GAP, margin=30)
    now = active(f)
    extra = set()
    kept = list(old.values())
    for n in (t.name for t in tr.tracks if t.name not in before):
        x, y = now[n]
        if any((x - a) ** 2 + (y - b) ** 2 < MIN_GAP ** 2 for a, b in kept):
            extra.add(n)
        else:
            kept.append((x, y))
    remove(extra)


t0 = time.time()
for f in range(1, END, STEP):
    scn.frame_set(f)
    area.spaces.active.clip_user.frame_current = f     # l'éditeur a sa propre image courante
    detect(f)
    live = active(f)
    for t in tr.tracks:
        t.select = t.name in live
    op(bpy.ops.clip.track_markers, backwards=False, sequence=True)
    if (f // STEP) % 8 == 0:
        print(f"SUIVI image {f}/{END} : {len(live)} points actifs, {len(tr.tracks)} au total, "
              f"{time.time() - t0:.0f} s", flush=True)

short = {t.name for t in tr.tracks if sum(not m.mute for m in t.markers) < 2 * STEP}
remove(short)
print(f"SUIVI terminé : {len(tr.tracks)} pistes d'au moins {2 * STEP} images", flush=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(OUT))
