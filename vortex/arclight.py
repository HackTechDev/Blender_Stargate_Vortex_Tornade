"""Les arcs éclairent l'écume : deux lampes ponctuelles posées, image par image, sur les plus
grands arcs électriques, dont la puissance suit leur taille et scintille."""
import random

import bpy
import numpy as np
from mathutils import Vector

from .params import ARC_LIGHT, FRAME_END, FRAME_START, SEED

LAMPS = 2               # nombre de lampes : les arcs les plus grands de chaque image
REF_SIZE = 240          # taille (sommets du cœur) d'un grand arc, qui reçoit ARC_LIGHT
MIN_GAP = 1.5           # écart minimal entre deux lampes (m) : sinon une seule lampe
LIFT = 0.25             # recul de la lampe hors de l'écume, depuis l'axe du vortex (m)


def arc_clusters(plume):
    """Arcs présents à l'image courante : liste de (taille, centre en coordonnées locales),
    du plus grand au plus petit. Un arc = un 'arc_id' (tracé principal et ramifications)."""
    ev = plume.evaluated_get(bpy.context.evaluated_depsgraph_get())
    m = ev.data
    names = [s.name if s else '' for s in m.materials]
    at = m.attributes.get('arc_id')
    if 'ArcCore' not in names or at is None or not len(m.polygons):
        return []
    mi = np.empty(len(m.polygons), 'i')
    m.polygons.foreach_get('material_index', mi)
    core = mi == names.index('ArcCore')
    if not core.any():
        return []
    ls = np.empty(len(m.polygons), 'i')
    m.polygons.foreach_get('loop_start', ls)
    lv = np.empty(len(m.loops), 'i')
    m.loops.foreach_get('vertex_index', lv)
    vi = np.unique(lv[ls[core]])
    co = np.empty(len(m.vertices) * 3, 'f')
    m.vertices.foreach_get('co', co)
    ids = np.empty(len(m.vertices), 'f')
    at.data.foreach_get('value', ids)
    co, ids = co.reshape(-1, 3)[vi], np.round(ids[vi])
    out = []
    for k in np.unique(ids):
        sel = ids == k
        out.append((int(sel.sum()), Vector(co[sel].mean(0))))
    return sorted(out, key=lambda c: -c[0])


def fcurves(ad):
    """Courbes d'animation d'un bloc animation_data (actions à calques de Blender 5.x)."""
    act = ad.action
    if hasattr(act, 'fcurves'):
        return list(act.fcurves)
    out = []
    for layer in act.layers:
        for strip in layer.strips:
            bag = strip.channelbag(ad.action_slot)
            if bag:
                out += list(bag.fcurves)
    return out


def build_arc_lights(scn, plume, mod):
    """Pose et anime les lampes des arcs. Pour aller vite, la tornade est évaluée avec une
    copie de ses nœuds réduite aux arcs (sans écume, embruns ni brume) : 0,01 s par image."""
    if ARC_LIGHT <= 0:
        return
    full = mod.node_group
    lite = full.copy()
    for link in list(lite.links):
        if link.to_node.bl_idname == 'GeometryNodeJoinGeometry':
            src = link.from_node
            mat = src.inputs['Material'].default_value if src.bl_idname == 'GeometryNodeSetMaterial' else None
            if not (mat and mat.name == 'ArcCore'):
                lite.links.remove(link)
    mod.node_group = lite

    lamps = []
    for i in range(LAMPS):
        data = bpy.data.lights.new(f"ArcLight{i + 1}", 'POINT')
        data.color = (0.72, 0.85, 1.0)
        data.shadow_soft_size = 0.3
        ob = bpy.data.objects.new(f"ArcLight{i + 1}", data)
        scn.collection.objects.link(ob)
        lamps.append(ob)

    rng = random.Random(13 + 7919 * SEED)
    mw = plume.matrix_world
    for f in range(FRAME_START, FRAME_END + 1):
        scn.frame_set(f)
        chosen = []
        for size, c in arc_clusters(plume):
            if len(chosen) == LAMPS:
                break
            if all((c - o).length > MIN_GAP for _, o in chosen):
                chosen.append((size, c))
        for i, ob in enumerate(lamps):
            if i < len(chosen):
                size, c = chosen[i]
                radial = Vector((c.x, c.y, 0.0))
                if c.z > 0.3 and radial.length > 1e-3:       # sur la tornade : hors de l'écume
                    c = c + radial.normalized() * LIFT
                else:                                        # sur l'anneau : devant l'horizon
                    c = c + Vector((0.0, 0.0, LIFT))
                ob.location = mw @ c
                ob.data.energy = ARC_LIGHT * min(size / REF_SIZE, 2.0) * rng.uniform(0.55, 1.0)
            else:
                ob.data.energy = 0.0
            ob.keyframe_insert("location", frame=f)
            ob.data.keyframe_insert("energy", frame=f)

    # les arcs changent à chaque image : pas d'interpolation entre deux positions
    for ob in lamps:
        for ad in (ob.animation_data, ob.data.animation_data):
            for fc in fcurves(ad):
                for kp in fc.keyframe_points:
                    kp.interpolation = 'CONSTANT'
    mod.node_group = full
    bpy.data.node_groups.remove(lite)
