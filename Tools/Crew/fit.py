"""Does every choice fit every other one? Poses the finished game models the way CrewFigure.cs does and measures what runs into what.

Head parts share one head and only the jaw, lids, brows, a beard and long hair move, so checking them pair by pair covers every
mix. They are then checked against each outfit on each body, standing, crouching, looking up and looking down.
Run it after `build.py low`: python fit.py. It lists the worst case of each kind and fails if one is past its limit.
The numbers marked CrewFigure are the ones that script uses. Change them in both."""
import math, sys
import numpy as np
import bpy                                                   # before mathutils, which it brings along
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import bodies, build, heads

FACES = dict(calm=(0, (0, 0), (0, 0), (0, 0)), grin=(19, (.012, .003), (6, 14), (.026, .024)), glance=(9, (.016, -.004), (-4, 16), (.026, .002)), alarm=(26, (.014, .014), (-16, -16), (-.006, -.006)),
             strain=(6, (-.008, -.008), (24, 24), (-.01, -.01)), sheepish=(3, (.016, .016), (-20, -20), (.012, .01)))          # CrewFigure: jaw in degrees, then rise in metres and tilt in degrees of the left brow and the right one, then rise of the lip corners in metres
POSES = dict(stand=(0, 0), up=(0, -40), down=(0, 45), crouch=(1, 0), crouch_up=(1, -40), crouch_down=(1, 45))        # crouching, and pitch of the look in degrees
CLOTH = ("sweater", "shirt", "vest", "coat", "bib", "collar", "coatcollar", "yoke")          # layers that beards, hair and mouths come to rest on
LIMITS = dict(brow=36, tongue=10, thatch=20, hair=10, beard=12, mouth=12, layer=5, teeth=-3)          # brow: percent tucked behind a hat, seen from the front. tongue, hair: millimetres inside a beard, the clothes. layer: millimetres an under layer comes through the one over it. teeth: millimetres a tooth stands in front of its lips, so below 0 is behind them. thatch: millimetres of hair outside a hat that should cover it, which locks curling over its rim do a little. beard, mouth: percent hidden behind clothes, from the side where it is worst
VIEWS = [Vector(q).normalized() for q in ((0, -1, .15), (.7, -.7, .15), (-.7, -.7, .15), (0, -.8, .6))]          # towards somebody in front, on either side, and taller
UP, DOWN = Vector((0, 1, 0)), Vector((0, -1, 0))             # out of the back, out of the chest


def spin(x, deg):
    """Matrix that turns deg degrees about an axis: x is 'x', 'y' or 'z'."""
    a = math.radians(deg); c, s = math.cos(a), math.sin(a)
    return np.array(dict(x=((1, 0, 0), (0, c, -s), (0, s, c)), y=((c, 0, s), (0, 1, 0), (-s, 0, c)), z=((c, -s, 0), (s, c, 0), (0, 0, 1)))[x])


class Rig:
    """Bones in a pose. bones: name -> (start, ..., parent). M: name -> how the bone has moved, 4 x 4."""
    def __init__(s, bones): s.bones, s.M = bones, {k: np.eye(4) for k in bones}
    def at(s, k): return (s.M[k] @ np.append(s.bones[k][0], 1))[:3]
    def move(s, k, turn=np.eye(3), by=(0, 0, 0)):
        """Turn bone k and all it carries about its own start, then shift it."""
        p = s.at(k); T = np.eye(4); T[:3, :3] = turn; T[:3, 3] = p - turn @ p + by
        for b in s.bones:
            up = b
            while up and up != k: up = s.bones[up][-1]
            if up: s.M[b] = T @ s.M[b]
    def reach(s, a, b, c, to, bend):
        """Bend the limb a, b so that its end c lands on point to. bend: which way the joint points. Same as Reach in CrewFigure."""
        def aim(k, tip, at):
            u, v = Vector(s.at(tip) - s.at(k)), Vector(at - s.at(k)); s.move(k, np.array(u.rotation_difference(v).to_matrix()))
        S = s.at(a); l1, l2 = (np.linalg.norm(s.at(q) - s.at(k)) for k, q in ((a, b), (b, c))); d = to - S; L = min(np.linalg.norm(d), (l1 + l2) * .9995); d = d / np.linalg.norm(d)
        x = (l1 * l1 - l2 * l2 + L * L) / (2 * L); n = np.array(bend, float); n -= d * (n @ d); n /= np.linalg.norm(n)          # x: how far along the way to the target the joint sits
        aim(a, b, S + d * x + n * math.sqrt(max(0, l1 * l1 - x * x))); aim(b, c, S + d * L)
    def skin(s, v, w):
        """Where vertices v end up. w: share of each bone."""
        q = np.c_[v, np.ones(len(v))]; total = sum(w.values()); return sum((x / total)[:, None] * (q @ s.M[k].T)[:, :3] for k, x in w.items() if np.any(x))


