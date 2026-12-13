"""La tornade : maillage de révolution et Geometry Nodes (relief, embruns, brume, arcs)."""
import bpy
import math
from .params import (
    ARC_WIDTH, BEAT_COUNT, BEAT_DELAY, BEAT_SWELL, BEAT_THUMPS, CONE_BASE, CONE_SHAPE,
    GATE_PINCH, GATE_PINCH_LEN, HEAD_START, PLUME_BASE_R, PLUME_LEN, PLUME_TIP_R, PLUME_WIDTH,
    R_INNER, SEED, SWAY, SWIRL_BANDS, SWIRL_PITCH, SWIRL_TWIST,
)


def plume_profile(u):
    """Rayon du vortex en fonction de u = z/L (0 = base, 1 = front).
    Entonnoir : étroit à la base, de plus en plus large vers la pointe, front émoussé."""
    body = PLUME_BASE_R + (PLUME_TIP_R - PLUME_BASE_R) * min(u / 0.85, 1.0)
    cap_start = 0.8
    if u > cap_start:
        # fermeture en super-ellipse : front aplati plutôt qu'en dôme
        t = (u - cap_start) / (1.0 - cap_start)
        p = 2.6
        body *= max(0.0, 1.0 - t ** p) ** (1.0 / p)
    return body


def build_plume_mesh(rings=300, segs=360):
    # anneaux espacés régulièrement le long du profil (longueur d'arc) : le front plat
    # est ainsi aussi finement maillé que la colonne
    n = 4000
    prof = [(plume_profile(i / n), PLUME_LEN * i / n) for i in range(n + 1)]
    arc = [0.0]
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        arc.append(arc[-1] + math.hypot(r1 - r0, z1 - z0))
    verts, faces = [], []
    k = 0
    for i in range(rings + 1):
        target = arc[-1] * i / (rings + 1)      # le dernier pas rejoint la pointe
        while arc[k + 1] < target:
            k += 1
        t = (target - arc[k]) / (arc[k + 1] - arc[k])
        r = prof[k][0] + t * (prof[k + 1][0] - prof[k][0])
        z = prof[k][1] + t * (prof[k + 1][1] - prof[k][1])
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


