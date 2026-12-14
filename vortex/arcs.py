"""Crépitements électriques : tracés des arcs et matériaux."""
import bpy
import math
import random
from .params import (
    ARC_RATE, FRAME_END, FRAME_START, GATE_PINCH, GATE_PINCH_LEN, HEAD_START, MICRO_ARC_RATE, PLUME_LEN,
    R_INNER, SEED, T_HOLD,
)
from .timing import arc_rate_at, extend_at
from .utils import new_mat
from .plume import plume_profile


def build_arc_source():
    """Tracés des arcs électriques : lignes brisées ramifiées posées sur le vortex au repos.
    Chaque arc vit quelques images ('arc_on' <= image < 'arc_off') ; Geometry Nodes ne garde
    que les arcs actifs et les déforme comme la surface du vortex."""
    rng = random.Random(5 + 7919 * SEED)
    verts, edges = [], []
    names = ('arc_on', 'arc_off', 'arc_lift', 'arc_w', 'arc_fix', 'arc_id', 'arc_micro')
    data = {k: [] for k in names}
    normals = []

    def zigzag(p, q, rough, step=0.06):
        """Éclair 2D de p à q par déplacement récursif du milieu, jusqu'à des segments de 'step'."""
        pts = [p, q]
        amp = rough * math.dist(p, q)
        while math.dist(pts[0], pts[1]) > step:
            new = [pts[0]]
            for a, b in zip(pts, pts[1:]):
                d = math.dist(a, b) or 1.0
                k = rng.gauss(0, amp) / d
                new += [((a[0] + b[0]) / 2 - (b[1] - a[1]) * k,
                         (a[1] + b[1]) / 2 + (b[0] - a[0]) * k), b]
            pts, amp = new, amp * 0.55
            if len(pts) > 128:
                break
        return pts

    def on_plume(a0, z0, stretch=1.0):
        def f(x, y):                        # x : le long de la circonférence, y : le long de l'axe
            z = min(max(z0 + y * stretch, 0.05), PLUME_LEN * 0.93)
            t = min(z / GATE_PINCH_LEN, 1.0)
            pinch = GATE_PINCH + (1 - GATE_PINCH) * t * t * (3 - 2 * t)
            r = plume_profile(z / PLUME_LEN)
            slope = (plume_profile(z / PLUME_LEN + 1e-3) - r) / (1e-3 * PLUME_LEN)
            a = a0 + x / (r * pinch)
            k = math.hypot(1, slope)
            return ((r * math.cos(a), r * math.sin(a), z),
                    (math.cos(a) / k, math.sin(a) / k, -slope / k))
        return f

    def on_ring(a0):
        def f(x, y):                        # y : distance au bord intérieur, vers le centre
            r = R_INNER + 0.06 - y
            a = a0 + x / R_INNER
            return (r * math.cos(a), r * math.sin(a), 0.1), (0.0, 0.0, 1.0)
        return f

    arc_count = [0]

    def add_line(pts, surf, on, off, w0, w1, lift, fix, whip=False, micro=0.0):
        n = len(pts) - 1
        for i, p in enumerate(pts):
            t = i / n
            co, no = surf(*p)
            if i:
                edges.append((len(verts) - 1, len(verts)))
            verts.append(co)
            normals.extend(no)
            rise = t ** 1.5 if whip else math.sin(math.pi * t)   # fouet : le bout est projeté
            for k, v in zip(names, (on, off, 0.07 + lift * rise,
                                    w0 + (w1 - w0) * t, fix, arc_count[0], micro)):
                data[k].append(v)

    def add_arc(surf, length, heading, on, lift, fix, whip=False):
        arc_count[0] += 1                   # numéro de l'arc, partagé par ses ramifications
        off = on + rng.choice((2, 2, 3, 4))
        end = (length * math.cos(heading), length * math.sin(heading))
        main = zigzag((0.0, 0.0), end, 0.16)
        add_line(main, surf, on, off, 1.0, 0.35, lift, fix, whip)
        for _ in range(rng.choice((0, 1, 1, 2, 3))):      # ramifications, plus fines
            s = main[rng.randrange(len(main) // 5, max(len(main) * 4 // 5, 1 + len(main) // 5))]
            h = heading + rng.choice((-1, 1)) * rng.uniform(0.4, 1.1)
            d = length * rng.uniform(0.2, 0.5)
            add_line(zigzag(s, (s[0] + d * math.cos(h), s[1] + d * math.sin(h)), 0.18),
                     surf, on, off, 0.55, 0.15, 0.0, fix)

    def add_micro(surf, on, fix):
        """Micro-crépitement : minuscule éclair de 15 à 40 cm, sans ramification, d'une seule image,
        collé à la surface."""
        arc_count[0] += 1
        length = rng.uniform(0.15, 0.4)
        h = rng.uniform(0, 2 * math.pi)
        pts = zigzag((0.0, 0.0), (length * math.cos(h), length * math.sin(h)), 0.25, step=0.02)
        add_line(pts, surf, on, on + 1, 0.7, 0.3, rng.uniform(0.02, 0.1), fix, micro=1.0)

    def suction_place(f):
        """Pendant l'aspiration, le corps de la tornade est comprimé contre la Porte : renvoie
        (hauteur au repos, étirement) d'un point pris sur la partie encore visible, ou None."""
        e = extend_at(f)
        shift = (1 - e) * PLUME_LEN
        head = PLUME_LEN * HEAD_START
        body_end = max(head - shift, 0.0)
        visible = e * PLUME_LEN
        if visible < 0.8:
            return None
        nz = rng.uniform(0.3, visible - 0.4)          # hauteur réelle visée, depuis la Porte
        if nz > body_end:                             # dans la tête, qui recule d'un bloc
            return nz + shift, 1.0
        return nz / body_end * head, min(head / body_end, 4.0)   # dans le corps, comprimé

    def suction_arc(f, a0):
        """Arc de l'aspiration : sur la partie visible, étiré pour compenser la compression, et
        qui fouette vers l'extérieur."""
        place = suction_place(f)
        if place is None:
            return
        add_arc(on_plume(a0, *place), rng.uniform(0.6, 1.6), rng.uniform(0, 2 * math.pi), f,
                rng.uniform(0.4, 1.2), 0.0, whip=True)

    for f in range(FRAME_START, FRAME_END + 1):
        # crépitement irrégulier : des salves séparées par des accalmies
        gust = rng.choice((0.2, 0.5, 1.0, 2.3)) * ARC_RATE
        for rate, ring in zip(arc_rate_at(f), (False, True)):
            count = int(rate * gust + rng.random())
            for _ in range(count if rate else 0):
                a0 = rng.uniform(0, 2 * math.pi)
                if ring:
                    add_arc(on_ring(a0), rng.uniform(0.5, 1.3), math.pi / 2 + rng.uniform(-1.2, 1.2),
                            f, 0.15, 1.0)
                elif f > T_HOLD:
                    suction_arc(f, a0)
                else:
                    add_arc(on_plume(a0, PLUME_LEN * rng.uniform(0.08, 0.88)), rng.uniform(0.6, 2.2),
                            rng.uniform(0, 2 * math.pi), f, rng.choice((0.0, 0.0, 0.15, 0.4)), 0.0)

    # micro-crépitements : beaucoup de minuscules éclairs, là où les grands arcs apparaissent ;
    # tirés après les grands arcs, avec leur propre générateur : les grands arcs ne changent pas
    rng = random.Random(17 + 7919 * SEED)
    for f in range(FRAME_START, FRAME_END + 1):
        for rate, ring in zip(arc_rate_at(f), (False, True)):
            count = int(MICRO_ARC_RATE * rate * rng.uniform(6.0, 14.0) + rng.random()) if rate else 0
            for _ in range(count):
                a0 = rng.uniform(0, 2 * math.pi)
                if ring:
                    add_micro(on_ring(a0), f, 1.0)
                elif f > T_HOLD:
                    place = suction_place(f)
                    if place:
                        add_micro(on_plume(a0, *place), f, 0.0)
                else:
                    add_micro(on_plume(a0, PLUME_LEN * rng.uniform(0.05, 0.92)), f, 0.0)

    me = bpy.data.meshes.new("ArcSource")
    me.from_pydata(verts, edges, [])
    for k in names:
        me.attributes.new(k, 'FLOAT', 'POINT').data.foreach_set('value', data[k])
    me.attributes.new('arc_n', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', normals)
    ob = bpy.data.objects.new("ArcSource", me)
    bpy.context.collection.objects.link(ob)
    ob.hide_render = ob.hide_viewport = True
    return ob


def arc_materials():
    """Arcs électriques : (cœur blanc bleuté très lumineux, halo bleu-violet qui s'estompe au bord)."""
    core, n, l = new_mat("ArcCore")
    n.remove(n['Principled BSDF'])
    em = n.new('ShaderNodeEmission')
    em.inputs['Color'].default_value = (0.45, 0.62, 1.0, 1)
    em.inputs['Strength'].default_value = 22.0
    l.new(em.outputs[0], n['Material Output'].inputs['Surface'])

    halo, n, l = new_mat("ArcHalo")
    n.remove(n['Principled BSDF'])
    halo.surface_render_method = 'BLENDED'
    em = n.new('ShaderNodeEmission')
    em.inputs['Color'].default_value = (0.12, 0.22, 1.0, 1)
    lw = n.new('ShaderNodeLayerWeight')
    lw.inputs['Blend'].default_value = 0.5
    face = n.new('ShaderNodeMath')          # 1 face à la caméra, 0 au bord du tube
    face.operation = 'SUBTRACT'
    face.inputs[0].default_value = 1.0
    l.new(lw.outputs['Facing'], face.inputs[1])
    pw = n.new('ShaderNodeMath')
    pw.operation = 'POWER'
    l.new(face.outputs[0], pw.inputs[0])
    pw.inputs[1].default_value = 3.0
    st = n.new('ShaderNodeMath')
    st.operation = 'MULTIPLY'
    l.new(pw.outputs[0], st.inputs[0])
    st.inputs[1].default_value = 4.0
    l.new(st.outputs[0], em.inputs['Strength'])
    add = n.new('ShaderNodeAddShader')
    l.new(em.outputs[0], add.inputs[0])
    l.new(n.new('ShaderNodeBsdfTransparent').outputs[0], add.inputs[1])
    l.new(add.outputs[0], n['Material Output'].inputs['Surface'])
    return core, halo
