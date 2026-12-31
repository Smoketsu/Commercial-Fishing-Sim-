#!/usr/bin/env python3
"""Draws the extra fish with Blender's renderer, to look at them without Unity.

Usage: python3 Tools/Fish/preview.py picture.png Name [Name ...] [--close] [--light] (from the top folder, needs bpy, see Tools/Astra/README.md)
--close: seen from ahead, as in the hand. --light: the simple shapes for schools.
"""
import math
import os
import sys

import bpy
import numpy as np

ROOT = os.getcwd()
ART = "Assets/Minnow/Marine/Art/"


def read(path):
    """Points, normals, places on the skin and triangles of a fish file, see fish.Mesh.save."""
    raw = open(path, "rb").read()
    count, faces = np.frombuffer(raw, "<i4", 2)
    at = 8 + 14 * 12
    rows = np.frombuffer(raw, "<f4", count * 9, at).reshape(count, 9)
    return rows[:, :3], rows[:, 3:6], rows[:, 6:8], np.frombuffer(raw, "<i4", faces * 4, at + count * 36).reshape(faces, 4)[:, :3]


def main():
    """Lays the fish out below each other, or beside each other for a close look, and takes the picture."""
    out, *names = [a for a in sys.argv[1:] if a[0] != "-"]
    close, light = "--close" in sys.argv, "--light" in sys.argv
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    columns = 1 if len(names) < 2 else 2
    rows = math.ceil(len(names) / columns)
    for i, name in enumerate(names):
        points, normals, uv, faces = read(f"{ART}{name}{'Shoal' if light else ''}.bytes")
        shape = bpy.data.meshes.new(name)
        shape.from_pydata(points[:, [0, 2, 1]] * [1, -1, 1] - [.5, 0, 0], [], faces.tolist())     # x along the fish, z up, its right side toward -y.
        layer = shape.uv_layers.new()
        layer.data.foreach_set("uv", uv[faces.ravel()].ravel())
        shape.polygons.foreach_set("use_smooth", [True] * len(faces))
        shape.normals_split_custom_set_from_vertices((normals[:, [0, 2, 1]] * [1, -1, 1]).tolist())
        paint = bpy.data.materials.new(name)
        paint.use_nodes = True
        tree = paint.node_tree
        skin = tree.nodes["Principled BSDF"]
        colour, bump, turn = (tree.nodes.new(k) for k in ("ShaderNodeTexImage", "ShaderNodeTexImage", "ShaderNodeNormalMap"))
        colour.image = bpy.data.images.load(f"{ROOT}/{ART}{name}.png")
        bump.image = bpy.data.images.load(f"{ROOT}/{ART}{name}-Normal.png")
        bump.image.colorspace_settings.name = "Non-Color"
        tree.links.new(colour.outputs[0], skin.inputs["Base Color"])
        tree.links.new(bump.outputs[0], turn.inputs[1])
        tree.links.new(turn.outputs[0], skin.inputs["Normal"])
        skin.inputs["Roughness"].default_value = .4
        shape.materials.append(paint)
        body = bpy.data.objects.new(name, shape)
        body.location = (1.06 * (i % columns), 0, -.48 * (i // columns) - .04)     # Fins on the back are higher than those below.
        if close:
            body.rotation_euler = (math.radians(12), 0, math.radians(-38))
        scene.collection.objects.link(body)
    lens = bpy.data.cameras.new("Lens")
    lens.type = "ORTHO"
    wide, tall = 1.06 * columns, .48 * rows
    lens.ortho_scale = max(wide, tall)
    eye = bpy.data.objects.new("Lens", lens)
    eye.location, eye.rotation_euler = (1.06 * (columns - 1) / 2, -4, -.48 * (rows - 1) / 2), (math.pi / 2, 0, 0)
    scene.collection.objects.link(eye)
    scene.camera = eye
    world = scene.world = bpy.data.worlds.new("Sky")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (.72, .78, .84, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = .7
    sun = bpy.data.lights.new("Sun", "SUN")
    sun.energy, sun.angle = 2.6, .3
    lamp = bpy.data.objects.new("Sun", sun)
    lamp.rotation_euler = (math.radians(42), 0, math.radians(-25))
    scene.collection.objects.link(lamp)
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = False
    scene.render.resolution_x, scene.render.resolution_y = (int(900 * columns), int(900 * columns * tall / wide))
    scene.view_settings.view_transform = "Standard"
    scene.render.filepath = out
    bpy.ops.render.render(write_still=True)


main()