def build_plume_gn(material, spray_material, mist_material, arc_source, arc_materials):
    ng = bpy.data.node_groups.new("KawooshGN", 'GeometryNodeTree')
    itf = ng.interface
    itf.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    itf.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
    s_ext = itf.new_socket("Extend", in_out='INPUT', socket_type='NodeSocketFloat')
    s_ext.default_value = 1.0
    s_amp = itf.new_socket("Turbulence", in_out='INPUT', socket_type='NodeSocketFloat')
    s_amp.default_value = 1.0
    s_scl = itf.new_socket("Noise Scale", in_out='INPUT', socket_type='NodeSocketFloat')
    s_scl.default_value = 0.5
    s_spd = itf.new_socket("Boil Speed", in_out='INPUT', socket_type='NodeSocketFloat')
    s_spd.default_value = 0.7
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
    s_bea = itf.new_socket("Beat Phase", in_out='INPUT', socket_type='NodeSocketFloat')
    s_bea.default_value = -1.0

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
    # --- relief : lobes emboîtés ------------------------------------------
    # Le relief est échantillonné dans un repère attaché au front : la colonne sort et
    # rentre d'un bloc, sans que ses lobes s'écrasent pendant que le maillage s'étire.
    flow = N.new('ShaderNodeCombineXYZ')
    L.new(sep.outputs['X'], flow.inputs['X'])
    L.new(sep.outputs['Y'], flow.inputs['Y'])
    L.new(math_node('SUBTRACT', new_z,
                    math_node('MULTIPLY', gi.outputs['Extend'], PLUME_LEN)), flow.inputs['Z'])
    # SEED décale le temps des bruits : autres lobes, même vitesse de bouillonnement
    cells = math_node('ADD', math_node('MULTIPLY', tim.outputs['Seconds'], gi.outputs['Boil Speed']), 17.3 * SEED)

    # distorsion du domaine : casse la régularité des cellules
    warp = N.new('ShaderNodeTexNoise')
    warp.noise_dimensions = '4D'
    L.new(flow.outputs[0], warp.inputs['Vector'])
    L.new(cells, warp.inputs['W'])
    warp.inputs['Scale'].default_value = 0.7
    warp.inputs['Detail'].default_value = 3.0
    wc = N.new('ShaderNodeVectorMath')
    wc.operation = 'SUBTRACT'
    L.new(warp.outputs['Color'], wc.inputs[0])
    wc.inputs[1].default_value = (0.5, 0.5, 0.5)
    ws = N.new('ShaderNodeVectorMath')
    ws.operation = 'SCALE'
    L.new(wc.outputs[0], ws.inputs[0])
    ws.inputs['Scale'].default_value = 1.0
    wa = N.new('ShaderNodeVectorMath')
    wa.operation = 'ADD'
    L.new(flow.outputs[0], wa.inputs[0])
    L.new(ws.outputs[0], wa.inputs[1])

    def lobes(scale_mul, speed):
        """Dômes arrondis séparés par des creux nets : 1 au sommet d'un lobe, ~0 au creux."""
        v = N.new('ShaderNodeTexVoronoi')
        v.voronoi_dimensions = '4D'
        scl = math_node('MULTIPLY', gi.outputs['Noise Scale'], scale_mul)
        L.new(wa.outputs[0], v.inputs['Vector'])
        L.new(scl, v.inputs['Scale'])
        # W est multiplié par l'échelle dans le nœud : on compense (vitesse en cellules/s)
        L.new(math_node('DIVIDE', math_node('MULTIPLY', cells, speed), scl), v.inputs['W'])
        d = v.outputs['Distance']
        return math_node('MAXIMUM', math_node('SUBTRACT', 1.0, math_node('MULTIPLY', d, d)), 0.0)

    l1, l2, l3, l4 = lobes(1.0, 0.8), lobes(2.3, 1.0), lobes(5.0, 1.3), lobes(10.5, 1.7)
    disp = math_node('MULTIPLY', math_node('SUBTRACT', l1, 0.65), 0.35)
    for lb, k in ((l2, 0.5), (l3, 0.36), (l4, 0.2)):
        disp = math_node('ADD', disp, math_node('MULTIPLY', math_node('SUBTRACT', lb, 0.65), k))
    # effilochage fin : évite l'aspect « plâtre » des lobes trop lisses
    fray = N.new('ShaderNodeTexNoise')
    fray.noise_dimensions = '4D'
    L.new(wa.outputs[0], fray.inputs['Vector'])
    L.new(cells, fray.inputs['W'])
    fray.inputs['Scale'].default_value = 2.2
    fray.inputs['Detail'].default_value = 5.0
    fray.inputs['Roughness'].default_value = 0.7
    disp = math_node('ADD', disp, math_node('MULTIPLY', math_node('SUBTRACT', fray.outputs['Fac'], 0.5), 0.6))
    # spires de la tornade : bandes en hélice, à peine déformées pour rester lisibles
    soft = N.new('ShaderNodeVectorMath')
    soft.operation = 'SCALE'
    L.new(ws.outputs[0], soft.inputs[0])
    soft.inputs['Scale'].default_value = 0.6
    sadd = N.new('ShaderNodeVectorMath')
    sadd.operation = 'ADD'
    L.new(flow.outputs[0], sadd.inputs[0])
    L.new(soft.outputs[0], sadd.inputs[1])
    wsep = N.new('ShaderNodeSeparateXYZ')
    L.new(sadd.outputs[0], wsep.inputs[0])
    ang = math_node('ARCTAN2', wsep.outputs['Y'], wsep.outputs['X'])

    def spiral(count, pitch):
        """Bourrelets arrondis à sillons nets, -0.5 à 0.5 ; count entier (raccord à 360°)."""
        ph = math_node('ADD', math_node('MULTIPLY', ang, float(count)),
                       math_node('MULTIPLY', wsep.outputs['Z'], pitch * count))
        ridge = math_node('ABSOLUTE', math_node('SINE', math_node('MULTIPLY', ph, 0.5)))
        return math_node('SUBTRACT', ridge, 0.5)

    band = spiral(SWIRL_BANDS, SWIRL_PITCH)
    streak = spiral(SWIRL_BANDS * 4, SWIRL_PITCH * 1.15)
    disp = math_node('ADD', disp, math_node('ADD', math_node('MULTIPLY', band, 1.0),
                                            math_node('MULTIPLY', streak, 0.28)))
    # creux (0) / sommets (1), pour le matériau
    crest = math_node('ADD', math_node('MULTIPLY', l1, 0.2),
                      math_node('ADD', math_node('MULTIPLY', l2, 0.35),
                                math_node('ADD', math_node('MULTIPLY', l3, 0.3), math_node('MULTIPLY', l4, 0.15))))
    crest = math_node('ADD', crest, math_node('ADD', math_node('MULTIPLY', band, 0.3),
                                              math_node('MULTIPLY', streak, 0.15)))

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

    # base étroite : le rayon dépend de la distance à la Porte. Le front sort donc fin
    # (il reste dans l'anneau) et prend du volume en s'éloignant.
    pinch = N.new('ShaderNodeMapRange')
    pinch.clamp = True
    pinch.interpolation_type = 'SMOOTHSTEP'
    L.new(new_z, pinch.inputs['Value'])
    pinch.inputs['From Min'].default_value = 0.0
    pinch.inputs['From Max'].default_value = GATE_PINCH_LEN
    pinch.inputs['To Min'].default_value = GATE_PINCH
    pinch.inputs['To Max'].default_value = 1.0
    # retrait (Collapse) : la tornade prend la forme d'un cône, large au ras de la Porte et
    # effilé vers la pointe, comme dans la référence. rayon = CONE_BASE·R·(1 - z/longueur)^CONE_SHAPE
    c = gi.outputs['Collapse']
    full = math_node('MULTIPLY', pinch.outputs['Result'], gi.outputs['Width'])
    rest_r = math_node('MAXIMUM', math_node('SQRT', math_node('ADD', math_node('MULTIPLY', sep.outputs['X'], sep.outputs['X']),
                                                              math_node('MULTIPLY', sep.outputs['Y'], sep.outputs['Y']))), 0.3)
    cur_len = math_node('MAXIMUM', math_node('MULTIPLY', gi.outputs['Extend'], PLUME_LEN), 0.1)
    u = math_node('MINIMUM', math_node('MAXIMUM', math_node('DIVIDE', new_z, cur_len), 0.0), 1.0)
    cone_r = math_node('MULTIPLY', math_node('POWER', math_node('SUBTRACT', 1.0, u), CONE_SHAPE), CONE_BASE * R_INNER)
    cone = math_node('DIVIDE', cone_r, rest_r)
    radial = math_node('ADD', math_node('MULTIPLY', full, math_node('SUBTRACT', 1.0, c)), math_node('MULTIPLY', cone, c))
    # battement de cœur : une onde part de la Porte et gonfle la tornade jusqu'à la pointe
    bx = math_node('SUBTRACT', gi.outputs['Beat Phase'], math_node('MULTIPLY', new_z, BEAT_DELAY / PLUME_LEN))
    beat = 0.0
    for centre, width, force in BEAT_THUMPS:
        d = math_node('DIVIDE', math_node('SUBTRACT', math_node('FRACT', bx), centre), width)
        thump = math_node('EXPONENT', math_node('MULTIPLY', math_node('MULTIPLY', d, d), -1.0))
        beat = math_node('ADD', beat, math_node('MULTIPLY', thump, force))
    beating = math_node('MULTIPLY', math_node('GREATER_THAN', bx, 0.0),
                        math_node('LESS_THAN', bx, float(BEAT_COUNT)))
    beat = math_node('MULTIPLY', beat, beating)
    radial = math_node('MULTIPLY', radial, math_node('ADD', 1.0, math_node('MULTIPLY', beat, BEAT_SWELL)))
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

    # ondulation de l'axe : nulle à la Porte, maximale vers la pointe
    sway_amp = N.new('ShaderNodeMapRange')
    sway_amp.interpolation_type = 'SMOOTHSTEP'
    L.new(new_z, sway_amp.inputs['Value'])
    sway_amp.inputs['From Min'].default_value = 0.0
    sway_amp.inputs['From Max'].default_value = PLUME_LEN * 0.7
    sway_amp.inputs['To Max'].default_value = SWAY
    sway_ph = math_node('SUBTRACT', math_node('MULTIPLY', new_z, 0.7),
                        math_node('ADD', math_node('MULTIPLY', tim.outputs['Seconds'], 2.2), 1.7 * SEED))
    sway = N.new('ShaderNodeCombineXYZ')
    L.new(math_node('MULTIPLY', math_node('SINE', sway_ph), sway_amp.outputs['Result']), sway.inputs['X'])
    L.new(math_node('MULTIPLY', math_node('COSINE', sway_ph), sway_amp.outputs['Result']), sway.inputs['Y'])

    def place(vec):
        """Position finale : rotation du tourbillon puis ondulation de l'axe."""
        n = N.new('ShaderNodeVectorMath')
        n.operation = 'ADD'
        L.new(swirl(vec), n.inputs[0])
        L.new(sway.outputs[0], n.inputs[1])
        return n.outputs[0]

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
    L.new(flow.outputs[0], rest.inputs['Value'])
    cst = N.new('GeometryNodeStoreNamedAttribute')
    cst.data_type = 'FLOAT'
    cst.inputs['Name'].default_value = 'crest'
    L.new(rest.outputs['Geometry'], cst.inputs['Geometry'])
    L.new(crest, cst.inputs['Value'])
    bst = N.new('GeometryNodeStoreNamedAttribute')
    bst.data_type = 'FLOAT'
    bst.inputs['Name'].default_value = 'beat'
    L.new(cst.outputs['Geometry'], bst.inputs['Geometry'])
    L.new(beat, bst.inputs['Value'])

    sp = N.new('GeometryNodeSetPosition')
    L.new(bst.outputs['Geometry'], sp.inputs['Geometry'])
    L.new(place(add.outputs[0]), sp.inputs['Position'])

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
        dist.inputs['Seed'].default_value = seed + 100 * SEED
        st_n = N.new('GeometryNodeStoreNamedAttribute')
        st_n.data_type = 'FLOAT_VECTOR'
        st_n.inputs['Name'].default_value = 'sp_n'
        L.new(dist.outputs['Points'], st_n.inputs['Geometry'])
        L.new(dist.outputs['Normal'], st_n.inputs['Value'])
        rnd = N.new('FunctionNodeRandomValue')
        rnd.data_type = 'FLOAT_VECTOR'
        rnd.inputs['Seed'].default_value = seed + 7 + 100 * SEED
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
        final = place(vmath('ADD', base, vmath('SCALE', direction, offset)))
        direction = swirl(direction)

        # garder : une part des points selon « Spray », jamais derrière l'horizon
        fs = N.new('ShaderNodeSeparateXYZ')
        L.new(final, fs.inputs[0])
        # grappes : seules les zones où un bruit animé est fort projettent
        cl = N.new('ShaderNodeTexNoise')
        cl.noise_dimensions = '4D'
        L.new(pos.outputs['Position'], cl.inputs['Vector'])
        L.new(math_node('ADD', math_node('MULTIPLY', tim.outputs['Seconds'], 0.8), 5.1 * SEED), cl.inputs['W'])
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
        smat.inputs['Material'].default_value = spray_material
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
        s = math_node('MULTIPLY', math_node('MULTIPLY', size, grow), head)   # fins près de la Porte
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
    L.new(spray_pass(11, 18.0, 0.9, 0.010, 0.038, droplets), join.inputs[0])
    L.new(spray_pass(23, 7.0, 1.7, 0.008, 0.020, filaments), join.inputs[0])

    # ------------------------------------------------ brume (volume)
    # Des points répartis sur le maillage d'origine (stables), poussés un peu vers
    # l'extérieur et déformés comme la surface, sont convertis en volume de brouillard.
    mdist = N.new('GeometryNodeDistributePointsOnFaces')
    mdist.distribute_method = 'RANDOM'
    L.new(gi.outputs['Geometry'], mdist.inputs['Mesh'])
    mdist.inputs['Density'].default_value = 14.0
    mdist.inputs['Seed'].default_value = 41 + 100 * SEED
    mst_n = N.new('GeometryNodeStoreNamedAttribute')
    mst_n.data_type = 'FLOAT_VECTOR'
    mst_n.inputs['Name'].default_value = 'mi_n'
    L.new(mdist.outputs['Points'], mst_n.inputs['Geometry'])
    L.new(mdist.outputs['Normal'], mst_n.inputs['Value'])
    mrnd = N.new('FunctionNodeRandomValue')
    mrnd.data_type = 'FLOAT_VECTOR'
    mrnd.inputs['Seed'].default_value = 43 + 100 * SEED
    mst_r = N.new('GeometryNodeStoreNamedAttribute')
    mst_r.data_type = 'FLOAT_VECTOR'
    mst_r.inputs['Name'].default_value = 'mi_r'
    L.new(mst_n.outputs['Geometry'], mst_r.inputs['Geometry'])
    L.new(mrnd.outputs[0], mst_r.inputs['Value'])
    mn, mrs = named('mi_n'), N.new('ShaderNodeSeparateXYZ')
    L.new(named('mi_r'), mrs.inputs[0])
    # dérive lente vers l'extérieur, en cycle
    mlife = math_node('FRACT', math_node('ADD', math_node('MULTIPLY', tim.outputs['Seconds'], 0.45), mrs.outputs['Y']))
    moff = math_node('ADD', math_node('ADD', -0.05, math_node('MULTIPLY', mrs.outputs['Z'], 0.2)),
                     math_node('MULTIPLY', mlife, 0.3))
    mbase = vmath('ADD', comb.outputs[0], vmath('SCALE', mn, disp))
    mfinal = place(vmath('ADD', mbase, vmath('SCALE', mn, moff)))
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
    mrad = math_node('MULTIPLY', math_node('ADD', 0.14, math_node('ADD', math_node('MULTIPLY', mrs.outputs['X'], 0.14),
                                                                   math_node('MULTIPLY', mlife, 0.14))), ext_c)
    L.new(mrad, p2v.inputs['Radius'])
    mmat = N.new('GeometryNodeSetMaterial')
    mmat.inputs['Material'].default_value = mist_material
    L.new(p2v.outputs['Volume'], mmat.inputs['Geometry'])
    L.new(mmat.outputs['Geometry'], join.inputs[0])

    # ------------------------------------------------ crépitements électriques
    def arc_attr(name):
        n = N.new('GeometryNodeInputNamedAttribute')
        n.data_type = 'FLOAT'
        n.inputs['Name'].default_value = name
        return n.outputs['Attribute']

    src = N.new('GeometryNodeObjectInfo')
    src.transform_space = 'ORIGINAL'
    src.inputs['Object'].default_value = arc_source
    frame = tim.outputs['Frame']
    fixed = arc_attr('arc_fix')
    # inactif, ou encore derrière l'horizon (sauf arcs de l'anneau)
    off_time = math_node('MAXIMUM', math_node('LESS_THAN', frame, math_node('SUBTRACT', arc_attr('arc_on'), 0.5)),
                         math_node('GREATER_THAN', frame, math_node('SUBTRACT', arc_attr('arc_off'), 0.5)))
    behind = math_node('MULTIPLY', math_node('LESS_THAN', new_z, 0.1), math_node('SUBTRACT', 1.0, fixed))
    adel = N.new('GeometryNodeDeleteGeometry')
    adel.domain = 'POINT'
    L.new(src.outputs['Geometry'], adel.inputs['Geometry'])
    L.new(math_node('MAXIMUM', off_time, behind), adel.inputs['Selection'])
    # l'arc se tord d'une image à l'autre
    jit = N.new('ShaderNodeTexNoise')
    jit.noise_dimensions = '4D'
    L.new(pos.outputs['Position'], jit.inputs['Vector'])
    L.new(math_node('ADD', math_node('MULTIPLY', frame, 3.7), 31.0 * SEED), jit.inputs['W'])
    jit.inputs['Scale'].default_value = 3.0
    jit.inputs['Detail'].default_value = 3.0
    jc = N.new('ShaderNodeVectorMath')
    jc.operation = 'SUBTRACT'
    L.new(jit.outputs['Color'], jc.inputs[0])
    jc.inputs[1].default_value = (0.5, 0.5, 0.5)
    jitter = vmath('SCALE', jc.outputs[0], 0.22)
    an = named('arc_n')
    lifted = vmath('SCALE', an, arc_attr('arc_lift'))
    on_plume = place(vmath('ADD', vmath('ADD', comb.outputs[0], vmath('SCALE', an, disp)),
                           vmath('ADD', lifted, jitter)))
    on_ring = vmath('ADD', vmath('ADD', pos.outputs['Position'], lifted), jitter)
    amix = N.new('ShaderNodeMix')
    amix.data_type = 'VECTOR'
    L.new(fixed, amix.inputs[0])
    vec_in = [k for k in amix.inputs if k.type == 'VECTOR' and k.name in 'AB']
    L.new(on_plume, vec_in[0])
    L.new(on_ring, vec_in[1])
    asp = N.new('GeometryNodeSetPosition')
    L.new(adel.outputs['Geometry'], asp.inputs['Geometry'])
    L.new(next(k for k in amix.outputs if k.type == 'VECTOR'), asp.inputs['Position'])
    m2c = N.new('GeometryNodeMeshToCurve')
    L.new(asp.outputs['Geometry'], m2c.inputs['Mesh'])
    # cœur fin et blanc, entouré d'un halo transparent
    for mat, radius, sides in ((arc_materials[0], ARC_WIDTH, 6), (arc_materials[1], ARC_WIDTH * 11, 12)):
        circ = N.new('GeometryNodeCurvePrimitiveCircle')
        circ.inputs['Resolution'].default_value = sides
        circ.inputs['Radius'].default_value = radius
        c2m = N.new('GeometryNodeCurveToMesh')
        L.new(m2c.outputs['Curve'], c2m.inputs['Curve'])
        L.new(circ.outputs['Curve'], c2m.inputs['Profile Curve'])
        L.new(arc_attr('arc_w'), c2m.inputs['Scale'])
        amat = N.new('GeometryNodeSetMaterial')
        amat.inputs['Material'].default_value = mat
        L.new(c2m.outputs['Mesh'], amat.inputs['Geometry'])
        L.new(amat.outputs['Geometry'], join.inputs[0])

    L.new(join.outputs['Geometry'], go.inputs['Geometry'])
    return ng, {k.name: k.identifier for k in (s_ext, s_spr, s_swa, s_col, s_bea)}