def head_pose(face, nod=0, swing=None, brim=False, lift=0):
    """Head parts showing a face. nod: how far the head tips down against the chest. swing: Body.swing, when it is on a body. brim: under a hat that keeps raised brows down. lift: degrees a beard is held up, without a body."""
    r = Rig(heads.BONES); jaw, rise, tilt, lip = FACES[face]
    if brim: rise, tilt = [min(0, x) for x in rise], (0, 0)          # CrewFigure
    r.move("jaw", spin("x", jaw * .6))
    if lift: r.move("whiskers", spin("x", -lift))
    if swing: r.move("whiskers", spin("x", -max(0, swing[0] + 1.1 * nod + jaw * .6))); r.move("mane", spin("x", min(40, max(0, swing[1] - nod))))       # CrewFigure
    for i, (t, m) in enumerate(((".L", -1), (".R", 1))): r.move("brow" + t, spin("y", m * tilt[i]), (0, .7 * max(0, rise[i]), rise[i])); r.move("lip" + t, by=(0, 0, lip[i] * .5))          # + drops the inner end
    return r


def body_pose(b, bones, pose, face):
    """Body b in a pose, showing a face, and its nod."""
    low, pitch = POSES[pose]; r = Rig(bones); foot = {t: r.at("foot" + t) for t in (".L", ".R")}; hip = bones["hips"][0][2]; squat = hip / .8 * (.7 if hip < .8 else 1); r.move("hips", by=(0, .05 * low, -.40 * low * squat))          # CrewFigure
    nod = pitch * (.5 if pitch > 0 else .7) - 22 * low       # CrewFigure
    if b.swing[0] > 0: nod = max(-46, min(nod, -.9 * FACES[face][0] - 8 * low))          # CrewFigure
    r.move("spine", spin("x", 16 * low)); r.move("chest", spin("x", 10 * low)); r.move("head", spin("x", nod), (0, -.001 * max(0, nod), 0))          # CrewFigure
    for t, m in ((".L", 1), (".R", -1)): r.reach("thigh" + t, "shin" + t, "foot" + t, foot[t], (m * .25, -1, 0)); r.move("foot" + t, r.M["foot" + t][:3, :3].T)          # feet stay put and flat
    return r, nod


def inside(v, tree, way=DOWN):
    """Metres the deepest of points v is inside a shape. way: where to look for the way out. An odd number of walls that way means inside."""
    deep = 0
    for p in v.tolist():
        q, n, _, d = tree.find_nearest(p, .15)
        if q is None or d <= deep or (Vector(p) - q).dot(n) >= 0: continue
        walls, at = 0, Vector(p)
        while (hit := tree.ray_cast(at, way, 1))[0] is not None: walls += 1; at = hit[0] + way * 1e-4
        if walls % 2: deep = d
    return deep


def hidden(v, t, cloth, ways=VIEWS, face=None):
    """Percent of the shape v, t that clothes hide from somebody looking at it. A beard may sink into a collar where its own locks cover that. face: what else hides it anyway, as lips hide a tongue."""
    own, most = BVHTree.FromPolygons(v.tolist(), t), 0
    for way in ways:
        seen = [p for p in map(Vector, v[::3].tolist()) if own.ray_cast(p + way * .002, way)[0] is None and not (face and face.ray_cast(p, way)[0])]
        most = max(most, 100 * sum(any(c.ray_cast(p, way)[0] is not None for c in cloth) for p in seen) / max(1, len(seen)))
    return most


def poke(v, hat):
    """Metres points v stand out of a hat, seen from the middle of the head."""
    out, mid = 0, Vector((0, 0, .03))
    for p in map(Vector, v.tolist()):
        way = mid - p; q = hat.ray_cast(p, way.normalized(), way.length)[0]
        if q is not None and (n := hat.ray_cast(p, -way.normalized(), .3)[0]) is None: out = max(out, (q - p).length)          # nothing further out covers it
    return out


