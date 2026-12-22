"""Render the sculpted crew on a wet steel deck at sunset. python scene.py OUT <view>-<who> [--w --h --samples]
view: body, face, side, back, low or trio. who: hero, bean, nug, or trio for all three."""
import argparse, math, os, sys
import numpy as np
import bpy
from mathutils import Vector as V

TOOLS = os.path.dirname(os.path.abspath(sys.argv[0]))        # this folder
WORK = os.environ.get("SCULPT", "/tmp/crew-sculpt")          # where hero.py and the others leave their sculpts


def srgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c) + (1,)


class Nodes:
    def __init__(s, mat):
        mat.use_nodes = True; s.t = mat.node_tree; s.b = s.t.nodes["Principled BSDF"]; s.mat = mat
        s.pos = s.n("ShaderNodeNewGeometry").outputs["Position"]
    def n(s, kind, **kw):
        x = s.t.nodes.new(kind)
        for k, v in kw.items(): setattr(x, k, v)
        return x
    def put(s, sock, v):
        if hasattr(v, "links") or isinstance(v, bpy.types.NodeSocket): s.t.links.new(v, sock)
        else: sock.default_value = v
    def m(s, op, a, b=0.0, c=None):
        x = s.n("ShaderNodeMath", operation=op); s.put(x.inputs[0], a); s.put(x.inputs[1], b)
        if c is not None: s.put(x.inputs[2], c)
        return x.outputs[0]
    def scale(s, v):
        x = s.n("ShaderNodeVectorMath", operation="MULTIPLY"); s.put(x.inputs[0], s.pos); x.inputs[1].default_value = v
        return x.outputs[0]
    def noise(s, scale, detail=3, vec=None, rough=.5, warp=0.0):
        x = s.n("ShaderNodeTexNoise"); s.put(x.inputs["Vector"], vec or s.pos); x.inputs["Scale"].default_value = scale; x.inputs["Detail"].default_value = detail
        x.inputs["Roughness"].default_value = rough; x.inputs["Distortion"].default_value = warp
        return x.outputs[0]
    def ramp(s, v, lo, hi, a=0.0, b=1.0):
        x = s.n("ShaderNodeMapRange"); s.put(x.inputs[0], v)
        for i, k in enumerate((lo, hi, a, b)): x.inputs[i + 1].default_value = k
        x.interpolation_type = "SMOOTHSTEP"
        return x.outputs[0]
    def mix(s, a, b, t, kind="MIX"):
        x = s.n("ShaderNodeMix", data_type="RGBA", blend_type=kind); s.put(x.inputs[0], t); s.put(x.inputs[6], a); s.put(x.inputs[7], b)
        return x.outputs[2]
    def attr(s, name="t"): return s.n("ShaderNodeAttribute", attribute_name=name).outputs["Fac"]
    def bump(s, h, dist, strength=1.0, normal=None):
        x = s.n("ShaderNodeBump"); s.put(x.inputs["Height"], h); x.inputs["Distance"].default_value = dist; x.inputs["Strength"].default_value = strength
        if normal: s.put(x.inputs["Normal"], normal)
        return x.outputs[0]


exec(open(os.path.join(TOOLS, "look.py")).read())
HEAD = ("neck", "beanie", "beaniecuff", "pom", "cap", "goggles", "gogglestrap", "fish", "fins", "fisheye", "gold", "skin", "nose", "eye1", "eye2", "mouthin", "teeth", "tongue", "beard", "tache", "brows")


def figure(st, x):
    hold = bpy.data.objects.new(st, None); bpy.context.collection.objects.link(hold)
    for part, (v, f, kind, extra) in np.load(f"{WORK}/{st}.npy", allow_pickle=True)[0].items():
        me = bpy.data.meshes.new(part); me.from_pydata(v.tolist() if len(f) and not isinstance(f, np.ndarray) else v, [], f if isinstance(f, list) else f.tolist())
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        for k, q in extra.items(): me.attributes.new(k, "FLOAT", "POINT").data.foreach_set("value", np.asarray(q, np.float32))
        me.materials.append(hero_surface(kind, part, st))
        o = bpy.data.objects.new(f"{st} {part}", me); bpy.context.collection.objects.link(o); o.parent = hold
    return hold


def solid(name, colour, rough=.5, metal=0.0, wear=0.0, wet=0.0):
    mat = bpy.data.materials.new(name); N = Nodes(mat); b = N.b.inputs; c = srgb(colour)
    big, fine = N.noise(3.1, 8, None, .65), N.noise(23, 6, N.scale((1, 1, .16)), .7)
    c = N.mix(c, N.mix(c, (0, 0, 0, 1), .5), N.ramp(big, .42, .66))
    if wear:
        c = N.mix(c, srgb("5a3a22"), N.m("MULTIPLY", N.ramp(fine, .56, .70), wear)); c = N.mix(c, srgb("c8bfae"), N.m("MULTIPLY", N.ramp(N.noise(19, 6, N.scale((1, 1, .2)), .72), .56, .68), wear * .7))
    N.put(b["Base Color"], c); b["Metallic"].default_value = metal
    N.put(b["Roughness"], N.ramp(big, .40, .60, rough * (1 - wet), rough))
    N.put(b["Normal"], N.bump(fine, .002, .5))
    return mat


