"""Make the middle-detail fish used in the packing trays from the detailed species fish.

Run: python3 Tools/Processing/tray_fish.py   (needs the bpy package, or run with blender -b -P)
Reads  Assets/Minnow/Marine/Art/<species>.bytes and writes <species>Tray.bytes beside it, in the same layout:
two counts, 14 joints, then 9 floats per point (position, normal, skin position, joint) and 4 ints per triangle.
"""
import struct
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.kdtree import KDTree

ART = Path(__file__).resolve().parents[2] / "Assets/Minnow/Marine/Art"
BUDGET = 4000        # most triangles in one tray fish; the detailed fish has about 25,000
JOINTS = 14 * 12     # bytes of skeleton joints, copied unchanged

for species in ("AtlanticMackerel", "AtlanticCod"):
    raw = (ART / f"{species}.bytes").read_bytes()
    count, faces = struct.unpack_from("<ii", raw)                # points and triangles in the detailed fish
    at = 8 + JOINTS                                              # read position in the file
    points = [struct.unpack_from("<9f", raw, at + 36 * i) for i in range(count)]
    at += 36 * count
    tris = [struct.unpack_from("<4i", raw, at + 16 * i) for i in range(faces)]

    # The file repeats points along skin seams. Join them first, so simplifying cannot open cracks there.
    index, places, joined = {}, [], []                           # position -> joined number, joined positions, number per file point
    for p in points:
        key = tuple(round(v, 6) for v in p[:3])
        if key not in index:
            index[key] = len(places)
            places.append(p[:3])
        joined.append(index[key])
    seen, keep = set(), []                                       # skip collapsed and repeated triangles
    for t in tris:
        corners = tuple(joined[i] for i in t[:3])
        if len(set(corners)) == 3 and frozenset(corners) not in seen:
            seen.add(frozenset(corners))
            keep.append((corners, t))
    mesh = bpy.data.meshes.new(species)
    mesh.from_pydata(places, [], [corners for corners, _ in keep])
    skin = mesh.uv_layers.new()                                  # skin position per triangle corner
    for face, (_, t) in zip(mesh.polygons, keep):
        face.material_index = t[3]
        for loop, i in zip(face.loop_indices, t[:3]):
            skin.data[loop].uv = points[i][6:8]
    for _ in range(max(t[3] for t in tris) + 1):
        mesh.materials.append(None)                              # slots, so the surface type survives simplifying
    body = bpy.data.objects.new(species, mesh)
    bpy.context.scene.collection.objects.link(body)
    shrink = body.modifiers.new("shrink", "DECIMATE")
    shrink.ratio = BUDGET / len(keep)
    shrink.use_collapse_triangulate = True
    small = body.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()

    tree = KDTree(count)                                         # finds the detailed point nearest each kept one
    for i, p in enumerate(points):
        tree.insert(p[:3], i)
    tree.balance()
    out, order, solid = [], {}, []                               # finished points, point -> number, finished triangles
    for face in small.polygons:
        row = []
        for loop in face.loop_indices:
            place = small.vertices[small.loops[loop].vertex_index].co
            # Borrow the detailed fish's shading, choosing a neighbour on the same side of a thin fin.
            near = [points[i] for _, i, _ in tree.find_n(place, 8)]
            best = next((p for p in near if Vector(p[3:6]).dot(face.normal) > 0), None)
            normal = best[3:6] if best else tuple(face.normal)
            paint = [min(1, max(0, v)) for v in small.uv_layers[0].data[loop].uv]    # simplifying can overshoot the skin edge
            point = (*place, *normal, *paint, near[0][8])
            row.append(order.setdefault(point, len(out)))
            if row[-1] == len(out):
                out.append(point)
        solid.append((*row, face.material_index))
    assert 0 < len(solid) <= BUDGET, f"{species}: {len(solid)} triangles"
    size = [max(p[a] for p in points) - min(p[a] for p in points) for a in range(3)]    # detailed fish extents
    trim = [max(p[a] for p in out) - min(p[a] for p in out) for a in range(3)]          # tray fish extents
    assert all(abs(a - b) < .02 for a, b in zip(size, trim)), f"{species} changed shape: {size} {trim}"
    (ART / f"{species}Tray.bytes").write_bytes(struct.pack("<ii", len(out), len(solid)) + raw[8:8 + JOINTS]
        + b"".join(struct.pack("<9f", *p) for p in out) + b"".join(struct.pack("<4i", *t) for t in solid))
    print(species, len(tris), "->", len(solid), "triangles,", len(out), "points")
