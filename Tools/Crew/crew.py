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
    "teeth": ("f3ecdc", .35, 0), "white": ("f7f3ea", .22, 0), "iris": ("1d1512", .15, 0), "metal": ("8a8d8e", .35, .3), "ice": ("cfe4ee", .12, 0), "gold": ("e2a92c", .22, .2), "lens": ("8fc7d6", .08, 0),
    "wool": ("f0e6d2", .9, .5), "stripe": ("2b5a8c", .9, .5), "hat": ("2c4a78", .85, .5), "hat2": ("f0e6d2", .85, .5),
    "oil": ("f2b418", .3, .7), "navy": ("22304c", .7, .5), "orange": ("ef5a1c", .45, .8), "strap": ("33363b", .7, .5),
    "duck": ("f7cf2b", .3, .3), "scarf": ("c8372d", .9, .5), "scale": ("9fb9c4", .2, .3), "back": ("23636b", .22, .5),
    "crab": ("cf4a26", .4, .6), "flipper": ("1f9fb0", .35, .6),
    "grip": ("008987", .6, .6), "band": ("f2b52a", .5, .4),
}

# The build every part is designed on. A SHAPE then stretches bones and mesh together, so clothes fit all of them.
BASE = dict(head=1.15, limb=1.0, brow=1.0, eye=1.0, beard=1.0, glove=1.14, nose=1.0)

# Body shapes. Each entry is bone -> (width, depth, height) for the torso and head, or (thickness, length) for limbs.
# Numbers are multipliers. A name without .L or .R covers both sides. "raise" lifts the whole body so the soles stay on deck.
SHAPES = {
    "Barrel": {"hips": (1.22, 1.32, .92), "spine": (1.36, 1.55, .95), "chest": (1.22, 1.26, .95), "neck": (1.3, 1.3, .55), "head": (1.20, 1.12, .94),
               "thigh": (1.12, .64), "shin": (1.12, .70), "foot": (1.25, 1.25), "arm": (1.18, .95), "forearm": (1.20, .95), "hand": (1.38, 1.38),
               "nose": (1.75, 1.35, 1.45), "eye.L": (1.42, 1.3, 1.42), "eye.R": (1.08, 1.1, 1.08), "brow": (1.15, 1.2, 1.7), "jaw": (1.10, 1.10, 1.12), "ear": (1.4, 1.4, 1.4)},
    "Beanpole": {"hips": (.80, .84, 1.0), "spine": (.70, .76, 1.10), "chest": (.80, .80, 1.06), "neck": (.9, .9, 2.3), "head": (.88, .96, 1.20),
                 "thigh": (.72, 1.0), "shin": (.76, 1.04), "foot": (1.32, 1.32), "arm": (.76, 1.04), "forearm": (.80, 1.02), "hand": (1.42, 1.42),
                 "nose": (.95, 2.1, 1.15), "eye.L": (1.18, 1.2, 1.34), "eye.R": (1.28, 1.25, 1.52), "brow": (.95, 1.2, 1.5), "jaw": (.86, .98, 1.22), "ear": (1.7, 1.2, 1.7)},
    "Nugget": {"hips": (1.02, 1.05, .76), "spine": (1.0, 1.10, .72), "chest": (.94, 1.0, .74), "neck": (1.0, 1.0, .5), "head": (1.44, 1.32, 1.34),
               "thigh": (1.05, .58), "shin": (1.08, .62), "foot": (1.42, 1.42), "arm": (.98, 1.0), "forearm": (1.04, 1.0), "hand": (1.5, 1.5),
               "nose": (1.15, .9, .95), "eye.L": (1.34, 1.25, 1.34), "eye.R": (1.58, 1.4, 1.58), "brow": (1.1, 1.1, 1.8), "jaw": (1.02, 1.0, .96), "ear": (1.3, 1.3, 1.3)},
}

# Things to wear. One choice per slot, any mix. Each name is a function below, slot first: hat_beanie, hair_walrus and so on.
WARDROBE = {
    "outfit": ("raincoat", "sweater", "lifevest"),
    "hat": ("none", "cap", "beanie", "souwester", "captain", "bucket", "mackerel", "crab"),
    "hair": ("none", "beard", "walrus", "chops", "braids"),
    "eyewear": ("none", "goggles", "patch", "glasses"),
    "boots": ("boots", "flippers"),
    "extra": ("none", "duck", "scarf"),
}

# Whole characters: a shape, an outfit and dyes. dye: PAINT entry -> hex colour.
LOOKS = {
    "Barrel": dict(shape="Barrel", outfit="raincoat", hat="cap", hair="beard", eyewear="none", boots="boots", extra="none", dye={}),
    "Beanpole": dict(shape="Beanpole", outfit="sweater", hat="beanie", hair="walrus", eyewear="none", boots="boots", extra="scarf",
                     dye={"bib": "e8641e", "cuff": "ee7a35", "wool": "f0e6d2", "stripe": "2b5a8c", "hat": "c8372d", "hat2": "f0e6d2", "beard": "b5531f",
                          "brow": "8f3f16", "glove": "2f8f6b", "scarf": "e3b23c"}),
    "Nugget": dict(shape="Nugget", outfit="lifevest", hat="mackerel", hair="none", eyewear="goggles", boots="flippers", extra="none",
                   dye={"bib": "2f7f86", "cuff": "3a949b", "wool": "e9c13b", "stripe": "2d3a52", "skin": "a86a48", "nose": "9a5138", "brow": "2a1c18", "beard": "2a1c18", "glove": "d9482b"}),
}
# Three more, so that six players all look different.
LOOKS.update({
    "Skipper": dict(shape="Barrel", outfit="sweater", hat="captain", hair="chops", eyewear="none", boots="boots", extra="none",
                    dye={"bib": "26436b", "cuff": "31548a", "wool": "f0e6d2", "stripe": "b3352c", "beard": "6b4a32", "brow": "4f3422", "glove": "c98f2c"}),
    "Stretch": dict(shape="Beanpole", outfit="raincoat", hat="bucket", hair="none", eyewear="glasses", boots="flippers", extra="none",
                    dye={"coat": "4f8f4a", "lining": "2c4a2c", "bib": "7a4a9c", "cuff": "8d5bb0", "skin": "8a5638", "nose": "7a4630", "brow": "241a16", "beard": "241a16",
                         "glove": "e8c33a", "flipper": "e2572b"}),
    "Pebble": dict(shape="Nugget", outfit="sweater", hat="crab", hair="braids", eyewear="patch", boots="boots", extra="duck",
                   dye={"bib": "b8402e", "cuff": "cc5341", "wool": "8fc1b5", "stripe": "2f5f63", "beard": "d9922e", "brow": "a8661a", "glove": "5a3f8f"}),
})
for _look in list(LOOKS.values()):
    _look.update({k: v for k, v in BASE.items() if k not in _look})
    _look["grip"] = BASE["glove"] * SHAPES[_look["shape"]]["hand"][0]        # finished glove size, for closing hands on things


