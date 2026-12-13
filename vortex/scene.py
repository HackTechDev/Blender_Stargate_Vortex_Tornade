"""Assemblage de la scène, animation image par image et réglages du moteur de rendu."""
import bpy
import math
from .params import (
    BEAT_GLOW, BEAT_SPRAY, BEAT_SWELL, FPS, FRAME_END, FRAME_START, MOTION_BLUR, PLUME_LEN, T_SETTLE,
)
from .timing import (
    beat_at, beat_phase_at, calm_at, collapse_at, extend_at, flash_at, haze_at, horizon_open_at,
    membrane_at, mist_at, spray_at, swirl_speed, wave_events, waves_at,
)
from .camera import camera_at, shake_noise
from .utils import look_at, look_quat, new_mat, reset_scene
from .plume import build_plume_gn, build_plume_mesh
from .arcs import arc_materials, build_arc_source
from .arclight import build_arc_lights
from .gate import build_horizon, build_ring
from .materials import build_haze, mist_material, plume_material, spray_material
from .compositor import build_compositor


def build_scene():
    reset_scene()
    scn = bpy.context.scene
    scn.render.fps = FPS
    scn.frame_start, scn.frame_end = FRAME_START, FRAME_END

    build_ring()
    hz = build_horizon()

    plume = build_plume_mesh()
    pmat = plume_material()
    mmat, mist_amount = mist_material("MistMat", 2.2, 0.8, grid='density')
    haze_amount = build_haze()
    ng, ids = build_plume_gn(pmat, spray_material(), mmat, build_arc_source(), arc_materials())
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
    events = wave_events()
    for f in range(FRAME_START, FRAME_END + 1):
        e = extend_at(f) + 0.2 * BEAT_SWELL * beat_at(f, 1.0)      # la pointe avance un peu à chaque battement
        if f > FRAME_START:
            swirl_angle += swirl_speed(f) / FPS
        for name, val in (("Extend", e), ("Spray", spray_at(f) + BEAT_SPRAY * beat_at(f, 0.5)),
                          ("Swirl Angle", swirl_angle), ("Collapse", collapse_at(f)),
                          ("Beat Phase", beat_phase_at(f))):
            sock = getattr(mod.properties.inputs, ids[name])   # API Blender 5.x
            sock.value = val
            sock.keyframe_insert("value", frame=f)
        for node, val in ((hz['open'], horizon_open_at(f)), (hz['flash'], flash_at(f) * (1 + 0.3 * BEAT_GLOW * beat_at(f))),
                          (hz['swirl'], swirl_angle * 1.3),
                          (mist_amount, mist_at(f)), (haze_amount, haze_at(f))):
            node.outputs[0].default_value = val
            node.outputs[0].keyframe_insert("default_value", frame=f)
        hz['calm'].outputs[0].default_value = calm_at(f)
        hz['calm'].outputs[0].keyframe_insert("default_value", frame=f)
        for (v_r, v_a), (front, amp) in zip(hz['waves'], waves_at(f, events)):
            for node, val in ((v_r, front), (v_a, amp)):
                node.outputs[0].default_value = val
                node.outputs[0].keyframe_insert("default_value", frame=f)
        for key, val in zip(hz['modes'], membrane_at(f)):      # relief de l'horizon
            key.value = val
            key.keyframe_insert("value", frame=f)
        inner.location = (0, -PLUME_LEN * 0.45 * max(e, 0.05), 0)
        inner.keyframe_insert("location", frame=f)
        inner.data.energy = (300 + 1500 * min(e, 1.0)) * flash_at(f) * (horizon_open_at(f) > 0)
        inner.data.energy *= 1 + BEAT_GLOW * beat_at(f, 0.45)
        inner.data.keyframe_insert("energy", frame=f)
    plume.hide_render = False

    # sol
    bpy.ops.mesh.primitive_plane_add(size=400, location=(0, -6, -4.3))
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

    # caméra : part de la vue latérale 3/4 de la référence, puis réagit à l'action (camera_at)
    from mathutils import Euler, Quaternion
    bpy.ops.object.camera_add()
    cam = bpy.context.active_object
    cam.rotation_mode = 'QUATERNION'
    prev = Quaternion()
    for f in range(FRAME_START, FRAME_END + 1):
        loc, aim, lens, shake = camera_at(f)
        cam.location = loc
        a = math.radians(shake)
        wobble = Euler((a * shake_noise(f, 0), a * shake_noise(f, 1), 0.6 * a * shake_noise(f, 2)))
        q = look_quat(cam.location, aim) @ wobble.to_quaternion()
        q.make_compatible(prev)
        cam.rotation_quaternion = prev = q
        cam.data.lens = lens
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_quaternion", frame=f)
        cam.data.keyframe_insert("lens", frame=f)
    scn.camera = cam

    scn.render.resolution_x, scn.render.resolution_y = 1920, 1080
    scn.view_settings.view_transform = 'AgX'
    scn.view_settings.look = 'AgX - Medium High Contrast' if hasattr(scn.view_settings, 'look') else 'None'
    build_arc_lights(scn, plume, mod)
    build_compositor(scn)
    # flou de mouvement (Eevee et Cycles) : caméra, écume qui tourne, embruns ; les arcs, dont la
    # forme change à chaque image, ne sont flous que par le mouvement de la caméra
    scn.render.use_motion_blur = MOTION_BLUR > 0
    if MOTION_BLUR > 0:
        scn.render.motion_blur_shutter = MOTION_BLUR
        scn.render.motion_blur_position = 'CENTER'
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
