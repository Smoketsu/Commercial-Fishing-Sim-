"""Does every choice fit every other one? Poses the finished game models the way CrewFigure.cs does and measures what runs into what.

Head parts share one head and only the jaw, lids, brows, a beard and long hair move, so checking them pair by pair covers every
mix. They are then checked against each outfit on each body, standing, crouching, looking up and looking down.
Run it after `build.py low`: python fit.py. It lists the worst overlap of each kind and fails if one is past its limit.
The numbers marked CrewFigure are the ones that script uses. Change them in both."""
import math, sys
import numpy as np
import bpy                                                   # before mathutils, which it brings along
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import bodies, build, heads

FACES = dict(calm=(0, 0, (0, 0)), grin=(19, .012, (6, 14)), alarm=(26, .014, (-16, -16)), strain=(6, -.008, (24, 24)))      # CrewFigure: jaw in degrees, brow rise in metres, brow tilt right and left
POSES = dict(stand=(0, 0), up=(0, -40), down=(0, 45), crouch=(1, 0), crouch_up=(1, -40), crouch_down=(1, 45))        # crouching, and pitch of the look in degrees
CLOTH = ("sweater", "shirt", "vest", "coat", "bib")          # outer layers that beards and hair come to rest on
LIMITS = dict(brow=.003, tongue=.010, mouth=.003, beard=.055, hair=.010)          # metres one thing may be inside another. A beard is deepest where its root under the jaw meets the collar, out of sight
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
    def skin(s, v, w):
        """Where vertices v end up. w: share of each bone."""
        q = np.c_[v, np.ones(len(v))]; total = sum(w.values()); return sum((x / total)[:, None] * (q @ s.M[k].T)[:, :3] for k, x in w.items() if np.any(x))


def head_pose(face, nod=0, swing=None, brim=False):
    """Head parts showing a face. nod: how far the head tips down against the chest. swing: Body.swing, when it is on a body. brim: under a hat that keeps raised brows down."""
    r = Rig(heads.BONES); jaw, rise, tilt = FACES[face]
    if brim: rise, tilt = min(0, rise), [max(0, t) for t in tilt]          # CrewFigure
    r.move("jaw", spin("x", jaw * .6))
    if swing: r.move("whiskers", spin("x", -max(0, swing[0] + 1.1 * nod + jaw * .6))); r.move("mane", spin("x", min(40, max(0, swing[1] - nod))))       # CrewFigure
    for i, (t, m) in enumerate(((".R", -1), (".L", 1))): r.move("brow" + t, spin("y", m * tilt[i]), (0, 0, rise))
    return r


def body_pose(b, bones, pose, face):
    """Body b in a pose, showing a face, and its nod."""
    low, pitch = POSES[pose]; r = Rig(bones); r.move("hips", by=(0, .05 * low, -.40 * low * bones["hips"][0][2] / .8))
    nod = pitch * (.5 if pitch > 0 else .7) - 30 * low       # CrewFigure
    if b.swing[0] > 0: nod = min(nod, 7 - .9 * FACES[face][0])          # CrewFigure
    r.move("spine", spin("x", 24 * low)); r.move("chest", spin("x", 14 * low)); r.move("head", spin("x", nod), (0, -.001 * max(0, nod), 0)); return r, nod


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
        if much > worst.get(kind, (0,))[0]: worst[kind] = much, " ".join(where)
    tops = {k: q for k, q in parts.items() if k[0] == "Heads"}
    for face in FACES:                                       # brows against hats, tongues against beards
        r = head_pose(face); at = {k: (r.skin(v, w), t) for k, (v, t, w) in tops.items()}
        for a, b, kind in (("brow", "hat_", "brow"), ("tongue", "beard_", "tongue")):
            for y in [k for k in tops if k[1].startswith(b) and k[2] != "hatband"]:
                low = head_pose(face, brim=y[1] in ("hat_souwester", "hat_captain"))
                tree = BVHTree.FromPolygons(at[y][0].tolist(), at[y][1])
                for x in [k for k in tops if k[2].startswith(a)]: note(kind, inside(low.skin(tops[x][0], tops[x][2]), tree), x[1], "in", y[1], face)
    for name, b in bodies.BODIES.items():
        mid, wide = np.array(b.face[0]), np.array(b.face[1])
        for pose, face in ((p, f) for p in POSES for f in FACES):
            r, nod = body_pose(b, bones[name], pose, face); loose = {}; h = head_pose(face, nod, b.swing)
            for (_, piece, part), (v, t, w) in tops.items():
                kind = "beard" if piece.startswith("beard") else "hair" if piece.startswith("hair") or piece == "hat_souwester" else "mouth" if part in ("tongue", "teeth", "lips") else None
                if not kind: continue
                x = h.skin(v, w) * wide + mid; free = np.full(len(x), True) if kind == "mouth" else (x[:, 2] < mid[2] - .10 * wide[2]) & (np.abs(x[:, 0]) < .10)          # the hanging middle, which the shoulders never touch
                loose[piece, part] = kind, (np.c_[x[free], np.ones(free.sum())] @ r.M["head"].T)[:, :3]
            for outfit in bodies.OUTFITS:
                cloth = [(r.skin(v, w), t) for (f, piece, part), (v, t, w) in parts.items() if f == name and piece == "outfit_" + outfit and part in CLOTH]; n, vs, ts = 0, [], []
                for v, t in cloth: vs += v.tolist(); ts += [tuple(i + n for i in q) for q in t]; n += len(v)
                tree = BVHTree.FromPolygons(vs, ts)
                for (piece, _), (kind, x) in loose.items(): note(kind, inside(x, tree, UP if kind == "hair" else DOWN), piece, "in", outfit, name, pose, face)
    for kind, most in LIMITS.items(): much, where = worst.get(kind, (0, "")); print(f"{'ok  ' if much <= most else 'FAIL'} {kind:7s}{much * 1000:4.0f} mm of {most * 1000:.0f}  {where}")
    sys.exit(any(worst.get(k, (0,))[0] > most for k, most in LIMITS.items()))


if __name__ == "__main__":
    slab = BVHTree.FromPolygons([(x, y, z) for y in (-.1, .1) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [(0, 1, 2, 3), (7, 6, 5, 4)])
    assert abs(inside(np.array([(0, .02, 0)]), slab) - .08) < 1e-5 and inside(np.array([(0, .2, 0), (0, -.2, 0)]), slab) == 0       # one point inside a slab, and one on each side of it
    main()
