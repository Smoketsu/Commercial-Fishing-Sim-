"""Take review pictures of a crew member on a stand-in deck.

    python Tools/Crew/look.py OUTPUT-FOLDER [shot ...] [--size 960] [--samples 48]

The deck, rod and fish are stand-ins built here. They are not the game's boat.
"""
import argparse
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Quaternion, Vector as V

sys.path.insert(0, str(Path(__file__).parent))
import crew

# Faces. brow: (raise in metres, tilt in degrees, + is angry) for left and right. lid: upper and lower closing in degrees
# (0 is wide open, 50 and 44 are shut). gaze: (character's left, up) in degrees. jaw: opening in degrees. lip: corner rise in metres, left and right.
FACES = {
    "neutral": dict(brow=((0, 0), (0, 0)), lid=(14, 4), gaze=(0, 0), jaw=0, lip=(0, 0)),
    "grin": dict(brow=((.012, 6), (.003, 14)), lid=(14, 12), gaze=(0, 0), jaw=19, lip=(.026, .024)),
    "sideways glance": dict(brow=((.016, -4), (-.004, 16)), lid=(24, 12), gaze=(32, 0), jaw=9, lip=(.026, .002)),
    "alarm": dict(brow=((.014, -16), (.014, -16)), lid=(0, 0), gaze=(0, 0), jaw=26, lip=(-.006, -.006)),
    "strain": dict(brow=((-.008, 24), (-.008, 24)), lid=(34, 28), gaze=(0, -5), jaw=6, lip=(-.010, -.010)),
    "suspicion": dict(brow=((-.007, 18), (.016, 2)), lid=(30, 20), gaze=(-24, 0), jaw=0, lip=(-.004, .002)),
    "sheepish": dict(brow=((.016, -20), (.016, -20)), lid=(16, 4), gaze=(20, -14), jaw=3, lip=(.012, .010)),
}


def turn(rig, bone, q):
    """Rotate a bone about its own joint. q: rotation in the character's axes, on top of the present pose."""
    b = rig.pose.bones[bone]
    at = b.matrix.translation.copy()
    b.matrix = Matrix.Translation(at) @ q.to_matrix().to_4x4() @ Matrix.Translation(-at) @ b.matrix
    bpy.context.view_layer.update()


def aim(rig, bone, to):
    """Point a bone at a position with the least twist."""
    b = rig.pose.bones[bone]
    turn(rig, bone, (b.tail - b.head).rotation_difference(V(to) - b.head))


def reach(rig, upper, lower, target, bend):
    """Bend a two-bone limb so its end meets target. bend: direction the knee or elbow points. Returns the miss in metres."""
    a, b = rig.pose.bones[upper], rig.pose.bones[lower]
    l1, l2 = a.length, b.length
    start, target = a.head.copy(), V(target)
    d = min((target - start).length, (l1 + l2) * .999)
    axis = (target - start).normalized()
    bend = V(bend)
    side = (bend - axis * bend.dot(axis)).normalized()
    x = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
    aim(rig, upper, start + axis * x + side * math.sqrt(max(0, l1 * l1 - x * x)))
    aim(rig, lower, start + axis * d)
    return (rig.pose.bones[lower].tail - target).length


def hand(rig, look, side, along, palm):
    """Set a hand's direction. along: wrist to knuckles. palm: out of the palm."""
    J = crew.joints(look)
    a, t, p = crew.hand_frame(J["hand.L"][0], J["hand.L"][1])
    if side == "R":
        a, p = V((-a.x, a.y, a.z)), V((-p.x, p.y, p.z))
    along = V(along).normalized()
    palm = V(palm)
    palm = (palm - along * palm.dot(along)).normalized()
    frame = lambda u, v: Matrix((u, v, u.cross(v))).transposed()
    b = rig.pose.bones[f"hand.{side}"]
    at = b.matrix.translation.copy()
    rest = b.bone.matrix_local.to_3x3()
    new = frame(along, palm) @ frame(a, p).transposed() @ rest
    b.matrix = Matrix.Translation(at) @ new.to_4x4()
    bpy.context.view_layer.update()


