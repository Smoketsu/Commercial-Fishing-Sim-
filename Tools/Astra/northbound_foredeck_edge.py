"""Finishes the after end of the Northbound's foredeck: pale plating along both sides, and a rail across its back edge.

    python northbound_foredeck_edge.py ../../Assets/Minnow/Art/Astra      needs bpy; overwrites both NorthboundForedeck FBX files

Astra's plating ends at z 30. This carries it on to the edge, and its picture is used again, mirrored, so no texture changes.
The rail leaves the ladder open. NorthboundHull has the same places for people and thrown things (Foredeck rail, and the last row of Fittings). Run it once, on files without the rail.
Points are ship axes: starboard, up and forward of the transom's middle, metres.
"""
import math, sys
import bpy
import bmesh                                                  # exists only after bpy
import numpy as np
from mathutils import Vector
from signs import EXPORT

NAME = "NorthboundForedeck"
DECK = 2.375                                                  # top of the deck plate, a little inside it
# After end of the plating, from Astra's last ring to the edge: z, inner face of the bulwark, underside of its lower pipe.
STATIONS = [(29.3, 4.112, 2.675), (28.6, 4.248, 2.64), (27.9, 4.343, 2.612), (27.2, 4.408, 2.597), (26.5, 4.452, 2.595)]
INSET = .165                                                  # how far the plating stands in front of the bulwark, over its dark knees
KNEES = (28.95, 27.6)                                         # z of two more pale knees on each side
RUNS = [(-4.22, -3.54, 1), (-2.44, 4.22, 6)]                  # rail: first and last post, and how many gaps between. The ladder is in the middle.
EDGE, TOP, MIDDLE = 26.52, 3.28, 2.83                         # z of the rail and the heights of its two pipes
TO_SHIP = np.array([[-1, 0, 0], [0, 0, 1], [0, -1, 0]])       # Blender's axes to the ship's; transposed, the way back


class Shape:
    """Collects the new faces. Each corner has its own place on the picture."""

    def __init__(self):
        self.points, self.faces, self.uvs, self.smooth = [], [], [], []

    def add(self, corners, uv, smooth):
        """One face. corners: points in ship axes, seen from outside. uv: place on the picture per corner."""
        b = len(self.points)
        self.points += [tuple(TO_SHIP.T @ np.asarray(c, float)) for c in corners]
        self.faces.append(tuple(range(b, b + len(corners))))
        self.uvs += [tuple(u) for u in uv]
        self.smooth.append(smooth)


