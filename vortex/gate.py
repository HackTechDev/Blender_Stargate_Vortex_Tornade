"""La Porte : anneau et horizon des événements."""
import bpy
import math
from .params import CALM_RIPPLE, GATE_PUSH, RING_MAJOR, RING_MINOR, R_INNER, SEED
from .timing import MEMBRANE_MODES
from .utils import bsdf_in, new_mat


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


def bessel_j0(x):
    """Fonction de Bessel J0 (série entière, précise pour x < 15) : profil d'une membrane tendue."""
    total = term = 1.0
    for k in range(1, 40):
        term *= -(x / 2) ** 2 / k ** 2
        total += term
    return total


def build_membrane(rings=64, segments=128):
    """Disque déformable, fixé à l'anneau par son bord.
    Renvoie (objet, clés de forme) : une clé par mode, dont la valeur est l'amplitude en mètres."""
    radius = R_INNER + 0.02
    verts, faces = [(0.0, 0.0, 0.0)], []
    for i in range(1, rings + 1):
        for j in range(segments):
            a = 2 * math.pi * j / segments
            verts.append((radius * i / rings * math.cos(a), radius * i / rings * math.sin(a), 0.0))
    for j in range(segments):
        k = (j + 1) % segments
        faces.append((0, 1 + j, 1 + k))
        for i in range(rings - 1):
            a, b = 1 + i * segments, 1 + (i + 1) * segments
            faces.append((a + j, b + j, b + k, a + k))
    mesh = bpy.data.meshes.new("EventHorizon")
    mesh.from_pydata(verts, [], faces)
    mesh.polygons.foreach_set('use_smooth', [True] * len(faces))
    mesh.update()
    disc = bpy.data.objects.new("EventHorizon", mesh)
    bpy.context.collection.objects.link(disc)

    disc.shape_key_add(name="Plat")
    keys = []
    for n, (zero, _) in enumerate(MEMBRANE_MODES):
        key = disc.shape_key_add(name="Mode%d" % (n + 1))
        key.slider_min, key.slider_max = -10.0, 10.0
        for i in range(rings + 1):
            z = bessel_j0(zero * i / rings)
            for v in ((0,) if i == 0 else range(1 + (i - 1) * segments, 1 + i * segments)):
                key.data[v].co.z = z
        key.value = 0.0
        keys.append(key)
    return disc, keys


def build_horizon():
    """Horizon des événements : membrane d'eau lumineuse en tourbillon.
    Pilotes animés (nœuds Valeur) : 'open' (formation depuis le bord), 'flash', 'swirl' (angle) ;
    'modes' : clés de forme de la membrane (voir membrane_at)."""
    disc, modes = build_membrane()
    disc.rotation_euler = (math.radians(90), 0, 0)      # z local > 0 : vers l'avant de la Porte
    m, n, l = new_mat("HorizonMat")
    b = n['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.15, 0.35, 0.75, 1)
    b.inputs['Roughness'].default_value = 0.05
    # pas de reflets : creusée, la membrane renverrait l'image carrée du projecteur
    bsdf_in(b, 'Specular IOR Level', 'Specular').default_value = 0.0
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
    waves = [(val('wave%d_r' % i, 0.0), val('wave%d_a' % i, 0.0)) for i in range(2)]
    v_calm = val('calm', 0.0)
    v_time = val('time', 0.0)
    v_time.outputs[0].driver_add('default_value').driver.expression = 'frame/24'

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
    angle = mth('MULTIPLY', angle, mth('SUBTRACT', 1.0, mth('MULTIPLY', v_calm.outputs[0], 0.8)))
    rot = n.new('ShaderNodeVectorRotate')
    rot.rotation_type = 'Z_AXIS'
    l.new(flat.outputs[0], rot.inputs['Vector'])     # sans z : le motif suit la membrane déformée
    l.new(angle, rot.inputs['Angle'])

    tex = n.new('ShaderNodeTexNoise')
    tex.noise_dimensions = '4D'
    tex.inputs['Scale'].default_value = 1.4
    tex.inputs['Detail'].default_value = 4
    drv = tex.inputs['W'].driver_add('default_value').driver
    drv.expression = 'frame/24*0.6 + %g' % (13.1 * SEED)
    l.new(rot.outputs['Vector'], tex.inputs['Vector'])

    ramp = n.new('ShaderNodeMapRange')
    l.new(tex.outputs['Fac'], ramp.inputs['Value'])
    ramp.inputs['From Min'].default_value = 0.35
    ramp.inputs['From Max'].default_value = 0.7
    ramp.inputs['To Min'].default_value = 0.6
    ramp.inputs['To Max'].default_value = 3.0
    # ondes concentriques : crête lumineuse qui file du centre vers le bord
    rm = mth('MULTIPLY', r, R_INNER)
    height, crest = 0.0, 0.0
    for v_r, v_a in waves:
        d = mth('SUBTRACT', rm, v_r.outputs[0])
        env = mth('MULTIPLY', mth('EXPONENT', mth('MULTIPLY', mth('MULTIPLY', d, d), -1 / 0.5 ** 2)), v_a.outputs[0])
        ripple = mth('MULTIPLY', mth('SINE', mth('MULTIPLY', d, 2 * math.pi / 0.55)), env)
        height = mth('ADD', height, ripple)
        crest = mth('ADD', crest, mth('MAXIMUM', ripple, 0.0))
    # eau calme : vaguelettes concentriques lentes, irrégulières, qui partent du centre
    calm_ph = mth('SUBTRACT', mth('MULTIPLY', rm, 2 * math.pi / 0.7), mth('MULTIPLY', v_time.outputs[0], 2 * math.pi * 0.6))
    calm_w = mth('MULTIPLY', mth('SINE', mth('ADD', calm_ph, mth('MULTIPLY', tex.outputs['Fac'], 4.0))),
                 mth('MULTIPLY', v_calm.outputs[0], 0.35 * CALM_RIPPLE))
    height = mth('ADD', height, calm_w)
    crest = mth('ADD', crest, mth('MULTIPLY', mth('MAXIMUM', calm_w, 0.0), 0.6))
    # l'horizon sature au blanc : l'onde doit assombrir ses creux pour se voir
    glow = mth('MULTIPLY', ramp.outputs['Result'],
               mth('MAXIMUM', mth('ADD', 1.0, mth('ADD', mth('MULTIPLY', height, 1.7),
                                                     mth('MULTIPLY', crest, 0.6))), 0.05))
    # relief de la membrane : creux plus sombres, bosses plus claires (sans effet à plat)
    # réglé sur GATE_PUSH : le dégradé couvre toute la profondeur du creux
    shade = 0.75 / max(GATE_PUSH, 0.9)
    relief = mth('MINIMUM', mth('MAXIMUM', mth('ADD', 1.0, mth('MULTIPLY', sxyz.outputs['Z'], shade)), 0.2), 1.6)
    glow = mth('MULTIPLY', glow, relief)
    l.new(mth('MULTIPLY', glow, v_flash.outputs[0]), bsdf_in(b, 'Emission Strength'))
    bump = n.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.6
    l.new(mth('ADD', tex.outputs['Fac'], mth('MULTIPLY', height, 0.5)), bump.inputs['Height'])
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
    return {'open': v_open, 'flash': v_flash, 'swirl': v_swirl, 'waves': waves, 'calm': v_calm,
            'modes': modes}
