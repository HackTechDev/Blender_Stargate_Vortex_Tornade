"""Étape 3 : place la maquette de Porte dans l'espace reconstruit, à partir de ses chevrons.

Usage : blender -b CAMERA.blend --python-exit-code 1 --python suivi/3_porte.py -- camera.json

Les pointes de 7 chevrons, relevées à la main sur quelques images, sont espacées de 40° sur un
cercle : on ajuste ce cercle en 3D, puis on exprime la caméra dans le repère de la Porte (trou de
rayon 3, avant = -y, haut = +z), celui de la scène du kawoosh.
"""
import json
import os
import sys

import bpy
import numpy as np

OUT = os.path.abspath(sys.argv[sys.argv.index('--') + 1])
# pointe des chevrons en pixels, propre à VID_20261215_192317917.mp4 ; à refaire pour une autre vidéo
ANGLES = np.radians([0, -40, 40, -80, 80, -120, 120])       # depuis le haut, sens horaire
CHEVRONS = {
    1: [(826.5, 264), (711, 316), (956, 317.5), (665, 421.5), (1021.5, 434), (695, 542.5), (1006, 561)],
    500: [(1044, 258.7), (906.7, 312), (1165.3, 306.7), (820, 435.3), (1210, 423.3), (843.3, 575.3), (1176.7, 562)],
    600: [(984, 229), (853, 287.5), (1103, 277.5), (772.5, 415), (1152.5, 391), (794, 552.5), (1114, 524)],
    800: [(885.5, 229), (744, 290), (1030, 281), (671, 416.5), (1091, 401.5), (706, 546), (1067.5, 536)],
}
HOLE_RATIO = 0.86           # rayon du trou / rayon du cercle des pointes de chevrons
FRONT = 0.26                # les chevrons sont sur la face avant, à cette distance du milieu

clip = bpy.data.movieclips[0]
tr = clip.tracking
W, H = clip.size
F = tr.camera.focal_length / 36.0 * W
CAM = {k.frame: np.array(k.matrix) for k in tr.reconstruction.cameras}


def project(f, x):
    m = CAM[f]
    y = (x - m[:3, 3]) @ m[:3, :3]
    return np.c_[W / 2 - F * y[:, 0] / y[:, 2], H / 2 + F * y[:, 1] / y[:, 2]]


def triangulate(k):
    q, b = np.zeros((3, 3)), np.zeros(3)
    for f, pts in CHEVRONS.items():
        v = CAM[f][:3, :3] @ np.array([(pts[k][0] - W / 2) / F, (H / 2 - pts[k][1]) / F, -1.0])
        v /= np.linalg.norm(v)
        m = np.eye(3) - np.outer(v, v)
        q += m
        b += m @ CAM[f][:3, 3]
    return np.linalg.solve(q, b)


def rotation(w):
    t = np.linalg.norm(w)
    if t < 1e-12:
        return np.eye(3)
    x, y, z = w / t
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(t) * k + (1 - np.cos(t)) * k @ k


# départ : cercle ajusté aux points triangulés ; puis affinage sur l'erreur en pixels
pts = np.array([triangulate(k) for k in range(7)])
c0, up, right = np.linalg.lstsq(np.c_[np.ones(7), np.cos(ANGLES), np.sin(ANGLES)], pts, rcond=None)[0]
r0 = (np.linalg.norm(up) + np.linalg.norm(right)) / 2
up /= np.linalg.norm(up)
right -= up * (right @ up)
right /= np.linalg.norm(right)
AXES = np.stack([right, up, np.cross(right, up)], 1)


def residual(p):
    a = AXES @ rotation(p[4:])
    x = c0 + p[:3] + r0 * (1 + p[3]) * (np.cos(ANGLES)[:, None] * a[:, 1] + np.sin(ANGLES)[:, None] * a[:, 0])
    return np.concatenate([(project(f, x) - np.array(q)).ravel() for f, q in CHEVRONS.items()])


p = np.zeros(7)
for _ in range(20):
    e = residual(p)
    jac = np.stack([(residual(p + d) - e) / 1e-5 for d in np.eye(7) * 1e-5], 1)
    p -= np.linalg.lstsq(jac, e, rcond=None)[0]
rms = np.sqrt((residual(p).reshape(-1, 2) ** 2).sum(1).mean())
a, centre, radius = AXES @ rotation(p[4:]), c0 + p[:3], r0 * (1 + p[3])
print(f"PORTE écart des chevrons : {rms:.1f} px")
if rms > 8:
    sys.exit("Porte mal placée : vérifier le relevé des chevrons")

scale = 3.0 / (HOLE_RATIO * radius)
gate = np.stack([a[:, 0], -a[:, 2], a[:, 1]])       # espace reconstruit -> repère de la Porte
cameras = []
for f in range(1, len(CAM) + 1):
    m = np.eye(4)
    m[:3, :3] = gate @ CAM[f][:3, :3]
    m[:3, 3] = scale * (gate @ (CAM[f][:3, 3] - centre)) + [0, -FRONT, 0]
    cameras.append(m.round(6).tolist())
json.dump({'focale_mm': tr.camera.focal_length, 'fps': round(clip.fps) if clip.source == 'MOVIE' else 30,
           'cameras': cameras}, open(OUT, 'w'))
print(f"PORTE {len(cameras)} caméras écrites dans {OUT}")
