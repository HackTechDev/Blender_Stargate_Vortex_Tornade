"""Compositeur : lueur (bloom) sur les zones très lumineuses."""
import bpy
from .params import BLOOM_SIZE, BLOOM_STRENGTH, BLOOM_THRESHOLD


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


def build_compositor(scn):
    """Compositeur : image rendue + lueur sur les zones très lumineuses (arcs, flash, horizon)."""
    if BLOOM_STRENGTH <= 0:
        return
    ng = bpy.data.node_groups.new("Compositing", 'CompositorNodeTree')
    ng.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
    rl = ng.nodes.new('CompositorNodeRLayers')
    out = ng.nodes.new('NodeGroupOutput')
    ng.links.new(add_bloom(ng, rl.outputs['Image']), out.inputs[0])
    scn.compositing_node_group = ng
    scn.render.use_compositing = True