def add(name, v, f, mat, smooth=False):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(q) for q in v], [], f); me.materials.append(mat)
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    if smooth: me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    return o


def cuboid(name, c, s, mat, bev=.008):
    bpy.ops.mesh.primitive_cube_add(size=1, location=c); o = bpy.context.object; o.name = name; o.scale = s; bpy.ops.object.transform_apply(location=False, rotation=False)
    o.data.materials.append(mat); m = o.modifiers.new("b", "BEVEL"); m.width = bev; m.segments = 2; return o


def pipe(a, b, r, mat):
    a, b = V(a), V(b); bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=(b - a).length, location=(a + b) / 2, vertices=24)
    o = bpy.context.object; o.rotation_euler = (b - a).to_track_quat("Z", "Y").to_euler(); o.data.materials.append(mat); bpy.ops.object.shade_smooth_by_angle(); return o


def stage():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    w = bpy.data.worlds.new("Sky"); sc.world = w; w.use_nodes = True; t = w.node_tree; bg = t.nodes["Background"]
    # Broken evening cloud over a warm horizon, as in the game.
    crd = t.nodes.new("ShaderNodeTexCoord").outputs["Generated"]; sep = t.nodes.new("ShaderNodeSeparateXYZ"); t.links.new(crd, sep.inputs[0])
    ramp = t.nodes.new("ShaderNodeValToRGB"); t.links.new(sep.outputs[2], ramp.inputs[0]); e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.0, (.95, .56, .26, 1); e[1].position, e[1].color = 1.0, (.10, .16, .27, 1)
    for p, c in ((.07, (.80, .55, .36, 1)), (.22, (.33, .37, .42, 1))): q = e.new(p); q.color = c
    def vm(op, a, b):
        x = t.nodes.new("ShaderNodeVectorMath"); x.operation = op; t.links.new(a, x.inputs[0])
        if isinstance(b, tuple): x.inputs[1].default_value = b
        else: t.links.new(b, x.inputs[1])
        return x.outputs[0]
    zz = t.nodes.new("ShaderNodeMath"); zz.operation = "ADD"; zz.inputs[1].default_value = .10; t.links.new(sep.outputs[2], zz.inputs[0])
    cmb = t.nodes.new("ShaderNodeCombineXYZ"); [t.links.new(zz.outputs[0], cmb.inputs[i]) for i in range(3)]
    flat = vm("MULTIPLY", vm("DIVIDE", crd, cmb.outputs[0]), (1, 1, 0))
    ns = t.nodes.new("ShaderNodeTexNoise"); t.links.new(flat, ns.inputs["Vector"]); ns.inputs["Scale"].default_value = 1.5; ns.inputs["Detail"].default_value = 9; ns.inputs["Roughness"].default_value = .62
    cr = t.nodes.new("ShaderNodeMapRange"); t.links.new(ns.outputs[0], cr.inputs[0]); cr.inputs[1].default_value, cr.inputs[2].default_value = .47, .62
    mx = t.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; t.links.new(cr.outputs[0], mx.inputs[0]); t.links.new(ramp.outputs[0], mx.inputs[6]); mx.inputs[7].default_value = (.86, .66, .56, 1)
    t.links.new(mx.outputs[2], bg.inputs[0]); bg.inputs[1].default_value = .62
    def sun(d, col, power, ang):
        l = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); l.data.energy, l.data.color, l.data.angle = power, col, math.radians(ang)
        l.rotation_euler = (-V(d)).to_track_quat("-Z", "Y").to_euler(); sc.collection.objects.link(l)
    sun((-.75, -.85, .62), (1, .80, .56), 3.4, 2.5); sun((.9, .9, .55), (1, .62, .34), 2.2, 4)
    # Sea
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, -1.25)); sea = bpy.context.object
    m = sea.modifiers.new("Ocean", "OCEAN"); m.geometry_mode = "GENERATE"; m.repeat_x = m.repeat_y = 5; m.resolution = 14; m.spatial_size = 60; m.wave_scale = 1.1; m.choppiness = 1.1; m.wind_velocity = 9; m.time = 3
    sea.location = (-100, -20, -1.6)
    sm = bpy.data.materials.new("Sea"); sm.use_nodes = True; b = sm.node_tree.nodes["Principled BSDF"].inputs
    b["Base Color"].default_value = srgb("0c2429"); b["Roughness"].default_value = .10; sea.data.materials.append(sm)
    # Deck plates with raised treads, wet in patches
    deck = solid("Deck", "3a4042", .55, .35, .5, .75); N = Nodes(deck); g = 34
    old = N.b.inputs["Normal"].links[0].from_socket
    def tread(sx):
        v = N.n("ShaderNodeVectorMath", operation="MULTIPLY"); rot = N.n("ShaderNodeVectorRotate", rotation_type="Z_AXIS"); N.put(rot.inputs["Vector"], N.pos); rot.inputs["Angle"].default_value = math.radians(45 * sx)
        s = N.n("ShaderNodeSeparateXYZ"); N.put(s.inputs[0], rot.outputs[0])
        cell = lambda q, off: N.m("SUBTRACT", N.m("FRACT", N.m("ADD", N.m("MULTIPLY", q, 14), off)), .5)
        a, b2 = cell(s.outputs[0], .25 if sx < 0 else .75), cell(s.outputs[1], .25)
        r = N.m("ADD", N.m("POWER", N.m("ABSOLUTE", N.m("DIVIDE", a, .40)), 2), N.m("POWER", N.m("ABSOLUTE", N.m("DIVIDE", b2, .11)), 2))
        return N.ramp(r, 1.1, .5)
    N.put(N.b.inputs["Normal"], N.bump(N.m("MAXIMUM", tread(1), tread(-1)), .0035, 1, old))
    for i in range(-3, 4):
        for j in range(3): cuboid("Plate", (i * 1.5 + .4, -2.9 + j * 1.5 + .55, -.02), (1.488, 1.488, .04), deck, .004)
    wall, rail, orange = solid("Wall", "8b877a", .6, 0, .9), solid("Rail", "a89a80", .42, .5, .5), solid("Buoy", "c23a22", .45, 0, .3)
    cuboid("Bulwark", (0, 1.42, .33), (12, .05, .66), wall); cuboid("Cap", (0, 1.41, .67), (12, .13, .035), rail)
    for x in np.arange(-5, 5.1, 1.0): cuboid("Rib", (x + .3, 1.37, .33), (.045, .07, .64), wall)
    for x in np.arange(-5, 5.1, 1.5): pipe((x + .1, 1.41, .68), (x + .1, 1.41, 1.06), .020, rail)
    pipe((-6, 1.41, 1.06), (6, 1.41, 1.06), .026, rail)
    bpy.ops.mesh.primitive_torus_add(location=(2.02, 1.30, .93), rotation=(math.pi / 2, 0, 0), major_radius=.27, minor_radius=.062, major_segments=64); bpy.context.object.data.materials.append(orange); bpy.ops.object.shade_smooth()
    chest = solid("Chest", "2f4d47", .45, 0, .6); cuboid("Ice chest", (-2.35, .92, .30), (.86, .62, .60), chest, .02); cuboid("Lid", (-2.35, .92, .625), (.90, .66, .055), solid("Lid", "c98f2c", .45, 0, .5), .015)
    return sc


