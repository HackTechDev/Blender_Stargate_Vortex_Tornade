"""Lumière et ombre du kawoosh sur la table et la rampe filmées.

Un calque de rendu à part ('Eclairage') ne contient que des copies blanches de la table, de la
rampe et de l'anneau. Elles reçoivent la lumière de l'horizon, des arcs et de l'écume ; leur
matériau calcule aussi l'ombre de la tornade. Le compositeur applique ensuite le tout à la vidéo.

La tornade y est remplacée par quelques sphères calées sur sa forme réelle : le calque reste très
léger et l'ombre est douce, sans bruit.
"""
import math

import bpy
import numpy as np

from vortex import params as P
from vortex.timing import beat_at, flash_at, horizon_open_at

HORIZON_W = 2600.0      # puissance de la lumière de l'horizon (W)
FOAM_GLOW = 0.35        # lumière renvoyée par l'écume sur ce qui l'entoure
SHADOW_SOFT = 0.95      # ombre diffuse, sous la tornade
SHADOW_LAMP = 0.60      # ombre portée par le plafonnier
TO_LAMP = (-0.6, -0.25, 0.76)   # direction du plafonnier, d'après l'ombre de la rampe
BLUE = (0.38, 0.66, 1.0)
LAMPS = 6
SPHERES = 5
STEP = 4                # la tornade est mesurée une image sur STEP


def measure_plume(scn, plume):
    """{image: [(centre, rayon), ...]} : sphères qui épousent la tornade."""
    mod = plume.modifiers[0]
    full = mod.node_group
    lite = full.copy()
    for l in list(lite.links):      # seulement l'écume : ni brume, ni embruns, ni arcs
        if l.to_node.bl_idname == 'GeometryNodeJoinGeometry' and l.from_node.name != 'Set Position':
            lite.links.remove(l)
    mod.node_group = lite
    out = {}
    for f in range(P.T_OPEN - 1, P.T_GONE + STEP + 1, STEP):
        scn.frame_set(f)
        ev = plume.evaluated_get(bpy.context.evaluated_depsgraph_get())
        co = np.empty(len(ev.data.vertices) * 3, 'f')
        ev.data.vertices.foreach_get('co', co)
        mw = np.array(ev.matrix_world)
        co = co.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3]
        d = -co[:, 1]                                   # distance devant la Porte
        tip = d.max() if len(d) else 0.0
        balls = []
        for k in range(SPHERES):
            a, b = tip * k / SPHERES, tip * (k + 1) / SPHERES
            s = co[(d >= max(a, 0.05)) & (d <= b)]
            if tip < 0.4 or len(s) < 20:
                balls.append(((0.0, 0.0, 0.0), 0.01))
                continue
            c = s.mean(0)
            r = 0.95 * float(np.hypot(s[:, 0] - c[0], s[:, 2] - c[2]).mean())
            balls.append(((float(c[0]), -min((a + b) / 2, max(tip - r, 0.0)), float(c[2])), max(r, 0.01)))
        out[f] = balls
    mod.node_group = full
    bpy.data.node_groups.remove(lite)
    return out


def build_spheres(coll, shapes):
    """Sphères invisibles à l'image, qui arrêtent la lumière de l'horizon et des arcs."""
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=1.0)
    first = bpy.context.active_object
    obs = []
    for k in range(SPHERES):
        ob = first if k == 0 else bpy.data.objects.new("x", first.data)
        ob.name = f"Ombre{k + 1}"
        for c in list(ob.users_collection):
            c.objects.unlink(ob)
        coll.objects.link(ob)
        ob.visible_camera = False
        for f, balls in shapes.items():
            ob.location, ob.scale = balls[k][0], (balls[k][1],) * 3
            ob.keyframe_insert("location", frame=f)
            ob.keyframe_insert("scale", frame=f)
        obs.append(ob)
    return obs


