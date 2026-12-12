"""
Kawoosh (vortex instable) devant un anneau simple — Blender 5.2

Usage :
  blender -b --python kawoosh.py                      # construit la scène et sauve kawoosh.blend
  blender -b --python kawoosh.py -- --render 6,12,20 --out /chemin/dossier [--cycles] [--pct 50]

Axes : la Porte est dans le plan XZ, centrée à l'origine ; le vortex jaillit vers -Y.
Le vortex est un maillage de révolution (profil en champignon) déformé par Geometry Nodes :
  - "Extend" (animé) étire le vortex le long de son axe (0 = rentré, 1 = déployé),
  - un bruit 4D animé dans le temps fait « bouillonner » la surface.
"""
import bpy
import math
import os
import sys

# ---------------------------------------------------------------- paramètres
R_INNER = 3.0          # rayon intérieur de l'anneau (m)
RING_MAJOR = 3.45
RING_MINOR = 0.45
PLUME_LEN = 11.0       # longueur du vortex déployé
PLUME_BASE_R = 2.85    # rayon à la base (juste sous R_INNER)
HEAD_START = 0.5       # fraction du profil (depuis la base) où commence la tête rigide
FPS = 24

# Timing (images), calé sur la série : formation de l'horizon depuis le bord (~0,4 s),
# flash, jaillissement (~0,6 s), maintien, retrait en s'évasant en cône (~1,25 s)
T_FORM = 2                                  # l'horizon commence à se former depuis le bord
T_OPEN = 12                                 # flash + début du jaillissement
EMERGE_SECONDS = 2.0                        # durée du jaillissement (sortie de l'anneau)
T_PEAK = T_OPEN + round(EMERGE_SECONDS * FPS)  # extension maximale (léger dépassement)
T_SETTLE = T_PEAK + 8                       # se stabilise à 1.0
HOLD_SECONDS = 3.0                          # durée du maintien en position déployée
T_HOLD = T_SETTLE + round(HOLD_SECONDS * FPS)  # fin du maintien
T_GONE = T_HOLD + 30                        # totalement rentré
PLUME_WIDTH = 0.82                          # largeur du vortex déployé (fraction du profil)
SWIRL_TWIST = 0.22                          # torsion du tourbillon (radians par mètre)
FRAME_START = 1
FRAME_END = T_GONE + round(1.5 * FPS)       # 1,5 s : la brume se dissipe devant l'horizon


def extend_at(f):
    """Courbe d'extension du vortex en fonction de l'image f."""
    def emerge(t):
        # départ très lent (la tête sort doucement de l'anneau), accélère, puis freine
        return t * t * (3 - 2 * t)                   # smoothstep

    def ease_in_out(t):
        return t * t * (3 - 2 * t)

    if f <= T_OPEN:
        return 0.0
    if f <= T_PEAK:
        return 1.08 * emerge((f - T_OPEN) / (T_PEAK - T_OPEN))
    if f <= T_SETTLE:
        return 1.08 - 0.08 * ease_in_out((f - T_PEAK) / (T_SETTLE - T_PEAK))
    if f <= T_HOLD:
        return 1.0
    if f <= T_GONE:
        t = (f - T_HOLD) / (T_GONE - T_HOLD)
        return 1.0 - t ** 1.6  # aspiré en accélérant
    return 0.0


def collapse_at(f):
    """0 = colonne étroite ; 1 = base évasée sur tout l'horizon, bout en cône (retrait)."""
    if f <= T_HOLD:
        return 0.0
    t = min(1.0, (f - T_HOLD) / (0.6 * (T_GONE - T_HOLD)))
    return t * t * (3 - 2 * t)


def swirl_speed(f):
    """Vitesse de rotation du tourbillon (rad/s) : modérée, puis s'emballe à l'aspiration."""
    if f <= T_HOLD:
        return 0.9
    t = min(1.0, (f - T_HOLD) / (T_GONE - T_HOLD))
    if f <= T_GONE:
        return 0.9 + 5.0 * t
    return max(0.9, 5.9 - 5.0 * (f - T_GONE) / FPS)   # se calme en 1 s


def mist_at(f):
    """Densité de la brume collée au vortex : forte au jaillissement et à l'aspiration."""
    if f <= T_OPEN:
        return 0.0
    if f <= T_SETTLE:
        return 0.9
    if f <= T_HOLD:
        return 0.9 - 0.4 * min(1.0, (f - T_SETTLE) / FPS)
    return 0.5 + 0.6 * min(1.0, (f - T_HOLD) / (T_GONE - T_HOLD))


def haze_at(f):
    """Nuage résiduel devant la Porte : bouffée au flash, puis voile laissé par l'aspiration."""
    puff = 0.35 * math.exp(-max(0, f - T_OPEN) / (0.6 * FPS)) if f >= T_OPEN - 1 else 0.0
    mid = T_HOLD + 0.4 * (T_GONE - T_HOLD)
    if f <= mid:
        trail = 0.0
    elif f <= T_GONE:
        trail = (f - mid) / (T_GONE - mid)
    else:
        trail = math.exp(-(f - T_GONE) / (0.5 * FPS))
    return puff + trail


def horizon_open_at(f):
    """Formation de l'horizon : 0 = invisible, 1 = disque plein (se referme du bord vers le centre)."""
    if f <= T_FORM:
        return 0.0
    t = min(1.0, (f - T_FORM) / (T_OPEN - T_FORM))
    return 1 - (1 - t) ** 2


def flash_at(f):
    """Multiplicateur de luminosité : pic au moment où l'horizon se ferme."""
    d = f - (T_OPEN - 1)
    if d < -2:
        return 1.0
    if d <= 0:
        return 1.0 + 5.0 * (d + 2) / 2
    return 1.0 + 5.0 * math.exp(-d / 2.5)


