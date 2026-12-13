"""Vérifications automatiques de kawoosh.blend, sans rendu.

Usage : ./check.sh            (ou blender -b kawoosh.blend --python-exit-code 1 --python check.py)

Contrôle, image par image, que la scène fait ce que les réglages de vortex/params.py annoncent.
Code de sortie 1 si une vérification échoue.
"""
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from vortex import params as P  # noqa: E402
from vortex.timing import beat_at, extend_at, push_at  # noqa: E402

scn = bpy.context.scene
cam = scn.camera
plume = bpy.data.objects['Kawoosh']
ring = bpy.data.objects['Ring']
results = []


def check(name, ok, detail):
    results.append((name, bool(ok), detail))


def plume_geometry(f):
    """(sommets de la surface de la tornade, sommets des arcs) en coordonnées monde."""
    scn.frame_set(f)
    ev = plume.evaluated_get(bpy.context.evaluated_depsgraph_get())
    m = ev.data
    co = np.empty(len(m.vertices) * 3, 'f')
    m.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    mw = np.array(ev.matrix_world)
    world = co @ mw[:3, :3].T + mw[:3, 3]
    # surface : sommets qui portent l'attribut 'crest' (écrit par Geometry Nodes)
    surf = np.zeros(len(co), bool)
    at = m.attributes.get('crest')
    if at is not None and at.domain == 'POINT' and len(at.data) == len(co):
        c = np.empty(len(co), 'f')
        at.data.foreach_get('value', c)
        surf = c != 0
    arcs = np.zeros(len(co), bool)
    names = [s.name if s else '' for s in m.materials]
    if 'ArcCore' in names and len(m.polygons):
        k = names.index('ArcCore')
        mi = np.empty(len(m.polygons), 'i')
        m.polygons.foreach_get('material_index', mi)
        if (mi == k).any():
            lv = np.empty(len(m.loops), 'i')
            m.loops.foreach_get('vertex_index', lv)
            ls = np.empty(len(m.polygons), 'i')
            m.polygons.foreach_get('loop_start', ls)
            for start in ls[mi == k]:
                arcs[lv[start]] = True
    return world[surf], co[surf], world[arcs]


def project(points):
    """Coordonnées normalisées dans l'image (0..1) et profondeur devant la caméra."""
    mi = np.array(cam.matrix_world.inverted())
    q = points @ mi[:3, :3].T + mi[:3, 3]
    depth = -q[:, 2]
    r = scn.render
    aspect = r.resolution_x / r.resolution_y
    k = cam.data.lens / cam.data.sensor_width
    x = 0.5 + q[:, 0] / depth * k
    y = 0.5 + q[:, 1] / depth * k * aspect
    return x, y, depth


# --- 1. durée --------------------------------------------------------------
check("Durée de l'animation", (scn.frame_start, scn.frame_end) == (P.FRAME_START, P.FRAME_END),
      f"images {scn.frame_start}-{scn.frame_end}, attendu {P.FRAME_START}-{P.FRAME_END} "
      f"({(P.FRAME_END - P.FRAME_START + 1) / P.FPS:.1f} s)"
      + ("" if scn.frame_end == P.FRAME_END else " : scène périmée ? reconstruire avec ./render.sh -r"))

ring_pts = np.array([ring.matrix_world @ v.co for v in ring.data.vertices])

worst_frame, worst_margin, min_dist = None, 1.0, 1e9
length_err, arcs_hold, arcs_hold_n = [], 0, 0
radius_beat, radius_rest = [], []
lead = []
for f in range(P.FRAME_START, P.FRAME_END + 1, 3):
    surf_w, surf_l, arcs_w = plume_geometry(f)
    # --- 2. longueur de la tornade conforme à la courbe d'extension ---------
    # le relief de l'écume dépasse la longueur nominale d'environ 1 m : on contrôle que cet
    # écart reste stable, c'est-à-dire que la tornade suit bien sa courbe d'extension
    e = extend_at(f)
    if len(surf_l) and e > 0.3 and f <= P.T_HOLD:
        length_err.append((surf_l[:, 2].max() - e * P.PLUME_LEN, f))
    # --- 3. cadrage : l'anneau et la tornade restent dans l'image ----------
    pts = np.vstack([ring_pts, surf_w]) if len(surf_w) else ring_pts
    x, y, d = project(pts)
    margin = min(x.min(), y.min(), 1 - x.max(), 1 - y.max())
    if margin < worst_margin:
        worst_frame, worst_margin = f, margin
    # --- 4. la caméra ne traverse ni la tornade ni l'anneau -----------------
    c = np.array(cam.matrix_world.translation)
    min_dist = min(min_dist, np.linalg.norm(pts - c, axis=1).min())
    # --- 5. arcs présents pendant le maintien ---------------------------------
    if P.T_SETTLE <= f <= P.T_HOLD:
        arcs_hold_n += 1
        arcs_hold += len(arcs_w) > 0
    if f < P.T_FORM:
        lead.append(len(arcs_w))
    # --- 6. battements : la tornade gonfle ------------------------------------
    if P.T_SETTLE + 4 <= f <= P.T_HOLD - 4 and len(surf_l):
        zs = surf_l[:, 2]
        band = (zs > 4.0) & (zs < 5.0)
        if band.any():
            r = np.percentile(np.hypot(surf_l[band, 0], surf_l[band, 1]), 90)
            (radius_beat if beat_at(f, 4.5 / P.PLUME_LEN) > 0.6 else
             radius_rest if beat_at(f, 4.5 / P.PLUME_LEN) < 0.05 else []).append(r)