def base_joints(look):
    """Return {bone: (head, tail, parent)} before the shape is applied, in a relaxed A pose."""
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
                ("lip", V((.058, -.135, 1.505)), V((.058, -.17, 1.505)), "head"), ("ear", V((.104, .0, 1.595)), V((.14, .0, 1.595)), "head")):
            out[n(bone)] = (f(a), f(b), parent)
    out["jaw"] = (face(look, V((0, -.005, 1.535))), face(look, V((0, -.12, 1.44))), "head")
    out["nose"] = (face(look, V((0, -.12, 1.590))), face(look, V((0, -.19, 1.575))), "head")
    out["tongue"] = (face(look, V((0, -.06, 1.476))), face(look, V((0, -.12, 1.476))), "jaw")
    out["belly"] = (V((0, -.05, 1.00)), V((0, -.17, .98)), "spine")
    return out


def stretch(look):
    """Return {bone: 3x3 matrix}, how the look's shape scales each bone's flesh about its joint."""
    shape, J = SHAPES.get(look.get("shape"), {}), base_joints(look)
    out = {}
    for bone, (a, b, parent) in J.items():
        stem = bone.split(".")[0].rstrip("123")
        size = shape.get(bone) or shape.get(stem)
        if stem in ("index", "middle", "ring", "pinky", "thumb"):
            size = shape.get("hand")
        elif stem in ("lidU", "lidD"):
            size = shape.get("eye." + bone[-1])
        elif stem == "toe":
            size = shape.get("foot")
        elif stem == "clavicle":
            size = shape.get("chest")
        elif stem == "lip":
            size = shape.get("head")
        elif stem in ("tongue", "belly"):
            size = shape.get({"tongue": "jaw", "belly": "spine"}[stem])
        size = size or (1, 1, 1)
        if len(size) == 2:                                   # thickness and length about the bone's own axis
            along = (b - a).normalized()
            m = Matrix.Identity(3) * size[0]
            for i in range(3):
                for j in range(3):
                    m[i][j] += (size[1] - size[0]) * along[i] * along[j]
            out[bone] = m
        else:
            out[bone] = Matrix.Diagonal(size)
    return out


def joints(look):
    """Return {bone: (head, tail, parent)} of the finished character, standing on z=0."""
    base, size = base_joints(look), stretch(look)
    out = {}
    def place(bone):
        """Work out a bone after its parent, because a wide chest pushes the shoulders out."""
        if bone in out:
            return
        a, b, parent = base[bone]
        if parent:
            place(parent)
            at = out[parent][0] + size[parent] @ (a - base[parent][0])
        else:
            at = a.copy()
        out[bone] = (at, at + size[bone] @ (b - a), parent)
    for bone in base:
        place(bone)
    drop = V((0, 0, (size["foot.L"] @ (base["foot.L"][0] * 1))[2] - out["foot.L"][0].z))   # soles back onto the deck
    return {k: (a + (drop if k != "root" else V()), b + (drop if k != "root" else V()), c) for k, (a, b, c) in out.items()}


def fit(look, m):
    """Move every point of a finished mesh from the base build to the look's shape, following its weights."""
    base, size, new = base_joints(look), stretch(look), joints(look)
    for i, v in enumerate(m.points):
        total, at = sum(m.weights[i].values()), V((0, 0, 0))
        for bone, share in m.weights[i].items():
            at += (new[bone][0] + size[bone] @ (v - base[bone][0])) * (share / total)
        m.points[i] = at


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


def pieces(look):
    """Return {slot: Mesh} for one character on the base build, before fit()."""
    J, out = base_joints(look), {}
    def piece(slot, make):
        m = out[slot] = Mesh()
        make(m, look, J)
    piece("head", skull)
    piece("legs", lambda m, l, j: [trousers(m, l, j, s) for s in (1, -1)])
    piece("hands", lambda m, l, j: [gloves(m, l, j, s) for s in (1, -1)])
    for slot in WARDROBE:
        name = look[slot]
        assert name in WARDROBE[slot], (slot, name)
        if name != "none":
            piece(slot, globals()[f"{slot}_{name}"])
    return out


def build(look, name="Deckhand", extra=None):
    """Make the skeleton and one skinned mesh of everything worn. look: one entry of LOOKS.
    extra: "ice" for icicles or "grips" for handling gloves, added after the body. Returns (rig, body)."""
    J = joints(look)
    m = Mesh()
    parts = pieces(look)
    if extra:
        parts[extra] = Mesh()
        {"ice": lambda q: icicles(q, look, base_joints(look), V()), "grips": lambda q: grips(q, look, base_joints(look))}[extra](parts[extra])
    for part in parts.values():
        fit(look, part)
        first = len(m.points)
        m.points += part.points
        m.weights += part.weights
        m.faces += [tuple(first + i for i in f) for f in part.faces]
        m.paints += part.paints

    data = bpy.data.meshes.new(name)
    data.from_pydata(m.points, [], m.faces)
    keys = list(PAINT)
    for key in keys:
        data.materials.append(material(key, look["dye"].get(key)))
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


def drape(lift):
    """Return the function that weights torso cloth. lift: torso height change."""
    def cloth(v):
        """Weights of the coat at a point: thighs carry the skirt, then hips, spine and chest."""
        z = v.z - lift.z
        if z < .80:
            t = .55 * smooth(.80, .60, z) * min(1, abs(v.x) / .08)       # share of the nearer thigh
            return mix("hips", "thigh.L" if v.x > 0 else "thigh.R", t)
        if z < 1.0:
            return mix("hips", "spine", smooth(.82, 1.0, z))
        if z < 1.22:
            t = smooth(1.0, 1.22, z)
            soft = .5 * smooth(-.02, -.14, v.y) * (1 - t)            # the front of the belly can wobble
            return {"spine": (1 - t) * (1 - soft), "chest": t, "belly": (1 - t) * soft}
        w = {"chest": 1.0}
        t = smooth(.13, .24, abs(v.x)) * .55
        return mix("chest", "arm.L" if v.x > 0 else "arm.R", t) if t else w

    return cloth