def through(v, t, over, was, cloth):
    """Metres the under layer v, t stands out of cloth where it was covered before the pose. over, was: the same of the rest pose."""
    def facing(v):
        f = np.array([q[:3] for q in t]); n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]); o = np.zeros_like(v)
        for i in range(3): np.add.at(o, f[:, i], n)
        return [Vector(q).normalized() for q in o.tolist()]
    out = 0
    for p, n, a, m in zip(map(Vector, v.tolist()), facing(v), map(Vector, over.tolist()), facing(over)):
        if was.ray_cast(a, m, .08)[0] is None or cloth.ray_cast(p, n, .10)[0] is not None: continue
        _, k, _, d = cloth.ray_cast(p, -n, .05)
        if k is not None and k.dot(n) > 0: out = max(out, d)
    return out


def bite(v, face):
    """Metres the foremost of tooth points v stands in front of a line from the upper lip to the lower one, or straight down where an open jaw has swung back. face: the lower face with its open mouth."""
    out = -1
    for x in np.unique(np.round(v[:, 0], 2)):                # one upright slice of the mouth for every centimetre
        rows = np.arange(.0, -.30, -.003); skin = [face.ray_cast(Vector((x, -.5, z)), UP, .375)[0] for z in rows]          # None where the ray flies into the mouth
        near = v[np.abs(v[:, 0] - x) < .006]
        if not len(near): continue
        gap = [i for i, q in enumerate(skin) if q is None and near[:, 2].min() - .02 < rows[i] < near[:, 2].max() + .02]          # the opening
        if not gap: continue
        a, b = [[(q.y, q.z) for q in part if q is not None][:8] for part in (skin[:gap[0]][::-1], skin[gap[-1] + 1:])]          # 24 mm of skin above the opening and below it
        if not a or not b: continue
        (ya, za), (yb, zb) = min(a), min(b); seen = near[(near[:, 2] < rows[gap[0]] + .003) & (near[:, 2] > rows[gap[-1]] - .003)]          # the foremost point of each lip, and the part of the teeth in the opening
        if len(seen): out = max(out, float((ya + (seen[:, 2] - za) / (zb - za) * min(0, yb - ya) - seen[:, 1]).max()))
    return out


def models():
    """Every game model: (file, piece, part) -> vertices, triangles, bone shares. And the bones of each file."""
    got = build.load(); bones = {f: build.joints(f, got) for f in ("Heads", *bodies.BODIES)}; out = {}; bpy.ops.wm.open_mainfile(filepath=str(build.WORK / "game.blend"))
    for o in bpy.data.objects:
        if o.type != "MESH": continue
        f, piece, part, _ = o.name.split("|"); v = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get("co", v); v = v.reshape(-1, 3)
        out[f, piece, part] = v, [tuple(p.vertices) for p in o.data.polygons], heads.weights(piece, part, v) if f == "Heads" else bodies.weights(bodies.BODIES[f], bones[f], piece, part, v)
    return out, bones


