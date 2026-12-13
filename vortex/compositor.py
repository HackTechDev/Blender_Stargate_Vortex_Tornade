"""Compositeur : lueur (bloom) sur les zones très lumineuses, puis étalonnage (teinte, vignettage, grain)."""
import bpy
from .params import BLOOM_SIZE, BLOOM_STRENGTH, BLOOM_THRESHOLD, GRADE_BLUE, GRAIN, VIGNETTE


def add_bloom(ng, image):
    """Ajoute la lueur (Glare en mode Bloom) derrière la prise 'image' ; renvoie l'image finale."""
    g = ng.nodes.new('CompositorNodeGlare')
    ng.links.new(image, g.inputs['Image'])
    g.inputs['Type'].default_value = 'Bloom'
    g.inputs['Quality'].default_value = 'High'
    g.inputs['Threshold'].default_value = BLOOM_THRESHOLD
    g.inputs['Smoothness'].default_value = 0.5      # entrée progressive : pas de lueur qui « clignote »
    g.inputs['Strength'].default_value = BLOOM_STRENGTH
    g.inputs['Size'].default_value = BLOOM_SIZE
    return g.outputs['Image']


def add_grade(ng, image):
    """Étalonnage « film » derrière la prise 'image' : dominante bleue dans les ombres, vignettage,
    grain qui change à chaque image. Renvoie l'image finale."""
    N, L = ng.nodes, ng.links

    def math(op, a, b=None):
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

    def vmath(op, a, b):
        n = N.new('ShaderNodeVectorMath')
        n.operation = op
        L.new(a, n.inputs[0])
        if op == 'SCALE':
            L.new(b, n.inputs['Scale'])
        else:
            L.new(b, n.inputs[1])
        return n.outputs[0]

    out = image
    if GRADE_BLUE > 0:
        # tons moyens et ombres légèrement bleutés, hautes lumières à peine réchauffées
        # (le « Lift » relèverait les noirs : tout le fond virerait au bleu)
        cb = N.new('CompositorNodeColorBalance')
        cb.inputs['Type'].default_value = 'Lift/Gamma/Gain'
        k = GRADE_BLUE
        cb.inputs['Color Gamma'].default_value = (1 - 0.04 * k, 1 - 0.01 * k, 1 + 0.05 * k, 1)
        cb.inputs['Color Gain'].default_value = (1 + 0.02 * k, 1, 1 - 0.02 * k, 1)
        L.new(out, cb.inputs['Image'])
        out = cb.outputs['Image']

    coords = N.new('CompositorNodeImageCoordinates')
    L.new(image, coords.inputs['Image'])
    if VIGNETTE > 0:
        # distance au centre, corrigée du format de l'image : 0 au centre, ~1 dans les coins
        uv = N.new('ShaderNodeSeparateXYZ')
        L.new(coords.outputs['Uniform'], uv.inputs[0])
        d = math('SQRT', math('ADD', math('MULTIPLY', uv.outputs['X'], uv.outputs['X']),
                                     math('MULTIPLY', uv.outputs['Y'], uv.outputs['Y'])))
        edge = N.new('ShaderNodeMapRange')
        edge.interpolation_type = 'SMOOTHSTEP'
        L.new(d, edge.inputs['Value'])
        edge.inputs['From Min'].default_value = 0.35
        edge.inputs['From Max'].default_value = 1.15
        gain = math('SUBTRACT', 1.0, math('MULTIPLY', edge.outputs['Result'], VIGNETTE))
        out = vmath('SCALE', out, gain)

    if GRAIN > 0:
        # bruit blanc par pixel, renouvelé à chaque image ; plus visible dans les tons moyens
        t = N.new('CompositorNodeSceneTime')
        wn = N.new('ShaderNodeTexWhiteNoise')
        wn.noise_dimensions = '4D'
        L.new(coords.outputs['Pixel'], wn.inputs['Vector'])
        L.new(t.outputs['Frame'], wn.inputs['W'])
        g = math('MULTIPLY', math('SUBTRACT', wn.outputs['Value'], 0.5), 2 * GRAIN)
        grain = vmath('SCALE', out, g)
        out = vmath('ADD', out, grain)
        add = N.new('ShaderNodeCombineXYZ')
        for c in ('X', 'Y', 'Z'):
            L.new(math('MULTIPLY', g, 0.01), add.inputs[c])
        out = vmath('ADD', out, add.outputs[0])
    return out


def build_compositor(scn):
    """Compositeur : image rendue, lueur sur les zones très lumineuses, puis étalonnage."""
    if BLOOM_STRENGTH <= 0 and GRADE_BLUE <= 0 and VIGNETTE <= 0 and GRAIN <= 0:
        return
    ng = bpy.data.node_groups.new("Compositing", 'CompositorNodeTree')
    ng.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
    rl = ng.nodes.new('CompositorNodeRLayers')
    out = ng.nodes.new('NodeGroupOutput')
    image = rl.outputs['Image']
    if BLOOM_STRENGTH > 0:
        image = add_bloom(ng, image)
    ng.links.new(add_grade(ng, image), out.inputs[0])
    scn.compositing_node_group = ng
    scn.render.use_compositing = True