def seat(m, lift):
    """Trouser seat and waist."""
    m.loft([oval(V((0, .01, z)) + lift, rx, ry, 10, .5, .85) for z, rx, ry in ((.70, .17, .125), (.80, .20, .14), (.93, .18, .135))],
           "bib", [{"hips": 1}] * 3)


def outfit_raincoat(m, look, J):
    """Long coat with a collar and a hood. The hood is up under a cap and down under any other hat."""
    lift, cloth = V(), drape(V())
    seat(m, lift)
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

    for s in (1, -1):
        sleeve(m, look, J, s, "coat")
    hood(m, look, up=look["hat"] in ("cap", "none"))


def trousers(m, look, J, s):
    """One trouser leg. s: +1 left, -1 right. Limbs are designed on the left and mirrored."""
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


def boots_boots(m, look, J):
    """Two chunky sea boots."""
    for s in (1, -1):
        side = "L" if s > 0 else "R"
        n = lambda b: f"{b}.{side}"
        left = lambda b, end=0: V((J[n(b)][end].x * s, J[n(b)][end].y, J[n(b)][end].z))     # joint as if on the left
        flip = lambda ring: [V((v.x * s, v.y, v.z)) for v in ring]
        # Boot: a chunky shoe block on a thick sole with a heel notch.
        c = left("foot").x + .004                                # middle of the boot
        foot = lambda v: {n("toe"): 1} if v.y < -.10 else {n("foot"): 1}
        upper = [(c + x, y, z) for x, y, z in (
            (-.062, .098, .05), (.062, .098, .05), (-.066, -.13, .05), (.070, -.13, .05), (-.048, -.175, .05), (.052, -.175, .05),
            (-.056, .088, .13), (.056, .088, .13), (-.044, .062, .19), (.044, .062, .19), (-.044, -.030, .19), (.044, -.030, .19),
            (-.052, -.125, .105), (.056, -.125, .105), (-.042, -.168, .085), (.046, -.168, .085))]
        upper = [(c + (x - c) * 1.13, .02 + (y - .02) * 1.1, z * 1.06) for x, y, z in upper]
        m.hull(flip([V(v) for v in upper]), "boot", lambda v: {n("toe"): .7, n("foot"): .3} if v.y < -.11 else {n("foot"): 1})
        for y0, y1, z in ((.118, .034, 0), (.030, -.105, .014), (-.105, -.206, 0)):    # heel, waist and toe of the sole
            w = .083 if y0 != .030 else .078
            m.hull(flip([V((c + x * w, y, h)) for x in (-1, 1) for y in (y0, y1 if y1 > -.2 or abs(x) < 1 else y1 + .012) for h in (z, .055)]),
                   "sole", foot)


def sleeve(m, look, J, s, paint, cuff="coat"):
    """One sleeve. paint: PAINT key, or a function of ring and side. cuff: paint of the turned-back end."""
    side = "L" if s > 0 else "R"
    n = lambda b: f"{b}.{side}"
    left = lambda b, end=0: V((J[n(b)][end].x * s, J[n(b)][end].y, J[n(b)][end].z))     # joint as if on the left
    flip = lambda ring: [V((v.x * s, v.y, v.z)) for v in ring]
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
    m.loft([ring(a, d, r, w) for a, d, r, w, _ in parts], paint, [p[4] for p in parts], rough=.004)
    fold = [(.58, .082), (.58, .092), (.93, .098), (.94, .080), (.72, .066)]
    m.loft([ring(elbow.lerp(wrist, t), fore, r, 1.05) for t, r in fold], lambda i, j: "lining" if i == 3 else cuff,
           [{n("forearm"): 1}] * 5, rough=.0015)


def gloves(m, look, J, s):
    """One glove with separate fingers."""
    side = "L" if s > 0 else "R"
    n = lambda b: f"{b}.{side}"
    left = lambda b, end=0: V((J[n(b)][end].x * s, J[n(b)][end].y, J[n(b)][end].z))     # joint as if on the left
    flip = lambda ring: [V((v.x * s, v.y, v.z)) for v in ring]
    wrist = left("hand")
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


def only(bone):
    return {bone: 1}


def heads(look):
    """Return two helpers that place designed head points: F for a list, both for a list to mirror left to right."""
    F = lambda pts: [face(look, v) for v in pts]
    both = lambda pts: F([V(v) for v in pts] + [V((-v[0], v[1], v[2])) for v in pts if abs(v[0]) > 1e-6])
    return F, both


def one_side(look, s):
    """Return a helper that places left-side head points on side s."""
    return lambda pts: [face(look, V((v[0] * s, v[1], v[2]))) for v in pts]


def lips(look, side):
    """Weights for hair on the upper lip: the outer end follows the corner of the mouth."""
    return lambda v: mix("head", f"lip.{side}", smooth(.012, .062, abs(v.x) / look["head"]))


def bowl(m, look, paint, rows, grow=1.0, rough=.004):
    """A shell from ear to ear with the lower lip as its front edge: a bare jaw or a beard.
    rows: (half width, reach forward, height at the front, height at the ears, middle), top to bottom. grow: size below the lip."""
    def weigh(v):
        """The jaw carries the middle, the head holds the ends at the ears."""
        x = abs(v.x) / look["head"]
        z = (v.z - NECK.z) / look["head"] + NECK.z
        ear = smooth(.085, .118, x) * smooth(1.44, 1.52, z)
        corner = smooth(.035, .06, x) * smooth(.105, .075, x) * smooth(1.46, 1.50, z) * .6
        return {"head": ear, "jaw": max(0, 1 - ear - corner), "lip.L" if v.x > 0 else "lip.R": corner}
    grid = []
    for i, (rx, ry, zf, ze, y0) in enumerate(rows):
        line = []
        k = grow if i > 1 else 1
        for q in (-102, -70, -43, -16, 16, 43, 70, 102):     # degrees round the face, 0 at the front
            r = math.radians(q)
            z = zf + (ze - zf) * smooth(35, 90, abs(q))
            if i >= 2:
                z = 1.50 + (z - 1.50) * grow
            line.append(face(look, V((rx * math.sin(r) * k, y0 - ry * math.cos(r) * k, z))))
        # close the ring behind the chin so the shell is solid
        grid.append(line + [face(look, V((-.04, .035, ze - .02))), face(look, V((.04, .035, ze - .02)))])
    m.loft(grid, lambda i, j: "mouth" if i == 0 and 1 <= j <= 5 else paint, [weigh] * len(grid), rough=rough)