def main():
    parts, bones = models(); worst = {}
    def note(kind, much, *where):
        if much >= worst.get(kind, (-1e9,))[0]: worst[kind] = much, " ".join(where)
    tops = {k[1:]: q for k, q in parts.items() if k[0] == "Heads"}; lifts = {f: set() for f in FACES}          # lifts: every angle a beard is held at while showing that face
    tree = lambda v, t: BVHTree.FromPolygons(v.tolist(), t)
    for name, b in bodies.BODIES.items():
        mid, wide = np.array(b.face[0]), np.array(b.face[1])
        for pose, face in ((p, f) for p in POSES for f in FACES):
            r, nod = body_pose(b, bones[name], pose, face); loose = {}; h = head_pose(face, nod, b.swing); lifts[face].add(round(max(0, b.swing[0] + 1.1 * nod + FACES[face][0] * .6)))
            for (piece, part), (v, t, w) in tops.items():
                kind = "beard" if piece.startswith("beard_") else "hair" if piece.startswith("hair") or piece == "hat_souwester" else "mouth" if part in ("tongue", "teeth", "lips") else "face" if piece.startswith("mouth_") and part == "face" else None
                if kind: loose[piece, part] = kind, (np.c_[h.skin(v, w) * wide + mid, np.ones(len(v))] @ r.M["head"].T)[:, :3], t
            faces = {k[0]: tree(x, t) for k, (kind, x, t) in loose.items() if kind == "face"}
            for outfit in bodies.OUTFITS:
                cloth = [tree(r.skin(v, w), t) for (f, piece, part), (v, t, w) in parts.items() if f == name and piece == "outfit_" + outfit and part in CLOTH]
                for (piece, _), (kind, x, t) in loose.items():
                    if kind == "face": continue
                    if kind == "hair": x = x[np.abs(x[:, 0]) < .10]          # the middle, which the shoulders never touch
                    note(kind, max(inside(x, c, UP) for c in cloth) * 1000 if kind == "hair" else hidden(x, t, cloth, face=faces.get(piece)), piece, "in", outfit, name, pose, face)
        r = body_pose(b, bones[name], "crouch", "calm")[0]
        for outfit, over, unders in (("holiday", "shirt", ("sweater", "shorts")), ("lifevest", "vest", ("sweater", "bib")), ("oilskins", "bib", ("sweater",))):          # hems over bent knees fold by design, so they are judged from pictures
            get = lambda k: parts[name, "outfit_" + outfit, k]; v, t, w = get(over); was, cloth = tree(v, t), tree(r.skin(v, w), t)
            for k in unders: v, t, w = get(k); note("layer", through(r.skin(v, w), t, v, was, cloth) * 1000, k, "through", over, outfit, name, "crouch")
    show = lambda r, k: tree(r.skin(tops[k][0], tops[k][2]), tops[k][1])
    for face in FACES:                                       # brows against hats, tongues against beards
        for hat in [k for k in tops if k[0].startswith("hat_") and k[1] != "hatband"]:
            r = head_pose(face, brim=hat[0] in ("hat_souwester", "hat_captain", "hat_goggles")); it = show(r, hat)
            for k in [k for k in tops if k[1].startswith("brow")]: note("brow", hidden(r.skin(tops[k][0], tops[k][2]), tops[k][1], [it], [DOWN]), k[0], "in", hat[0], face)
        for lift in lifts[face]:
            r = head_pose(face, lift=lift)
            for beard in [k for k in tops if k[0].startswith("beard_")]:
                it = show(r, beard)
                for k in [k for k in tops if k[1] == "tongue"]: note("tongue", inside(r.skin(tops[k][0], tops[k][2]), it) * 1000, k[0], "in", beard[0], face, str(lift))
    for face, piece in ((f, k[0]) for f in FACES for k in tops if k[1] == "face" and k[0].startswith("mouth_")):          # teeth behind the lips. A body only stretches the head, which keeps their order
        r = head_pose(face); much = bite(np.concatenate([r.skin(tops[k][0], tops[k][2]) for k in ((piece, "teeth"), (piece, "gold")) if k in tops]), show(r, (piece, "lips" if (piece, "lips") in tops else "face")))          # puckered lips are a part of their own
        assert much > -1, (piece, face); note("teeth", much * 1000, piece, face)
    for up in (0, 20, 40):                                   # hair under hats, hanging and lifted
        r = Rig(heads.BONES); r.move("mane", spin("x", up))
        for hat in [("hat_beanie", "beanie"), ("hat_souwester", "hat"), ("hat_goggles", "cap"), ("hat_captain", "capband")]:
            it = show(r, hat)
            for k in [k for k in tops if k[0].startswith("hair_")]: note("thatch", poke(r.skin(tops[k][0], tops[k][2]), it) * 1000, k[0], "through", hat[0], str(up))
    bad = {k for k, most in LIMITS.items() if k not in worst or worst[k][0] > most}          # a kind that nothing was measured for fails too
    for k, most in LIMITS.items(): much, where = worst.get(k, (0, "nothing measured")); print(f"{'FAIL' if k in bad else 'ok  '} {k:7s}{much:4.0f} of {most}  {where}")
    sys.exit(bool(bad))


if __name__ == "__main__":
    slab = BVHTree.FromPolygons([(x, y, z) for y in (-.1, .1) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [(0, 1, 2, 3), (7, 6, 5, 4)])
    assert abs(inside(np.array([(0, .02, 0)]), slab) - .08) < 1e-5 and inside(np.array([(0, .2, 0), (0, -.2, 0)]), slab) == 0       # one point inside a slab, and one on each side of it
    front = np.array([(x, -.2, z) for x, z in ((0, 0), (.1, 0), (0, .1))])          # a small sheet in front of the slab, and the same sheet inside it
    assert hidden(front, [(0, 1, 2)], [slab]) == 0 and hidden(front * (1, .1, 1), [(0, 1, 2)], [slab]) == 100
    main()
