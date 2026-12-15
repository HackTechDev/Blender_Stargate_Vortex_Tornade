"""Incruste le kawoosh dans une vidéo filmée, avec la caméra reconstruite par le suivi.

Usage : blender -b --python-exit-code 1 --python incrustation.py [-- PREMIÈRE_IMAGE_VIDÉO]

Lit renders/suivi/camera.json (caméra dans le repère de la Porte) et renders/suivi/images/,
écrit incrustation.blend, à rendre comme kawoosh.blend.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SUIVI = os.path.join(HERE, 'renders', 'suivi')
LEAD_SECONDS = 1.5              # maquette seule, avant la formation de l'horizon
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
FIRST = int(args[0]) if args else 180   # image de la vidéo où commence l'incrustation

track = json.load(open(os.path.join(SUIVI, 'camera.json')))
os.environ['KAWOOSH_FPS'] = str(track['fps'])
os.environ['KAWOOSH_T_FORM'] = str(round(LEAD_SECONDS * track['fps']))
sys.path[:0] = [HERE, os.path.join(HERE, 'suivi')]

import bpy  # noqa: E402
from mathutils import Matrix, Quaternion, Vector  # noqa: E402
from eclairage import build_lighting  # noqa: E402
from vortex import params as P  # noqa: E402
from vortex.compositor import add_bloom  # noqa: E402
from vortex.scene import build_scene, set_engine  # noqa: E402
from vortex.timing import flash_at  # noqa: E402

# relevés sur la maquette, dans le repère de la Porte (rayon intérieur = 3, avant = -y)
RING_HALF_DEPTH = 0.26
GATE_OFFSET = (0.07, 0.0, -0.09)     # recalage fin du centre de la Porte, relevé sur les images
HOLE_R = 3.05                       # rayon du trou de l'anneau ; l'horizon déborde un peu derrière
HORIZON_SCALE = 1.05
RAMP = [(-0.75, -0.35, -2.76), (0.75, -0.4, -2.76), (1.5, -3.7, -4.85), (-1.5, -3.7, -4.85)]


# contour de la table, relevé sur les images (x, y)
TABLE = [(-22, -8.0), (7.15, -10.08), (8.3, 6.0), (8.4, 9.0), (-22, 9.2)]
LIGHT_GAIN = 1.0                    # force de la lumière du kawoosh sur le décor (0 = aucune)
ROOM_FLASH = 0.10                   # éclaircissement de toute la pièce, au plus fort du flash


def table_z(y):
    return -5.25 - 0.062 * y


def holdout(name, verts, faces):
    """Cache invisible : masque le rendu et laisse voir la vidéo."""
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.is_holdout = True
    return ob


def build_holdouts():
    import math
    n = 96
    verts, faces = [], []
    for i in range(n):
        a = 2 * math.pi * i / n
        for r, y in ((HOLE_R, -1), (3.95, -1), (3.95, 1), (HOLE_R, 1)):
            verts.append((r * math.cos(a), y * RING_HALF_DEPTH, r * math.sin(a)))
        for k in range(4):
            j = (i + 1) % n
            faces.append((4 * i + k, 4 * i + (k + 1) % 4, 4 * j + (k + 1) % 4, 4 * j + k))
    holdout("CacheAnneau", verts, faces)
    feet = [(x, y, table_z(y)) for x, y, _ in RAMP]
    holdout("CacheRampe", RAMP + feet, [(0, 1, 2, 3), (0, 3, 7, 4), (1, 2, 6, 5), (0, 1, 5, 4)])
    holdout("CacheTable", [(x, y, table_z(y)) for x, y in TABLE], [tuple(range(len(TABLE)))])


def set_camera(scn):
    cam = scn.camera
    cam.animation_data_clear()
    cam.data.animation_data_clear()
    cam.data.sensor_width = 36.0
    cam.data.lens = track['focale_mm']
    cam.data.clip_end = 500
    prev = Quaternion()
    for f in range(P.FRAME_START, P.FRAME_END + 1):
        m = Matrix(track['cameras'][min(FIRST + f - P.FRAME_START, len(track['cameras'])) - 1])
        q = m.to_quaternion()
        q.make_compatible(prev)
        cam.location, cam.rotation_quaternion = m.to_translation() - Vector(GATE_OFFSET), q
        prev = q
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_quaternion", frame=f)


def build_compositor(scn):
    """Vidéo + rendu : le rendu passe par AgX, la vidéo garde exactement ses couleurs."""
    ng = bpy.data.node_groups.new("Incrustation", 'CompositorNodeTree')
    ng.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
    N, L = ng.nodes, ng.links
    rl = N.new('CompositorNodeRLayers')
    rl.layer = 'Kawoosh'
    glow = add_bloom(ng, rl.outputs['Image'])
    opaque = N.new('CompositorNodeSetAlpha')            # garde la lueur, qui déborde de l'alpha
    opaque.inputs['Type'].default_value = 'Replace Alpha'
    opaque.inputs['Alpha'].default_value = 1.0
    L.new(glow, opaque.inputs['Image'])
    disp = N.new('CompositorNodeConvertToDisplay')
    disp.view_settings.view_transform = 'AgX'
    disp.view_settings.look = 'AgX - Medium High Contrast'
    L.new(opaque.outputs[0], disp.inputs['Image'])
    lin = N.new('CompositorNodeConvertColorSpace')
    lin.from_color_space, lin.to_color_space = 'sRGB', 'Linear Rec.709'
    L.new(disp.outputs[0], lin.inputs['Image'])

    img = bpy.data.images.load(os.path.join(SUIVI, 'images', 'v_0001.jpg'))
    img.source = 'SEQUENCE'
    plate = N.new('CompositorNodeImage')
    plate.image = img
    plate.frame_duration = len(track['cameras'])
    plate.frame_start = P.FRAME_START
    plate.frame_offset = FIRST - 1
    plate.use_auto_refresh = True
    scale = N.new('CompositorNodeScale')
    scale.inputs['Type'].default_value = 'Render Size'
    L.new(plate.outputs['Image'], scale.inputs['Image'])

    def vmath(op, a, b):
        n = N.new('ShaderNodeVectorMath')
        n.operation = op
        L.new(a, n.inputs[0])
        L.new(b, n.inputs['Scale' if op == 'SCALE' else 1])
        return n.outputs[0]

    inv = N.new('ShaderNodeMath')
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.0
    L.new(rl.outputs['Alpha'], inv.inputs[1])
    # décor filmé : assombri par l'ombre, puis éclairé par le kawoosh selon sa propre couleur
    def value(v):
        n = N.new('ShaderNodeValue')
        n.outputs[0].default_value = v
        return n.outputs[0]

    relight = N.new('CompositorNodeRLayers')
    relight.layer = 'Eclairage'
    lit = N.new('ShaderNodeMath')
    lit.operation = 'SUBTRACT'
    lit.inputs[0].default_value = 1.0
    L.new(relight.outputs['Ombre'], lit.inputs[1])
    room = value(1.0)
    for f in range(P.FRAME_START, P.FRAME_END + 1):
        room.default_value = 1 + ROOM_FLASH * (flash_at(f) - 1) / 5
        room.keyframe_insert("default_value", frame=f)
    grey = N.new('ShaderNodeCombineXYZ')
    for c in 'XYZ':
        L.new(lit.outputs[0], grey.inputs[c])
    light = vmath('ADD', grey.outputs[0], vmath('SCALE', relight.outputs['Image'], value(LIGHT_GAIN)))
    set_ = vmath('SCALE', vmath('MULTIPLY', scale.outputs[0], light), room)
    out = vmath('ADD', vmath('SCALE', set_, inv.outputs[0]), lin.outputs[0])
    go = N.new('NodeGroupOutput')
    L.new(out, go.inputs[0])
    scn.compositing_node_group = ng
    scn.render.use_compositing = True
    scn.view_settings.look = 'None'
    scn.view_settings.view_transform = 'Standard'


scn = build_scene()
set_engine(scn, False)
bpy.data.objects.remove(bpy.data.objects['Ring'])
bpy.data.objects['EventHorizon'].scale = (HORIZON_SCALE,) * 3
build_holdouts()
set_camera(scn)
build_lighting(scn, [bpy.data.objects[n] for n in ('CacheTable', 'CacheRampe', 'CacheAnneau')])
scn.render.film_transparent = True
build_compositor(scn)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'incrustation.blend'))
print(f"INCRUSTATION images {P.FRAME_START}-{P.FRAME_END} à {P.FPS} i/s, vidéo à partir de l'image {FIRST}")
