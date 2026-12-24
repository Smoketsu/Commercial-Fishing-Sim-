"""Make the light king crab, Jonah crab, squid, live mackerel or other whole fish for full baskets from the finished detailed one. Free: Astra is not asked.

    python Tools/Astra/far_king_crab.py KingCrab-folder KingCrabFar-folder      (needs `pip install bpy`)
    python Tools/Astra/far_king_crab.py JonahCrab-folder JonahCrabFar-folder
    python Tools/Astra/far_king_crab.py Squid-folder SquidFar-folder
    python Tools/Astra/far_king_crab.py LiveMackerel-folder LiveMackerelFar-folder
    python Tools/Astra/far_king_crab.py Pollock-folder PollockFar-folder        (also AlaskaPollock, Sockeye, Bluefin)

Every piece (shell, leg, claw ...) is simplified by itself, the biggest thorns come back as three-sided points,
tiny pieces are left out, and the detailed animal's look is baked onto one small texture.
"""
import sys
from pathlib import Path

import bpy                    # first: bmesh and mathutils only exist once bpy is loaded
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).parent))
from build import MOVING, detach, finish, photograph, save, unwrap

SOURCE, OUT = (Path(a).resolve() for a in sys.argv[1:3])
NAME = OUT.name
SQUID = NAME == "SquidFar"
JONAH = NAME == "JonahCrabFar"                            # smooth: no thorns, and its belly stays
MACKEREL = NAME == "LiveMackerelFar"                  # built from a few rings instead, because its tail must bend
FISH = NAME in ("PollockFar", "AlaskaPollockFar", "SockeyeFar", "BluefinFar")    # one piece, measured from the detailed fish
SIZE, BUDGET = (512, 560) if FISH else (512, 400) if SQUID or MACKEREL else (1024, 1500)
# Triangles a piece may keep, by its triangles in the detailed crab: (at least this many, keep). Smaller pieces go,
SHARE = ((2000, 300), (600, 112), (500, 92), (90, 20), (84, 14), (70, 12), (50, 10), (40, 0), (31, 8))
if SQUID:
    SHARE = ((600, 204), (210, 16), (150, 16), (110, 22))
if JONAH:
    SHARE = ((2000, 330), (400, 112), (180, 40), (170, 36), (130, 30), (120, 22), (100, 22), (90, 14), (79, 14), (77, 0), (76, 20))
LOW, WIDE = (-1, 0) if SQUID or JONAH else (.047, .050)        # and so do the belly plates: pieces lower and wider than this, in metres

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(SOURCE / f"{SOURCE.name}.fbx"))
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
high = next(o for o in meshes if o.parent not in meshes)
if MACKEREL:                                               # read the picture from all three parts at once
    for o in meshes:
        place = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = place
        o.select_set(True)
    bpy.context.view_layer.objects.active = high
    bpy.ops.object.join()
high.data.transform(high.matrix_world)
high.matrix_world.identity()
work = bmesh.new()
work.from_mesh(high.data)
bmesh.ops.remove_doubles(work, verts=work.verts, dist=1e-6)
bmesh.ops.triangulate(work, faces=work.faces)