def curl(rig, look, side, amount, thumb=None, spread=0):
    """Close a hand. amount: degrees per joint, or four of them from index to pinky."""
    if not hasattr(amount, "__len__"):
        amount = [amount] * 4
    b = rig.pose.bones[f"hand.{side}"]
    J = crew.joints(look)
    a, t, p = crew.hand_frame(J["hand.L"][0], J["hand.L"][1])
    if side == "R":
        a, t, p = (V((-v.x, v.y, v.z)) for v in (a, t, p))
    move = b.matrix.to_3x3() @ b.bone.matrix_local.to_3x3().inverted()
    a, t, p = move @ a, move @ t, move @ p                    # hand axes as posed
    hinge = a.cross(p)
    for f, angle, fan in zip(("index", "middle", "ring", "pinky"), amount, (1, .3, -.4, -1)):
        if spread:
            turn(rig, f"{f}1.{side}", Quaternion(a.cross(t), math.radians(spread * fan)))
        for i, share in ((1, 1), (2, 1.1), (3, .7)):
            turn(rig, f"{f}{i}.{side}", Quaternion(hinge, math.radians(angle * share)))
    if thumb is not None:
        turn(rig, f"thumb1.{side}", Quaternion(a, math.radians(thumb * (1 if side == "L" else -1))))
        for i in (2, 3):
            turn(rig, f"thumb{i}.{side}", Quaternion(p, math.radians(thumb * .5 * (1 if side == "L" else -1))))


def emote(rig, name):
    """Set the face. Runs after the head is posed."""
    f = FACES[name]
    q = rig.pose.bones["head"].matrix.to_3x3() @ rig.pose.bones["head"].bone.matrix_local.to_3x3().inverted()
    x, y, z = q @ V((1, 0, 0)), q @ V((0, 1, 0)), q @ V((0, 0, 1))
    spin = lambda axis, deg: Quaternion(axis, math.radians(deg))
    turn(rig, "jaw", spin(x, f["jaw"]))
    for i, (side, s) in enumerate((("L", 1), ("R", -1))):
        lift, tilt = f["brow"][i]
        turn(rig, f"brow.{side}", spin(y, -tilt * s))
        for bone, move in ((f"brow.{side}", lift), (f"lip.{side}", f["lip"][i])):
            b = rig.pose.bones[bone]
            b.matrix = Matrix.Translation(z * move + y * move * (.25 if bone[0] == "l" else 0)) @ b.matrix
        turn(rig, f"eye.{side}", spin(z, f["gaze"][0]) @ spin(x, -f["gaze"][1]))
        turn(rig, f"lidU.{side}", spin(x, f["lid"][0] - 52))
        turn(rig, f"lidD.{side}", spin(x, 44 - f["lid"][1]))
    bpy.context.view_layer.update()


def plain(name, code, rough=.5, metal=0.0, grain=30, streak=False):
    """Weathered material for the stand-in set."""
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
    sh = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    tex, mixn, rr = nodes.new("ShaderNodeTexNoise"), nodes.new("ShaderNodeMix"), nodes.new("ShaderNodeMapRange")
    tex.inputs["Scale"].default_value, tex.inputs["Detail"].default_value = grain, 10
    where = nodes.new("ShaderNodeTexCoord")
    scale = nodes.new("ShaderNodeMapping")
    scale.inputs["Scale"].default_value = (1, 1, .12) if streak else (1, 1, 1)
    link(where.outputs["Object"], scale.inputs[0]), link(scale.outputs[0], tex.inputs["Vector"])
    mixn.data_type = "RGBA"
    c = crew.srgb(code)
    mixn.inputs[6].default_value, mixn.inputs[7].default_value = c, [v * .35 for v in c[:3]] + [1]
    for i, v in enumerate((.42, .68, 0, 1)):
        rr.inputs[i + 1].default_value = v
    link(tex.outputs[0], rr.inputs[0]), link(rr.outputs[0], mixn.inputs[0]), link(mixn.outputs[2], sh.inputs["Base Color"])
    sh.inputs["Roughness"].default_value, sh.inputs["Metallic"].default_value = rough, metal
    return mat


