"""Pile copies of one finished shrimp into a tight heap. Free: Astra is not asked.

    python Tools/Astra/shrimp_heap.py PinkShrimp-folder ShrimpScoop-folder LooseShrimp-folder [seed]      (needs `pip install bpy`)

Each copy is turned, flipped, curled a little and lowered until it rests on the ones under it, so none floats or cuts deep.
Writes two models with the same shrimp in the same places: the detailed heap, and a light one for many heaps at once.
"""
import sys
from math import cos, pi, radians, sin
from pathlib import Path

import bpy                    # first: mathutils only exists once bpy is loaded
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).parent))
from build import finish, photograph, save

SOURCE, FULL, LIGHT = (Path(a).resolve() for a in sys.argv[1:4])
MOST, HALF = 9000, np.array([.085, .100])                    # triangles of the detailed heap, half the heap's size in metres
CELL, SINK, SEED = .0015, .0020, int((sys.argv + [4])[4])  # height grid, how far soft bodies press together
ALONG = (-.045, .03, .20, .40, .60, .80, 1)
SECTIONS = len(ALONG)                                        # cross sections of a light body
rng = np.random.default_rng(SEED)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(SOURCE / f"{SOURCE.name}.fbx"))
one = next(o for o in bpy.data.objects if o.type == "MESH")
mesh = one.data
mesh.transform(one.matrix_world)
mesh.calc_loop_triangles()
P = np.array([v.co[:] for v in mesh.vertices])
T = np.array([t.vertices[:] for t in mesh.loop_triangles])
L = np.array([t.loops[:] for t in mesh.loop_triangles])
UV = np.array([d.uv[:] for d in mesh.uv_layers[0].data])[L]

# Pieces that share places belong together; a long piece with hardly any surface is a feeler.
_, same = np.unique(P.round(6), axis=0, return_inverse=True)
same = same.ravel()
group = np.arange(same.max() + 1)
def root(i):
    while group[i] != i:
        group[i] = group[group[i]]
        i = group[i]
    return i
for a, b, c in same[T]:
    group[root(a)] = root(b)
    group[root(b)] = root(c)
piece = np.array([root(i) for i in same])
area = np.linalg.norm(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), axis=1) / 2
feeler = np.zeros(len(P), bool)
for g in np.unique(piece):
    mine = piece == g
    reach = np.ptp(P[mine], 0).max()
    if reach > .035 and area[mine[T[:, 0]]].sum() < .035 * reach ** 2:
        feeler |= mine