def skull(m, look, J):
    """Bare head: skin, ears, googly eyes, brows, nose, jaw, teeth and tongue."""
    F, both = heads(look)
    head_ = only("head")
    m.hull(both([(.055, -.118, 1.675), (.096, -.085, 1.665), (.112, .02, 1.66), (.112, .03, 1.52), (.108, -.060, 1.572),
                 (.082, -.108, 1.562), (.030, -.130, 1.558), (.030, -.122, 1.625), (.045, -.110, 1.535), (.095, -.035, 1.51),
                 (.075, .11, 1.68), (.075, .11, 1.53), (.05, -.05, 1.78), (.05, .08, 1.79)]), "skin", head_)
    m.hull(both([(.052, -.126, 1.558), (.060, -.118, 1.516), (.018, -.141, 1.518), (.018, -.136, 1.556), (.055, -.06, 1.56), (.055, -.06, 1.52)]), "skin", head_)  # upper lip
    m.hull(both([(.075, -.060, 1.545), (.060, -.045, 1.45), (.075, .02, 1.54), (.050, .02, 1.44)]), "mouth", head_)
    m.loft([[face(look, v) for v in oval((0, .012, z), .062, .06, 8)] for z in (1.33, 1.47)], "skin", [mix("chest", "neck", .5), head_])
    # Hair round the back, below any hat.
    m.hull(both([(.118, .005, 1.665), (.121, .02, 1.56), (.10, .125, 1.67), (.095, .120, 1.52), (.04, .140, 1.66), (.04, .132, 1.50), (.10, .03, 1.52)]), "beard", head_)

    for s in (1, -1):
        side = "L" if s > 0 else "R"
        bone = lambda b: {f"{b}.{side}": 1}
        S = one_side(look, s)
        ball = .0315                                         # eyeball radius
        dome = lambda r, lo, hi, rows=5, n=10: [EYE + V((r * math.cos(e) * math.cos(q), r * math.cos(e) * math.sin(q), r * math.sin(e)))
                                                for e in [lo + (hi - lo) * i / (rows - 1) for i in range(rows)]
                                                for q in [2 * math.pi * (j + .5) / n for j in range(n)]]
        m.hull(S(dome(ball, -math.pi / 2, math.pi / 2, 7, 12)), "white", bone("eye"))
        disc = lambda r, y: [EYE + V((r * math.cos(q), y, r * math.sin(q))) for q in [2 * math.pi * j / 8 for j in range(8)]]
        m.hull(S(disc(.0118, -math.sqrt(ball ** 2 - .0118 ** 2) + .002) + disc(.0085, -ball - .0012)), "iris", bone("eye"))
        glint = V((.004 * s, 0, .0048))                      # both eyes catch the light on the same side
        m.hull(S([v + glint for v in disc(.0028, -ball - .0024) + disc(.0028, -ball + .002)]), "teeth", bone("eye"))
        m.hull(S(dome(ball * 1.10, 0, math.pi / 2)), "skin", bone("lidU"))
        m.hull(S(dome(ball * 1.09, -math.pi / 2, 0)), "skin", bone("lidD"))
        c = V((.050, -.147, 1.649))                          # middle of the brow
        m.hull(S([c + V(v) for v in ((-.034, -.010, -.007), (-.034, -.010, .010), (.004, -.016, .015), (.004, -.016, -.007), (.036, .010, .004),
                                     (.036, .010, -.011), (-.034, .022, -.007), (-.034, .022, .010), (.036, .036, .004), (.036, .036, -.010),
                                     (.004, .02, .013))]), "brow", bone("brow"))
        m.hull(S([(.104, -.012, 1.622), (.128, .012, 1.632), (.134, .022, 1.600), (.122, .010, 1.560), (.104, -.006, 1.560),
                  (.104, .03, 1.62), (.104, .025, 1.57)]), "nose", bone("ear"))

    base = V((0, -.12, 1.565))                               # Nose: one big wedge on its own bone
    m.hull(both([base + V(v) for v in ((.008, -.012, .062), (.014, .01, .056), (.013, -.084, .008), (.020, -.070, -.016), (.030, -.028, -.013),
                                       (.030, -.012, .010), (.028, .01, -.012), (.008, -.074, -.024))]), "nose", only("nose"))
    # Teeth hang from the head with a gap in the middle. One of them is gold. The tongue has a bone, to poke out.
    m.hull(F([(-.055, -.098, 1.516), (-.053, -.098, 1.490), (-.006, -.143, 1.516), (-.006, -.143, 1.484), (-.05, -.05, 1.514), (-.05, -.05, 1.490), (-.006, -.06, 1.514), (-.006, -.06, 1.49)]), "teeth", head_)
    m.hull(F([(.030, -.123, 1.516), (.030, -.123, 1.484), (.007, -.143, 1.516), (.007, -.143, 1.480), (.03, -.06, 1.514), (.007, -.06, 1.49)]), "teeth", head_)
    m.hull(F([(.055, -.098, 1.516), (.053, -.098, 1.490), (.032, -.121, 1.516), (.032, -.121, 1.486), (.05, -.05, 1.514), (.03, -.05, 1.49)]), "gold", head_)
    m.hull(both([(.026, -.05, 1.484), (.028, -.110, 1.486), (.014, -.132, 1.488), (.026, -.05, 1.468), (.024, -.112, 1.470), (.012, -.130, 1.474)]), "tongue", only("tongue"))
    bowl(m, look, "skin", [(.084, .092, 1.470, 1.535, -.030), (.112, .112, 1.500, 1.578, -.030), (.113, .124, 1.452, 1.505, -.024),
                           (.094, .124, 1.405, 1.455, -.020), (.050, .090, 1.378, 1.425, -.022)], rough=.002)


def moustache(m, look, size=1.0, droop=0.0, paint="beard"):
    """Two halves of a moustache. size: thickness and spread. droop: how far the tips hang, in metres."""
    for s in (1, -1):
        side = "L" if s > 0 else "R"
        w = size
        m.hull(one_side(look, s)([(0, -.150, 1.545), (0, -.150 - .020 * w, 1.531), (0, -.160, 1.512), (.030, -.150 - .018 * w, 1.546), (.040, -.150 - .020 * w, 1.510 - .1 * droop),
                                  (.078 * w, -.128, 1.518 - .3 * droop), (.084 * w, -.120, 1.486 - droop), (.062 * w, -.150, 1.488 - droop), (.074, -.105, 1.535), (0, -.11, 1.545),
                                  (.075, -.09, 1.49), (0, -.12, 1.514)]), paint, lips(look, side))