def pieces(mesh):
    """Lists of vertex numbers, one per loose piece."""
    parent = list(range(len(mesh.vertices)))

    def root(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for e in mesh.edges:
        parent[root(e.vertices[0])] = root(e.vertices[1])
    found = {}
    for i in range(len(parent)):
        found.setdefault(root(i), []).append(i)
    return list(found.values())


def load(path):
    """The mesh object of one FBX and its points in ship axes."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=path)
    o = next(o for o in bpy.data.objects if o.type == "MESH")
    return o, np.array([o.matrix_world @ v.co for v in o.data.vertices]) @ TO_SHIP.T


def build(folder):
    """Makes the new faces from the detailed model, whose plating consists of clean rings."""
    o, spots = load(f"{folder}/{NAME}/{NAME}.fbx")
    layer, parts = o.data.uv_layers[0].data, pieces(o.data)
    of = {}                                                   # piece of each vertex
    for n, p in enumerate(parts):
        for i in p:
            of[i] = n
    faces = {}                                                # piece to its faces: vertex numbers and picture places
    for f in o.data.polygons:
        faces.setdefault(of[f.vertices[0]], []).append((list(f.vertices), [tuple(layer[l].uv) for l in f.loop_indices]))

    def find(count, low, high):
        """The piece with this many points between the heights low and high that starts at z 30 on both sides."""
        for n, p in enumerate(parts):
            a = spots[p]
            if len(p) == count and a[:, 2].min() < 30.1 and a[:, 2].max() > 33.7 and a[:, 1].min() > low and a[:, 1].max() < high:
                return n
        raise SystemExit("No plating found. Has Astra made a new foredeck?")

    out = Shape()
    plate, pipe = find(64, 2.36, 3.3), find(128, 2.6, 3.3)    # 16 rings of 4 and of 8 points, from starboard round the bow to port
    pb, tb = min(parts[plate]), min(parts[pipe])
    tube = {}                                                 # gap between rings k and k + 1 to the picture places of its 8 strips
    for v, uv in faces[pipe]:
        if len(v) == 4:
            tube.setdefault(min((i - tb) // 8 for i in v), []).append((v, uv))
    lid = next(uv for v, uv in faces[pipe] if len(v) == 8)    # round end of a pipe

    for side in (1, -1):                                      # starboard, port
        def ring(k):                                          # number of the ring that lies k rings ahead of this side's after end
            return k if side > 0 else 15 - k

        old = {k: ([spots[pb + ring(k) * 4 + i] for i in range(4)], [spots[tb + ring(k) * 8 + i] for i in range(8)]) for k in range(6)}
        first = old[0][1]
        middle = np.mean(first, 0)
        outward = np.array([side * .91, 0, .41])              # square to the plating there
        new = [old[0]]                                        # rings of the new part, plate and pipe, first the old end itself
        for z, hull, cap in STATIONS:
            inner, outer = hull - INSET, hull + .01
            four = [(outer, 2.371), (inner, 2.371), (outer, cap), (inner, cap)]   # the order of Astra's own rings: bottom outer, bottom inner, top outer, top inner
            at = np.array([side * inner, cap, z])
            new.append(([np.array([side * x, y, z]) for x, y in four],
                        [at + np.array([side, 0, .1]) * float((p - middle) @ outward) + np.array([0, p[1] - middle[1], 0]) for p in first]))
        for part, base, size, kind in ((plate, pb, 4, 0), (pipe, tb, 8, 1)):
            for v, uv in faces[part]:
                at = [divmod(i - base, size) for i in v]      # ring and place in it, per corner
                ks = [r if side > 0 else 15 - r for r, _ in at]
                if max(ks) - min(ks) == 1 and max(ks) <= len(STATIONS):         # a strip between two rings, mirrored to run aft
                    out.add([new[k][kind][i] for k, (_, i) in zip(ks, at)][::-1], uv[::-1], kind == 1)
                elif max(ks) == 0:                            # the closed end moves to the new end
                    out.add([new[-1][kind][i] for _, i in at], uv, False)
        for n, p in enumerate(parts):                         # Astra's own aftermost pair of knee pieces, made lower and set in two more places
            low, high = spots[p].min(0), spots[p].max(0)
            if len(p) in (8, 10) and low[2] > 31.3 and high[2] < 31.6 and side * low[0] > 0 and high[1] > 2.9 and abs(low[0]) < 3.05:
                for z in KNEES:
                    inner = np.interp(z, [s[0] for s in STATIONS[::-1]], [s[1] for s in STATIONS[::-1]]) - INSET
                    for v, uv in faces[n]:
                        out.add([(side * (inner - (2.985 - side * spots[i][0]) * .6), 2.37 + (spots[i][1] - 2.37) * .46, z + spots[i][2] - 31.45) for i in v], uv, False)

    def bar(a, b, r, ends=True):
        """A round pipe from a to b with radius r."""
        a, b = np.array(a, float), np.array(b, float)
        way = (b - a) / np.linalg.norm(b - a)
        u = np.cross(way, [0, 0, 1.0])
        u /= np.linalg.norm(u)
        w = np.cross(way, u)
        pieces_ = max(1, math.ceil(np.linalg.norm(b - a) / .9))                  # each as long as the pipe piece whose picture it borrows
        loop = [u * math.cos(math.tau * i / 8) * r + w * math.sin(math.tau * i / 8) * r for i in range(8)]
        for s in range(pieces_):
            p, q = a + (b - a) * s / pieces_, a + (b - a) * (s + 1) / pieces_
            strips = tube[s % len(tube)]
            for i in range(8):
                v, uv = strips[i]
                r0 = min((j - tb) // 8 for j in v)
                near = sorted((c for c in range(4) if (v[c] - tb) // 8 == r0), key=lambda c: (v[c] - tb - i) % 8)   # its two corners at p
                far = sorted((c for c in range(4) if (v[c] - tb) // 8 != r0), key=lambda c: (v[c] - tb - i) % 8)
                j = (i + 1) % 8
                out.add([p + loop[i], q + loop[i], q + loop[j], p + loop[j]], [uv[near[0]], uv[far[0]], uv[far[1]], uv[near[1]]], True)
        if ends:
            out.add([a + c for c in loop], lid[::-1], False)
            out.add([b + c for c in loop[::-1]], lid, False)

    for left, right, gaps in RUNS:
        for i in range(gaps + 1):
            x = left + (right - left) * i / gaps
            bar((x, DECK, EDGE), (x, TOP, EDGE), .024, False)
            bar((x, DECK, EDGE), (x, DECK + .018, EDGE), .055)                  # foot
        bar((left - .03, TOP, EDGE), (right + .03, TOP, EDGE), .03)
        bar((left, MIDDLE, EDGE), (right, MIDDLE, EDGE), .018, False)
    return out


def join(folder, file, new):
    """Adds the new faces to one FBX. file: the full or the -Far version."""
    path = f"{folder}/{NAME}/{file}.fbx"
    o, spots = load(path)
    if ((spots[:, 2] < 27) & (spots[:, 1] > 3.2) & (np.abs(spots[:, 0]) < 2)).any():
        raise SystemExit(file + " already has the rail")
    mesh = bpy.data.meshes.new("edge")
    mesh.from_pydata([o.matrix_world.inverted() @ Vector(p) for p in new.points], [], new.faces)
    layer = mesh.uv_layers.new(name=o.data.uv_layers[0].name)
    for i, uv in enumerate(new.uvs):
        layer.data[i].uv = uv
    mesh.materials.append(o.data.materials[0])
    mesh.polygons.foreach_set("use_smooth", new.smooth)
    bm = bmesh.new()                            # strips of one pipe share points, so that it is shaded round
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.0002)
    bm.to_mesh(mesh)
    mesh.set_sharp_from_angle(angle=math.radians(50))
    e = bpy.data.objects.new("edge", mesh)
    e.matrix_world = o.matrix_world
    bpy.context.scene.collection.objects.link(e)
    for x in (e, o):
        x.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.join()
    bpy.ops.object.transform_apply(rotation=True)             # EXPORT turns the axes itself, as for a new model
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, **EXPORT)
    print(file, len(new.faces), "faces more")


if __name__ == "__main__":
    edge = build(sys.argv[1])
    for end in ("", "-Far"):
        join(sys.argv[1], NAME + end, edge)