if length_err:
    lo, hi = min(length_err), max(length_err)
    check("Longueur de la tornade", hi[0] - lo[0] < 1.2,
          f"dépassement du relief entre {lo[0]:+.2f} m (image {lo[1]}) et {hi[0]:+.2f} m (image {hi[1]})")
else:
    check("Longueur de la tornade", False, "non mesurée")
check("Cadrage", worst_margin > 0.0,
      f"marge minimale {worst_margin * 100:.1f} % de l'image (image {worst_frame})")
check("Distance caméra", min_dist > 2.0, f"au plus près : {min_dist:.1f} m de l'anneau ou de la tornade")
if P.BEAT_SWELL <= 0:
    check("Battements", True, "désactivés (BEAT_SWELL = 0)")
elif radius_beat and radius_rest:
    swell = np.mean(radius_beat) / np.mean(radius_rest) - 1
    check("Battements", P.BEAT_SWELL <= 0 or swell > 0.3 * P.BEAT_SWELL,
          f"{P.BEAT_COUNT} battements, gonflement mesuré {swell * 100:.1f} % (réglé à {P.BEAT_SWELL * 100:.0f} %)")
else:
    check("Battements", False, "gonflement non mesurable : maintien trop court ?")
check("Arcs électriques", P.ARC_RATE <= 0 or arcs_hold >= 0.7 * arcs_hold_n,
      f"présents sur {arcs_hold}/{arcs_hold_n} images contrôlées du maintien")
check("Pas d'arc avant l'ouverture", sum(lead) == 0, f"{sum(lead)} sommets d'arc avant l'image {P.T_FORM}")

# --- 7. aspiration complète ---------------------------------------------------
after = [len(plume_geometry(f)[0]) for f in range(P.T_GONE + 2, P.FRAME_END + 1, 6)]
check("Aspiration complète", max(after, default=0) == 0,
      f"tornade entièrement rentrée de l'image {P.T_GONE + 2} à la fin" if max(after, default=0) == 0
      else f"il reste jusqu'à {max(after)} sommets après l'image {P.T_GONE}")

# --- 8. horizon : se creuse au retour du vortex, puis redevient plat ----------
hz = bpy.data.objects['EventHorizon']


def horizon_center(f):
    scn.frame_set(f)
    m = hz.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    return m.vertices[0].co.z          # sommet central, z local > 0 : vers l'avant de la Porte


if hz.data.shape_keys:
    pushes = [(push_at(f), f) for f in range(P.T_GONE, P.FRAME_END + 1)]
    deepest, f_deep = min(pushes)
    z_deep, z_end = horizon_center(f_deep), horizon_center(P.FRAME_END)
    ok = abs(z_deep - deepest) <= 0.1 * max(abs(deepest), 0.1) and abs(z_end) < 0.01
    check("Horizon déformable", ok,
          f"creux de {-z_deep:.2f} m à l'image {f_deep} (attendu {-deepest:.2f} m), "
          f"{abs(z_end) * 100:.1f} cm à la fin")
else:
    check("Horizon déformable", P.GATE_PUSH <= 0, "pas de clés de forme sur l'horizon")

# --- 9. lueur -----------------------------------------------------------------
ng = scn.compositing_node_group
has_glare = bool(ng) and any(n.bl_idname == 'CompositorNodeGlare' for n in ng.nodes)
check("Lueur (bloom)", has_glare == (P.BLOOM_STRENGTH > 0) and (not has_glare or scn.render.use_compositing),
      "active" if has_glare else "désactivée")

# --- bilan --------------------------------------------------------------------
width = max(len(n) for n, _, _ in results)
print()
for name, ok, detail in results:
    print(f"{'OK  ' if ok else 'ÉCHEC'}  {name:<{width}}  {detail}")
failed = [n for n, ok, _ in results if not ok]
print(f"\n{len(results) - len(failed)}/{len(results)} vérifications réussies")
if failed:
    raise SystemExit(1)