def sideburns(m, look):
    for s in (1, -1):
        m.hull(one_side(look, s)([(.098, -.066, 1.640), (.117, -.045, 1.650), (.116, .0, 1.645), (.100, -.088, 1.560), (.123, -.055, 1.530),
                                  (.121, .0, 1.520), (.095, 0, 1.52), (.095, 0, 1.64)]), "beard", only("head"))


BEARD = [(.084, .098, 1.474, 1.535, -.030), (.120, .128, 1.500, 1.578, -.030), (.134, .152, 1.450, 1.500, -.024),
         (.122, .152, 1.392, 1.445, -.018), (.074, .118, 1.345, 1.400, -.022)]     # rows for bowl()


def hair_beard(m, look, J):
    """The big square beard from the design picture."""
    sideburns(m, look), moustache(m, look), bowl(m, look, "beard", BEARD, rough=.005)


def hair_walrus(m, look, J):
    """An enormous drooping moustache over a bare chin."""
    sideburns(m, look), moustache(m, look, 1.5, .055)


def hair_chops(m, look, J):
    """Mutton chops: two puffs of whisker and nothing on the chin."""
    sideburns(m, look)
    for s in (1, -1):
        m.hull(one_side(look, s)([(.108, -.07, 1.585), (.150, -.03, 1.570), (.172, -.02, 1.515), (.160, -.05, 1.455), (.112, -.10, 1.470), (.085, -.128, 1.500),
                                  (.115, .03, 1.57), (.13, .03, 1.48), (.09, -.05, 1.46)]), "beard", mix("head", "jaw", .45), rough=.006)


def hair_braids(m, look, J):
    """A short beard with two braids and brass rings."""
    sideburns(m, look), moustache(m, look, 1.15, .02), bowl(m, look, "beard", BEARD, .92)
    for s in (1, -1):
        for i in range(4):                                   # four knots, each smaller and lower
            c, r = V((s * (.040 + .008 * i), -.150 + .004 * i, 1.365 - .042 * i)), .031 - .004 * i
            m.hull([face(look, v) for v in oval(c + V((0, 0, .024)), r * .6, r * .6, 6) + oval(c, r, r, 6, 0) + oval(c - V((0, 0, .022)), r * .55, r * .55, 6)],
                   "beard" if i < 3 else "gold", only("jaw"))


def crown(m, look, paint, rows, rough=.0015):
    """A hat's round part. rows: (height, half width, half depth, shift back)."""
    m.loft([[face(look, v) for v in oval((0, .012 + d, z), rx, ry, 10)] for z, rx, ry, d in rows], paint, [only("head")] * len(rows), rough=rough)


def hat_cap(m, look, J):
    """Cream cap with a blue brim, from the design picture."""
    F, both = heads(look)
    crown(m, look, "crown", [(1.655, .124, .136, 0), (1.72, .124, .137, 0), (1.775, .104, .115, -.006), (1.805, .055, .062, -.012)])
    m.hull(F(oval((0, -.02, 1.807), .012, .012, 6) + oval((0, -.02, 1.818), .009, .009, 6)), "brim", only("head"))
    edge = [(.115, -.075, 1.697), (.108, -.118, 1.702), (.082, -.182, 1.698), (.040, -.214, 1.704), (0, -.220, 1.707), (0, -.10, 1.726)]
    m.hull(both(edge + [(x, y, z - .013) for x, y, z in edge] + [(.06, -.12, 1.721)]), "brim", only("head"))
    badge = [V((.017 * math.cos(q), -.128 + .012 * math.sin(q), 1.748 + .017 * math.sin(q))) for q in [math.pi * j / 3 for j in range(6)]]
    m.hull(F(badge + [v + V((0, -.008, .001)) for v in badge]), "brim", only("head"))


def hat_beanie(m, look, J):
    """Tall knitted hat that flops to one side, with a pom-pom."""
    F, _ = heads(look)
    rows = [(1.668, .126, .138, 0, 0), (1.670, .137, .149, 0, 0), (1.728, .140, .152, 0, 0), (1.730, .127, .138, 0, 0),
            (1.785, .118, .128, .004, .006), (1.835, .088, .094, .016, .022), (1.868, .044, .046, .034, .048)]
    m.loft([F(oval((x, .012 + d, z), rx, ry, 12)) for z, rx, ry, d, x in rows],
           lambda i, j: "hat2" if i < 3 and j % 2 else ("hat" if i != 4 else "hat2"), [only("head")] * len(rows), rough=.001)
    c = V((.050, .055, 1.898))
    m.hull(F(oval(c + V((0, 0, .032)), .020, .020, 6) + oval(c + V((0, 0, .012)), .042, .042, 7) + oval(c - V((0, 0, .016)), .040, .040, 7, 0) + oval(c - V((0, 0, .034)), .018, .018, 6)),
           "hat2", only("head"), rough=.004)


def hat_souwester(m, look, J):
    """Yellow oilskin rain hat, short in front and long behind."""
    F, _ = heads(look)
    ring = lambda k, z, drop: F([V((v.x, v.y + (.050 if v.y > .05 else 0) * k, z - drop * smooth(-.05, .20, v.y))) for v in oval((0, .012, 0), .120 + .075 * k, .132 + .065 * k, 12)])
    m.loft([ring(0, 1.690, 0), ring(1, 1.672, .10), ring(1, 1.684, .10), ring(0, 1.712, 0), F(oval((0, .012, 1.780), .112, .122, 12)), F(oval((0, .012, 1.822), .062, .068, 12))],
           "oil", [only("head")] * 6, rough=.0015)


def hat_captain(m, look, J):
    """Captain's hat, far too big, with a gold badge."""
    F, both = heads(look)
    crown(m, look, lambda i, j: "navy" if i < 2 else "white", [(1.672, .126, .139, 0), (1.735, .130, .143, 0), (1.738, .142, .156, 0), (1.800, .182, .196, .008), (1.828, .165, .178, .012), (1.835, .05, .06, .012)])
    edge = [(.112, -.085, 1.690), (.085, -.165, 1.672), (.040, -.192, 1.668), (0, -.196, 1.668), (.09, -.08, 1.70)]
    m.hull(both(edge + [(x, y, z - .010) for x, y, z in edge]), "strap", only("head"))
    m.hull(both([(0, -.150, 1.778), (.026, -.146, 1.758), (.018, -.140, 1.722), (0, -.138, 1.710), (0, -.166, 1.755), (.012, -.160, 1.735)]), "gold", only("head"))