def spray_at(f):
    """Proportion de gouttelettes/filaments actifs : maximum pendant le jaillissement."""
    if f <= T_OPEN or f >= T_GONE:
        return 0.0
    if f <= T_SETTLE:
        return 0.7
    if f <= T_HOLD:
        # retombe en ~0,5 s puis reste à un niveau modéré pendant le maintien
        return 0.7 - 0.3 * min(1.0, (f - T_SETTLE) / (FPS * 0.5))
    return 0.45 + 0.2 * (f - T_HOLD) / (T_GONE - T_HOLD)


def plume_profile(u):
    """Rayon du vortex en fonction de u = z/L (0 = base, 1 = bout). Forme en champignon."""
    # corps : léger étranglement au milieu, tête renflée
    body = PLUME_BASE_R * (1.0
                           - 0.07 * math.sin(math.pi * min(u / 0.6, 1.0))
                           + 0.12 * math.exp(-((u - 0.66) / 0.14) ** 2))
    # fermeture arrondie de la tête (ellipse sur les derniers 34 %)
    cap_start = 0.66
    if u > cap_start:
        t = (u - cap_start) / (1.0 - cap_start)
        body *= math.sqrt(max(0.0, 1.0 - t * t))
    return body


# ---------------------------------------------------------------- utilitaires
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    prefs = bpy.context.preferences.edit
    prefs.keyframe_new_interpolation_type = 'LINEAR'


def look_at(obj, target):
    from mathutils import Vector
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, m.node_tree.nodes, m.node_tree.links


def bsdf_in(bsdf, *names):
    for n in names:
        if n in bsdf.inputs:
            return bsdf.inputs[n]
    raise KeyError(names)


# ---------------------------------------------------------------- géométrie
def build_plume_mesh(rings=220, segs=144):
    verts, faces = [], []
    for i in range(rings + 1):
        u = i / rings
        # resserrer les anneaux vers la tête pour plus de détail
        u = 1 - (1 - u) ** 1.3
        r = plume_profile(u)
        z = u * PLUME_LEN
        for j in range(segs):
            a = 2 * math.pi * j / segs
            verts.append((r * math.cos(a), r * math.sin(a), z))
    tip = len(verts)
    verts.append((0, 0, PLUME_LEN))
    for i in range(rings):
        for j in range(segs):
            a = i * segs + j
            b = i * segs + (j + 1) % segs
            faces.append((a, b, b + segs, a + segs))
    last = rings * segs
    for j in range(segs):
        faces.append((last + j, last + (j + 1) % segs, tip))
    me = bpy.data.meshes.new("KawooshMesh")
    me.from_pydata(verts, [], faces)
    for p in me.polygons:
        p.use_smooth = True
    me.update()
    ob = bpy.data.objects.new("Kawoosh", me)
    bpy.context.collection.objects.link(ob)
    ob.rotation_euler = (math.radians(90), 0, 0)   # +Z local -> -Y monde
    return ob