def light_mackerel(mesh, sides=10):
    """Fill mesh with the light mackerel: rings of `sides` corners, round ends inside the joints, flat two-sided fins.

    Returns each moving part's name and its turning point.
    """
    girth = [(9, 8.6, 8.0), (40, 17.0, 20.3), (88, 29.0, 35.4), (140, 33.0, 41.6), (195, 28.9, 36.9), (239, 23.3, 30.7),
             (282, 16.8, 21.6), (312, 9.4, 12.2), (340, 4.6, 7.3)]           # distance from the nose, half width, half height, mm
    points, faces, owner = [], [], []

    def point(x, y, z):
        points.append((x / 1000, y / 1000, z / 1000))
        return len(points) - 1

    def face(part, *corners):
        ring = [c for i, c in enumerate(corners) if c != corners[i - 1]]
        if len(ring) > 2:
            faces.append(ring)
            owner.append(part)

    def ring(y, w, h):
        return [point(w * np.sin(2 * np.pi * i / sides), y, h * np.cos(2 * np.pi * i / sides)) for i in range(sides)]

    def tube(part, rings):
        for a, b in zip(rings, rings[1:]):
            for i in range(sides):
                j = (i + 1) % sides
                face(part, a[i], a[j], b[j], b[i])

    def dome(part, first, y, w, h):                           # round about the upright axis, so it stays flush as it turns
        rows = []
        for k in range(sides // 2 + 1):
            a = 2 * np.pi * k / sides
            left, right = first[k], first[-k % sides]
            rows.append([left] + [left if left == right else point(w * np.sin(a) * np.cos(b), y - w * np.sin(a) * np.sin(b), h * np.cos(a))
                                  for b in (np.pi / 3, 2 * np.pi / 3)] + [right])
        for a, b in zip(rows, rows[1:]):
            for i in range(3):
                face(part, a[i], a[i + 1], b[i + 1], b[i])

    def fin(part, *corners):                                  # both sides, a hair apart, for a one-sided material
        flat = np.array(corners, float)
        out = np.cross(flat[1] - flat[0], flat[-1] - flat[0])
        out /= np.linalg.norm(out)
        for sign in (1, -1):
            side = [point(*(c + out * sign * .12)) for c in flat]
            face(part, *(side if sign > 0 else side[::-1]))

    rings = [ring(*g) for g in girth[:6]]
    nose = point(0, 0, 0)
    for i in range(sides):
        face("", nose, rings[0][(i + 1) % sides], rings[0][i])
    tube("", rings)
    face("", *rings[-1])
    tail = [ring(*g) for g in girth[5:]]
    tube("Peduncle", tail)
    face("Peduncle", *tail[-1])
    dome("Peduncle", tail[0], *girth[5])
    root = ring(*girth[-1])
    dome("Fork", root, *girth[-1])
    end = point(0, 361, 0)
    for i in range(sides):
        face("Fork", root[i], root[(i + 1) % sides], end)

    fin("", (0, 100, 37), (0, 110, 62), (0, 126, 57), (0, 171, 38))
    fin("", (0, 205, 33), (0, 217, 45.5), (0, 236, 30))
    fin("", (0, 208, -33), (0, 219, -43), (0, 236, -30))
    for x in (1, -1):
        fin("", (x * 25, 86, 10), (x * 34, 115, 6), (x * 36, 142, -7), (x * 26, 90, -4))
        fin("", (x * 8, 126, -39), (x * 16, 157, -46), (x * 14, 138, -37))
    for y, length, h, tall in ((245.3, 9.6, 28.5, 5.6), (260, 9.3, 25.6, 5), (274.5, 8.9, 21.8, 4.6), (288.8, 8.4, 17.6, 4.2), (302.4, 7.8, 13.4, 3.8)):
        for z in (1, -1):
            fin("Peduncle", (0, y, z * h), (0, y + length * .8, z * (h + tall - 2.4)), (0, y + length * 1.2, z * (h - 3.4)))
    for z in (1, -1):
        fin("Fork", (0, 340, z * 2), (0, 341, z * 8), (0, 365, z * 27), (0, 410, z * 46), (0, 382, z * 22), (0, 363, z * 2))
    mesh.from_pydata(points, [], faces)
    for name in ("Peduncle", "Fork"):
        mesh.attributes.new(MOVING + name, "BOOLEAN", "FACE").data.foreach_set("value", [o == name for o in owner])
    return {"Peduncle": Vector((0, .239, 0)), "Fork": Vector((0, .340, 0))}


def light_fish(mesh, detailed, rings=17, sides=8):
    """Fill mesh with a light copy of a whole fish lying nose first along +Y: body rings and flat two-sided fins, all measured."""
    p = np.array([v.co for v in detailed.verts])
    length = p[:, 1].max()
    points, faces, loose, left = [], [], [], set(detailed.verts)
    while left:                                              # the body, each fin and each eye are loose pieces
        todo = [left.pop()]
        piece = set(todo)
        while todo:
            more = {e.other_vert(v) for v in [todo.pop()] for e in v.link_edges} - piece
            piece |= more
            todo += more
        left -= piece
        loose.append(piece)
    trunk = max(loose, key=lambda c: np.prod(np.ptp([v.co for v in c], 0)))
    tail = [c for c in loose if c is not trunk and max(v.co.y for v in c) > .97 * length and np.ptp([v.co.z for v in c]) > .1 * length]
    tail += [c for c in loose if c is not trunk and c not in tail and np.ptp([v.co for v in c], 0).max() < .05 * length and min(abs(v.co.x) for v in c) > .01 * length]   # an eye of its own closes the hole in the head
    if tail:                                                 # a tail made as its own piece still belongs to the body
        loose = [c for c in loose if c is not trunk and c not in tail]
        trunk = trunk.union(*tail)
        loose.append(trunk)
    number = {v: i for i, v in enumerate(trunk)}             # the body alone: fin roots buried in it do not count
    bare = BVHTree.FromPolygons([v.co for v in trunk], [[number[v] for v in f.verts] for f in detailed.faces if f.verts[0] in number])
    print("Far: loose pieces", sorted((len(c) for c in loose), reverse=True))

    def point(x, y, z):
        points.append((x, y, z))
        return len(points) - 1

    def reach(y, a):                                         # from the middle line out to the skin, the first thing met
        hit = bare.ray_cast(Vector((0, y, 0)), Vector((np.sin(a), 0, np.cos(a))))[0]
        return float(np.hypot(hit.x, hit.z)) if hit else 0.0

    def thick(q):                                            # half the thickness of the tail here: more at its fleshy root
        hit = bare.ray_cast(Vector((1, q[1], q[2])), Vector((-1, 0, 0)))[0] if q[1] >= stem - .02 * length and abs(q[0]) < 1e-9 else None
        return min(hit.x, length * .02) * float(np.clip((fork - q[1]) / (fork - stem), 0, 1)) if hit else 0      # closed at the fork

    def sheet(columns):                                       # columns of (lower, upper) corners, seen from both sides
        for (a, b), (c, d) in zip(columns, columns[1:]):
            flat = [np.array(q, float) for q in (a, c, d, b)]
            out = np.cross(flat[2] - flat[0], flat[3] - flat[1])
            out *= length * .0003 / max(np.linalg.norm(out), 1e-12)          # a hair apart, for a one-sided material
            for sign, order in ((1, flat), (-1, flat[::-1])):
                k = [point(*(q + out * sign * max(1, thick(q) / (length * .0003)))) for q in order]
                # Both sides are cut along the same diagonal, or they would cross.
                faces.extend([[k[0], k[1], k[2]], [k[0], k[2], k[3]]] if sign > 0 else [[k[0], k[1], k[3]], [k[1], k[2], k[3]]])

    def tall(y):                                             # height of the outline here, seen from the side
        z = [z for z in np.linspace(-.12, .12, 241) * length if bare.ray_cast(Vector((1, y, z)), Vector((-1, 0, 0)))[0]]
        return max(z) - min(z) if z else length

    # Body: rings closer together at the head and the tail root.
    fork = next(y for y in np.linspace(.97, .7, 200) * length if bare.ray_cast(Vector((1, y, 0)), Vector((-1, 0, 0)))[0])
    stem = min(np.linspace(.72 * length, fork - .02 * length, 60), key=tall)      # thinnest place
    at = [length * .012 + (stem - length * .012) * t for t in np.linspace(0, 1, rings) ** 1.15]
    angles = [2 * np.pi * i / sides for i in range(sides)]
    body = []
    for y in at:
        out = [reach(y, a) for a in angles]
        middle = float(np.median(out))
        out = [min(max(o, middle * .4), middle * 2.2) for o in out]
        body.append([point(o * np.sin(a), y, o * np.cos(a)) for o, a in zip(out, angles)])
    nose, end = point(0, 0, 0), point(0, min(stem + length * .03, fork), 0)
    for i in range(sides):
        j = (i + 1) % sides
        faces.append([nose, body[0][j], body[0][i]])
        faces.append([body[-1][i], body[-1][j], end])
        for a, b in zip(body, body[1:]):
            faces.append([a[i], a[j], b[j], b[i]])

    # The tail: what sticks out above and below behind the thinnest place, read from the side.
    def filled(y, z):
        return bare.ray_cast(Vector((1, y, z)), Vector((-1, 0, 0)))[0] is not None

    def edge(y, up):                                         # (inner, outer) height of the fin at this place, or nothing
        far = max(abs(p[:, 2].max()), abs(p[:, 2].min()))
        heights = [z for z in np.linspace(0, far * 1.01, 160) if filled(y, z * up)]
        if not heights:
            return None
        inner = reach(y, 0 if up > 0 else np.pi) if y < stem - .02 * length else 0
        step = far * 1.01 / 159
        breaks = [b for a, b in zip(heights, heights[1:]) if b - a > step * 1.5]      # a swept-back tip hangs free of the back
        inner = max(inner, heights[0], breaks[-1] if breaks else 0)
        return (inner * .96, heights[-1]) if heights[-1] - inner > length * .006 else None

    ys = np.linspace(stem - .012 * length, .9995 * length, 50)
    for up in (1, -1):
        run = []
        for y in [*ys, None]:
            e = edge(y, up) if y is not None else None
            if e:
                run.append((y, e))
                continue
            if len(run) > 1:                                 # keep only the corners the outline needs
                keep = [0, len(run) - 1]
                while len(keep) < 9:
                    keep.sort()
                    worst, where = length * .004, None
                    for a, b in zip(keep, keep[1:]):
                        for k in range(a + 1, b):
                            t = (run[k][0] - run[a][0]) / (run[b][0] - run[a][0])
                            off = max(abs(run[k][1][n] - run[a][1][n] * (1 - t) - run[b][1][n] * t) for n in (0, 1))
                            if off > worst:
                                worst, where = off, k
                    if where is None:
                        break
                    keep.append(where)
                sheet([((0, run[k][0], run[k][1][0] * up), (0, run[k][0], run[k][1][1] * up)) for k in sorted(keep)])
            run = []

    # Every other fin is its own piece: keep its shape, with far fewer triangles. A finlet becomes one flat blade.
    for piece in loose:
        q = np.array([v.co for v in piece])
        off = np.hypot(q[:, 0], q[:, 2]) - [reach(y, np.arctan2(x, z)) for x, y, z in q]
        if piece is trunk or off.max() < .005 * length:      # an eye lies in the skin: the picture shows it
            continue
        if len(q) < 60:
            behind = q[:, 1] > q[:, 1].mean()
            ring = [q[k] for k in (q[:, 1].argmin(), off.argmax(), q[:, 1].argmax(), np.where(behind, off, 9).argmin())]
            wide = np.array([length * .0006, 0, 0])
            one, two = ([point(*(a + wide * s)) for a in ring] for s in (1, -1))
            if np.cross(ring[1] - ring[0], ring[2] - ring[0])[0] < 0:        # the first side looks to +X
                one, two = two, one
            faces += [one[:3], [one[0], *one[2:]], two[2::-1], [two[3], two[2], two[0]]]
            continue
        place = {v: k for k, v in enumerate(piece)}
        data = bpy.data.meshes.new("Fin")
        data.from_pydata([v.co for v in piece], [], [[place[v] for v in face.verts] for face in detailed.faces if face.verts[0] in place])
        fin = bpy.data.objects.new("Fin", data)
        bpy.context.scene.collection.objects.link(fin)
        less = fin.modifiers.new("Less", "DECIMATE")
        less.ratio = 20 / len(data.polygons)
        small = fin.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        small.calc_loop_triangles()
        near = [np.hypot(v.co.x, v.co.z) - reach(v.co.y, np.arctan2(v.co.x, v.co.z)) < .006 * length and q[:, 2].mean() < -.05 * length and v.co.y < q[:, 1].min() + .3 * np.ptp(q[:, 1]) for v in small.vertices]
        corner = [point(v.co.x * (.88 if low else 1), v.co.y, v.co.z * (.88 if low else 1)) for v, low in zip(small.vertices, near)]   # a root sits in the body, whose sides are flatter now
        faces += [[corner[k] for k in t.vertices] for t in small.loop_triangles]
        bpy.data.objects.remove(fin)
    mesh.from_pydata([tuple(map(float, q)) for q in points], [], faces)
    return {}


pieces, seen = [], set()
for v in () if MACKEREL or FISH else work.verts:
    if v in seen:
        continue
    todo, piece = [v], []
    seen.add(v)
    while todo:
        x = todo.pop()
        piece.append(x)
        for e in x.link_edges:
            y = e.other_vert(x)
            if y not in seen:
                seen.add(y)
                todo.append(y)
    pieces.append(piece)
print("Far: pieces", sorted((len({f for v in p for f in v.link_faces}) for p in pieces), reverse=True)[:24])

scene, parts, thorns = bpy.context.scene, [], []
for piece in pieces:
    faces = {f for v in piece for f in v.link_faces}
    keep = next((k for least, k in SHARE if len(faces) >= least), 0)
    p = np.array([v.co for v in piece])
    if not keep or (p[:, 2].max() < LOW and np.ptp(p[:, 0]) > WIDE):
        continue
    place = {v: v.co.copy() for v in piece}
    if len(faces) > 500 and not SQUID and not JONAH:                                     # shell, legs and arms: note each thorn, then press it flat
        for v in piece:
            near = {e.other_vert(v) for e in v.link_edges}
            foot = {e.other_vert(n) for n in near for e in n.link_edges} - near - {v}
            middle = sum((n.co for n in foot), Vector()) / len(foot)
            out = v.co - middle
            tall = out.length
            out.normalize()
            # A tip: everything next to it lies behind it, inside a narrow cone. Feet are not thorns.
            if .003 < tall < .016 and v.co.z > .012 and all((v.co - n.co).normalized().dot(out) > .55 for n in near):
                thorns.append((tall, v.co.copy(), out, tall * (1.6 if len(faces) > 2000 else 1)))
                for n in near | {v}:
                    place[n] = middle
    index = {v: i for i, v in enumerate(piece)}
    data = bpy.data.meshes.new("Part")
    data.from_pydata([place[v] for v in piece], [], [[index[v] for v in f.verts] for f in faces])
    clean = bmesh.new()                                      # pressed thorns leave points on top of each other
    clean.from_mesh(data)
    bmesh.ops.remove_doubles(clean, verts=clean.verts, dist=1e-5)
    bmesh.ops.triangulate(clean, faces=clean.faces)
    clean.to_mesh(data)
    part = bpy.data.objects.new("Part", data)
    scene.collection.objects.link(part)
    less = part.modifiers.new("Less", "DECIMATE")
    less.ratio = min(1, keep / len(data.polygons))
    parts.append(part)

graph = bpy.context.evaluated_depsgraph_get()
low = bmesh.new()
pivots = {}
if MACKEREL:
    whole = bpy.data.meshes.new("Part")
    pivots = light_mackerel(whole)
    low.from_mesh(whole)
if FISH:
    whole = bpy.data.meshes.new("Part")
    light_fish(whole, work)
    low.from_mesh(whole)
for part in parts:
    low.from_mesh(part.evaluated_get(graph).to_mesh())
bmesh.ops.triangulate(low, faces=low.faces)
body = len(low.faces)
thorns.sort(key=lambda t: -t[3])                          # the shell's thorns first: they make the outline
fit = (BUDGET - body) // 3
print("Far: body", body, "triangles, thorns", len(thorns), "kept", min(fit, len(thorns)))
for size, tip, out, _ in thorns[:fit]:
    side = out.orthogonal().normalized()
    other = out.cross(side)
    root = tip - out * (size + .0015)                        # starts a little under the skin
    foot = [low.verts.new(root + (side * np.cos(a) + other * np.sin(a)) * size * .42) for a in (0, 2.0944, 4.1888)]
    top = low.verts.new(tip)
    for a, b in ((0, 1), (1, 2), (2, 0)):
        low.faces.new((foot[a], foot[b], top))
if not SQUID and not MACKEREL and not FISH:
    for v in low.verts:
        v.co.z = max(v.co.z, 0)
for f in low.faces:
    f.smooth = True
if SQUID or MACKEREL or FISH:                              # thin fins and the free collar: no shading across their folds
    low.normal_update()
    for e in low.edges:
        e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(0) < 1.0
mesh = bpy.data.meshes.new(NAME)
low.to_mesh(mesh)
crab = bpy.data.objects.new(NAME, mesh)
scene.collection.objects.link(crab)
for part in parts:
    bpy.data.objects.remove(part)
tris = sum(len(p.vertices) - 2 for p in mesh.polygons)
assert tris <= BUDGET, tris

bpy.ops.object.select_all(action="DESELECT")
crab.select_set(True)
bpy.context.view_layer.objects.active = crab
used = unwrap(crab, SIZE)

# Read the detailed crab's pictures along rays from the light crab's surface.
skin = bpy.data.materials.new("Skin")
skin.use_nodes = True
high.data.materials.clear()
high.data.materials.append(skin)
for p in high.data.polygons:
    p.material_index = 0
tree = skin.node_tree
shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
output = next(n for n in tree.nodes if n.type == "OUTPUT_MATERIAL")
glow, picture, bend = (tree.nodes.new("ShaderNode" + k) for k in ("Emission", "TexImage", "NormalMap"))
blank = bpy.data.materials.new("Blank")
blank.use_nodes = True
mesh.materials.append(blank)
target = blank.node_tree.nodes.new("ShaderNodeTexImage")
blank.node_tree.nodes.active = target
longest = max(high.dimensions)
REACH = (longest * .013, longest * .027) if FISH else (.0035, .009) if SQUID or MACKEREL else (.005, .014)
scene.render.engine, scene.cycles.device, scene.cycles.samples = "CYCLES", "CPU", 4
high.select_set(True)
maps = {}
for name, source, alpha in (("Colour", "Colour", False), ("Mask", "Mask", False), ("Smooth", "Mask", True), ("Normal", "Normal", False)):
    image = bpy.data.images.load(str(SOURCE / f"{SOURCE.name}-{source}.png"), check_existing=False)
    image.colorspace_settings.name = "sRGB" if name == "Colour" else "Non-Color"
    image.alpha_mode = "CHANNEL_PACKED"
    picture.image = image
    if name == "Normal":
        tree.links.new(picture.outputs["Color"], bend.inputs["Color"])
        tree.links.new(bend.outputs[0], shader.inputs["Normal"])
        tree.links.new(shader.outputs[0], output.inputs["Surface"])
    else:
        tree.links.new(picture.outputs["Alpha" if alpha else "Color"], glow.inputs["Color"])
        tree.links.new(glow.outputs[0], output.inputs["Surface"])
    baked = bpy.data.images.new(name, SIZE, SIZE, alpha=False)
    baked.colorspace_settings.name = "sRGB" if name == "Colour" else "Non-Color"
    target.image = baked
    bpy.ops.object.bake(type="NORMAL" if name == "Normal" else "EMIT", use_selected_to_active=True,
                        cage_extrusion=REACH[0], max_ray_distance=REACH[1], margin=8)
    pixels = np.empty(SIZE * SIZE * 4, np.float32)
    baked.pixels.foreach_get(pixels)
    maps[name] = pixels.reshape(SIZE, SIZE, 4)
hit = (maps["Smooth"][..., 0] > .23) & ((not SQUID) | (maps["Colour"][..., :3].sum(2) > .06))                            # where pieces meet, some rays find nothing: fill from beside
if MACKEREL or FISH:                                       # its eye is truly black, so go by gloss and shade, and drop half-missed edges too
    hit = (maps["Smooth"][..., 0] > .36) & (maps["Mask"][..., 1] > .12)
    for _ in range(2):
        hit = hit & np.roll(hit, 1, 0) & np.roll(hit, -1, 0) & np.roll(hit, 1, 1) & np.roll(hit, -1, 1)
for _ in range(80):
    count = sum(np.roll(hit, st, ax) for st, ax in ((1, 0), (-1, 0), (1, 1), (-1, 1)))
    fill = ~hit & (count > 0)
    for a in maps.values():
        a[fill] = (sum(np.roll(a * hit[..., None], st, ax) for st, ax in ((1, 0), (-1, 0), (1, 1), (-1, 1)))[fill] / count[fill][:, None])
    hit |= fill
mask = np.dstack([maps["Mask"][..., 0], maps["Mask"][..., 1], np.zeros((SIZE, SIZE), np.float32), maps["Smooth"][..., 0]])
bpy.data.objects.remove(high)
OUT.mkdir(parents=True, exist_ok=True)
finish(crab, save(maps["Colour"], OUT / f"{NAME}-Colour.png", False), save(maps["Normal"], OUT / f"{NAME}-Normal.png", True),
       save(mask, OUT / f"{NAME}-Mask.png", True))
p = np.array([v.co for v in mesh.vertices])                  # before the moving parts are cut out
if pivots:
    detach(crab, pivots)
    bpy.ops.object.select_all(action="SELECT")
bpy.ops.export_scene.fbx(filepath=str(OUT / f"{NAME}.fbx"), use_selection=True, object_types={"MESH"},
                         axis_forward="-Z", axis_up="Y", bake_space_transform=True,
                         apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE", use_tspace=True)
print("Far:", tris, "triangles, size", np.ptp(p, 0).round(3), "base", p[:, 2].min().round(4), "texture", round(used, 2))
photograph(Vector(p.min(0)), Vector(p.max(0)), OUT)