def catcher_material(spheres):
    """Blanc mat + lumière de l'écume ; l'ombre sort dans l'AOV 'Ombre' (0 = aucune, 1 = noir)."""
    m = bpy.data.materials.new("Receveur")
    m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    N.clear()

    def math_(op, a, b=0.0, c=0.0, clamp=False):
        n = N.new('ShaderNodeMath')
        n.operation, n.use_clamp = op, clamp
        for i, v in enumerate((a, b, c)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L.new(v, n.inputs[i])
        return n.outputs[0]

    def vmath(op, a, b, out=0):
        n = N.new('ShaderNodeVectorMath')
        n.operation = op
        for i, v in enumerate((a, b)):
            if isinstance(v, tuple):
                n.inputs[i].default_value = v
            elif v is not None:
                L.new(v, n.inputs[i])
        return n.outputs[out]

    normal = N.new('ShaderNodeNewGeometry').outputs['Normal']
    lamp = tuple(v / math.dist(TO_LAMP, (0, 0, 0)) for v in TO_LAMP)
    clear_soft, clear_lamp = 1.0, 1.0
    for ob in spheres:
        tc = N.new('ShaderNodeTexCoord')
        tc.object = ob
        p = tc.outputs['Object']                    # position, en rayons, depuis le centre de la sphère
        dist = math_('MAXIMUM', vmath('LENGTH', p, None, 1), 1.0)
        # part du ciel cachée par la sphère : cos / d²
        cos = math_('DIVIDE', math_('MULTIPLY', vmath('DOT_PRODUCT', p, normal, 1), -1.0), dist)
        hidden = math_('DIVIDE', math_('ADD', math_('MULTIPLY', cos, 0.9), 0.1), math_('MULTIPLY', dist, dist), clamp=True)
        clear_soft = math_('MULTIPLY', clear_soft, math_('SUBTRACT', 1.0, math_('MULTIPLY', hidden, 0.85)))
        # ombre portée : distance du rayon vers le plafonnier au centre de la sphère
        miss = vmath('LENGTH', vmath('CROSS_PRODUCT', p, lamp), None, 1)
        mr = N.new('ShaderNodeMapRange')
        mr.interpolation_type = 'SMOOTHSTEP'
        L.new(miss, mr.inputs['Value'])
        for name, v in (('From Min', 1.35), ('From Max', 0.65)):
            mr.inputs[name].default_value = v
        ahead = math_('LESS_THAN', vmath('DOT_PRODUCT', p, lamp, 1), 0.0)
        clear_lamp = math_('MULTIPLY', clear_lamp, math_('SUBTRACT', 1.0, math_('MULTIPLY', mr.outputs['Result'], ahead)))
    soft = math_('SUBTRACT', 1.0, clear_soft)
    cast = math_('SUBTRACT', 1.0, clear_lamp)
    lit = math_('MULTIPLY', math_('SUBTRACT', 1.0, math_('MULTIPLY', soft, SHADOW_SOFT)),
                math_('SUBTRACT', 1.0, math_('MULTIPLY', cast, SHADOW_LAMP)))
    aov = N.new('ShaderNodeOutputAOV')
    aov.aov_name = "Ombre"
    L.new(math_('SUBTRACT', 1.0, lit), aov.inputs['Value'])

    glow = N.new('ShaderNodeValue')
    for f in range(P.FRAME_START, P.FRAME_END + 1):
        glow.outputs[0].default_value = FOAM_GLOW * (1 + 0.15 * (flash_at(f) - 1) + 0.9 * beat_at(f, 0.45))
        glow.outputs[0].keyframe_insert("default_value", frame=f)
    em = N.new('ShaderNodeEmission')
    em.inputs['Color'].default_value = (0.62, 0.80, 1.0, 1)
    L.new(math_('MULTIPLY', soft, glow.outputs[0]), em.inputs['Strength'])
    dif = N.new('ShaderNodeBsdfDiffuse')
    dif.inputs['Color'].default_value = (0.8, 0.8, 0.8, 1)
    add = N.new('ShaderNodeAddShader')
    L.new(dif.outputs[0], add.inputs[0])
    L.new(em.outputs[0], add.inputs[1])
    L.new(add.outputs[0], N.new('ShaderNodeOutputMaterial').inputs['Surface'])
    return m


def horizon_lamp(coll):
    """Couronne de petites lampes à la place de l'horizon, tournées vers l'avant (-y). Une seule
    grande lampe ne convient pas : Eevee calcule son ombre depuis son centre, là où naît la tornade."""
    data = bpy.data.lights.new("LumiereHorizon", 'AREA')
    data.shape, data.size, data.color = 'DISK', 1.3, BLUE
    for k in range(LAMPS):
        a = 2 * math.pi * (k + 0.5) / LAMPS
        ob = bpy.data.objects.new(f"LumiereHorizon{k + 1}", data)
        ob.location = (2.2 * math.cos(a), -0.3, 2.2 * math.sin(a))
        ob.rotation_euler = (math.radians(-90), 0, 0)       # -z local vers -y
        coll.objects.link(ob)
    for f in range(P.FRAME_START, P.FRAME_END + 1):
        data.energy = HORIZON_W / LAMPS * horizon_open_at(f) * (1 + 0.5 * (flash_at(f) - 1))
        data.keyframe_insert("energy", frame=f)


def build_lighting(scn, proxies):
    """Crée le calque 'Eclairage' ; 'proxies' : caches (table, rampe, anneau) à copier."""
    plume = bpy.data.objects['Kawoosh']
    shapes = measure_plume(scn, plume)

    def collection(name):
        c = bpy.data.collections.new(name)
        scn.collection.children.link(c)
        return c
    main, shared, relight = collection("Incrustation"), collection("Arcs"), collection("Eclairage")
    for ob in list(scn.collection.objects):
        (shared if ob.name.startswith('ArcLight') else main).objects.link(ob)
        scn.collection.objects.unlink(ob)

    spheres = build_spheres(relight, shapes)
    mat = catcher_material(spheres)
    for src in proxies:
        ob = bpy.data.objects.new("Receveur" + src.name, src.data.copy())
        ob.data.materials.append(mat)
        ob.visible_shadow = src.name != 'CacheRampe'    # sinon, bande d'ombre nette à son pied
        relight.objects.link(ob)
    horizon_lamp(relight)

    first = scn.view_layers[0]
    first.name = "Kawoosh"
    layer = scn.view_layers.new("Eclairage")
    aov = layer.aovs.add()
    aov.name, aov.type = "Ombre", 'VALUE'
    first.layer_collection.children["Eclairage"].exclude = True
    layer.layer_collection.children["Incrustation"].exclude = True