shell = piece == max(np.unique(piece[~feeler]), key=lambda g: area[(piece == g)[T[:, 0]]].sum())
print("Heap: shrimp", len(T), "triangles, feelers", feeler.sum(), "points, main body", shell.sum(), "points")
P[:, :2] -= (P[shell].min(0) + P[shell].max(0))[:2] / 2
P[:, 2] -= P[shell, 2].min()
THICK, COUNT = P[shell, 2].max(), min(16, MOST // len(T))


def posed(points, yaw, flip, curl):
    q = points.copy()
    y = q[:, 1]
    turn = curl * np.sign(y) * np.minimum(abs(y), .06) ** 2 / .06  # bend about the middle, more toward the ends
    q[:, 0], q[:, 1] = q[:, 0] * np.cos(turn) - y * np.sin(turn), q[:, 0] * np.sin(turn) + y * np.cos(turn)
    if flip:                                                 # onto its other side: half a turn about its length
        q[:, 0], q[:, 2] = -q[:, 0], THICK - q[:, 2]
    c, s = cos(yaw), sin(yaw)
    q[:, 0], q[:, 1] = q[:, 0] * c - q[:, 1] * s, q[:, 0] * s + q[:, 1] * c
    return q


thread = np.flatnonzero(feeler)                              # the points around one spot of a feeler share a height, or it tears into a band
ring = thread[np.array([np.argmax((np.linalg.norm(P[thread] - P[p], axis=1) < .0015) & (piece[thread] == piece[p])) for p in thread])]
solid = T[~feeler[T[:, 0]]]
bary = np.array([(a, b, 3 - a - b) for a in range(4) for b in range(4 - a)]) / 3
grid = np.zeros((240, 280))
cells = lambda p: (np.floor(p[:, 0] / CELL).astype(int) + 120, np.floor(p[:, 1] / CELL).astype(int) + 140)
table = np.zeros_like(grid, bool)
gx, gy = (np.indices(grid.shape) + .5) * CELL - np.array([.18, .21])[:, None, None]
table[(gx / HALF[0]) ** 2 + (gy / HALF[1]) ** 2 < .80] = True  # the heap's outline: an oval
placed = []
for n in range(COUNT):
    best = None
    for _ in range(500):
        yaw, flip, curl = rng.uniform(0, 2 * pi), rng.random() < .5, rng.uniform(-3, 7)
        q = posed(P, yaw, flip, curl)
        spread = 1 if n < COUNT * .55 else .45                 # the last ones go on top, near the middle
        away = rng.uniform(-1, 1, 2) * HALF * .72 * spread
        q[:, :2] += away
        s = q[~feeler]
        if (abs(s[:, :2]) > HALF + .004).any():
            continue
        dots = (bary @ q[solid]).reshape(-1, 3)
        # Lean on what lies below: fit a plane to the heights under it, then lower it until it touches.
        i, j = cells(dots)
        under = grid[i, j]
        mid = dots.mean(0)
        A = np.c_[dots[:, 0] - mid[0], dots[:, 1] - mid[1], np.ones(len(dots))]
        slope = np.clip(np.linalg.lstsq(A, under, rcond=None)[0][:2], -.45, .45)
        q[:, 2] += (q[:, :2] - mid[:2]) @ slope
        dots[:, 2] += (dots[:, :2] - mid[:2]) @ slope
        gap = under - dots[:, 2]
        rest = np.sort(gap)[-max(1, len(gap) // 50)]         # ignores the few highest dots
        lift = max(rest - SINK * (under.max() > 0), -dots[:, 2].min())
        fresh = np.unique(np.c_[i, j][(under == 0) & table[i, j]], axis=0)
        outside = np.mean(~table[i, j])
        score = len(fresh) / 700 - lift * 32 - outside * 2.2 + rng.uniform(0, .05)
        if best is None or score > best[0]:
            best = score, q, dots, lift, (yaw, flip, curl), away, slope, mid
    _, q, dots, lift, turn, away, slope, mid = best
    q[:, 2] += lift
    dots[:, 2] += lift
    for p, near in zip(thread, ring):                        # feelers lie down on whatever is there
        i, j = cells(np.clip(q[near:near + 1], [-.17, -.2, 0], [.17, .2, 1]))
        q[p, 2] = max(grid[i[0], j[0]], 0) + .0004 + min(.0012, max(0, P[p, 2] % .001))
    q[:, 2] = np.maximum(q[:, 2], 0)
    np.maximum.at(grid, cells(dots), dots[:, 2])
    placed.append((q, turn, away, slope, mid, lift))
bare = (grid == 0) & table
wide = bare.copy()
for _ in range(5):                                           # is any bare patch wider than one shrimp, about 16 mm?
    wide = wide & np.roll(wide, 1, 0) & np.roll(wide, -1, 0) & np.roll(wide, 1, 1) & np.roll(wide, -1, 1)
print("Heap: bare inside the outline", round(bare.sum() / table.sum(), 2), "spots wider than a shrimp", int(wide.sum()), "height mm", round(grid.max() * 1000, 1))


def picture(part):
    image = bpy.data.images.load(str(SOURCE / f"{SOURCE.name}-{part}.png"))
    image.colorspace_settings.name = "Non-Color"
    image.alpha_mode = "CHANNEL_PACKED"
    pixels = np.empty(len(image.pixels), np.float32)
    image.pixels.foreach_get(pixels)
    return pixels.reshape(image.size[1], image.size[0], 4)


maps = {part: picture(part) for part in ("Colour", "Normal", "Mask")}
TINTS = np.array([(1, 1, 1), (1.05, .93, .90), (.93, .90, .87), (1.04, 1.03, .99)])  # four slightly different shrimp


def halve(a):
    a = a[:len(a) // 2 * 2, :a.shape[1] // 2 * 2]
    return (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4


def make(out, points, faces, uvs, pictures, smooth=True):
    data = bpy.data.meshes.new(out.name)
    data.from_pydata(points.tolist(), [], faces.tolist())
    data.uv_layers.new(name="UVMap").data.foreach_set("uv", uvs.reshape(-1).astype(np.float32))
    for f in data.polygons:
        f.use_smooth = smooth
    thing = bpy.data.objects.new(out.name, data)
    bpy.context.scene.collection.objects.link(thing)
    out.mkdir(parents=True, exist_ok=True)
    finish(thing, *(save(pictures[k].astype(np.float32), out / f"{out.name}-{k}.png", k != "Colour") for k in ("Colour", "Normal", "Mask")))
    bpy.ops.object.select_all(action="DESELECT")
    thing.select_set(True)
    bpy.context.view_layer.objects.active = thing
    bpy.ops.export_scene.fbx(filepath=str(out / f"{out.name}.fbx"), use_selection=True, object_types={"MESH"},
                             axis_forward="-Z", axis_up="Y", bake_space_transform=True,
                             apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE", use_tspace=True)
    print("Heap:", out.name, len(faces), "triangles, low", points.min(0).round(3), "high", points.max(0).round(3))
    photograph(Vector(points.min(0)), Vector(points.max(0)), out)
    bpy.data.objects.remove(thing)


for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)

# The detailed heap: every copy uses one quarter of the picture, each quarter a slightly different shrimp.
size = maps["Colour"].shape[0]
quarters = {}
for part, pixels in maps.items():
    small = halve(pixels)
    sheet = np.tile(small, (2, 2, 1))
    if part == "Colour":
        for k, tint in enumerate(TINTS):
            r, c = (k // 2) * size // 2, (k % 2) * size // 2
            sheet[r:r + size // 2, c:c + size // 2, :3] = np.clip(small[..., :3] * tint, 0, 1)
    quarters[part] = sheet
points = np.concatenate([q for q, *_ in placed])
faces = np.concatenate([T + len(P) * k for k in range(COUNT)])
uvs = np.concatenate([UV / 2 + np.array([k % 4 % 2, k % 4 // 2]) / 2 for k in range(COUNT)])
make(FULL, points, faces, uvs, quarters)

# The light shrimp. Seen from above, a body is a curved band: slice it across its curve and keep four points a slice.
blades = np.zeros(len(P), bool)                              # the tail fan: the larger loose pieces at the tail end
for g in np.unique(piece[~feeler & ~shell]):
    blades |= (piece == g) & (area[(piece == g)[T[:, 0]]].sum() > 6e-5) & (P[piece == g][:, 1].mean() > .01)
assert blades.any()
fine = np.array([(a, b, 12 - a - b) for a in range(13) for b in range(13 - a)]) / 12
length = np.zeros(len(P))                                    # how far along its feeler each point lies
edges = np.unique(np.sort(np.concatenate([same[T[:, [0, 1]]], same[T[:, [1, 2]]], same[T[:, [2, 0]]]]), 1), axis=0)
spot = np.zeros((same.max() + 1, 3))
spot[same] = P
eyes = P[shell][np.argmin(P[shell][:, 1])]                   # the head points toward -Y
far = np.full(len(spot), np.inf)
for g in np.unique(piece[feeler]):
    mine = np.unique(same[piece == g])
    far[mine[np.argmin(np.linalg.norm(spot[mine] - eyes, axis=1))]] = 0
cost = np.linalg.norm(spot[edges[:, 0]] - spot[edges[:, 1]], axis=1)
for _ in range(200):
    np.minimum.at(far, edges[:, 0], far[edges[:, 1]] + cost)
    np.minimum.at(far, edges[:, 1], far[edges[:, 0]] + cost)
far = far[same]
long_ones = sorted(np.unique(piece[feeler]), key=lambda g: -far[piece == g][np.isfinite(far[piece == g])].max())[:2]


def light_shrimp(flip):
    q = posed(P, 0, flip, 0)
    band = (fine @ q[T[shell[T[:, 0]]]]).reshape(-1, 3)
    x, y = band[:, 0], band[:, 1]                            # the circle that fits the curve of the body
    a, b, _ = np.linalg.lstsq(np.c_[2 * x, 2 * y, np.ones(len(x))], x * x + y * y, rcond=None)[0]
    centre = np.array([a, b])
    angle = np.arctan2(y - b, x - a)
    middle = np.arctan2(y.mean() - b, x.mean() - a)
    angle = (angle - middle + pi) % (2 * pi) - pi
    away = np.hypot(x - a, y - b)
    ends = np.quantile(angle, [.002, .998])
    if np.interp(ends[0], np.sort(angle), y[np.argsort(angle)]) > 0:
        ends = ends[::-1]                                    # start at the head
    rows = []
    for k, t in enumerate(ALONG):
        at = ends[0] + (ends[1] - ends[0]) * t
        near = np.argsort(abs(angle - at))[:max(60, len(angle) // 60)]
        inner, outer = np.quantile(away[near], [.01, .99])
        top = np.quantile(band[near, 2], .97)
        if k == 0:                                           # a narrow front that carries the eyes
            inner, outer, top = inner + (outer - inner) * .16, outer - (outer - inner) * .10, top * .72
        for share, height in ((0, .30), (.28, .95), (.74, 1), (1, .40)):
            d = inner + (outer - inner) * share
            rows.append((centre[0] + d * cos(at + middle), centre[1] + d * sin(at + middle), top * height))
    faces = [f for k in range(SECTIONS - 1) for c in range(3)
             for f in ((4 * k + c, 4 * k + c + 1, 4 * k + c + 5), (4 * k + c, 4 * k + c + 5, 4 * k + c + 4))]
    rest = q[~feeler]
    beak = rest[np.argmin(rest[:, 1])]                       # flat pieces: the beak, then the tail fan
    rows += [(beak[0], beak[1], THICK * .5)]
    faces += [(3, 2, len(rows) - 1), (2, 1, len(rows) - 1)]
    last = 4 * (SECTIONS - 1)
    fan = q[blades]
    out = fan[:, :2].mean(0) - np.mean([w[:2] for w in rows[last:last + 4]], 0)
    out /= np.linalg.norm(out)
    side = np.array([-out[1], out[0]])
    side *= np.sign(side @ (np.array(rows[last + 3][:2]) - rows[last][:2]))
    reach, across = fan[:, :2] @ out, fan[:, :2] @ side
    base = len(rows)
    lo, hi, end, start = across.min(), across.max(), reach.max(), reach.min()
    for u, v in ((lo, start + (end - start) * .70), ((lo + hi) / 2, end), (hi, start + (end - start) * .70)):
        rows.append((*(out * v + side * u), THICK * .42))
    faces += [(last, last + 1, base), (last + 1, base + 1, base), (last + 1, last + 2, base + 1), (last + 2, base + 2, base + 1), (last + 2, last + 3, base + 2)]
    rows, faces = np.array(rows), np.array(faces)
    n = np.cross(rows[faces[:, 1]] - rows[faces[:, 0]], rows[faces[:, 2]] - rows[faces[:, 0]])[:, 2]
    faces[n < 0] = faces[n < 0][:, ::-1]                     # everything faces up
    return q, rows, faces


def smooth_normals(points, faces):
    n = np.zeros_like(points)
    flat = np.cross(points[faces[:, 1]] - points[faces[:, 0]], points[faces[:, 2]] - points[faces[:, 0]])
    for c in range(3):
        np.add.at(n, faces[:, c], flat)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


# Photograph both sides of the detailed shrimp from straight above: that picture is the light shrimp's texture.
TILE, SHEET, SPAN = 256, 512, .122                           # pixels of one picture, of the sheet, metres one picture shows
sheets = {k: np.zeros((SHEET, SHEET, 4)) for k in ("Colour", "Normal", "Mask")}
lights = []
dense = np.array([(a, b, 60 - a - b) for a in range(61) for b in range(61 - a)]) / 60
_, first = np.unique(same, return_index=True)
for flip in (False, True):
    q, rows, faces = light_shrimp(flip)
    shift = np.array([SPAN / 2, SPAN / 2])
    n = np.zeros((len(first), 3))                            # shared points, so that the shell shades smoothly
    spot = q[first]
    flat = np.cross(spot[same[T[:, 1]]] - spot[same[T[:, 0]]], spot[same[T[:, 2]]] - spot[same[T[:, 0]]])
    for c in range(3):
        np.add.at(n, same[T[:, c]], flat)
    n = (n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12))[same]
    light_n = smooth_normals(rows, faces)
    z = np.full((TILE, TILE), -1.)
    seen = {k: np.zeros((TILE, TILE, 4)) for k in sheets}
    detail, base = np.zeros((TILE, TILE, 3)), np.tile([0., 0., 1.], (TILE, TILE, 1))

    def paint(tri, values, write, depth):
        dots = dense @ tri
        i, j = (np.floor((dots[:, k] + shift[k]) / SPAN * TILE).astype(int) for k in (1, 0))
        ok = (i >= 0) & (j >= 0) & (i < TILE) & (j < TILE)
        order = np.argsort(dots[ok, 2])
        i, j, h = i[ok][order], j[ok][order], dots[ok, 2][order]
        win = h >= depth[i, j]
        depth[i[win], j[win]] = h[win]
        for value, target in zip(values, write):
            target[i[win], j[win]] = value[ok][order][win]

    for t, uv in zip(T, UV):
        if feeler[t[0]]:
            continue
        w = dense @ uv
        i, j = (np.clip((w[:, k] % 1 * size).astype(int), 0, size - 1) for k in (1, 0))
        paint(q[t], (maps["Colour"][i, j], maps["Mask"][i, j], dense @ n[t]), (seen["Colour"], seen["Mask"], detail), z)
    low = np.full((TILE, TILE), -1.)
    for t in faces:
        paint(rows[t], (dense @ light_n[t],), (base,), low)
    hit = z >= 0
    base /= np.linalg.norm(base, axis=2, keepdims=True)
    tangent = np.array([1., 0, 0]) - base * base[..., :1]
    tangent /= np.linalg.norm(tangent, axis=2, keepdims=True)
    slope = np.stack([(detail * tangent).sum(2), (detail * np.cross(base, tangent)).sum(2), (detail * base).sum(2)], 2)
    slope[..., 2] = np.maximum(slope[..., 2], .35)
    slope /= np.linalg.norm(slope, axis=2, keepdims=True)
    seen["Normal"][..., :3], seen["Normal"][..., 3] = slope / 2 + .5, 1
    missing = ~hit
    while missing.any():                                     # spread the picture's edge into the empty space around it
        good = (~missing).astype(float)
        total = sum(np.roll(good, st, ax) for st, ax in ((1, 0), (-1, 0), (1, 1), (-1, 1)))
        fill = missing & (total > 0)
        for a in seen.values():
            a[fill] = (sum(np.roll(a * good[..., None], st, ax) for st, ax in ((1, 0), (-1, 0), (1, 1), (-1, 1)))[fill] / total[fill][:, None])
        missing &= ~fill
    for tone in (0, 1):
        r, c = tone * TILE, int(flip) * TILE
        for k, a in seen.items():
            sheets[k][r:r + TILE, c:c + TILE] = a
        sheets["Colour"][r:r + TILE, c:c + TILE, :3] *= TINTS[tone * 2]
    lights.append((rows, faces, (rows[:, :2] + shift) / SPAN))
red = maps["Colour"][np.clip((UV[feeler[T[:, 0]]].mean(1)[:, 1] * size).astype(int), 0, size - 1), np.clip((UV[feeler[T[:, 0]]].mean(1)[:, 0] * size).astype(int), 0, size - 1)].mean(0)
sheets["Colour"][:10, :10], sheets["Normal"][:10, :10], sheets["Mask"][:10, :10] = red, (.5, .5, 1, 1), (0, 1, 0, .6)

sheets["Colour"][:10, 10:20] = np.clip(red * (1.5, 1.45, 1.4, 1), 0, 1)
sheets["Normal"][:10, 10:20], sheets["Mask"][:10, 10:20] = (.5, .5, 1, 1), (0, 1, 0, .7)

points, faces, uvs, start = [], [], [], 0
for k, (q, (yaw, flip, curl), away, slope, mid, lift) in enumerate(placed):
    rows, tris, uv = lights[int(flip)]
    p = posed(rows, yaw, False, -curl if flip else curl)     # rows of a flipped shrimp are flipped already
    p[:, :2] += away
    p[:, 2] += (p[:, :2] - mid[:2]) @ slope + lift
    points.append(p)
    faces.append(tris + start)
    corners = ((uv + np.array([int(flip), k % 2])) / 2)[tris]
    corners[6 * (SECTIONS - 1):6 * (SECTIONS - 1) + 2] = 15 / SHEET, 5 / SHEET  # the beak takes a plain brighter red
    uvs.append(corners)
    start += len(p)
    for g, stops in zip(long_ones, ((0, .12, .3, .5, .75, 1), (0, .3, .6, 1))):  # a feeler: a flat ribbon through a few points
        mine = np.flatnonzero((piece == g) & np.isfinite(far))
        path = np.array([q[mine[np.argmin(abs(far[mine] - far[mine].max() * u))]] for u in stops])
        ahead = np.gradient(path[:, :2], axis=0)
        ahead /= np.linalg.norm(ahead, axis=1, keepdims=True)
        wide = np.c_[-ahead[:, 1], ahead[:, 0], np.zeros(len(path))] * .00028
        points.append(np.r_[path + wide, path - wide] + [0, 0, .0006])
        ribbon = np.array([f for c in range(len(path) - 1) for f in ((c, c + len(path), c + len(path) + 1), (c, c + len(path) + 1, c + 1))])
        faces.append(ribbon + start)
        uvs.append(np.full((len(ribbon), 3, 2), 5 / SHEET))
        start += 2 * len(path)
points = np.concatenate(points)
points[:, 2] = np.maximum(points[:, 2], 0)
faces = np.concatenate(faces)
assert len(faces) <= 900, len(faces)
make(LIGHT, points, faces, np.concatenate(uvs), sheets)
