"""Étape 2 : reconstruit le mouvement de la caméra à partir des pistes de 1_pistes.py.

Usage : blender -b PISTES.blend --python-exit-code 1 --python suivi/2_camera.py -- SORTIE.blend [IMAGE_A IMAGE_B]

1. Écarte les pistes incompatibles avec une scène rigide (RANSAC sur la matrice fondamentale) :
   reflets, croisements de contours qui glissent... Sans ce tri, l'erreur dépasse 15 pixels.
2. Reconstruit la caméra, retire les pistes les moins précises, recommence.
IMAGE_A et IMAGE_B : deux images à la fois écartées et riches en points communs.
"""
import os
import sys

import bpy
import numpy as np

args = sys.argv[sys.argv.index('--') + 1:]
OUT = os.path.abspath(args[0])
KEYS = (int(args[1]), int(args[2])) if len(args) >= 3 else (460, 520)
MIN_POINTS = 25         # points à garder sur chaque image

clip = bpy.data.movieclips[0]
tr, (W, H), N = clip.tracking, clip.size, clip.frame_duration
win = bpy.context.window_manager.windows[0]
area = win.screen.areas[0]
area.type = 'CLIP_EDITOR'
area.spaces.active.clip = clip
region = next(r for r in area.regions if r.type == 'WINDOW')


def op(func):
    with bpy.context.temp_override(window=win, area=area, region=region):
        func()


def remove(names):
    for t in tr.tracks:
        t.select = t.name in names
    if names:
        op(bpy.ops.clip.delete_track)


def frames(t):
    return [m.frame for m in t.markers if not m.mute and 1 <= m.frame <= N]


# --- 1. tri géométrique des pistes ----------------------------------------------
def fundamental(a, b):
    """Matrice fondamentale (algorithme des 8 points normalisé)."""
    def norm(x):
        c = x.mean(0)
        s = np.sqrt(2) / max(np.linalg.norm(x - c, axis=1).mean(), 1e-6)
        m = np.array([[s, 0, -s * c[0]], [0, s, -s * c[1]], [0, 0, 1]])
        return np.c_[x, np.ones(len(x))] @ m.T, m
    x, ma = norm(a)
    y, mb = norm(b)
    f = np.linalg.svd(np.einsum('ni,nj->nij', y, x).reshape(-1, 9))[2][-1].reshape(3, 3)
    u, s, v = np.linalg.svd(f)
    return mb.T @ u @ np.diag([s[0], s[1], 0]) @ v @ ma


def sampson(f, a, b):
    """Écart (pixels) de chaque paire de points à la géométrie f."""
    x, y = np.c_[a, np.ones(len(a))], np.c_[b, np.ones(len(b))]
    l, m = x @ f.T, y @ f
    return np.abs((y * l).sum(1)) / np.sqrt(l[:, 0] ** 2 + l[:, 1] ** 2 + m[:, 0] ** 2 + m[:, 1] ** 2)


def rigid_outliers():
    names = [t.name for t in tr.tracks]
    pos = np.full((len(names), N + 1, 2), np.nan)
    for i, t in enumerate(tr.tracks):
        for m in t.markers:
            if not m.mute and 1 <= m.frame <= N:
                pos[i, m.frame] = (m.co[0] * W, m.co[1] * H)
    rng = np.random.default_rng(0)
    bad, tested = np.zeros(len(names)), np.zeros(len(names))
    for gap in (30, 90):
        for f in range(1, N + 1 - gap, 15):
            idx = np.flatnonzero(~np.isnan(pos[:, f, 0]) & ~np.isnan(pos[:, f + gap, 0]))
            if len(idx) < 20:
                continue
            a, b = pos[idx, f], pos[idx, f + gap]
            best, score = None, -1
            for _ in range(300):
                s = rng.choice(len(idx), 8, False)
                ok = sampson(fundamental(a[s], b[s]), a, b) < 1.5
                if ok.sum() > score:
                    best, score = ok, ok.sum()
            for _ in range(3):
                best = sampson(fundamental(a[best], b[best]), a, b) < 1.5
            bad[idx[~best]] += 1
            tested[idx] += 1
    return {n for n, r in zip(names, bad / np.maximum(tested, 1)) if r > 0.1}


total = len(tr.tracks)
remove(rigid_outliers())
print(f"CAMÉRA tri géométrique : {len(tr.tracks)} pistes gardées sur {total}", flush=True)

# --- 2. reconstruction ------------------------------------------------------------
cam, st, obj = tr.camera, tr.settings, tr.objects[0]
cam.sensor_width, cam.focal_length = 36.0, 28.0      # téléphone : départ plausible, puis affiné
st.use_keyframe_selection = False
obj.keyframe_a, obj.keyframe_b = KEYS
st.refine_intrinsics_focal_length = True
for limit in (None, 6, 4, 3, 2.2, 1.7, 1.3):
    if limit:
        count = np.zeros(N + 1, int)
        for t in tr.tracks:
            count[frames(t)] += 1
        names = set()
        for t in sorted(tr.tracks, key=lambda t: -t.average_error if t.has_bundle else -1e9):
            fr = frames(t)
            if (t.has_bundle and t.average_error <= limit) or (fr and count[fr].min() <= MIN_POINTS):
                continue
            count[fr] -= 1
            names.add(t.name)
        remove(names)
    op(bpy.ops.clip.solve_camera)
    r = tr.reconstruction
    print(f"CAMÉRA {len(tr.tracks)} pistes, erreur {r.average_error:.2f} px, focale "
          f"{cam.focal_length:.2f} mm, {len(r.cameras)}/{N} images", flush=True)
if not r.is_valid or len(r.cameras) < N or r.average_error > 1.5:
    sys.exit("Reconstruction insuffisante : essayer d'autres IMAGE_A IMAGE_B")
bpy.ops.wm.save_as_mainfile(filepath=OUT)