def hat_bucket(m, look, J):
    """An orange bait bucket worn upside down, handle and all."""
    F, _ = heads(look)
    crown(m, look, "orange", [(1.665, .150, .160, 0), (1.665, .162, .172, 0), (1.690, .162, .172, 0), (1.692, .150, .160, 0), (1.90, .122, .130, .01), (1.905, .112, .12, .01)], rough=.001)
    for i in range(8):                                       # wire handle hanging over the brow
        a, b = (math.pi * (k / 8) for k in (i, i + 1))
        p, q = (V((.160 * math.cos(t), -.02 - .165 * math.sin(t), 1.700 - .012 * math.sin(t))) for t in (a, b))
        m.hull(F(oval(p, .005, .005, 4) + oval(p + V((0, 0, .008)), .005, .005, 4) + oval(q, .005, .005, 4) + oval(q + V((0, 0, .008)), .005, .005, 4)), "metal", only("head"))


def hat_mackerel(m, look, J):
    """A whole mackerel lying across the head, still surprised."""
    F, _ = heads(look)
    x, z = V((0, 1, 0)), V((0, 0, 1))
    body = [(-.31, .010, .014, .020), (-.27, .030, .040, .010), (-.17, .052, .066, 0), (-.03, .060, .074, .004), (.10, .046, .056, .000), (.21, .022, .026, -.022), (.27, .010, .012, -.040)]
    rings = [F(oval((s, -.005, 1.845 + up), w, h, 8, .5, 1, (x, z))) for s, w, h, up in body]     # nose at the character's right
    m.loft(rings, lambda i, j: "back" if j in (0, 1, 2, 3) and i else "scale", [only("head")] * len(rings), rough=.001)
    m.hull(F([V((s, y, 1.845 + h)) for s, h in ((.26, -.040), (.35, .035), (.33, -.03), (.36, -.115)) for y in (-.011, .001)]), "back", only("head"))
    m.hull(F([V((s, y, 1.845 + h)) for s, h in ((-.07, .065), (.02, .125), (.05, .062)) for y in (-.009, -.001)]), "back", only("head"))
    for y in (-1, 1):                                        # eyes on both sides
        c = V((-.232, -.005 + y * .040, 1.868))
        d = V((0, y, 0))
        m.hull(F(oval(c, .021, .021, 8, axes=(V((1, 0, 0)), z)) + oval(c + d * .012, .015, .015, 8, axes=(V((1, 0, 0)), z))), "white", only("head"))
        m.hull(F(oval(c + d * .010, .010, .010, 6, axes=(V((1, 0, 0)), z)) + oval(c + d * .015, .008, .008, 6, axes=(V((1, 0, 0)), z))), "iris", only("head"))
    m.loft([F(oval((0, .012, h), .124 - g, .136 - g, 10)) for h, g in ((1.690, 0), (1.76, .010), (1.80, .045))], "strap", [only("head")] * 3)   # knit cap it is tied to


def hat_crab(m, look, J):
    """A crab that has moved in."""
    F, both = heads(look)
    m.hull(F(oval((0, 0, 1.758), .155, .110, 10) + oval((0, .005, 1.808), .105, .075, 8) + oval((0, 0, 1.733), .110, .085, 8)), "crab", only("head"), rough=.004)
    for s in (1, -1):
        S = one_side(look, s)
        m.hull(S(oval((.035, -.095, 1.788), .008, .008, 5) + oval((.040, -.115, 1.853), .007, .007, 5)), "crab", only("head"))
        c = V((.040, -.116, 1.863))
        m.hull(S(oval(c, .021, .021, 8) + oval(c + V((0, 0, .015)), .014, .014, 8) + oval(c - V((0, 0, .015)), .014, .014, 8)), "white", only("head"))
        m.hull(S([c + V((dx, -.021, dz)) for dx, dz in ((-.007, 0), (.007, 0), (0, .009), (0, -.009))] + [c + V((dx, -.010, dz)) for dx, dz in ((-.009, 0), (.009, 0), (0, .011), (0, -.011))]), "iris", only("head"))
        for i in range(3):                                   # legs gripping the head
            y = -.045 + .055 * i
            m.hull(S([(.125, y, 1.773), (.125, y + .018, 1.758), (.160, y + .006, 1.758), (.160, y + .020, 1.743), (.12, y, 1.753)]), "crab", only("head"))
            m.hull(S([(.154, y + .004, 1.760), (.164, y + .020, 1.746), (.122, y + .010, 1.675), (.148, y, 1.748)]), "crab", only("head"))
        m.hull(S([(.110, -.085, 1.778), (.110, -.070, 1.758), (.185, -.130, 1.803), (.185, -.110, 1.783), (.175, -.135, 1.788)]), "crab", only("head"))
        m.hull(S([(.165, -.120, 1.788), (.215, -.110, 1.808), (.235, -.120, 1.858), (.225, -.130, 1.913), (.195, -.125, 1.858), (.170, -.145, 1.808), (.20, -.09, 1.838)]), "crab", only("head"))
        m.hull(S([(.168, -.128, 1.820), (.180, -.130, 1.848), (.178, -.128, 1.898), (.160, -.128, 1.843), (.17, -.11, 1.838)]), "crab", only("head"))


def eyewear_goggles(m, look, J):
    """Diving mask, pushed down over one brow. The lens is a rim only, so the eyes stay readable."""
    F, both = heads(look)
    def rim(k, y, z=0):
        return [V((x * k, y, 1.606 + (h + z) * k)) for x, h in ((-.098, .030), (-.070, .052), (.070, .052), (.098, .030), (.098, -.022), (.066, -.040), (.028, -.020), (-.028, -.020), (-.066, -.040), (-.098, -.022))]
    m.loft([F(rim(1.0, -.100)), F(rim(1.12, -.104)), F(rim(1.12, -.160)), F(rim(1.0, -.166)), F(rim(.97, -.110))], "orange", [only("head")] * 5, caps=(False, False))
    m.loft([F(oval((0, .012, z), .121 + g, .133 + g, 12)) for z, g in ((1.590, 0), (1.592, .009), (1.620, .009), (1.622, 0))], "strap", [only("head")] * 4)


