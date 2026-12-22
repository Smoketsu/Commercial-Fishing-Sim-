"""Build one crew member: angular low-poly mesh, skin weights and skeleton, in Blender.

Imported by look.py (review pictures). Needs Python 3.13 and `pip install bpy==5.3.1`.
Metres, Z up, facing -Y, soles on z=0. The character's left is +X. Bones ending in .L are left, .R right.
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector as V

# Paint per surface: (sRGB hex, roughness, strength of the wear and grain). One Blender material each.
PAINT = {
    "coat": ("7f7265", .62, 1), "lining": ("3f3934", .8, .4), "bib": ("f2a90c", .38, .8), "cuff": ("f7b822", .38, .8),
    "boot": ("4b433e", .55, 1), "sole": ("2b2725", .8, 1), "glove": ("2b57a0", .5, .8), "skin": ("d6936f", .55, .25),
    "nose": ("c96e52", .5, .25), "beard": ("c4bfb8", .8, .5), "brow": ("95918b", .8, .4), "crown": ("e6d9c4", .8, .6),
    "brim": ("274b8c", .7, .6), "dark": ("2a1512", .9, 0), "mouth": ("5b1d1b", .6, 0), "tongue": ("c4544c", .45, 0),
    "teeth": ("f3ecdc", .35, 0), "white": ("f7f3ea", .22, 0), "iris": ("1d1512", .15, 0), "metal": ("8a8d8e", .35, .3), "ice": ("cfe4ee", .12, 0),
    "grip": ("008987", .6, .6), "band": ("f2b52a", .5, .4),
}

# The three looks to compare. Every number is a multiplier except where noted.
LOOKS = {
    "A": dict(head=1.15, limb=1.0, brow=1.0, eye=1.0, beard=1.0, glove=1.14, nose=1.0),  # matches the design picture
    "B": dict(head=.94, limb=1.08, brow=.9, eye=.9, beard=.92, glove=1.0, nose=.92),     # longer limbs, smaller head
    "C": dict(head=1.20, limb=.98, brow=1.45, eye=1.3, beard=1.08, glove=1.32, nose=1.1),  # stronger face and hands
}


def joints(look):
    """Return {bone: (head, tail, parent)} in the rest pose, a relaxed A shape."""
    limb = look["limb"]                                      # leg length multiplier; the torso rides on top
    lift = .80 * (limb - 1)                                  # how much higher the hips sit than in look A
    up = V((0, 0, lift))
    p = {
        "hips": ((0, .01, .80), (0, .01, .92), None), "spine": ((0, .01, .92), (0, .01, 1.12), "hips"),
        "chest": ((0, .01, 1.12), (0, .01, 1.36), "spine"), "neck": ((0, .015, 1.36), (0, .01, 1.43), "chest"),
        "head": ((0, .01, 1.43), (0, .01, 1.80), "neck"),
    }
    out = {k: (V(a) + up, V(b) + up, c) for k, (a, b, c) in p.items()}
    out["root"] = (V((0, 0, 0)), V((0, -.2, 0)), None)
    out["hips"] = (*out["hips"][:2], "root")
    reach = V((.62, 0, -.785)).normalized()                  # rest direction of the left arm
    for side, s in (("L", 1), ("R", -1)):                    # s: +1 left, -1 right
        flip = lambda v: V((v.x * s, v.y, v.z))              # mirror a left-side point
        shoulder = V((.205, .015, 1.30)) + up
        elbow = shoulder + reach * .265 * limb
        wrist = elbow + (reach + V((0, -.12, 0))).normalized() * .24 * limb
        end = wrist + (wrist - elbow).normalized() * .10
        n = lambda b: f"{b}.{side}"                          # bone name on this side
        out[n("clavicle")] = (flip(V((.03, .01, 1.30)) + up), flip(shoulder), "chest")
        out[n("arm")] = (flip(shoulder), flip(elbow), n("clavicle"))
        out[n("forearm")] = (flip(elbow), flip(wrist), n("arm"))
        out[n("hand")] = (flip(wrist), flip(end), n("forearm"))
        hip, knee = V((.10, .01, .78 + lift)), V((.115, -.012, .45 * limb))
        ankle, ball, toe = V((.125, .02, .115)), V((.13, -.09, .035)), V((.13, -.17, .035))
        out[n("thigh")] = (flip(hip), flip(knee), "hips")
        out[n("shin")] = (flip(knee), flip(ankle), n("thigh"))
        out[n("foot")] = (flip(ankle), flip(ball), n("shin"))
        out[n("toe")] = (flip(ball), flip(toe), n("foot"))
        for name, chain in fingers(look, wrist, end).items():
            for i in range(3):                               # three bones per finger, two bends and a knuckle
                out[n(f"{name}{i+1}")] = (flip(chain[i]), flip(chain[i + 1]), n("hand") if i == 0 else n(f"{name}{i}"))
        f = lambda v: flip(face(look, v))                    # place a face point for this look and side
        eye = EYE
        for bone, a, b, parent in (
                ("eye", eye, eye + V((0, -.05, 0)), "head"), ("lidU", eye, eye + V((0, -.05, .01)), "head"),
                ("lidD", eye, eye + V((0, -.05, -.01)), "head"), ("brow", V((.050, -.150, 1.649)), V((.050, -.19, 1.649)), "head"),
                ("lip", V((.058, -.135, 1.505)), V((.058, -.17, 1.505)), "head")):
            out[n(bone)] = (f(a), f(b), parent)
    out["jaw"] = (face(look, V((0, -.005, 1.535))), face(look, V((0, -.12, 1.44))), "head")
    return out


EYE = V((.047, -.113, 1.600))                                # middle of the left eyeball before the head is scaled
NECK = V((0, .01, 1.43))                                     # point the head is scaled about


def face(look, v):
    """Move a head point designed for look A to where this look has it."""
    k = look["head"]                                         # head size multiplier
    return NECK + (V(v) - NECK) * k + V((0, 0, .80 * (look["limb"] - 1)))


def hand_frame(wrist, end):
    """Return the axes of the left hand: along the fingers, toward the thumb, out of the palm."""
    along = (end - wrist).normalized()
    palm = V((-1, .15, -.2))                                 # palms face the thighs
    palm = (palm - along * palm.dot(along)).normalized()
    thumb = palm.cross(along).normalized()
    if thumb.y > 0:                                          # thumbs point forward, which is -Y
        thumb = -thumb
    return along, thumb, palm


def fingers(look, wrist, end):
    """Return {finger: four joint positions} for the left hand, slightly curled as a resting hand is."""
    a, t, p = hand_frame(wrist, end)
    k = look["glove"]                                        # glove size multiplier
    out = {}
    for name, across, length in (("index", .040, .080), ("middle", .0135, .088), ("ring", -.0135, .083), ("pinky", -.040, .067)):
        at = wrist + (a * .112 + t * across) * k
        chain, bend = [at], .10                              # bend: angle toward the palm in radians
        for share in (.42, .32, .26):
            at = at + (a * math.cos(bend) + p * math.sin(bend)) * length * share * k
            chain.append(at)
            bend += .17
        out[name] = chain
    at = wrist + (a * .034 + t * .040 + p * .010) * k
    chain = [at]
    for step in (a * .020 + t * .026 + p * .006, a * .028 + t * .012 + p * .006, a * .024 + t * .002 + p * .006):
        at = at + step * k
        chain.append(at)
    out["thumb"] = chain
    return out


class Mesh:
    """Collects painted, weighted pieces, then makes one mesh."""

    def __init__(self):
        self.points, self.weights = [], []                   # vertex positions; {bone: share} per vertex
        self.faces, self.paints = [], []                     # vertex numbers per face; PAINT key per face
        self.random = random.Random(7)                       # small uneven steps, the same on every run

    def loft(self, rings, paint, weights, caps=(True, True), rough=0.0):
        """Skin a tube. rings: lists of points, all as long. weights: one dict or function(point) per ring.
        paint: one key, or function(ring number, side number). rough: largest random shift in metres."""
        n, first = len(rings[0]), len(self.points)
        for ring, weight in zip(rings, weights):
            for v in ring:
                v = V(v)
                self.weights.append(weight(v) if callable(weight) else weight)
                self.points.append(v + V([self.random.uniform(-rough, rough) for _ in range(3)]))
        colour = paint if callable(paint) else lambda i, j: paint
        for i in range(len(rings) - 1):
            for j in range(n):
                a, b = first + i * n + j, first + i * n + (j + 1) % n
                c, d = b + n, a + n
                split = ((a, b, c), (a, c, d)) if (i + j) % 2 else ((a, b, d), (b, c, d))   # alternate folds, like paper
                for f in split:
                    self.faces.append(f)
                    self.paints.append(colour(i, j))
        for cap, i in zip(caps, (0, len(rings) - 1)):
            if cap:
                self.faces.append(tuple(first + i * n + j for j in range(n)))
                self.paints.append(colour(min(i, len(rings) - 2), 0))

    def hull(self, points, paint, weight, rough=0.0):
        """Wrap points in the tightest solid. weight: dict, or function(point)."""
        bm = bmesh.new()
        for v in points:
            bm.verts.new(V(v) + V([self.random.uniform(-rough, rough) for _ in range(3)]))
        got = bmesh.ops.convex_hull(bm, input=bm.verts)
        bmesh.ops.delete(bm, geom=[g for g in got["geom_interior"] if isinstance(g, bmesh.types.BMVert)], context="VERTS")
        bmesh.ops.dissolve_limit(bm, angle_limit=.02, verts=bm.verts, edges=bm.edges)
        first = len(self.points)
        bm.verts.index_update()
        for v in bm.verts:
            self.points.append(v.co.copy())
            self.weights.append(weight(v.co) if callable(weight) else weight)
        for f in bm.faces:
            self.faces.append(tuple(first + v.index for v in f.verts))
            self.paints.append(paint)
        bm.free()


def oval(centre, rx, ry, n=8, turn=.5, square=1.0, axes=None):
    """Points round an oval. turn: rotation in steps. square: under 1 makes it boxier. axes: its two directions."""
    x, y = axes or (V((1, 0, 0)), V((0, 1, 0)))
    out = []
    for i in range(n):
        a = 2 * math.pi * (i + turn) / n
        c, s = math.cos(a), math.sin(a)
        out.append(V(centre) + x * rx * math.copysign(abs(c) ** square, c) + y * ry * math.copysign(abs(s) ** square, s))
    return out


def mix(a, b, t):
    """Weights shared between two bones. t: share of b."""
    return {a: 1 - t, b: t}


def smooth(lo, hi, x):
    t = max(0, min(1, (x - lo) / (hi - lo)))
    return t * t * (3 - 2 * t)


def build(look, name="Deckhand", extra=None):
    """Make the skeleton and the skinned mesh. look: one entry of LOOKS.
    extra: "ice" for icicles or "grips" for handling gloves, added after the body. Returns (rig, body)."""
    J = joints(look)
    m = Mesh()
    lift = V((0, 0, .80 * (look["limb"] - 1)))               # torso height change for this look
    body(m, look, J, lift)
    for s in (1, -1):
        limbs(m, look, J, s)
    head(m, look)
    if extra == "ice":
        icicles(m, look, J, lift)
    if extra == "grips":
        grips(m, look, J)

    data = bpy.data.meshes.new(name)
    data.from_pydata(m.points, [], m.faces)
    keys = list(PAINT)
    for key in keys:
        data.materials.append(material(key))
    data.polygons.foreach_set("material_index", [keys.index(p) for p in m.paints])
    bm = bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(data)
    bm.free()
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)

    arm = bpy.data.armatures.new(name + " rig")
    rig = bpy.data.objects.new(name + " rig", arm)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for bone, (a, b, _) in J.items():
        e = arm.edit_bones.new(bone)
        e.head, e.tail = a, b
    for bone, (_, _, parent) in J.items():
        if parent:
            arm.edit_bones[bone].parent = arm.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    groups = {b: obj.vertex_groups.new(name=b) for b in J}
    for i, w in enumerate(m.weights):
        total = sum(w.values())
        for b, share in w.items():
            if share > 0:
                groups[b].add([i], share / total, "REPLACE")
    obj.parent = rig
    obj.modifiers.new("Rig", "ARMATURE").object = rig
    return rig, obj


def body(m, look, J, lift):
    """Coat, collar and hips."""
    def cloth(v):
        """Weights of the coat at a point: thighs carry the skirt, then hips, spine and chest."""
        z = v.z - lift.z
        if z < .80:
            t = .55 * smooth(.80, .60, z) * min(1, abs(v.x) / .08)       # share of the nearer thigh
            return mix("hips", "thigh.L" if v.x > 0 else "thigh.R", t)
        if z < 1.0:
            return mix("hips", "spine", smooth(.82, 1.0, z))
        if z < 1.22:
            return mix("spine", "chest", smooth(1.0, 1.22, z))
        w = {"chest": 1.0}
        t = smooth(.13, .24, abs(v.x)) * .55
        return mix("chest", "arm.L" if v.x > 0 else "arm.R", t) if t else w

    # height, half width, half depth, forward shift: a wide skirt, a belly, sloping shoulders
    rows = [(.635, .285, .205, 0), (.78, .258, .188, -.004), (.94, .230, .176, -.012), (1.08, .226, .174, -.014),
            (1.20, .230, .160, -.002), (1.31, .212, .132, .012), (1.375, .135, .105, .014), (1.42, .095, .09, .01)]
    rings = []
    for z, rx, ry, dy in rows:
        ring = oval(V((0, .01 + dy, z)) + lift, rx, ry, 12, 0, .82)
        rings.append(ring)
    front = 9                                                # number of the point at the front middle, -Y
    rings[0][front].z += .085                                # the skirt parts where the buttons stop
    rings[0][front].y += .03
    inside = [V((v.x * .9, v.y * .9, v.z + .012)) for v in rings[0]]
    up = [V((v.x * .8, v.y * .8, .75 + lift.z)) for v in rings[0]]
    m.loft([up, inside] + rings, lambda i, j: "lining" if i < 2 and i != 1 else "coat", [cloth] * (len(rings) + 2), rough=.003)

    # Button flap, a flat strip standing off the front.
    strip = []
    for i in range(1, len(rings) - 1):
        v = rings[i][front]
        strip.append([V((x, v.y + y, v.z)) for x, y in ((-.016, -.007), (.034, -.005), (.034, .02), (-.016, .02))])
    m.loft(strip, "coat", [cloth] * len(strip))
    for z in (.84, .97, 1.10, 1.22):                         # press studs
        y = min(v.y for v in oval(V((0, 0, 0)), .1, .185, 12, 0, .82)) - .003
        y += .004 if z < 1.15 else .018
        m.hull(oval(V((.009, y - .012, z)) + lift, .008, .008, 6, axes=(V((1, 0, 0)), V((0, 0, 1)))) +
               oval(V((.009, y + .014, z)) + lift, .009, .009, 6, axes=(V((1, 0, 0)), V((0, 0, 1)))), "metal", cloth)
    for s in (1, -1):                                        # slanted pocket flaps
        a, b = V((s * .100, -.176, .835)) + lift, V((s * .200, -.122, .900)) + lift
        out = V((s * .4, -1, 0)).normalized()                # away from the coat
        down = V((s * .012, 0, -.052))
        quad = [a, b, b + down, a + down]
        m.hull([v + out * .013 for v in quad] + [v - out * .02 for v in quad], "coat", cloth)

    for s in (1, -1):                                        # collar points under the chin
        m.hull([V((s * x, y, z)) + lift for x, y, z in ((.012, -.118, 1.372), (.105, -.105, 1.425), (.150, -.100, 1.375), (.085, -.178, 1.292),
                                                         (.012, -.095, 1.36), (.105, -.075, 1.41), (.140, -.080, 1.36), (.080, -.150, 1.285))], "coat", {"chest": 1})

    # Trouser seat under the skirt.
    m.loft([oval(V((0, .01, z)) + lift, rx, ry, 10, .5, .85) for z, rx, ry in ((.70, .17, .125), (.80, .20, .14), (.93, .18, .135))],
           "bib", [{"hips": 1}] * 3)


def limbs(m, look, J, s):
    """One leg, boot, sleeve and glove. s: +1 left, -1 right. Shapes are designed on the left and mirrored."""
    side = "L" if s > 0 else "R"
    n = lambda b: f"{b}.{side}"
    left = lambda b, end=0: V((J[n(b)][end].x * s, J[n(b)][end].y, J[n(b)][end].z))     # joint as if on the left
    flip = lambda ring: [V((v.x * s, v.y, v.z)) for v in ring]

    # Trouser leg: straight and boxy, a crease at the knee, a turned-up cuff.
    hip, knee, ankle = left("thigh"), left("shin"), left("foot")
    at = lambda t: hip.lerp(knee, t) if t <= 1 else knee.lerp(ankle, t - 1)
    rows = [(-.04, .108, .124, mix("hips", n("thigh"), .55)), (.35, .112, .124, {n("thigh"): 1}),
            (.80, .103, .113, mix(n("thigh"), n("shin"), .12)), (1.0, .106, .118, mix(n("thigh"), n("shin"), .5)),
            (1.18, .101, .109, mix(n("thigh"), n("shin"), .9)), (1.55, .106, .114, {n("shin"): 1}),
            (1.80, .108, .116, {n("shin"): 1})]
    rings = [flip(oval(at(t), rx, ry, 8, .5, .62)) for t, rx, ry, _ in rows]
    m.loft(rings, "bib", [r[3] for r in rows], rough=.004)
    low = at(1.80)
    turn = [flip(oval(low + V((0, 0, z)), .121 * k, .130 * k, 8, .5, .62)) for z, k in ((.062, .9), (.060, 1), (-.028, 1.05), (-.03, .8), (.02, .78))]
    m.loft(turn, "cuff", [{n("shin"): 1}] * 5, rough=.002)

    # Boot: a chunky shoe block on a thick sole with a heel notch.
    c = left("foot").x + .004                                # middle of the boot
    foot = lambda v: {n("toe"): 1} if v.y < -.10 else {n("foot"): 1}
    upper = [(c + x, y, z) for x, y, z in (
        (-.062, .098, .05), (.062, .098, .05), (-.066, -.13, .05), (.070, -.13, .05), (-.048, -.175, .05), (.052, -.175, .05),
        (-.060, .092, .20), (.060, .092, .20), (-.058, -.045, .20), (.058, -.045, .20),
        (-.052, -.125, .105), (.056, -.125, .105), (-.042, -.168, .085), (.046, -.168, .085))]
    upper = [(c + (x - c) * 1.13, .02 + (y - .02) * 1.1, z * 1.06) for x, y, z in upper]
    m.hull(flip([V(v) for v in upper]), "boot", lambda v: {n("toe"): .7, n("foot"): .3} if v.y < -.11 else {n("foot"): 1})
    for y0, y1, z in ((.118, .034, 0), (.030, -.105, .014), (-.105, -.206, 0)):    # heel, waist and toe of the sole
        w = .083 if y0 != .030 else .078
        m.hull(flip([V((c + x * w, y, h)) for x in (-1, 1) for y in (y0, y1 if y1 > -.2 or abs(x) < 1 else y1 + .012) for h in (z, .055)]),
               "sole", foot)

    # Sleeve: wide at the shoulder, a clear elbow, a folded cuff.
    shoulder, elbow, wrist = left("arm"), left("forearm"), left("hand")
    down, fore = (elbow - shoulder).normalized(), (wrist - elbow).normalized()
    front = V((0, -1, 0))
    def ring(at, axis, r, wide=1.0):
        """Six-sided ring square to axis. r: radius in metres. wide: front-to-back stretch."""
        y = (front - axis * front.dot(axis)).normalized()
        return flip(oval(at, r, r * wide, 7, .5, .95, (y.cross(axis), y)))
    mid = (down + fore).normalized()
    chest = mix("chest", n("arm"), .35)
    parts = [(shoulder - down * .055 - V((.05, 0, -.01)), down, .064, 1.25, chest), (shoulder + down * .01, down, .102, 1.14, mix("chest", n("arm"), .75)),
             (shoulder.lerp(elbow, .45), down, .096, 1.1, {n("arm"): 1}), (shoulder.lerp(elbow, .84), down, .088, 1.06, mix(n("arm"), n("forearm"), .12)),
             (elbow, mid, .093, 1.06, mix(n("arm"), n("forearm"), .5)), (elbow.lerp(wrist, .2), fore, .085, 1.05, mix(n("arm"), n("forearm"), .9)),
             (elbow.lerp(wrist, .62), fore, .084, 1.05, {n("forearm"): 1})]
    m.loft([ring(a, d, r, w) for a, d, r, w, _ in parts], "coat", [p[4] for p in parts], rough=.004)
    cuff = [(.58, .082), (.58, .092), (.93, .098), (.94, .080), (.72, .066)]
    m.loft([ring(elbow.lerp(wrist, t), fore, r, 1.05) for t, r in cuff], lambda i, j: "lining" if i == 3 else "coat",
           [{n("forearm"): 1}] * 5, rough=.0015)

    # Glove: gauntlet, a block for the palm, and square-cut fingers.
    a, t, p = hand_frame(wrist, left("hand", 1))
    k = look["glove"]
    g = lambda along, across, out: wrist + (a * along + t * across + p * out) * k       # point in the hand's own axes
    slab = lambda along, w, d, tilt=0: flip([g(along + tilt * x, x * w, y * d) for x, y in
                                             ((1, .55), (.6, 1), (-.6, 1), (-1, .55), (-1, -.55), (-.55, -1), (.55, -1), (1, -.55))])
    m.loft([slab(-.055, .046, .040), slab(-.010, .040, .034), slab(.030, .053, .034), slab(.075, .057, .032), slab(.116, .054, .024)],
           "glove", [{n("forearm"): 1}, mix(n("forearm"), n("hand"), .7), {n("hand"): 1}, {n("hand"): 1}, {n("hand"): 1}], rough=.001)
    chains = fingers(look, wrist, left("hand", 1))
    for name, chain in chains.items():
        thumb = name == "thumb"
        r = (.0165 if thumb else .0134) * k                  # half the finger's thickness
        for i in range(3):
            u, v = chain[i], chain[i + 1]
            d = (v - u).normalized()
            x = (t if not thumb else (p.cross(d))).normalized()
            x = (x - d * x.dot(d)).normalized()
            y = d.cross(x)
            grow = r * (1.08 - .10 * i)
            start = u - d * r * (.9 if i else 1.4)           # overlap the joint so a bent finger has no gap
            tip = v + d * r * (.15 if i < 2 else .1)
            pts = [q + x * grow * h * e + y * grow * c * e for q, e in ((start, .92), (u + d * r * .4, 1.04), (tip, .98 if i < 2 else .72))
                   for h, c in ((1, .6), (.6, 1), (-.6, 1), (-1, .6), (-1, -.6), (-.6, -1), (.6, -1), (1, -.6))]
            m.hull(flip(pts), "glove", {n(f"{name}{i+1}"): 1})


def head(m, look):
    """Face, beard, cap and hood, designed for look A and moved by face()."""
    F = lambda pts: [face(look, v) for v in pts]
    only = {"head": 1}
    both = lambda pts: [V(v) for v in pts] + [V((-v[0], v[1], v[2])) for v in pts if abs(v[0]) > 1e-6]

    # Skull with broad cheek planes. Below the nose it steps back to leave room for the mouth.
    m.hull(F(both([(.055, -.118, 1.675), (.096, -.085, 1.665), (.112, .02, 1.66), (.112, .03, 1.52), (.108, -.060, 1.572),
                   (.082, -.108, 1.562), (.030, -.130, 1.558), (.030, -.122, 1.625), (.045, -.110, 1.535), (.095, -.035, 1.51),
                   (.075, .11, 1.68), (.075, .11, 1.53), (.05, -.05, 1.78), (.05, .08, 1.79)])), "skin", only)
    m.hull(F(both([(.075, -.060, 1.545), (.075, -.045, 1.45), (.075, .05, 1.54), (.07, .05, 1.40)])), "mouth", only)
    m.loft([[face(look, v) for v in oval((0, .012, z), .062, .06, 8)] for z in (1.33, 1.47)], "skin", [mix("chest", "neck", .5), only])

    for s in (1, -1):
        side = "L" if s > 0 else "R"
        bone = lambda b: {f"{b}.{side}": 1}
        S = lambda pts: [face(look, V((v[0] * s, v[1], v[2]))) for v in pts]            # one side only
        eye, k = EYE, look["eye"]
        ball = .0315 * k                                     # eyeball radius
        dome = lambda r, lo, hi, rows=5, n=10: [eye + V((r * math.cos(e) * math.cos(q), r * math.cos(e) * math.sin(q), r * math.sin(e)))
                                                for e in [lo + (hi - lo) * i / (rows - 1) for i in range(rows)]
                                                for q in [2 * math.pi * (j + .5) / n for j in range(n)]]
        m.hull(S(dome(ball, -math.pi / 2, math.pi / 2, 7, 12)), "white", bone("eye"))
        disc = lambda r, y: [eye + V((r * math.cos(q), y, r * math.sin(q))) for q in [2 * math.pi * j / 8 for j in range(8)]]
        m.hull(S(disc(.0150 * k, -math.sqrt(ball ** 2 - (.0150 * k) ** 2) + .002) + disc(.0105 * k, -ball - .0012)), "iris", bone("eye"))
        glint = V((.005 * k * s, 0, .006 * k))               # both eyes catch the light on the same side
        m.hull(S([v * 1 + glint for v in disc(.0035 * k, -ball - .0024) + disc(.0035 * k, -ball + .002)]), "teeth", bone("eye"))
        m.hull(S(dome(ball * 1.10, 0, math.pi / 2)), "skin", bone("lidU"))
        m.hull(S(dome(ball * 1.09, -math.pi / 2, 0)), "skin", bone("lidD"))

        b = look["brow"]                                     # brow thickness
        c = V((.050, -.147, 1.649))                          # middle of the brow
        m.hull(S([c + V((x, y, z)) for x, y, z in (
            (-.034, -.010, -.007 * b), (-.034, -.010, .010 * b), (.004, -.016, .015 * b), (.004, -.016, -.007 * b), (.036, .010, .004 * b),
            (.036, .010, -.011 * b), (-.034, .022, -.007 * b), (-.034, .022, .010 * b), (.036, .036, .004 * b), (.036, .036, -.010 * b),
            (.004, .02, .013 * b))]), "brow", bone("brow"))
        # Ear, tucked behind the sideburn.
        m.hull(S([(.104, -.012, 1.622), (.128, .012, 1.632), (.134, .022, 1.600), (.122, .010, 1.560), (.104, -.006, 1.560),
                  (.104, .03, 1.62), (.104, .025, 1.57)]), "nose", only)
        # Sideburn joins the hair to the beard.
        m.hull(S([(.098, -.066, 1.640), (.117, -.045, 1.650), (.116, .0, 1.645), (.100, -.088, 1.560), (.123, -.055, 1.530),
                  (.121, .0, 1.520), (.095, 0, 1.52), (.095, 0, 1.64)]), "beard", only)
        # Half a moustache. The outer end follows the corner of the mouth.
        lip = lambda v: mix("head", f"lip.{side}", smooth(.012, .062, abs(v.x) / look["head"]))
        w = look["beard"]
        m.hull(S([(0, -.150, 1.540), (0, -.168, 1.528), (0, -.160, 1.507 + .003), (.030, -.166, 1.541), (.040, -.168, 1.508),
                  (.078 * w, -.126, 1.516), (.086 * w, -.118, 1.488), (.062, -.146, 1.488), (.074, -.105, 1.535), (0, -.11, 1.54),
                  (.075, -.09, 1.49), (0, -.12, 1.51)]), "beard", lip)

    # Nose: one big wedge.
    k = look["nose"]
    base = V((0, -.12, 1.565))
    m.hull(F(both([base + V((x, y, z)) * k for x, y, z in (
        (.008, -.012, .062), (.014, .01, .056), (.010, -.082, .006), (.016, -.068, -.014), (.029, -.028, -.012), (.029, -.012, .008),
        (.028, .01, -.012), (.007, -.072, -.021))])), "nose", only)

    # Teeth hang from the head, the tongue lies on the jaw.
    m.hull(F(both([(.056, -.098, 1.514), (.054, -.098, 1.488), (0, -.146, 1.514), (0, -.146, 1.482), (.05, -.05, 1.514), (.05, -.05, 1.488)])), "teeth", only)
    m.hull(F(both([(.030, -.07, 1.476), (.026, -.118, 1.474), (.010, -.13, 1.480), (.03, -.05, 1.45), (.02, -.12, 1.455)])), "tongue", {"jaw": 1})

    # Beard: a faceted bowl from ear to ear. Its top edge is the lower lip.
    w = look["beard"]
    columns = [-102, -70, -43, -16, 16, 43, 70, 102]      # degrees round the face, 0 at the front
    def beard(v):
        """Weights of the beard: the jaw carries the middle, the head holds it at the ears."""
        x = abs(v.x) / look["head"]
        z = (v.z - .80 * (look["limb"] - 1) - NECK.z) / look["head"] + NECK.z
        ear = smooth(.085, .118, x) * smooth(1.44, 1.52, z)
        corner = smooth(.035, .06, x) * smooth(.105, .075, x) * smooth(1.46, 1.50, z) * .6
        out = {"head": ear, "jaw": max(0, 1 - ear - corner)}
        out["lip.L" if v.x > 0 else "lip.R"] = corner
        return out
    # per row: half width, reach forward, height at the front, height at the ears, middle of the bowl
    rows = [(.084, .098, 1.474, 1.535, -.030), (.120, .128, 1.500, 1.578, -.030), (.134, .152, 1.450, 1.500, -.024),
            (.122, .152, 1.392, 1.445, -.018), (.074, .118, 1.345, 1.400, -.022)]
    grid = []
    for i, (rx, ry, zf, ze, y0) in enumerate(rows):
        line = []
        for q in columns:
            r = math.radians(q)
            t = smooth(35, 90, abs(q))                       # 0 at the mouth, 1 at the ear
            grow = w if i > 1 else 1
            z = zf + (ze - zf) * t
            if i >= 2:
                z = 1.50 + (z - 1.50) * w
            line.append(face(look, V((rx * math.sin(r) * grow, y0 - ry * math.cos(r) * (grow if i > 1 else 1), z))))
        # close the ring behind the chin so the bowl is solid
        grid.append(line + [face(look, V((-.04, .035, ze - .02))), face(look, V((.04, .035, ze - .02)))])
    m.loft(grid, lambda i, j: "mouth" if i == 0 and 1 <= j <= 5 else "beard", [beard] * len(grid), rough=.005)

    # Cap: cream front, blue brim.
    dome = [face(look, v) for v in oval((0, .012, 1.655), .124, .136, 10)]
    rings = [dome] + [F(oval((0, .012 - .006 * i, z), rx, ry, 10)) for i, (z, rx, ry) in enumerate(((1.72, .124, .137), (1.775, .104, .115), (1.805, .055, .062)))]
    m.loft(rings, "crown", [only] * 4, rough=.0015)
    m.hull(F(oval((0, -.02, 1.807), .012, .012, 6) + oval((0, -.02, 1.818), .009, .009, 6)), "brim", only)
    m.hull(F(both([(.115, -.075, 1.697), (.108, -.118, 1.702), (.082, -.182, 1.698), (.040, -.214, 1.704), (0, -.220, 1.707), (0, -.10, 1.726),
                   (.115, -.075, 1.684), (.108, -.118, 1.688), (.082, -.182, 1.684), (.040, -.214, 1.691), (0, -.220, 1.694), (0, -.10, 1.712),
                   (.06, -.12, 1.721)])), "brim", only)
    badge = [V((.017 * math.cos(q), -.128 + .012 * math.sin(q), 1.748 + .017 * math.sin(q))) for q in [math.pi * j / 3 for j in range(6)]]
    m.hull(F(badge + [v + V((0, -.008, .001)) for v in badge]), "brim", only)

    # Hood: a big faceted shell, open at the front, sitting on the shoulders.
    def hood(v):
        z = (v.z - .80 * (look["limb"] - 1))
        t = smooth(1.36, 1.50, z)                            # 0 on the collar, 1 above the jaw
        return mix("chest", "head", t)
    def arch(y, rx, top, low, tilt, peak):
        """One opening-shaped ring, a pointed arch. y: depth. top, low: heights. tilt: how far its foot sits forward."""
        out = []
        for x, h in ((0, 1), (.62, .90), (1, .62), (1, .34), (.80, .10), (.36, 0), (-.36, 0), (-.80, .10), (-1, .34), (-1, .62), (-.62, .90)):
            z = low + (top - low) * h + (peak if h == 1 else 0)
            back = .075 * max(0, 1 - abs(h - .5) / .5) if y < 0 else 0      # the rim sweeps back past the ears
            out.append(V((x * rx, y + back - tilt * (1 - h), z)))
        return [NECK + (v - NECK) * look["head"] / 1.15 * 1.06 + V((0, 0, .80 * (look["limb"] - 1))) for v in out]
    outer = [arch(-.075, .182, 1.838, 1.385, .0, .016), arch(-.050, .200, 1.856, 1.365, .010, .018), arch(.060, .198, 1.848, 1.350, .01, .014),
             arch(.150, .160, 1.785, 1.360, -.03, .012), arch(.205, .085, 1.690, 1.400, -.06, .01)]
    inner = [arch(-.070, .164, 1.820, 1.402, .0, .016), arch(.04, .158, 1.820, 1.39, .01, .01), arch(.13, .125, 1.755, 1.40, -.03, .01)]
    m.loft(inner[::-1] + outer, lambda i, j: "lining" if i < 2 else "coat", [hood] * 8, rough=.003)


def grips(m, look, J):
    """Teal cuff with a yellow band over each glove: the sign that handling gloves are on."""
    for s in (1, -1):
        n = lambda b: f"{b}.{'L' if s > 0 else 'R'}"
        wrist, end = J["hand.L"][0], J["hand.L"][1]
        a, t, p = hand_frame(wrist, end)
        k = look["glove"]
        ring = lambda along, w, d: [V((v.x * s, v.y, v.z)) for v in oval(wrist + a * along * k, w * k, d * k, 8, .5, .7, (t, p))]
        m.loft([ring(.004, .040, .034), ring(.004, .060, .046), ring(.034, .064, .044), ring(.034, .048, .034)], "grip", [{n("hand"): 1}] * 4)
        m.loft([ring(.014, .056, .040), ring(.014, .0655, .0490), ring(.024, .0668, .0485), ring(.024, .056, .040)], "band", [{n("hand"): 1}] * 4)


def icicles(m, look, J, lift):
    """Ice hanging from the cap, beard, cuffs and coat, and a crust on the shoulders."""
    def spike(at, length, r, weight):
        """at: top of the spike. length and r: its size in metres."""
        at = V(at)
        m.hull(crew_ring(at + V((0, 0, .006)), r) + crew_ring(at - V((0, 0, length * .45)), r * .6) + [at - V((0, 0, length))], "ice", weight)
    crew_ring = lambda at, r: oval(at, r, r, 5)
    deal = random.Random(3)                                  # spike sizes, the same on every run
    for x, y in ((-.085, -.172), (-.060, -.196), (-.022, -.214), (.012, -.216), (.048, -.206), (.078, -.180)):
        spike(face(look, V((x, y, 1.690))), deal.uniform(.022, .05), .007, {"head": 1})
    for x, y, z in ((-.07, -.140, 1.395), (-.035, -.150, 1.365), (0, -.146, 1.352), (.030, -.150, 1.362), (.066, -.143, 1.392)):
        spike(face(look, V((x, y, z))), deal.uniform(.035, .07), .010, {"jaw": 1})
    for x, y, bone in ((-.21, -.12, "thigh.R"), (-.12, -.175, "thigh.R"), (.10, -.18, "thigh.L"), (.17, -.15, "thigh.L"), (.24, -.08, "thigh.L"), (-.26, -.03, "thigh.R")):
        spike(V((x, y, .640)) + lift, deal.uniform(.04, .08), .011, mix("hips", bone, .5))
    for s in (1, -1):
        n = lambda b: f"{b}.{'L' if s > 0 else 'R'}"
        a, b = J[n("arm")][0], J[n("arm")][1]
        crust = [a.lerp(b, t) + V((s * x, y, z)) for t, x, y, z in ((-.25, 0, -.06, .085), (-.25, 0, .07, .085), (.0, .02, -.085, .078), (.0, .02, .085, .078),
                                                                  (.32, .06, -.05, .070), (.32, .06, .05, .070), (.0, .0, 0, .118), (.2, .06, 0, .098))]
        m.hull(crust, "ice", mix("chest", n("arm"), .6), rough=.006)


def srgb(code):
    """Hex colour to the linear values Blender wants."""
    return [(c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4) for c in (int(code[i:i + 2], 16) / 255 for i in (0, 2, 4))] + [1]


# Weather sets how every material looks: water darkens cloth and makes it shine, ice whitens what faces up.
WEATHER = {"wet": 0.0, "ice": 0.0}                           # each 0 to 1, read when a material is made


def material(key):
    """One painted surface with light grain and grime. key: PAINT entry."""
    label = f"{key} wet{WEATHER['wet']} ice{WEATHER['ice']}"
    if label in bpy.data.materials:
        return bpy.data.materials[label]
    code, rough, wear = PAINT[key]
    mat = bpy.data.materials.new(label)
    mat.use_nodes = True
    tree, nodes = mat.node_tree, mat.node_tree.nodes
    shader = next(x for x in nodes if x.type == "BSDF_PRINCIPLED")
    link = tree.links.new
    where = nodes.new("ShaderNodeTexCoord").outputs["Object"]
    def noise(scale, detail=4):
        x = nodes.new("ShaderNodeTexNoise")
        x.inputs["Scale"].default_value, x.inputs["Detail"].default_value = scale, detail
        link(where, x.inputs["Vector"])
        return x.outputs[0]
    def blend(a, b, t, kind="MIX"):
        """Mix two colours. t: number or socket."""
        x = nodes.new("ShaderNodeMix")
        x.data_type, x.blend_type = "RGBA", kind
        for socket, value in ((x.inputs[0], t), (x.inputs[6], a), (x.inputs[7], b)):
            if hasattr(value, "links"):
                link(value, socket)
            else:
                socket.default_value = value
        return x.outputs[2]
    def ramp(value, lo, hi, a=0.0, b=1.0):
        x = nodes.new("ShaderNodeMapRange")
        link(value, x.inputs[0])
        for i, number in enumerate((lo, hi, a, b)):
            x.inputs[i + 1].default_value = number
        return x.outputs[0]
    base = srgb(code)
    dark = [c * .62 for c in base[:3]] + [1]
    colour = blend(base, dark, ramp(noise(5), .45, .75, 0, .45 * wear))
    colour = blend(colour, [min(1, c * 1.25 + .02) for c in base[:3]] + [1], ramp(noise(60, 8), .55, .8, 0, .3 * wear))
    wet, ice = WEATHER["wet"], WEATHER["ice"]
    porous = key not in ("white", "iris", "teeth", "tongue", "mouth", "metal", "ice")
    if key in ("skin", "nose"):                              # a warm face sheds most of the water and ice
        wet, ice = wet * .3, ice * .35
    if wet and porous:
        colour = blend(colour, [c * .42 for c in base[:3]] + [1], ramp(noise(3), .3, .6, .45 * wet, 1 * wet))
        rough *= 1 - .62 * wet
    shader.inputs["Roughness"].default_value = rough
    if ice and porous:
        facing = nodes.new("ShaderNodeSeparateXYZ")
        link(nodes.new("ShaderNodeNewGeometry").outputs["Normal"], facing.inputs[0])
        patch = nodes.new("ShaderNodeMath")                  # frost gathers on top and in patches
        patch.operation = "ADD"
        link(ramp(facing.outputs[2], -.35, .75, 0, .85), patch.inputs[0])
        link(ramp(noise(22, 8), .35, .65, 0, .28), patch.inputs[1])
        colour = blend(colour, srgb("dfe9ef"), ramp(patch.outputs[0], .40, .95, 0, .9 * ice))
    if key == "ice":
        shader.inputs["Transmission Weight"].default_value = .45
    link(colour, shader.inputs["Base Color"])
    if wear:
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = .12 * wear, .002
        link(noise(180, 3), bump.inputs["Height"])
        link(bump.outputs[0], shader.inputs["Normal"])
    if key == "metal":
        shader.inputs["Metallic"].default_value = 1
    return mat
