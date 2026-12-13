"""Petits utilitaires Blender : remise à zéro, orientation, matériaux."""
import bpy


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    prefs = bpy.context.preferences.edit
    prefs.keyframe_new_interpolation_type = 'LINEAR'


def look_quat(location, target):
    from mathutils import Vector
    return (Vector(target) - Vector(location)).to_track_quat('-Z', 'Y')


def look_at(obj, target):
    obj.rotation_euler = look_quat(obj.location, target).to_euler()


def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, m.node_tree.nodes, m.node_tree.links


def bsdf_in(bsdf, *names):
    for n in names:
        if n in bsdf.inputs:
            return bsdf.inputs[n]
    raise KeyError(names)