def eyewear_patch(m, look, J):
    """Eye patch over the right eye."""
    F, _ = heads(look)
    c = V((-.048, -.152, 1.602))
    m.hull(F([c + V(v) for v in ((-.036, .016, .024), (.030, 0, .026), (.034, 0, 0), (.004, -.004, -.036), (-.034, .014, -.012), (0, -.016, 0), (-.03, .05, .02), (.03, .05, .02), (0, .05, -.03))]), "strap", only("head"))
    a, b = V((-.110, -.080, 1.622)), V((.100, -.095, 1.690))
    m.hull(F([a, a + V((0, .01, -.012)), V((-.03, -.136, 1.650)), V((-.03, -.136, 1.638)), V((-.02, -.10, 1.644))]), "strap", only("head"))
    m.hull(F([b, b + V((0, .01, -.012)), V((-.035, -.136, 1.640)), V((-.030, -.136, 1.626)), V((0, -.10, 1.640))]), "strap", only("head"))


def eyewear_glasses(m, look, J):
    """Thick round glasses."""
    F, _ = heads(look)
    for s in (1, -1):
        S = one_side(look, s)
        ring = lambda r, y: S([V((.050 + r * math.cos(q), y, 1.602 + r * math.sin(q))) for q in [2 * math.pi * j / 12 for j in range(12)]])
        m.loft([ring(.040, -.150), ring(.049, -.150), ring(.049, -.166), ring(.040, -.166), ring(.040, -.150)], "strap", [only("head")] * 5, caps=(False, False))
        m.hull(S([(.096, -.160, 1.612), (.096, -.160, 1.600), (.126, 0, 1.622), (.126, 0, 1.610), (.118, 0, 1.62)]), "strap", only("head"))
    m.hull(F([(x, y, z) for x in (-.012, .012) for y in (-.166, -.152) for z in (1.603, 1.613)]), "strap", only("head"))


def hood(m, look, up):
    """The coat's hood. up: over the head, or lying in folds behind the neck."""
    if not up:
        rows = [(1.345, .120, .105, .02), (1.375, .160, .140, .045), (1.420, .165, .145, .055), (1.440, .125, .115, .045), (1.40, .085, .08, .02)]
        m.loft([oval((0, .01 + d, z), rx, ry, 10) for z, rx, ry, d in rows], lambda i, j: "coat" if i < 3 else "lining", [mix("chest", "neck", .3)] * 5, rough=.006)
        return
    def weigh(v):
        return mix("chest", "head", smooth(1.36, 1.50, v.z))   # the collar stays with the coat
    def arch(y, rx, top, low, tilt, peak):
        """One opening-shaped ring, a pointed arch. y: depth. top, low: heights. tilt: how far its foot sits forward."""
        out = []
        for x, h in ((0, 1), (.62, .90), (1, .62), (1, .34), (.80, .10), (.36, 0), (-.36, 0), (-.80, .10), (-1, .34), (-1, .62), (-.62, .90)):
            z = low + (top - low) * h + (peak if h == 1 else 0)
            back = .075 * max(0, 1 - abs(h - .5) / .5) if y < 0 else 0      # the rim sweeps back past the ears
            out.append(NECK + (V((x * rx, y + back - tilt * (1 - h), z)) - NECK) * 1.06)
        return out
    outer = [arch(-.075, .182, 1.838, 1.385, .0, .016), arch(-.050, .200, 1.856, 1.365, .010, .018), arch(.060, .198, 1.848, 1.350, .01, .014),
             arch(.150, .160, 1.785, 1.360, -.03, .012), arch(.205, .085, 1.690, 1.400, -.06, .01)]
    inner = [arch(-.070, .164, 1.820, 1.402, .0, .016), arch(.04, .158, 1.820, 1.39, .01, .01), arch(.13, .125, 1.755, 1.40, -.03, .01)]
    m.loft(inner[::-1] + outer, lambda i, j: "lining" if i < 2 else "coat", [weigh] * 8, rough=.003)


def outfit_sweater(m, look, J):
    """Striped fisherman's sweater under bibs with straps."""
    cloth = drape(V())
    seat(m, V())
    rows = [(.80, .205, .155, 0), (.88, .212, .160, -.004), (.96, .214, .163, -.008), (1.04, .214, .163, -.010), (1.12, .216, .160, -.008), (1.20, .218, .150, -.002),
            (1.27, .212, .138, .006), (1.33, .185, .122, .012), (1.375, .125, .100, .014), (1.40, .090, .085, .012)]
    m.loft([oval((0, .01 + d, z), rx, ry, 12, 0, .82) for z, rx, ry, d in rows], lambda i, j: "stripe" if i % 2 else "wool", [cloth] * len(rows), rough=.002)
    m.loft([oval((0, .018, z), r, r * .95, 10) for z, r in ((1.375, .094), (1.38, .108), (1.425, .104), (1.43, .080))], "wool", [mix("chest", "neck", .5)] * 4)
    for s in (1, -1):
        sleeve(m, look, J, s, lambda i, j: "stripe" if i in (1, 3, 5) else "wool", "wool")
    # Bibs: trousers to the ribs, a front panel, and straps over the shoulders.
    m.loft([oval((0, .01 + d, z), rx, ry, 12, 0, .82) for z, rx, ry, d in ((.76, .212, .160, 0), (.88, .224, .172, -.004), (.985, .226, .175, -.008), (.990, .205, .15, -.008))], "bib", [cloth] * 4, rough=.002)
    at = lambda x, z, off: V((x, -.150 - off + .10 * abs(x) ** 1.2 + .10 * max(0, z - 1.10), z))
    m.hull([at(x, z, o) for o in (.026, -.03) for x, z in ((-.130, .97), (.130, .97), (-.120, 1.10), (.120, 1.10), (-.095, 1.215), (.095, 1.215), (0, .97), (0, 1.215))], "bib", cloth)
    m.hull([at(x, z, o) for o in (.036, 0) for x, z in ((-.050, 1.08), (.050, 1.08), (-.050, 1.165), (.050, 1.165), (0, 1.065))], "cuff", cloth)
    for s in (1, -1):
        path = [(.085, -.165, 1.19), (.098, -.140, 1.275), (.112, -.075, 1.372), (.112, .03, 1.388), (.095, .125, 1.31), (.050, .165, 1.16), (.02, .180, .98)]
        for p, q in zip(path, path[1:]):
            m.hull([V((s * (v[0] + dx), v[1] + dy, v[2] + dz)) for v in (p, q) for dx in (-.019, .019) for dy, dz in ((0, .007), (0, -.010))], "strap", cloth)
        m.hull([V((s * (.085 + x), y, 1.20 + z)) for x in (-.026, .026) for y in (-.190, -.170) for z in (-.022, .022)], "metal", cloth)