def build_plume_gn(material, mist_material):
    ng = bpy.data.node_groups.new("KawooshGN", 'GeometryNodeTree')
    itf = ng.interface
    itf.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    itf.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
    s_ext = itf.new_socket("Extend", in_out='INPUT', socket_type='NodeSocketFloat')
    s_ext.default_value = 1.0
    s_amp = itf.new_socket("Turbulence", in_out='INPUT', socket_type='NodeSocketFloat')
    s_amp.default_value = 0.9
    s_scl = itf.new_socket("Noise Scale", in_out='INPUT', socket_type='NodeSocketFloat')
    s_scl.default_value = 0.32
    s_spd = itf.new_socket("Boil Speed", in_out='INPUT', socket_type='NodeSocketFloat')
    s_spd.default_value = 1.6
    s_spr = itf.new_socket("Spray", in_out='INPUT', socket_type='NodeSocketFloat')
    s_spr.default_value = 0.6
    s_swa = itf.new_socket("Swirl Angle", in_out='INPUT', socket_type='NodeSocketFloat')
    s_swa.default_value = 0.0
    s_twi = itf.new_socket("Twist", in_out='INPUT', socket_type='NodeSocketFloat')
    s_twi.default_value = SWIRL_TWIST
    s_col = itf.new_socket("Collapse", in_out='INPUT', socket_type='NodeSocketFloat')
    s_col.default_value = 0.0
    s_wid = itf.new_socket("Width", in_out='INPUT', socket_type='NodeSocketFloat')
    s_wid.default_value = PLUME_WIDTH

    N, L = ng.nodes, ng.links
    gi = N.new('NodeGroupInput')
    go = N.new('NodeGroupOutput')
    pos = N.new('GeometryNodeInputPosition')
    nrm = N.new('GeometryNodeInputNormal')
    tim = N.new('GeometryNodeInputSceneTime')
    sep = N.new('ShaderNodeSeparateXYZ')
    L.new(pos.outputs['Position'], sep.inputs[0])

    def math_node(op, a=None, b=None):
        n = N.new('ShaderNodeMath')
        n.operation = op
        for k, v in ((0, a), (1, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[k].default_value = v
            else:
                L.new(v, n.inputs[k])
        return n.outputs[0]

    w = math_node('MULTIPLY', tim.outputs['Seconds'], gi.outputs['Boil Speed'])

    def noise(scale_mul, detail, rough):
        n = N.new('ShaderNodeTexNoise')
        n.noise_dimensions = '4D'
        L.new(pos.outputs['Position'], n.inputs['Vector'])
        L.new(w, n.inputs['W'])
        L.new(math_node('MULTIPLY', gi.outputs['Noise Scale'], scale_mul), n.inputs['Scale'])
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        return math_node('SUBTRACT', n.outputs['Fac'], 0.5)

    big = noise(1.0, 4.0, 0.55)        # gros bouillons
    small = noise(4.0, 6.0, 0.6)       # écume fine
    mid = noise(2.2, 3.0, 0.5)         # bouillons moyens (aspect chou-fleur)
    disp = math_node('ADD', big, math_node('MULTIPLY', mid, 0.6))
    disp = math_node('ADD', disp, math_node('MULTIPLY', small, 0.3))

    # masque : faible à la base (reste dans l'anneau), fort vers la tête
    mr = N.new('ShaderNodeMapRange')
    mr.clamp = True
    L.new(sep.outputs['Z'], mr.inputs['Value'])
    mr.inputs['From Min'].default_value = 0.0
    mr.inputs['From Max'].default_value = PLUME_LEN * 0.45
    mr.inputs['To Min'].default_value = 0.3
    mr.inputs['To Max'].default_value = 1.0

    amp = math_node('MULTIPLY', gi.outputs['Turbulence'], mr.outputs['Result'])
    # la turbulence suit l'extension (rien ne dépasse quand c'est rentré)
    ext_c = math_node('MINIMUM', math_node('MULTIPLY', gi.outputs['Extend'], 3.0), 1.0)
    amp = math_node('MULTIPLY', amp, ext_c)
    disp = math_node('MULTIPLY', disp, amp)
    # gonflement global léger pendant le jaillissement
    disp = math_node('ADD', disp, math_node('MULTIPLY', math_node('MULTIPLY', mr.outputs['Result'], 0.15), ext_c))

    off = N.new('ShaderNodeVectorMath')
    off.operation = 'SCALE'
    L.new(nrm.outputs['Normal'], off.inputs[0])
    L.new(disp, off.inputs['Scale'])

    # --- déploiement « tête en premier » ---------------------------------
    # La tête (z > Lh) est translatée d'un bloc : son bout est à L*Extend.
    # Le corps (z < Lh) s'étire entre la base et l'arrière de la tête,
    # il ne sort qu'une fois la tête entièrement dehors.
    Lh = PLUME_LEN * HEAD_START
    z = sep.outputs['Z']
    shift = math_node('MULTIPLY', math_node('SUBTRACT', 1.0, gi.outputs['Extend']), PLUME_LEN)
    head_z = math_node('SUBTRACT', z, shift)
    body_end = math_node('MAXIMUM', math_node('SUBTRACT', Lh, shift), 0.0)
    body_z = math_node('MULTIPLY', math_node('DIVIDE', z, Lh), body_end)
    is_head = math_node('GREATER_THAN', z, Lh)
    new_z = math_node('ADD', body_z,
                      math_node('MULTIPLY', is_head, math_node('SUBTRACT', head_z, body_z)))
    # ce qui est encore derrière l'horizon est resserré pour rester dans l'anneau
    pinch = N.new('ShaderNodeMapRange')
    pinch.clamp = True
    L.new(new_z, pinch.inputs['Value'])
    pinch.inputs['From Min'].default_value = -1.5
    pinch.inputs['From Max'].default_value = 0.4
    pinch.inputs['To Min'].default_value = 0.8
    pinch.inputs['To Max'].default_value = 1.0
    # largeur : colonne étroite, qui s'évase en cône pendant le retrait (Collapse)
    #   w = Width·(1-c) + c·(1.08 - 0.65·u),  u = z/L
    u = math_node('DIVIDE', z, PLUME_LEN)
    cone = math_node('SUBTRACT', 1.08, math_node('MULTIPLY', u, 0.65))
    c = gi.outputs['Collapse']
    wf = math_node('ADD', math_node('MULTIPLY', gi.outputs['Width'], math_node('SUBTRACT', 1.0, c)),
                   math_node('MULTIPLY', c, cone))
    radial = math_node('MULTIPLY', pinch.outputs['Result'], wf)
    comb = N.new('ShaderNodeCombineXYZ')
    L.new(math_node('MULTIPLY', sep.outputs['X'], radial), comb.inputs['X'])
    L.new(math_node('MULTIPLY', sep.outputs['Y'], radial), comb.inputs['Y'])
    L.new(new_z, comb.inputs['Z'])

    # tourbillon : rotation autour de l'axe, angle animé + torsion en hélice le long du vortex
    theta = math_node('ADD', gi.outputs['Swirl Angle'], math_node('MULTIPLY', z, gi.outputs['Twist']))

    def swirl(vec):
        n = N.new('ShaderNodeVectorRotate')
        n.rotation_type = 'Z_AXIS'
        L.new(vec, n.inputs['Vector'])
        L.new(theta, n.inputs['Angle'])
        return n.outputs['Vector']

    add = N.new('ShaderNodeVectorMath')
    add.operation = 'ADD'
    L.new(comb.outputs[0], add.inputs[0])
    L.new(off.outputs[0], add.inputs[1])

    # supprime ce qui est encore derrière l'horizon (évalué sur les positions d'origine)
    dele = N.new('GeometryNodeDeleteGeometry')
    dele.domain = 'POINT'
    L.new(gi.outputs['Geometry'], dele.inputs['Geometry'])
    L.new(math_node('LESS_THAN', new_z, 0.02), dele.inputs['Selection'])

    # coordonnées « de repos » pour le shader : la texture suit la matière qui tourne
    rest = N.new('GeometryNodeStoreNamedAttribute')
    rest.data_type = 'FLOAT_VECTOR'
    rest.inputs['Name'].default_value = 'rest'
    L.new(dele.outputs['Geometry'], rest.inputs['Geometry'])
    L.new(pos.outputs['Position'], rest.inputs['Value'])

    sp = N.new('GeometryNodeSetPosition')
    L.new(rest.outputs['Geometry'], sp.inputs['Geometry'])
    L.new(swirl(add.outputs[0]), sp.inputs['Position'])

    # ------------------------------------------------ gouttelettes & filaments
    # Les points sont répartis sur le maillage d'origine (graine fixe => pas de
    # scintillement), puis déformés exactement comme la surface du vortex.
    def vmath(op, a, b):
        n = N.new('ShaderNodeVectorMath')
        n.operation = op
        L.new(a, n.inputs[0])
        if b is None:
            return n.outputs[0]
        if op == 'SCALE':
            if isinstance(b, (int, float)):
                n.inputs['Scale'].default_value = b
            else:
                L.new(b, n.inputs['Scale'])
        else:
            L.new(b, n.inputs[1])
        return n.outputs[0]

    def named(name):
        n = N.new('GeometryNodeInputNamedAttribute')
        n.data_type = 'FLOAT_VECTOR'
        n.inputs['Name'].default_value = name
        return n.outputs['Attribute']

    def spray_pass(seed, density, rate, size_min, size_max, build_offset_scale):
        dist = N.new('GeometryNodeDistributePointsOnFaces')
        dist.distribute_method = 'RANDOM'
        L.new(gi.outputs['Geometry'], dist.inputs['Mesh'])
        dist.inputs['Density'].default_value = density
        dist.inputs['Seed'].default_value = seed
        st_n = N.new('GeometryNodeStoreNamedAttribute')
        st_n.data_type = 'FLOAT_VECTOR'
        st_n.inputs['Name'].default_value = 'sp_n'
        L.new(dist.outputs['Points'], st_n.inputs['Geometry'])
        L.new(dist.outputs['Normal'], st_n.inputs['Value'])
        rnd = N.new('FunctionNodeRandomValue')
        rnd.data_type = 'FLOAT_VECTOR'
        rnd.inputs['Seed'].default_value = seed + 7
        st_r = N.new('GeometryNodeStoreNamedAttribute')
        st_r.data_type = 'FLOAT_VECTOR'
        st_r.inputs['Name'].default_value = 'sp_r'
        L.new(st_n.outputs['Geometry'], st_r.inputs['Geometry'])
        L.new(rnd.outputs[0], st_r.inputs['Value'])

        nrm_a, rnd_a = named('sp_n'), named('sp_r')
        rs = N.new('ShaderNodeSeparateXYZ')
        L.new(rnd_a, rs.inputs[0])
        # cycle de vie : 0 = vient de jaillir, 1 = disparaît
        life = math_node('FRACT', math_node('ADD', math_node('MULTIPLY', tim.outputs['Seconds'], rate), rs.outputs['Y']))
        size = math_node('ADD', size_min, math_node('MULTIPLY', rs.outputs['Z'], size_max - size_min))
        size = math_node('MULTIPLY', size, ext_c)
        offset, scale, direction = build_offset_scale(life, size, rs, mr.outputs['Result'], nrm_a)
        base = vmath('ADD', comb.outputs[0], vmath('SCALE', nrm_a, disp))
        final = swirl(vmath('ADD', base, vmath('SCALE', direction, offset)))
        direction = swirl(direction)

        # garder : une part des points selon « Spray », jamais derrière l'horizon
        fs = N.new('ShaderNodeSeparateXYZ')
        L.new(final, fs.inputs[0])
        # grappes : seules les zones où un bruit animé est fort projettent
        cl = N.new('ShaderNodeTexNoise')
        cl.noise_dimensions = '4D'
        L.new(pos.outputs['Position'], cl.inputs['Vector'])
        L.new(math_node('MULTIPLY', tim.outputs['Seconds'], 0.8), cl.inputs['W'])
        cl.inputs['Scale'].default_value = 0.35
        cl.inputs['Detail'].default_value = 1.0
        drop = math_node('MAXIMUM', math_node('GREATER_THAN', rs.outputs['X'], gi.outputs['Spray']),
                         math_node('LESS_THAN', fs.outputs['Z'], 0.1))
        drop = math_node('MAXIMUM', drop, math_node('LESS_THAN', cl.outputs['Fac'], 0.53))
        dl = N.new('GeometryNodeDeleteGeometry')
        dl.domain = 'POINT'
        L.new(st_r.outputs['Geometry'], dl.inputs['Geometry'])
        L.new(drop, dl.inputs['Selection'])

        ico = N.new('GeometryNodeMeshIcoSphere')
        ico.inputs['Radius'].default_value = 1.0
        ico.inputs['Subdivisions'].default_value = 2
        smat = N.new('GeometryNodeSetMaterial')
        smat.inputs['Material'].default_value = material
        L.new(ico.outputs['Mesh'], smat.inputs['Geometry'])
        smooth = N.new('GeometryNodeSetShadeSmooth')
        L.new(smat.outputs['Geometry'], smooth.inputs['Geometry'])
        rot = N.new('FunctionNodeAlignRotationToVector')
        rot.axis = 'Z'
        L.new(direction, rot.inputs['Vector'])
        inst = N.new('GeometryNodeInstanceOnPoints')
        L.new(dl.outputs['Geometry'], inst.inputs['Points'])
        L.new(smooth.outputs['Geometry'], inst.inputs['Instance'])
        L.new(rot.outputs['Rotation'], inst.inputs['Rotation'])
        L.new(scale, inst.inputs['Scale'])
        spp = N.new('GeometryNodeSetPosition')
        L.new(inst.outputs['Instances'], spp.inputs['Geometry'])
        L.new(final, spp.inputs['Position'])
        return spp.outputs['Geometry']

    def droplets(life, size, rs, head, nrm):
        # gouttes rondes qui s'éloignent puis rétrécissent
        reach = math_node('MULTIPLY', math_node('ADD', 0.4, math_node('MULTIPLY', rs.outputs['Z'], 1.3)), head)
        offset = math_node('ADD', 0.15, math_node('MULTIPLY', math_node('POWER', life, 0.7), reach))
        s = math_node('MULTIPLY', size, math_node('POWER', math_node('SUBTRACT', 1.0, life), 0.6))
        sv = N.new('ShaderNodeCombineXYZ')
        for k in ('X', 'Y'):
            L.new(s, sv.inputs[k])
        L.new(math_node('MULTIPLY', s, 1.3), sv.inputs['Z'])
        return offset, sv.outputs[0], nrm

    def filaments(life, size, rs, head, nrm):
        # gouttes très étirées, enracinées dans la surface, qui poussent puis se résorbent
        grow = math_node('SINE', math_node('MULTIPLY', life, math.pi))
        s = math_node('MULTIPLY', size, grow)
        stretch = math_node('ADD', 2.5, math_node('MULTIPLY', rs.outputs['Z'], 5.0))
        stretch = math_node('MULTIPLY', stretch, math_node('ADD', 0.4, head))
        length = math_node('MULTIPLY', s, stretch)
        offset = math_node('ADD', math_node('MULTIPLY', life, 0.25), math_node('MULTIPLY', length, 0.55))
        sv = N.new('ShaderNodeCombineXYZ')
        for k in ('X', 'Y'):
            L.new(s, sv.inputs[k])
        L.new(length, sv.inputs['Z'])
        # inclinaison vers l'arrière (vers la Porte = -Z local), soufflés par le jet :
        # dir = normalize(normale - k·Z), k entre 0.6 et 1.5 (≈ 30° à 55°)
        k = math_node('ADD', 0.6, math_node('MULTIPLY', rs.outputs['X'], 0.9))
        back = N.new('ShaderNodeCombineXYZ')
        L.new(math_node('MULTIPLY', k, -1.0), back.inputs['Z'])
        direction = vmath('NORMALIZE', vmath('ADD', nrm, back.outputs[0]), None)
        return offset, sv.outputs[0], direction

    join = N.new('GeometryNodeJoinGeometry')
    L.new(sp.outputs['Geometry'], join.inputs[0])
    L.new(spray_pass(11, 9.0, 0.9, 0.045, 0.14, droplets), join.inputs[0])
    L.new(spray_pass(23, 8.0, 1.7, 0.035, 0.07, filaments), join.inputs[0])

    # ------------------------------------------------ brume (volume)
    # Des points répartis sur le maillage d'origine (stables), poussés un peu vers
    # l'extérieur et déformés comme la surface, sont convertis en volume de brouillard.
    mdist = N.new('GeometryNodeDistributePointsOnFaces')
    mdist.distribute_method = 'RANDOM'
    L.new(gi.outputs['Geometry'], mdist.inputs['Mesh'])
    mdist.inputs['Density'].default_value = 3.0
    mdist.inputs['Seed'].default_value = 41
    mst_n = N.new('GeometryNodeStoreNamedAttribute')
    mst_n.data_type = 'FLOAT_VECTOR'
    mst_n.inputs['Name'].default_value = 'mi_n'
    L.new(mdist.outputs['Points'], mst_n.inputs['Geometry'])
    L.new(mdist.outputs['Normal'], mst_n.inputs['Value'])
    mrnd = N.new('FunctionNodeRandomValue')
    mrnd.data_type = 'FLOAT_VECTOR'
    mrnd.inputs['Seed'].default_value = 43
    mst_r = N.new('GeometryNodeStoreNamedAttribute')
    mst_r.data_type = 'FLOAT_VECTOR'
    mst_r.inputs['Name'].default_value = 'mi_r'
    L.new(mst_n.outputs['Geometry'], mst_r.inputs['Geometry'])
    L.new(mrnd.outputs[0], mst_r.inputs['Value'])
    mn, mrs = named('mi_n'), N.new('ShaderNodeSeparateXYZ')
    L.new(named('mi_r'), mrs.inputs[0])
    # dérive lente vers l'extérieur, en cycle
    mlife = math_node('FRACT', math_node('ADD', math_node('MULTIPLY', tim.outputs['Seconds'], 0.45), mrs.outputs['Y']))
    moff = math_node('ADD', math_node('ADD', 0.1, math_node('MULTIPLY', mrs.outputs['Z'], 0.7)),
                     math_node('MULTIPLY', mlife, 0.6))
    mbase = vmath('ADD', comb.outputs[0], vmath('SCALE', mn, disp))
    mfinal = swirl(vmath('ADD', mbase, vmath('SCALE', mn, moff)))
    mfs = N.new('ShaderNodeSeparateXYZ')
    L.new(mfinal, mfs.inputs[0])
    mdel = N.new('GeometryNodeDeleteGeometry')
    mdel.domain = 'POINT'
    L.new(mst_r.outputs['Geometry'], mdel.inputs['Geometry'])
    L.new(math_node('LESS_THAN', mfs.outputs['Z'], 0.25), mdel.inputs['Selection'])
    msp = N.new('GeometryNodeSetPosition')
    L.new(mdel.outputs['Geometry'], msp.inputs['Geometry'])
    L.new(mfinal, msp.inputs['Position'])
    p2v = N.new('GeometryNodePointsToVolume')
    L.new(msp.outputs['Geometry'], p2v.inputs['Points'])
    p2v.inputs['Density'].default_value = 1.0
    try:
        p2v.inputs['Resolution Mode'].default_value = 'Size'
    except TypeError:
        p2v.inputs['Resolution Mode'].default_value = 'VOXEL_SIZE'
    p2v.inputs['Voxel Size'].default_value = 0.09
    # rayon : grossit avec l'âge (la brume se diffuse), nul quand le vortex est rentré
    mrad = math_node('MULTIPLY', math_node('ADD', 0.3, math_node('ADD', math_node('MULTIPLY', mrs.outputs['X'], 0.35),
                                                                   math_node('MULTIPLY', mlife, 0.3))), ext_c)
    L.new(mrad, p2v.inputs['Radius'])
    mmat = N.new('GeometryNodeSetMaterial')
    mmat.inputs['Material'].default_value = mist_material
    L.new(p2v.outputs['Volume'], mmat.inputs['Geometry'])
    L.new(mmat.outputs['Geometry'], join.inputs[0])

    L.new(join.outputs['Geometry'], go.inputs['Geometry'])
    return ng, {k.name: k.identifier for k in (s_ext, s_spr, s_swa, s_col)}


def build_ring():
    bpy.ops.mesh.primitive_torus_add(major_radius=RING_MAJOR, minor_radius=RING_MINOR,
                                     major_segments=128, minor_segments=32)
    ring = bpy.context.active_object
    ring.name = "Ring"
    ring.rotation_euler = (math.radians(90), 0, 0)
    ring.scale = (1, 1, 0.55)   # anneau plus plat que profond
    bpy.ops.object.shade_smooth()
    m, n, l = new_mat("RingMetal")
    b = n['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.11, 0.11, 0.12, 1)
    b.inputs['Metallic'].default_value = 0.85
    b.inputs['Roughness'].default_value = 0.38
    ring.data.materials.append(m)
    return ring


def build_horizon():
    """Horizon des événements : disque d'eau lumineuse en tourbillon.
    Pilotes animés (nœuds Valeur) : 'open' (formation depuis le bord), 'flash', 'swirl' (angle)."""
    bpy.ops.mesh.primitive_circle_add(vertices=128, radius=R_INNER + 0.02, fill_type='NGON')
    disc = bpy.context.active_object
    disc.name = "EventHorizon"
    disc.rotation_euler = (math.radians(90), 0, 0)
    m, n, l = new_mat("HorizonMat")
    b = n['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.15, 0.35, 0.75, 1)
    b.inputs['Roughness'].default_value = 0.05
    bsdf_in(b, 'Emission Color', 'Emission').default_value = (0.35, 0.6, 1.0, 1)

    def val(name, v):
        nd = n.new('ShaderNodeValue')
        nd.name = nd.label = name
        nd.outputs[0].default_value = v
        return nd

    def mth(op, a, b2=None):
        nd = n.new('ShaderNodeMath')
        nd.operation = op
        for k, v in ((0, a), (1, b2)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                nd.inputs[k].default_value = v
            else:
                l.new(v, nd.inputs[k])
        return nd.outputs[0]

    v_open, v_flash, v_swirl = val('open', 1.0), val('flash', 1.0), val('swirl', 0.0)

    coord = n.new('ShaderNodeTexCoord')
    sxyz = n.new('ShaderNodeSeparateXYZ')
    l.new(coord.outputs['Object'], sxyz.inputs[0])
    flat = n.new('ShaderNodeCombineXYZ')
    l.new(sxyz.outputs['X'], flat.inputs['X'])
    l.new(sxyz.outputs['Y'], flat.inputs['Y'])
    ln = n.new('ShaderNodeVectorMath')
    ln.operation = 'LENGTH'
    l.new(flat.outputs[0], ln.inputs[0])
    r = mth('DIVIDE', ln.outputs['Value'], R_INNER)          # 0 au centre, 1 au bord
    inv = mth('MAXIMUM', mth('SUBTRACT', 1.0, r), 0.0)

    # tourbillon : spirale figée (plus serrée au centre) + rotation animée plus rapide au centre
    angle = mth('ADD', mth('MULTIPLY', mth('POWER', inv, 2.0), 5.0),
                mth('MULTIPLY', v_swirl.outputs[0], mth('SUBTRACT', 1.2, r)))
    rot = n.new('ShaderNodeVectorRotate')
    rot.rotation_type = 'Z_AXIS'
    l.new(coord.outputs['Object'], rot.inputs['Vector'])
    l.new(angle, rot.inputs['Angle'])

    tex = n.new('ShaderNodeTexNoise')
    tex.noise_dimensions = '4D'
    tex.inputs['Scale'].default_value = 1.4
    tex.inputs['Detail'].default_value = 4
    drv = tex.inputs['W'].driver_add('default_value').driver
    drv.expression = 'frame/24*0.6'
    l.new(rot.outputs['Vector'], tex.inputs['Vector'])

    ramp = n.new('ShaderNodeMapRange')
    l.new(tex.outputs['Fac'], ramp.inputs['Value'])
    ramp.inputs['From Min'].default_value = 0.35
    ramp.inputs['From Max'].default_value = 0.7
    ramp.inputs['To Min'].default_value = 0.6
    ramp.inputs['To Max'].default_value = 3.0
    l.new(mth('MULTIPLY', ramp.outputs['Result'], v_flash.outputs[0]), bsdf_in(b, 'Emission Strength'))
    bump = n.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.6
    l.new(tex.outputs['Fac'], bump.inputs['Height'])
    l.new(bump.outputs['Normal'], b.inputs['Normal'])

    # formation : l'eau apparaît au bord et se referme vers le centre (bord irrégulier)
    edge = mth('MULTIPLY', mth('SUBTRACT', 1.0, v_open.outputs[0]), 1.1)
    r_noisy = mth('ADD', r, mth('MULTIPLY', mth('SUBTRACT', tex.outputs['Fac'], 0.5), 0.25))
    vis = n.new('ShaderNodeMapRange')
    vis.clamp = True
    l.new(r_noisy, vis.inputs['Value'])
    l.new(mth('SUBTRACT', edge, 0.06), vis.inputs['From Min'])
    l.new(edge, vis.inputs['From Max'])
    transp = n.new('ShaderNodeBsdfTransparent')
    mix = n.new('ShaderNodeMixShader')
    l.new(vis.outputs['Result'], mix.inputs['Fac'])
    l.new(transp.outputs[0], mix.inputs[1])
    l.new(b.outputs[0], mix.inputs[2])
    out = n['Material Output']
    l.new(mix.outputs[0], out.inputs['Surface'])
    disc.data.materials.append(m)
    return {'open': v_open, 'flash': v_flash, 'swirl': v_swirl}


def plume_material():
    m, n, l = new_mat("KawooshMat")
    b = n['Principled BSDF']
    b.inputs['Roughness'].default_value = 0.32
    b.inputs['IOR'].default_value = 1.33
    bsdf_in(b, 'Transmission Weight', 'Transmission').default_value = 0.12
    bsdf_in(b, 'Coat Weight', 'Coat').default_value = 0.3
    bsdf_in(b, 'Emission Color', 'Emission').default_value = (0.4, 0.62, 1.0, 1)

    rest = n.new('ShaderNodeAttribute')     # position de repos écrite par Geometry Nodes
    rest.attribute_name = 'rest'

    class _C:                                # même interface que TexCoord.outputs['Object']
        outputs = {'Object': rest.outputs['Vector']}
    coord = _C
    # zones denses / lumineuses
    nz = n.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 0.9
    nz.inputs['Detail'].default_value = 5
    l.new(coord.outputs['Object'], nz.inputs['Vector'])
    mr = n.new('ShaderNodeMapRange')
    l.new(nz.outputs['Fac'], mr.inputs['Value'])
    mr.inputs['From Min'].default_value = 0.4
    mr.inputs['From Max'].default_value = 0.75
    mr.inputs['To Min'].default_value = 0.08
    mr.inputs['To Max'].default_value = 0.65
    # couleur : volumes gris-bleu denses / zones claires glacées
    cr = n.new('ShaderNodeValToRGB')
    l.new(nz.outputs['Fac'], cr.inputs['Fac'])
    cr.color_ramp.elements[0].position = 0.35
    cr.color_ramp.elements[0].color = (0.36, 0.48, 0.66, 1)
    cr.color_ramp.elements[1].position = 0.7
    cr.color_ramp.elements[1].color = (0.92, 0.96, 1.0, 1)
    l.new(cr.outputs['Color'], b.inputs['Base Color'])
    # liseré lumineux sur les bords (fresnel)
    lw = n.new('ShaderNodeLayerWeight')
    lw.inputs['Blend'].default_value = 0.35
    rim = n.new('ShaderNodeMath')
    rim.operation = 'MULTIPLY'
    l.new(lw.outputs['Facing'], rim.inputs[0])
    rim.inputs[1].default_value = 0.6
    tot = n.new('ShaderNodeMath')
    tot.operation = 'ADD'
    l.new(mr.outputs['Result'], tot.inputs[0])
    l.new(rim.outputs[0], tot.inputs[1])
    l.new(tot.outputs[0], bsdf_in(b, 'Emission Strength'))
    # micro-relief : écume / bulles
    vor = n.new('ShaderNodeTexVoronoi')
    vor.inputs['Scale'].default_value = 9.0
    l.new(coord.outputs['Object'], vor.inputs['Vector'])
    fine = n.new('ShaderNodeTexNoise')
    fine.inputs['Scale'].default_value = 14.0
    fine.inputs['Detail'].default_value = 8
    l.new(coord.outputs['Object'], fine.inputs['Vector'])
    mix = n.new('ShaderNodeMath')
    mix.operation = 'ADD'
    l.new(vor.outputs['Distance'], mix.inputs[0])
    l.new(fine.outputs['Fac'], mix.inputs[1])
    bump = n.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.45
    bump.inputs['Distance'].default_value = 0.05
    l.new(mix.outputs[0], bump.inputs['Height'])
    l.new(bump.outputs['Normal'], b.inputs['Normal'])
    return m


def mist_material(name, density_scale, noise_scale, radial=None, grid=None):
    """Brume bleutée : volume dont la densité est modulée par un bruit animé.
    Renvoie (matériau, nœud Valeur 'amount' à animer)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    n.remove(n['Principled BSDF'])
    vol = n.new('ShaderNodeVolumePrincipled')
    vol.inputs['Color'].default_value = (0.78, 0.87, 1.0, 1)
    vol.inputs['Anisotropy'].default_value = 0.3
    vol.inputs['Emission Color'].default_value = (0.45, 0.65, 1.0, 1)
    amount = n.new('ShaderNodeValue')
    amount.name = amount.label = 'amount'
    coord = n.new('ShaderNodeTexCoord')
    tex = n.new('ShaderNodeTexNoise')
    tex.noise_dimensions = '4D'
    tex.inputs['Scale'].default_value = noise_scale
    tex.inputs['Detail'].default_value = 4
    tex.inputs['W'].driver_add('default_value').driver.expression = 'frame/24*0.5'
    l.new(coord.outputs['Object'], tex.inputs['Vector'])
    mr = n.new('ShaderNodeMapRange')
    mr.clamp = True
    l.new(tex.outputs['Fac'], mr.inputs['Value'])
    mr.inputs['From Min'].default_value = 0.38
    mr.inputs['From Max'].default_value = 0.72
    d = n.new('ShaderNodeMath')
    d.operation = 'MULTIPLY'
    l.new(mr.outputs['Result'], d.inputs[0])
    l.new(amount.outputs[0], d.inputs[1])
    out = d
    if radial is not None:
        # atténuation radiale (sphère de rayon 'radial' autour de l'origine de l'objet)
        ln = n.new('ShaderNodeVectorMath')
        ln.operation = 'LENGTH'
        l.new(coord.outputs['Object'], ln.inputs[0])
        fall = n.new('ShaderNodeMapRange')
        fall.clamp = True
        l.new(ln.outputs['Value'], fall.inputs['Value'])
        fall.inputs['From Min'].default_value = 0.0
        fall.inputs['From Max'].default_value = radial
        fall.inputs['To Min'].default_value = 1.0
        fall.inputs['To Max'].default_value = 0.0
        out = n.new('ShaderNodeMath')
        out.operation = 'MULTIPLY'
        l.new(d.outputs[0], out.inputs[0])
        l.new(fall.outputs['Result'], out.inputs[1])
    sc = n.new('ShaderNodeMath')
    sc.operation = 'MULTIPLY'
    l.new(out.outputs[0], sc.inputs[0])
    sc.inputs[1].default_value = density_scale
    if grid:
        # densité de la grille produite par Geometry Nodes (Points to Volume)
        ga = n.new('ShaderNodeAttribute')
        ga.attribute_name = grid
        gm = n.new('ShaderNodeMath')
        gm.operation = 'MULTIPLY'
        l.new(sc.outputs[0], gm.inputs[0])
        l.new(ga.outputs['Fac'], gm.inputs[1])
        sc = gm
    vol.inputs['Density Attribute'].default_value = ''
    l.new(sc.outputs[0], vol.inputs['Density'])
    # légère lueur, proportionnelle à la densité (une émission constante remplirait
    # toute la boîte englobante du volume)
    em = n.new('ShaderNodeMath')
    em.operation = 'MULTIPLY'
    l.new(sc.outputs[0], em.inputs[0])
    em.inputs[1].default_value = 0.25
    l.new(em.outputs[0], vol.inputs['Emission Strength'])
    l.new(vol.outputs[0], n['Material Output'].inputs['Volume'])
    return m, amount


def build_haze():
    """Nuage résiduel devant l'horizon (volume dans un cylindre)."""
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=4.2, depth=4.5, location=(0, -2.0, 0),
                                        rotation=(math.radians(90), 0, 0))
    haze = bpy.context.active_object
    haze.name = "Haze"
    m, amount = mist_material("HazeMat", 0.25, 0.55, radial=3.6)
    haze.data.materials.append(m)
    return amount


# ---------------------------------------------------------------- scène
def build_scene():
    reset_scene()
    scn = bpy.context.scene
    scn.render.fps = FPS
    scn.frame_start, scn.frame_end = FRAME_START, FRAME_END

    build_ring()
    hz = build_horizon()

    plume = build_plume_mesh()
    pmat = plume_material()
    mmat, mist_amount = mist_material("MistMat", 1.4, 0.8, grid='density')
    haze_amount = build_haze()
    ng, ids = build_plume_gn(pmat, mmat)
    mod = plume.modifiers.new("Kawoosh", 'NODES')
    mod.node_group = ng
    plume.data.materials.append(pmat)

    # lumière interne qui suit le vortex
    bpy.ops.object.light_add(type='POINT', location=(0, -3.0, 0))
    inner = bpy.context.active_object
    inner.name = "KawooshGlow"
    inner.data.color = (0.5, 0.72, 1.0)
    inner.data.shadow_soft_size = 2.0

    swirl_angle = 0.0
    for f in range(FRAME_START, FRAME_END + 1):
        e = extend_at(f)
        if f > FRAME_START:
            swirl_angle += swirl_speed(f) / FPS
        for name, val in (("Extend", e), ("Spray", spray_at(f)),
                          ("Swirl Angle", swirl_angle), ("Collapse", collapse_at(f))):
            sock = getattr(mod.properties.inputs, ids[name])   # API Blender 5.x
            sock.value = val
            sock.keyframe_insert("value", frame=f)
        for node, val in ((hz['open'], horizon_open_at(f)), (hz['flash'], flash_at(f)),
                          (hz['swirl'], swirl_angle * 1.3),
                          (mist_amount, mist_at(f)), (haze_amount, haze_at(f))):
            node.outputs[0].default_value = val
            node.outputs[0].keyframe_insert("default_value", frame=f)
        inner.location = (0, -PLUME_LEN * 0.45 * max(e, 0.05), 0)
        inner.keyframe_insert("location", frame=f)
        inner.data.energy = (300 + 1500 * min(e, 1.0)) * flash_at(f) * (horizon_open_at(f) > 0)
        inner.data.keyframe_insert("energy", frame=f)
    plume.hide_render = False

    # sol
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, -6, -4.3))
    floor = bpy.context.active_object
    floor.name = "Floor"
    m, n, l = new_mat("Floor")
    n['Principled BSDF'].inputs['Base Color'].default_value = (0.05, 0.05, 0.055, 1)
    n['Principled BSDF'].inputs['Roughness'].default_value = 0.35
    floor.data.materials.append(m)

    # lumières d'ambiance
    bpy.ops.object.light_add(type='AREA', location=(-8, -10, 9))
    key = bpy.context.active_object
    key.data.energy = 2500
    key.data.size = 6
    key.data.color = (0.75, 0.85, 1.0)
    look_at(key, (0, -4, 0))
    bpy.ops.object.light_add(type='AREA', location=(10, 6, 4))
    back = bpy.context.active_object
    back.data.energy = 1200
    back.data.size = 4
    back.data.color = (1.0, 0.85, 0.7)
    look_at(back, (0, -2, 0))

    # monde
    world = bpy.data.worlds.new("World")
    scn.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (0.008, 0.01, 0.016, 1)

    # caméra : vue latérale 3/4, comme la référence
    bpy.ops.object.camera_add(location=(21.0, -9.0, 0.6))
    cam = bpy.context.active_object
    cam.data.lens = 30
    look_at(cam, (0, -6.2, -0.3))
    scn.camera = cam

    scn.render.resolution_x, scn.render.resolution_y = 1920, 1080
    scn.view_settings.view_transform = 'AgX'
    scn.view_settings.look = 'AgX - Medium High Contrast' if hasattr(scn.view_settings, 'look') else 'None'
    scn.frame_set(T_SETTLE)
    return scn


def set_engine(scn, cycles):
    if cycles:
        scn.render.engine = 'CYCLES'
        scn.cycles.samples = 64
        scn.cycles.use_denoising = True
    else:
        engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items]
        scn.render.engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in engines else 'BLENDER_EEVEE_NEXT'
        ev = scn.eevee
        if hasattr(ev, 'use_raytracing'):
            ev.use_raytracing = True
        ev.taa_render_samples = 64
        # brume : grille volumique fine, ombres volumétriques
        ev.volumetric_tile_size = '4'
        ev.volumetric_samples = 96
        ev.use_volumetric_shadows = True
        ev.volumetric_end = 60.0


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    here = os.path.dirname(os.path.abspath(__file__))
    scn = build_scene()
    cycles = '--cycles' in argv
    set_engine(scn, cycles)
    try:
        scn.view_settings.look = 'AgX - Medium High Contrast'
    except TypeError:
        pass
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(here, 'kawoosh.blend'))

    if '--render' in argv:
        frames = [int(x) for x in argv[argv.index('--render') + 1].split(',')]
        out = argv[argv.index('--out') + 1] if '--out' in argv else os.path.join(here, 'renders')
        pct = int(argv[argv.index('--pct') + 1]) if '--pct' in argv else 50
        os.makedirs(out, exist_ok=True)
        scn.render.resolution_percentage = pct
        for f in frames:
            scn.frame_set(f)
            scn.render.filepath = os.path.join(out, f'kawoosh_{f:03d}.png')
            bpy.ops.render.render(write_still=True)
            print('RENDERED', scn.render.filepath)


if __name__ == '__main__':
    main()