def main():
    p = argparse.ArgumentParser(); p.add_argument("out"); p.add_argument("shot"); p.add_argument("--w", type=int, default=640); p.add_argument("--h", type=int, default=640); p.add_argument("--samples", type=int, default=24)
    a = p.parse_args(); kind, _, st = a.shot.partition("-"); sc = stage()
    if st == "trio":                                     # all three, spread along the rail
        for k, x_ in (("bean", -1.02), ("hero", 0), ("nug", 1.10)): figure(k, 0).location.x = x_
    else: figure(st, 0)
    fz = {"bean": .33, "nug": -.425}.get(st, 0)          # how much higher or lower this face is than the first one's
    if kind == "trio": at, to, lens = (0, -7.2, 1.30), (.02, 0, .98), 72
    elif kind == "body": at, to, lens = (0, -4.6, 1.25), (.03, 0, {"bean": 1.08, "nug": .66}.get(st, .83)), {"bean": 60, "nug": 78}.get(st, 72)
    elif kind == "side": at, to, lens = (-3.9, -2.2, 1.25), (0, 0, .83), 72
    elif kind == "back": at, to, lens = (1.2, 1.35, 1.35), (0, 0, .9), 20
    elif kind == "low": at, to, lens = (.5, -2.2, .75), (.0, 0, .42), 50
    else: at, to, lens = (-.42, -1.75, 1.46 + fz), (0, -.05, 1.385 + fz), 62
    c = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera")); c.data.lens = lens; c.location = at; c.rotation_euler = (V(to) - V(at)).to_track_quat("-Z", "Y").to_euler(); sc.collection.objects.link(c); sc.camera = c
    c.data.dof.use_dof = kind == "face"; c.data.dof.focus_distance = (V(at) - V((0, -.2, 1.4))).length; c.data.dof.aperture_fstop = 5.6
    sc.render.engine = "CYCLES"; sc.cycles.samples = a.samples; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 5
    sc.render.resolution_x, sc.render.resolution_y = a.w, a.h; sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = .25
    sc.render.filepath = a.out; bpy.ops.render.render(write_still=True)


main()