def block(low, high, mat):
    """A box between two corners."""
    x, y, z = ((a, b) for a, b in zip(low, high))
    pts = [(i, j, k) for i in x for j in y for k in z]
    mesh = bpy.data.meshes.new("Block")
    mesh.from_pydata(pts, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    mesh.materials.append(mat)
    o = bpy.data.objects.new("Block", mesh)
    bpy.context.collection.objects.link(o)
    return o


def rod(a, b, r, mat, r2=None, n=12):
    """A round bar from a to b."""
    a, b = V(a), V(b)
    bpy.ops.mesh.primitive_cone_add(vertices=n, radius1=r, radius2=r if r2 is None else r2, depth=(b - a).length, location=(a + b) / 2)
    o = bpy.context.object
    o.rotation_mode, o.rotation_quaternion = "QUATERNION", (b - a).to_track_quat("Z", "Y")
    o.data.materials.append(mat)
    return o


def lamp(kind, at, to, power, colour, size=.5):
    d = bpy.data.lights.new(kind, kind)
    d.energy, d.color = power, colour
    if kind == "AREA":
        d.size = size
    elif kind == "SUN":
        d.angle = size
    o = bpy.data.objects.new(kind, d)
    o.location = at
    o.rotation_mode, o.rotation_quaternion = "QUATERNION", (V(to) - V(at)).to_track_quat("-Z", "Y")
    bpy.context.collection.objects.link(o)


def stage(light="overcast", deck=True, ahead=4):
    """Empty the scene, then add light and a small aluminium deck. light: overcast, storm or studio.
    ahead: metres of deck in front of the character."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    world = scene.world = bpy.data.worlds.new("Sky")
    world.use_nodes = True
    back = world.node_tree.nodes["Background"]
    sky, power = {"overcast": ((.55, .66, .80), .75), "storm": ((.10, .16, .27), .55), "studio": ((.40, .54, .72), .9)}[light]
    back.inputs[0].default_value, back.inputs[1].default_value = (*sky, 1), power
    if light == "storm":
        lamp("AREA", (-1.6, -2.2, 3.2), (0, 0, 1.1), 210, (1, .80, .58), .5)
        lamp("AREA", (2.4, 1.6, 2.8), (0, 0, 1.2), 130, (.5, .68, 1), 1.2)
    else:
        lamp("SUN", (-2.2, -2.6, 3.2), (0, 0, 1), 3.6, (1, .87, .72), .06)
        lamp("AREA", (2.6, 1.6, 2.4), (0, 0, 1.2), 90, (.62, .78, 1), 1.5)
    if deck:
        alloy, dark = plain("Alloy", "9a9d9b", .38, .75, 7, True), plain("Deck", "4a4b49", .2 if light == "storm" else .34, .35, 5)
        block((-2.6, -ahead, -.06), (2.6, 2.2, 0), dark)
        block((-2.6, 1.15, 0), (2.6, 1.21, .82), alloy)
        block((-2.6, 1.05, .82), (2.6, 1.3, .87), alloy)
        for x in (-2.0, -1.0, 0, 1.0, 2.0):
            block((x - .03, 1.07, 0), (x + .03, 1.15, .82), alloy)
        rod((-1.9, 1.17, 1.06), (-.5, 1.17, 1.06), .022, alloy)
        for x in (-1.9, -.5):
            rod((x, 1.17, .85), (x, 1.17, 1.07), .022, alloy)
        sea = plain("Sea", "1f4a57" if light != "storm" else "14303c", .16, 0, 1.2)
        swell(sea, 1.5 if light == "storm" else .7)
    else:
        block((-20, -20, -.05), (20, 20, 0), plain("Floor", "8ea5bd", .9, 0, .01))
    return scene


def swell(mat, height):
    """Open water round the deck. height: wave size, 1 is a fresh breeze."""
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, -1.0))
    o = bpy.context.object
    m = o.modifiers.new("Swell", "OCEAN")
    m.geometry_mode, m.repeat_x, m.repeat_y = "GENERATE", 5, 5
    m.resolution = m.viewport_resolution = 9
    m.spatial_size, m.wave_scale, m.choppiness, m.wind_velocity, m.random_seed = 24, height, 1.1, 9, 4
    o.location = (-48, -48, -1.1)
    o.data.materials.append(mat)


def boxes():
    """The game's present crew member, from the sizes in Assets/Minnow/Editor/BoatBuilder.cs."""
    def box(code, x, y, z, w, h, d):                         # Unity order: right, up, forward
        block((x - w / 2, -z - d / 2, y - h / 2), (x + w / 2, -z + d / 2, y + h / 2), plain("Box " + code, code, .5, 0, 1))
    for s in (-1, 1):
        box("1c2226", .125 * s, .135, .035, .2, .27, .33), box("36454d", .125 * s, .47, 0, .215, .51, .24)
        box("efb32c", .295 * s, 1.0, 0, .14, .56, .26), box("1c2226", .295 * s, .72, .045, .14, .17, .19)
        box("1c2226", .065 * s, 1.536, .161, .038, .038, .024)
    for part in (("efb32c", 0, 1, 0, .475, .70, .34), ("e8ece8", 0, 1.145, 0, .49, .058, .35), ("d39870", 0, 1.505, 0, .29, .32, .3),
                 ("603c33", 0, 1.404, .055, .3, .13, .235), ("bb7751", 0, 1.49, .18, .076, .07, .085), ("efb32c", 0, 1.699, 0, .34, .165, .35)):
        box(*part)


def fish(at, along, length=.42):
    """A plain low-poly mackerel hung by the tail. along: from tail to nose."""
    m = crew.Mesh()
    rows = [(0, .012, .010), (.12, .020, .014), (.35, .048, .030), (.62, .058, .036), (.85, .042, .028), (1, .008, .006)]
    m.loft([crew.oval((0, 0, -t * length), w, d, 8) for t, w, d in rows], lambda i, j: "metal" if j in (3, 4, 5, 6) else "back", [{}] * 6)
    m.hull([(.075, .003, .07), (-.075, .003, .07), (0, .006, .02), (0, .004, -.02), (.075, -.003, .07), (-.075, -.003, .07), (0, -.006, .02)], "back", {})
    m.hull([(.05, .003, -.45 * length), (.095, .003, -.36 * length), (.05, .003, -.34 * length), (.05, -.003, -.45 * length), (.095, -.003, -.36 * length)], "back", {})
    mesh = bpy.data.meshes.new("Fish")
    mesh.from_pydata(m.points, [], m.faces)
    mat = plain("Scales", "9fb4bd", .22, .5, 12)
    mesh.materials.append(mat)
    mesh.materials.append(plain("Fish back", "2f5f63", .25, .3, 45, True))
    mesh.polygons.foreach_set("material_index", [int(k == "back") for k in m.paints])
    o = bpy.data.objects.new("Fish", mesh)
    o.location = at
    o.rotation_mode, o.rotation_quaternion = "QUATERNION", V((0, 0, -1)).rotation_difference(V(along))
    bpy.context.collection.objects.link(o)


def stand(rig, wide=.05, bend=.02, turn_out=0):
    """Plant both boots on the deck and lower the hips a little."""
    hips = rig.pose.bones["hips"]
    hips.matrix = Matrix.Translation((0, 0, -bend)) @ hips.matrix
    bpy.context.view_layer.update()
    for side, s in (("L", 1), ("R", -1)):
        rest = rig.data.bones[f"foot.{side}"]
        plant(rig, side, rest.head_local + V((s * wide, 0, 0)))


def plant(rig, side, ankle, yaw=0):
    """Put one ankle at a point, knee forward, with the boot flat. yaw: toes outward in degrees."""
    s = 1 if side == "L" else -1
    miss = reach(rig, f"thigh.{side}", f"shin.{side}", ankle, (s * .25, -1, 0))
    b = rig.pose.bones[f"foot.{side}"]
    flat = Matrix.Rotation(math.radians(yaw * s), 3, "Z") @ b.bone.matrix_local.to_3x3()
    b.matrix = Matrix.Translation(b.matrix.translation) @ flat.to_4x4()
    bpy.context.view_layer.update()
    return miss


def idle(rig, look):
    """Relaxed stance, arms hanging a little off the coat."""
    stand(rig)
    for side, s in (("L", 1), ("R", -1)):
        up = rig.pose.bones[f"arm.{side}"].head
        reach(rig, f"arm.{side}", f"forearm.{side}", up + V((s * .13, -.10, -.455 * look["limb"])), (s * .6, .8, 0))
        hand(rig, look, side, (s * .05, -.22, -1), (-s, 0, 0))
        curl(rig, look, side, 24, 10)


def boast(rig, look):
    """The design picture: one fist on the hip, the other holding up a mackerel."""
    stand(rig, .07, .03)
    turn(rig, "spine", Quaternion((0, 1, 0), math.radians(-5)))
    turn(rig, "chest", Quaternion((1, 0, 0), math.radians(5)))
    turn(rig, "clavicle.L", Quaternion((0, 1, 0), math.radians(-16)))
    turn(rig, "head", Quaternion((0, 0, 1), math.radians(24)) @ Quaternion((1, 0, 0), math.radians(-7)))
    up = .80 * (look["limb"] - 1)
    wrist = V((.52, -.20, 1.50 + up))
    reach(rig, "arm.L", "forearm.L", wrist, (.5, .3, -1))
    hand(rig, look, "L", (.25, -.35, 1), (-.45, -1, -.1))
    curl(rig, look, "L", 72, 50)
    k = look["glove"]
    p = rig.pose.bones["hand.L"]
    grip = p.head + (p.tail - p.head).normalized() * .115 * k + V((-.45, -1, -.1)).normalized() * .034 * k
    fish(grip + V((0, 0, -.03)), (.03, -.05, -1), .56)
    reach(rig, "arm.R", "forearm.R", (-.275, -.06, .97 + up), (-1, .5, 0))
    hand(rig, look, "R", (.35, -.5, -.6), (.8, .3, -.2))
    curl(rig, look, "R", 62, 40)


def rail(rig, look, high=0.0):
    """Leaning back against a loaded rod. high: extra hand height in metres, for the player's own view.
    Returns how far each wrist missed its grip, in metres."""
    stand(rig, .06, .05)
    up = .80 * (look["limb"] - 1)
    turn(rig, "spine", Quaternion((1, 0, 0), math.radians(-7)))
    turn(rig, "head", Quaternion((1, 0, 0), math.radians(8)))
    butt, way = V((-.055, -.20 - high * .5, .93 + up + high)), V((.02, -.70, .66)).normalized()
    black, cork = plain("Blank", "1c1c1e", .3, 0, 20), plain("Cork", "3a3634", .6, 0, 60)
    rod(butt - way * .10, butt + way * .52, .0165, cork)
    at, step, bent = butt + way * .52, way.copy(), .0098
    for i in range(16):                                      # the rod bends down toward the line
        step = (step + V((0, -.030, -.055 * i / 9))).normalized()
        rod(at, at + step * .115, bent, black, bent * .9)
        at, bent = at + step * .115, bent * .9
    rod(at, at + V((0, -.6, -1.6)), .0012, plain("Line", "dfe7dc", .4))
    silver, brass = plain("Reel", "6d7275", .25, .9, 40), plain("Spool", "a9b04a", .5, 0, 90)
    seat = butt + way * .30
    under = V((0, -.62, -.68)).normalized()
    hub = seat + under * .085                                # middle of the reel, below the rod
    rod(seat + under * .01, hub, .009, silver)
    rod(hub - way * .045, hub + way * .03, .030, silver, .034)
    rod(hub + way * .035, hub + way * .075, .036, brass), rod(hub + way * .075, hub + way * .083, .040, silver)
    crank = hub + V((.075, 0, 0))
    rod(hub, crank, .009, silver)
    knob = crank + V((.004, .030, .055))
    rod(crank, knob, .008, silver), rod(knob, knob + V((.085, 0, 0)), .012, cork)
    # The right hand holds the rod at the reel, the left hand turns the handle.
    miss = [hold(rig, look, "R", seat - way * .01, way, V((-.62, .25, .55)), .0165, 66, (-1, .4, -.7), 28),
            hold(rig, look, "L", knob + V((.052, 0, 0)), V((1, 0, 0)), V((.1, .45, .8)), .012, 72, (1, .4, -.7), 0)]
    return miss


def hold(rig, look, side, at, bar, back, radius, close, elbow, skew=0):
    """Close a hand round a bar. at: point on the bar. bar: its direction. back: from the bar toward the back of the hand.
    radius: of the bar. close: finger bend in degrees. elbow: where the elbow points.
    skew: degrees the hand slants up the bar, as a real grip does. Returns the wrist's miss in metres."""
    k = look["glove"]
    bar, back = V(bar).normalized(), V(back)
    back = (back - bar * back.dot(bar)).normalized()         # square to the bar
    along = bar.cross(back).normalized()                     # wrist to knuckles
    wrist_side = V((1 if side == "L" else -1, .8, -.3))
    if along.dot(wrist_side) > 0:
        along = -along                                       # fingers point away from the arm
    along = (along * math.cos(math.radians(skew)) + bar * math.sin(math.radians(skew))).normalized()
    palm = -back
    wrist = V(at) - along * .098 * k + back * (.026 * k + radius)
    miss = reach(rig, f"arm.{side}", f"forearm.{side}", wrist, elbow)
    hand(rig, look, side, along, palm)
    curl(rig, look, side, close, 55)
    return miss


def camera(scene, at, to, lens=50):
    c = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    c.data.lens, c.data.clip_start = lens, .02
    c.location = at
    c.rotation_mode, c.rotation_quaternion = "QUATERNION", (V(to) - V(at)).to_track_quat("-Z", "Y")
    scene.collection.objects.link(c)
    scene.camera = c


def snap(scene, path, width, height, samples):
    scene.render.engine, scene.cycles.device = "CYCLES", "CPU"
    scene.cycles.samples, scene.cycles.use_denoising = samples, True
    scene.cycles.max_bounces = 4
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def shoot(name, folder, size, samples):
    """Make one named picture. Names: SHOT-LOOK, such as boast-A."""
    shot, key = name.split("-")[:2]
    look = crew.LOOKS[key]
    wet = shot in ("storm", "ice")
    crew.WEATHER.update(wet=1.0 if wet else 0.0, ice=1.0 if shot == "ice" else 0.0)
    head = V((0, -.02, 1.60 + .80 * (look["limb"] - 1)))
    if shot == "now":                                        # today's box crew, framed like the boast shot
        scene = stage()
        boxes()
        camera(scene, (1.0, -3.6, 1.45), (.12, 0, 1.0), 60)
        snap(scene, folder / f"{name}.png", int(size * .8), size, samples)
        return
    if shot in ("front", "side", "back", "three"):
        scene = stage("studio", False)
        rig, obj = crew.build(look)
        idle(rig, look), emote(rig, "neutral")
        at = {"front": (0, -5.2, 1.15), "side": (5.2, 0, 1.15), "back": (0, 5.2, 1.15), "three": (-3.2, -4.1, 1.5)}[shot]
        camera(scene, at, (0, 0, .94), 85)
        snap(scene, folder / f"{name}.png", int(size * .62), size, samples)
    elif shot == "boast":
        scene = stage()
        rig, obj = crew.build(look)
        boast(rig, look), emote(rig, "grin")
        camera(scene, (1.0, -3.6, 1.45), (.12, 0, 1.0), 60)
        snap(scene, folder / f"{name}.png", int(size * .8), size, samples)
    elif shot in ("rail", "storm", "ice"):
        scene = stage("overcast" if shot == "rail" else "storm")
        rig, obj = crew.build(look, extra={"ice": "ice", "storm": "grips"}.get(shot))
        miss = rail(rig, look)
        emote(rig, "strain")
        print("grip miss in metres", [round(m, 4) for m in miss], flush=True)
        camera(scene, (-2.3, -2.9, 1.5), (-.02, -.15, 1.02), 58)
        snap(scene, folder / f"{name}.png", int(size * .8), size, samples)
    elif shot == "eyes":
        scene = stage(ahead=1.3)
        rig, obj = crew.build(look)
        print("grip miss in metres", [round(m, 4) for m in rail(rig, look, .065)], flush=True)
        eye = rig.matrix_world @ rig.pose.bones["eye.L"].head
        eye.x = 0
        hide_head(obj)
        block((-2.6, -1.30, 0), (2.6, -1.24, .82), plain("Alloy", "")), block((-2.6, -1.38, .82), (2.6, -1.14, .87), plain("Alloy", ""))
        camera(scene, eye + V((0, -.03, .02)), eye + V((0, -.62, -.34)), 20)
        snap(scene, folder / f"{name}.png", size, int(size * .5625), samples)
    elif shot.startswith("face"):
        mood = list(FACES)[int(shot[4:])]
        scene = stage("studio", False)
        rig, obj = crew.build(look)
        idle(rig, look), emote(rig, mood)
        camera(scene, head + V((-.75, -1.75, .02)), head + V((0, 0, -.02)), 85)
        snap(scene, folder / f"{name}.png", size, size, samples)
    print("saved", name, "triangles", sum(len(p.vertices) - 2 for p in obj.data.polygons), flush=True)


def hide_head(obj):
    """Remove the head and hood, as the game hides the player's own head."""
    import bmesh
    ids = {obj.vertex_groups[n].index for n in ("head", "neck", "jaw", "eye.L", "eye.R", "lidU.L", "lidU.R", "lidD.L", "lidD.R", "brow.L", "brow.R", "lip.L", "lip.R")}
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    layer = bm.verts.layers.deform.verify()
    gone = [v for v in bm.verts if any(g in ids and w > .02 for g, w in v[layer].items())]
    bmesh.ops.delete(bm, geom=gone, context="VERTS")
    bm.to_mesh(obj.data)
    bm.free()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("shots", nargs="*", default=["boast-A"])
    p.add_argument("--size", type=int, default=960)          # longest side in pixels
    p.add_argument("--samples", type=int, default=48)        # light samples per pixel
    o = p.parse_args()
    o.folder.mkdir(parents=True, exist_ok=True)
    for shot in o.shots:
        shoot(shot, o.folder.resolve(), o.size, o.samples)