def outfit_lifevest(m, look, J):
    """Sweater and bibs with a puffy orange life vest and buckles."""
    outfit_sweater(m, look, J)
    cloth = drape(V())
    for s in (1, -1):
        for lo, hi, w in ((.985, 1.085, .205), (1.095, 1.195, .205), (1.205, 1.315, .180)):       # three fat cushions a side
            mid = (lo + hi) / 2
            pts = [V((s * x, y, z)) for z, k in ((lo, .8), (mid, 1), (hi, .8)) for x, y in ((.016, -.165 - .060 * k), (w * .62, -.150 - .055 * k), (w + .035 * k, -.055), (.018, -.12), (w, -.03))]
            m.hull(pts, "orange", cloth, rough=.003)
        m.hull([V((s * x, y, z)) for x, y, z in ((.05, -.19, 1.31), (.15, -.15, 1.30), (.065, -.10, 1.41), (.155, -.05, 1.40), (.07, .07, 1.41), (.155, .07, 1.39), (.06, .16, 1.30), (.17, .14, 1.28))], "orange", cloth)
    m.hull([V((s * x, y, z)) for s in (1, -1) for x, y, z in ((.14, .195, 1.02), (.19, .13, 1.02), (.14, .200, 1.28), (.18, .13, 1.30), (.13, .13, 1.0), (0, .215, 1.15))], "orange", cloth)
    for z in (1.090, 1.200):
        m.loft([oval((0, -.004, z + h), .236 + g, .222 + g, 12, 0, .85) for h, g in ((-.012, 0), (-.012, .008), (.012, .008), (.012, 0))], "strap", [cloth] * 4)
        m.hull([V((x, y, z + h)) for x in (-.030, .030) for y in (-.242, -.215) for h in (-.020, .020)], "strap", cloth)


def extra_scarf(m, look, J):
    """A long scarf that never stays tucked in."""
    w = mix("chest", "neck", .5)
    m.loft([oval((0, .010, z), r, r * .98, 9) for z, r in ((1.372, .100), (1.366, .128), (1.400, .138), (1.436, .126), (1.440, .095))], "scarf", [w] * 5, rough=.005)
    for x, bottom, lean in ((.045, 1.02, .05), (.085, 1.10, .11)):
        n = 5
        for i in range(n):
            t, u = i / n, (i + 1) / n
            z0, z1 = 1.385 + (bottom - 1.385) * t, 1.385 + (bottom - 1.385) * u
            m.hull([V((x + lean * q + dx, -.140 - .062 * min(1, q * 2.4) + dy, z)) for q, z in ((t, z0), (u, z1)) for dx in (-.032, .032) for dy in (-.010, .008)],
                   "scarf" if i % 2 == 0 else "hat2", drape(V()))


def extra_duck(m, look, J):
    """An inflatable duck round the waist. Not approved safety equipment."""
    w = {"spine": .5, "hips": .5}
    n, tube = 14, 8
    rings = []
    for i in range(n + 1):
        a = 2 * math.pi * i / n
        out = V((math.cos(a), math.sin(a), 0))
        rings.append(oval(V((0, 0, .925)) + V((out.x * .295, out.y * .255, 0)), .092, .088, tube, .5, 1, (out, V((0, 0, 1)))))
    m.loft(rings, "duck", [w] * (n + 1), caps=(False, False), rough=0)
    neck = V((0, -.315, .98))
    m.loft([oval(neck + V((0, y, z)), r, r, 8) for y, z, r in ((0, -.03, .075), (-.02, .07, .058), (-.03, .11, .072), (-.04, .165, .086), (-.035, .215, .072), (-.03, .24, .035))], "duck", [w] * 6)
    c = neck + V((0, -.12, .155))
    m.hull([c + V(v) for v in ((-.040, 0, .012), (.040, 0, .012), (-.040, 0, -.018), (.040, 0, -.018), (-.030, -.062, .004), (.030, -.062, .004), (-.03, -.058, -.012), (.03, -.058, -.012))], "orange", w)
    for s in (1, -1):
        e = neck + V((s * .055, -.095, .195))
        m.hull(oval(e, .012, .012, 6, axes=(V((1, 0, 0)), V((0, 0, 1)))) + [e + V((s * .008, -.014, 0))], "iris", w)


def boots_flippers(m, look, J):
    """Diving flippers over bare-ankled socks."""
    for s in (1, -1):
        n = lambda b: f"{b}.{'L' if s > 0 else 'R'}"
        c = J["foot.L"][0].x + .004
        q = lambda pts: [V(((c + x) * s, y, z)) for x, y, z in pts]
        m.hull(q([(x, y, z) for x in (-.060, .060) for y, z in ((.100, 0), (.100, .07), (-.13, .085), (-.13, 0))] + [(x, y, .19) for x in (-.044, .044) for y in (.062, -.030)]), "flipper", {n("foot"): 1})
        blade = [(-.075, -.10, .0), (.075, -.10, .0), (-.125, -.345, .0), (.135, -.345, .0), (.005, -.375, .0)]
        m.hull(q(blade + [(x, y, .030 if y > -.2 else .014) for x, y, _ in blade]), "flipper", {n("toe"): 1})
        for x0, x1 in ((-.05, -.085), (.005, .005), (.06, .095)):
            m.hull(q([(x0 - .008, -.10, .02), (x0 + .008, -.10, .02), (x0, -.10, .062), (x1 - .008, -.350, .01), (x1 + .008, -.350, .01), (x1, -.350, .026)]), "strap", {n("toe"): 1})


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


def material(key, dye=None):
    """One painted surface with light grain and grime. key: PAINT entry. dye: hex colour that replaces the usual one."""
    label = f"{key} {dye} wet{WEATHER['wet']} ice{WEATHER['ice']}"
    if label in bpy.data.materials:
        return bpy.data.materials[label]
    code, rough, wear = PAINT[key]
    code = dye or code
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
    porous = key not in ("white", "iris", "teeth", "tongue", "mouth", "metal", "ice", "gold", "lens")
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
    if key in ("metal", "gold"):
        shader.inputs["Metallic"].default_value = 1
    return mat
