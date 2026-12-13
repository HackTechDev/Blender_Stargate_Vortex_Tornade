"""Matériaux de la tornade, des embruns et de la brume, et nuage résiduel."""
import bpy
import math
from .params import BEAT_GLOW, SEED
from .utils import bsdf_in, new_mat


def plume_material():
    """Écume dense : diffuse et mate, éclairée de l'intérieur, creux bleus / sommets blancs."""
    m, n, l = new_mat("KawooshMat")
    b = n['Principled BSDF']
    b.inputs['Roughness'].default_value = 0.85
    bsdf_in(b, 'Specular IOR Level', 'Specular').default_value = 0.2
    # diffusion interne : adoucit le modelé comme dans un nuage
    bsdf_in(b, 'Subsurface Weight', 'Subsurface').default_value = 0.6
    b.inputs['Subsurface Radius'].default_value = (0.5, 0.75, 1.0)
    b.inputs['Subsurface Scale'].default_value = 0.25

    def attr(name):                         # attributs écrits par Geometry Nodes
        nd = n.new('ShaderNodeAttribute')
        nd.attribute_name = name
        return nd
    rest, crest = attr('rest'), attr('crest')

    fine = n.new('ShaderNodeTexNoise')
    fine.inputs['Scale'].default_value = 5.0
    fine.inputs['Detail'].default_value = 8
    fine.inputs['Roughness'].default_value = 0.65
    l.new(rest.outputs['Vector'], fine.inputs['Vector'])

    # creux / sommets, un peu brouillés par le bruit fin
    h = n.new('ShaderNodeMath')
    h.operation = 'MULTIPLY_ADD'
    l.new(fine.outputs['Fac'], h.inputs[0])
    h.inputs[1].default_value = 0.35
    l.new(crest.outputs['Fac'], h.inputs[2])
    mr = n.new('ShaderNodeMapRange')
    mr.interpolation_type = 'SMOOTHSTEP'
    l.new(h.outputs[0], mr.inputs['Value'])
    mr.inputs['From Min'].default_value = 0.6
    mr.inputs['From Max'].default_value = 1.05

    def ramp(c0, c1):
        cr = n.new('ShaderNodeValToRGB')
        l.new(mr.outputs['Result'], cr.inputs['Fac'])
        cr.color_ramp.elements[0].color = c0
        cr.color_ramp.elements[1].color = c1
        return cr.outputs['Color']
    l.new(ramp((0.46, 0.58, 0.78, 1), (0.93, 0.96, 1.0, 1)), b.inputs['Base Color'])
    l.new(ramp((0.07, 0.13, 0.27, 1), (0.22, 0.31, 0.46, 1)), bsdf_in(b, 'Emission Color', 'Emission'))
    # la matière baigne dans la lumière de l'horizon : lueur qui décroît en s'éloignant
    # de la Porte (plan Y = 0, vortex vers -Y)
    geo = n.new('ShaderNodeNewGeometry')
    sxyz = n.new('ShaderNodeSeparateXYZ')
    l.new(geo.outputs['Position'], sxyz.inputs[0])
    glow = n.new('ShaderNodeMapRange')
    glow.interpolation_type = 'SMOOTHSTEP'
    l.new(sxyz.outputs['Y'], glow.inputs['Value'])
    glow.inputs['From Min'].default_value = -5.0
    glow.inputs['From Max'].default_value = 0.0
    glow.inputs['To Min'].default_value = 0.8
    glow.inputs['To Max'].default_value = 2.6
    # ... et s'illumine au passage de chaque battement
    pulse = n.new('ShaderNodeMath')
    pulse.operation = 'MULTIPLY_ADD'
    l.new(attr('beat').outputs['Fac'], pulse.inputs[0])
    pulse.inputs[1].default_value = BEAT_GLOW
    pulse.inputs[2].default_value = 1.0
    lit = n.new('ShaderNodeMath')
    lit.operation = 'MULTIPLY'
    l.new(glow.outputs['Result'], lit.inputs[0])
    l.new(pulse.outputs[0], lit.inputs[1])
    l.new(lit.outputs[0], bsdf_in(b, 'Emission Strength'))

    bump = n.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.5
    bump.inputs['Distance'].default_value = 0.06
    l.new(fine.outputs['Fac'], bump.inputs['Height'])
    l.new(bump.outputs['Normal'], b.inputs['Normal'])
    return m


def spray_material():
    """Embruns : gouttelettes blanches et mates, légèrement lumineuses."""
    m, n, l = new_mat("SprayMat")
    b = n['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.85, 0.93, 1.0, 1)
    b.inputs['Roughness'].default_value = 0.5
    bsdf_in(b, 'Emission Color', 'Emission').default_value = (0.4, 0.62, 1.0, 1)
    bsdf_in(b, 'Emission Strength').default_value = 0.7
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
    tex.inputs['W'].driver_add('default_value').driver.expression = 'frame/24*0.5 + %g' % (7.7 * SEED)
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
    # face avant (z local > 0) repoussée au-delà du rayon d'atténuation : sinon la brume est coupée net
    for v in haze.data.vertices:
        if v.co.z > 0:
            v.co.z = 3.7
    m, amount = mist_material("HazeMat", 0.25, 0.55, radial=3.6)
    haze.data.materials.append(m)
    return amount
