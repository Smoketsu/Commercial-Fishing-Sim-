import bpy
import bmesh
import mathutils
import math
import random

from mathutils import Vector

random.seed(73149)

# All construction coordinates are in millimetres.
# The finished mesh is converted to metres, with its origin at the
# suspension point in the middle of the waistband.

sin = math.sin
cos = math.cos
pi = math.pi
tau = 2.0 * pi

verts = []
faces = []
face_materials = []
face_detail = []
face_groups = []
attributes = {
    "band_drop": [],
    "leg_edge": [],
    "leg_run": [],
    "waist_run": [],
    "fly_edge": [],
    "front_panel": [],
    "flap": [],
}

def vertex(p, data=None):
    i = len(verts)
    verts.append(Vector(p))
    defaults = {
        "band_drop": 500.0,
        "leg_edge": 500.0,
        "leg_run": 0.0,
        "waist_run": 0.0,
        "fly_edge": 500.0,
        "front_panel": 0.0,
        "flap": 0.0,
    }
    if data:
        defaults.update(data)
    for key in attributes:
        attributes[key].append(float(defaults[key]))
    return i

def copy_vertex(index, position, changes=None):
    data = {key: values[index] for key, values in attributes.items()}
    if changes:
        data.update(changes)
    return vertex(position, data)

def face(indices, material=0, detail=0.85, group="cloth"):
    faces.append(tuple(indices))
    face_materials.append(material)
    face_detail.append(detail)
    face_groups.append(group)

def unit(v, fallback=(0.0, 0.0, 1.0)):
    if v.length_squared < 1.0e-16:
        return Vector(fallback)
    return v.normalized()

def polygon_normal(indices):
    n = Vector((0.0, 0.0, 0.0))
    for i, a in enumerate(indices):
        b = indices[(i + 1) % len(indices)]
        n += verts[a].cross(verts[b])
    return unit(n)

def surface_normals(polygons):
    accum = {}
    for poly in polygons:
        n = polygon_normal(poly)
        for j, index in enumerate(poly):
            a = unit(verts[poly[j - 1]] - verts[index])
            b = unit(verts[poly[(j + 1) % len(poly)]] - verts[index])
            angle = math.acos(max(-1.0, min(1.0, a.dot(b))))
            accum[index] = accum.get(index, Vector((0, 0, 0))) + n * angle
    return {i: unit(n) for i, n in accum.items()}

def boundary_edges(polygons):
    edges = {}
    for poly in polygons:
        for j, a in enumerate(poly):
            b = poly[(j + 1) % len(poly)]
            key = (min(a, b), max(a, b))
            if key in edges:
                del edges[key]
            else:
                edges[key] = (a, b)
    return list(edges.values())

# -------------------------------------------------------------------
# Tailored outer surface
# -------------------------------------------------------------------

front_x = [0, 26, 55, 83, 109, 135, 161, 185, 207, 223, 230]
front_hem_x = [0, 22, 43, 54, 68, 89, 115, 146, 176, 198, 210]
front_hem_d = [297, 296, 294, 263, 235, 207, 183, 165, 154, 151, 157]

back_x = [0, 33, 65, 97, 130, 162, 193, 218, 230]
back_hem_x = [0, 22, 43, 61, 86, 116, 150, 185, 210]
back_hem_d = [301, 301, 298, 268, 237, 210, 187, 168, 157]

front_y = [
    [1.5, 9, 16, 18, 23, 21, 26, 24, 22, 13, 0],
    [10, 16, 21, 21, 27, 23, 29, 26, 23, 14, 0],
    [14, 23, 18, 29, 22, 32, 25, 31, 22, 15, 0],
    [28, 34, 20, 32, 20, 35, 24, 33, 24, 16, 0],
    [40, 36, 25, 33, 18, 34, 21, 32, 23, 14, 0],
    [30, 29, 26, 28, 17, 29, 20, 28, 22, 14, 0],
]

back_y = [
    [9, 15, 19, 24, 23, 27, 24, 16, 0],
    [15, 21, 23, 27, 25, 30, 26, 17, 0],
    [21, 31, 20, 34, 21, 35, 25, 17, 0],
    [37, 27, 41, 24, 40, 24, 34, 18, 0],
    [44, 34, 47, 27, 42, 25, 32, 17, 0],
    [29, 27, 33, 26, 34, 24, 27, 15, 0],
]

row_blend = [0.0, 0.012, 0.064, 0.32, 0.655, 1.0]
row_drift = [0.0, -0.35, -0.8, 2.6, -2.3, 1.8]

def waist_sag(x):
    t = abs(x) / 230.0
    return (
        44.5 * (1.0 - math.exp(-1.24 * t)) /
        (1.0 - math.exp(-1.24))
        + 1.45 * sin(x * 0.026) * t
        + 0.75 * sin(x * 0.061) * t
    )

def cloth_point(is_front, r, j):
    k = abs(j)
    side = -1 if j < 0 else 1
    xs = front_x if is_front else back_x
    he_x = front_hem_x if is_front else back_hem_x
    he_d = front_hem_d if is_front else back_hem_d
    ys = front_y if is_front else back_y

    max_k = len(xs) - 1
    fraction = k / max_k
    blend = row_blend[r]
    original_x = side * xs[k]
    edge = k == max_k

    x = side * ((1.0 - blend) * xs[k] + blend * he_x[k])
    x += row_drift[r] * (1.0 - fraction ** 3)

    if j != 0 and not edge and r > 0:
        x += (
            1.1 * sin(0.054 * original_x + 0.73 * r)
            * sin(pi * fraction)
        )

    top = waist_sag(original_x)
    if not is_front:
        top += 8.8 * (1.0 - fraction) ** 2

    bottom = he_d[k]
    if not edge:
        bottom += 2.0 * sin(original_x * 0.043 + 0.6) * fraction
        bottom += 1.1 * sin(original_x * 0.083) * fraction

    if r == 0:
        depth = top
    elif r == 1:
        depth = top + 35.0
    elif r == 2:
        depth = top + 51.0 + 1.6 * sin(original_x * 0.117)
    elif r == 3:
        depth = top + 51.0 + 0.31 * (bottom - top - 51.0)
        depth += 1.5 * sin(original_x * 0.049 + 0.7)
    elif r == 4:
        depth = top + 51.0 + 0.65 * (bottom - top - 51.0)
        depth += 1.35 * sin(original_x * 0.056 - 0.4)
    else:
        depth = bottom

    y = ys[r][k]
    if not edge:
        if is_front:
            y += (
                (0.65 if r < 2 else 2.15)
                * sin(0.071 * original_x + 0.63 * r)
                * sin(pi * fraction)
            )
            y += (
                (0.0 if r < 2 else 1.55)
                * sin(0.032 * original_x - 0.8 * r)
                * sin(pi * fraction)
            )
        else:
            y += (
                (0.75 if r < 2 else 1.8)
                * sin(0.058 * original_x - 0.51 * r)
                * sin(pi * fraction)
            )
            y += (0.0 if r < 2 else 4.2) * sin(0.031 * original_x + 0.9 * r + 0.8) * sin(pi * fraction)

    if is_front:
        y = -y
    if edge:
        y = 1.8 * sin(original_x * 0.021 + 0.44 * r)

    if r == 0 and j == 0 and is_front:
        return Vector((0.0, -1.5, 0.0)), 0.0

    return Vector((x, y, -depth)), depth - top

front = []
back = []

for r in range(6):
    row = {}
    for j in range(-10, 11):
        p, drop = cloth_point(True, r, j)
        near_edge = 10.5 if r == 5 and abs(j) >= 2 else 500.0
        if r == 5 and abs(j) < 2:
            near_edge = 10.5 + (2 - abs(j)) * 21.5
        if r == 4:
            near_edge = 33.0 + 7.0 * (10 - abs(j))

        seam_index = [3, 3, 2, 1, 0, 0][r]
        seam_x = cloth_point(True, r, seam_index)[0].x
        center_x = cloth_point(True, r, 0)[0].x
        seam = abs(p.x - center_x) - abs(seam_x - center_x)
        if abs(j) == seam_index:
            seam = 0.0

        row[j] = vertex(p, {
            "band_drop": drop,
            "leg_edge": near_edge,
            "waist_run": p.x,
            "fly_edge": seam,
            "front_panel": 1.0,
        })
    front.append(row)

for r in range(6):
    row = {}
    for j in range(-8, 9):
        if abs(j) == 8:
            row[j] = front[r][10 if j > 0 else -10]
            continue

        p, drop = cloth_point(False, r, j)
        near_edge = 10.5 if r == 5 and abs(j) >= 2 else 500.0
        if r == 5 and abs(j) < 2:
            near_edge = 10.5 + (2 - abs(j)) * 21.5
        if r == 4:
            near_edge = 32.0 + 7.0 * (8 - abs(j))

        row[j] = vertex(p, {
            "band_drop": drop,
            "leg_edge": near_edge,
            "waist_run": p.x,
            "fly_edge": abs(p.x - cloth_point(False, r, 0)[0].x),
            "front_panel": 0.0,
        })
    back.append(row)

outer = []
outer_detail = []

def outer_face(indices, detail=0.88):
    outer.append(tuple(indices))
    outer_detail.append(detail)

# Diagonals are chosen so the fly's folded edge follows actual edges.
for r in range(5):
    for j in range(-10, 10):
        a = front[r][j]
        b = front[r + 1][j]
        c = front[r + 1][j + 1]
        d = front[r][j + 1]
        importance = 1.0 if r < 2 or abs(j) <= 4 else 0.88
        if j >= 0:
            outer_face((a, b, d), importance)
            outer_face((b, c, d), importance)
        else:
            outer_face((a, b, c), importance)
            outer_face((a, c, d), importance)

for r in range(5):
    for j in range(-8, 8):
        a = back[r][j]
        b = back[r][j + 1]
        c = back[r + 1][j + 1]
        d = back[r + 1][j]
        importance = 0.90 if r < 2 else 0.64
        if (r + j) % 2:
            outer_face((a, b, c), importance)
            outer_face((a, c, d), importance)
        else:
            outer_face((a, b, d), importance)
            outer_face((b, c, d), importance)

# The gusset curls underneath the garment and joins the seat.
gusset = [{j: front[5][j] for j in range(-2, 3)}]

for s in range(1, 4):
    row = {}
    t = s / 4.0
    for j in range(-2, 3):
        a = verts[front[5][j]]
        b = verts[back[5][j]]
        p = a.lerp(b, t)
        ratio = abs(j) / 2.0
        p.x += 1.3 * sin(pi * t) * (1.0 - ratio)
        p.x += (1 if j > 0 else -1 if j < 0 else 0) * (
            1.5 * sin(pi * t) * ratio
        )
        p.y = [-16.0, 0.8, 16.0][s - 1] * (1.0 - 0.08 * ratio)
        depth = [313.0, 320.0, 314.0][s - 1]
        depth -= 4.8 * ratio ** 2
        depth -= 0.6 * ratio * sin(1.3 * j + 0.8 * s)
        p.z = -depth

        row[j] = vertex(p, {
            "band_drop": 290.0,
            "leg_edge": 10.5 + (2 - abs(j)) * 21.5,
            "waist_run": p.x,
            "fly_edge": abs(p.x) + 10.0 * s,
            "front_panel": 1.0 - t,
        })
    gusset.append(row)

gusset.append({j: back[5][j] for j in range(-2, 3)})

for s in range(4):
    for j in range(-2, 2):
        a = gusset[s][j]
        b = gusset[s + 1][j]
        c = gusset[s + 1][j + 1]
        d = gusset[s][j + 1]
        outer_face((a, b, c), 0.77)
        outer_face((a, c, d), 0.77)

# Arc-length coordinates for the woven elastic.
for rows, count in ((front, 10), (back, 8)):
    for r, row in enumerate(rows):
        for sign in (-1, 1):
            arc = 0.0
            for k in range(1, count + 1):
                curr = row[sign * k]
                prev = row[sign * (k - 1)]
                arc += (verts[curr] - verts[prev]).length
                if rows is front or k != count:
                    attributes["waist_run"][curr] = sign * arc

# -------------------------------------------------------------------
# Continuous folded leg bindings
# -------------------------------------------------------------------

pre_normals = surface_normals(outer)
top_ids = set(front[0].values()) | set(back[0].values())
leg_boundaries = [
    (a, b) for a, b in boundary_edges(outer)
    if a not in top_ids and b not in top_ids
]

edge_out = {}
for a, b in leg_boundaries:
    tangent = unit(verts[b] - verts[a])
    n = unit(pre_normals[a] + pre_normals[b])
    outward = unit(tangent.cross(n))
    for i in (a, b):
        edge_out[i] = edge_out.get(i, Vector((0, 0, 0))) + outward

# Each half of the binding has its own continuous run from the side.
for sign in (-1, 1):
    front_path = [front[5][sign * k] for k in range(10, 1, -1)]
    front_path += [gusset[s][2 * sign] for s in (1, 2)]
    back_path = [back[5][sign * k] for k in range(8, 1, -1)]
    back_path += [gusset[s][2 * sign] for s in (3, 2)]

    def cumulative(path):
        values = [0.0]
        for i in range(1, len(path)):
            values.append(values[-1] + (verts[path[i]] - verts[path[i - 1]]).length)
        return values

    front_lengths = cumulative(front_path)
    back_lengths = cumulative(back_path)
    target = 0.5 * (front_lengths[-1] + back_lengths[-1])

    for path, lengths in ((front_path, front_lengths), (back_path, back_lengths)):
        for index, length in zip(path, lengths):
            attributes["leg_run"][index] = length * target / lengths[-1]

rim = {}
for i, direction in edge_out.items():
    n = pre_normals[i]
    out = direction - n * direction.dot(n)
    out = unit(out)
    p = verts[i] + out * 10.5 + n * 0.85
    p.z = max(p.z, -319.3)
    rim[i] = copy_vertex(i, p, {"leg_edge": 0.0})

for a, b in leg_boundaries:
    outer_face((b, a, rim[a]), 0.97)
    outer_face((b, rim[a], rim[b]), 0.97)

# -------------------------------------------------------------------
# Closed 3 mm cloth shell
# -------------------------------------------------------------------

cloth_normals = surface_normals(outer)
open_edges = boundary_edges(outer)
inner = {}

for i, n in cloth_normals.items():
    if i in top_ids:
        horizontal = unit(Vector((n.x, n.y, 0.0)), (0.0, -1.0, 0.0))
        p = verts[i] - horizontal * 3.0
    else:
        p = verts[i] - n * 3.0

    if i == front[0][0]:
        p = Vector((0.0, 1.5, 0.0))

    inner[i] = copy_vertex(i, p)

for poly, importance in zip(outer, outer_detail):
    face(poly, 0, importance, "outer")
    face(tuple(inner[i] for i in reversed(poly)), 0, 0.33, "inner")

for a, b in open_edges:
    face((b, a, inner[a], inner[b]), 0, 0.75, "binding_wall")

# -------------------------------------------------------------------
# Actual layered fly panel
# -------------------------------------------------------------------

# This bib follows the diagonals of the front topology. Its free
# right-hand edge is turned outward while the left edge is sewn down.
panel_rows = {
    1: list(range(-3, 4)),
    2: list(range(-2, 3)),
    3: list(range(-1, 2)),
    4: [0],
}
panel_ids = {
    front[r][j] for r, columns in panel_rows.items() for j in columns
}
panel_surface = [poly for poly in outer if all(i in panel_ids for i in poly)]

panel_top = {}
panel_bottom = {}

for r, columns in panel_rows.items():
    extent = max(1, max(abs(j) for j in columns))
    for j in columns:
        i = front[r][j]
        n = cloth_normals[i]
        lateral = j / extent
        free = 0.5 + 0.5 * lateral
        rise = 0.8 + 1.9 * free ** 2

        if r == 1:
            rise *= 0.47
        if r == 4:
            rise = 0.65

        p = verts[i] + n * rise
        if j == max(columns) and r in (2, 3):
            p.x += 0.55
            p.y -= 0.35

        panel_top[i] = copy_vertex(i, p, {"flap": 1.0})
        panel_bottom[i] = copy_vertex(
            i, verts[i] - n * 0.45, {"flap": 1.0}
        )

for poly in panel_surface:
    face(tuple(panel_top[i] for i in poly), 0, 1.0, "flap_outer")
    face(tuple(panel_bottom[i] for i in reversed(poly)), 0, 0.3, "flap_inner")

for a, b in boundary_edges(panel_surface):
    face(
        (panel_top[b], panel_top[a], panel_bottom[a], panel_bottom[b]),
        0, 0.95, "flap_wall"
    )

# -------------------------------------------------------------------
# Forged fishing hook and eye
# -------------------------------------------------------------------

def loft(rings, material, detail, group, closed=False):
    pairs = len(rings) if closed else len(rings) - 1
    sides = len(rings[0])
    for j in range(pairs):
        a = rings[j]
        b = rings[(j + 1) % len(rings)]
        for k in range(sides):
            q = (k + 1) % sides
            face((a[k], a[q], b[q], b[k]), material, detail, group)
    if not closed:
        face(tuple(reversed(rings[0])), material, detail, group + "_cap")
        face(tuple(rings[-1]), material, detail, group + "_cap")

def tube(points, radii, sides, material, group):
    centers = [Vector(p) for p in points]
    rings = []
    u = Vector((0.0, 1.0, 0.0))

    for j, center in enumerate(centers):
        if j == 0:
            tangent = unit(centers[1] - centers[0])
        elif j == len(centers) - 1:
            tangent = unit(centers[-1] - centers[-2])
        else:
            tangent = unit(
                unit(centers[j] - centers[j - 1]) +
                unit(centers[j + 1] - centers[j])
            )

        u = unit(u - tangent * tangent.dot(u), (1.0, 0.0, 0.0))
        v = unit(tangent.cross(u))
        ring = []
        for k in range(sides):
            angle = tau * k / sides
            p = center + radii[j] * (u * cos(angle) + v * sin(angle))
            ring.append(vertex(p))
        rings.append(ring)

    loft(rings, material, 0.95, group)

hook_path = [
    (0.0, -5.0, -9.1),
    (-0.2, -8.2, -17.0),
    (-0.6, -13.3, -28.5),
    (-0.5, -19.1, -40.0),
    (0.0, -23.7, -48.0),
    (1.3, -26.5, -53.2),
    (4.6, -27.8, -56.8),
    (9.4, -27.9, -58.0),
    (14.2, -26.8, -56.5),
    (17.9, -24.3, -52.9),
    (19.0, -20.0, -47.5),
    (18.4, -14.8, -40.8),
    (16.1, -9.4, -33.3),
]

hook_radii = [
    1.65, 1.7, 1.72, 1.74, 1.76, 1.76, 1.73,
    1.68, 1.60, 1.48, 1.26, 0.86, 0.10
]
tube(hook_path, hook_radii, 6, 1, "hook")

eye = []
for j in range(10):
    a = tau * j / 10
    radial = Vector((sin(a), 0.0, cos(a)))
    center = Vector((0.0, -4.7, -6.0)) + radial * 4.5
    ring = []
    for k in range(5):
        angle = tau * k / 5
        p = center + 1.5 * (
            radial * cos(angle) + Vector((0.0, -1.0, 0.0)) * sin(angle)
        )
        ring.append(vertex(p))
    eye.append(ring)
loft(eye, 1, 0.95, "hook", True)

# -------------------------------------------------------------------
# Small scraps of wet bladderwrack caught in the bindings
# -------------------------------------------------------------------

def weed_blade(anchor, bends, widths, tilts):
    rings = []
    centers = [anchor + Vector(delta) for delta in bends]

    for j, p in enumerate(centers):
        if j == 0:
            tangent = unit(centers[1] - p)
        elif j == len(centers) - 1:
            tangent = unit(p - centers[j - 1])
        else:
            tangent = unit(centers[j + 1] - centers[j - 1])

        axis = Vector((cos(tilts[j]), sin(tilts[j]), 0.0))
        axis = unit(axis - tangent * axis.dot(tangent))
        normal = unit(tangent.cross(axis))
        w = widths[j] * 0.5
        h = 0.34 if j < len(centers) - 1 else 0.18
        ring = [
            vertex(p + axis * w + normal * h),
            vertex(p - axis * w + normal * h),
            vertex(p - axis * w - normal * h),
            vertex(p + axis * w - normal * h),
        ]
        rings.append(ring)

    loft(rings, 2, 0.8, "weed")

def binding_anchor(i, fraction=0.0, neighbor=None):
    root = verts[rim[i]].lerp(verts[inner[rim[i]]], 0.42)
    if neighbor is not None:
        other = verts[rim[neighbor]].lerp(verts[inner[rim[neighbor]]], 0.42)
        root = root.lerp(other, fraction)
    return root

root_a = binding_anchor(front[5][-6], 0.36, front[5][-5])
weed_blade(
    root_a,
    [(0, 0, 0), (-1.5, -2.4, -5.0), (-4.5, -3.8, -12.0),
     (-3.2, -5.6, -20.0), (-6.5, -4.6, -27.0)],
    [2.0, 4.2, 4.8, 3.0, 0.7],
    [0.1, 0.3, 0.8, 0.45, -0.12]
)
weed_blade(
    root_a + Vector((0.4, -0.1, -0.3)),
    [(0, 0, 0), (2.4, -1.7, -4.5), (5.3, -2.8, -8.0),
     (6.3, -4.9, -13.0), (5.5, -6.0, -16.8)],
    [1.7, 3.0, 3.6, 2.1, 0.6],
    [0.0, -0.3, -0.55, 0.1, 0.6]
)
root_b = binding_anchor(front[5][4], 0.55, front[5][3])
weed_blade(
    root_b,
    [(0, 0, 0), (1.8, -1.4, -3.8), (3.8, -2.2, -8.5),
     (3.4, -3.1, -13.5), (1.9, -2.7, -18.0)],
    [1.3, 2.8, 3.2, 2.0, 0.5],
    [0.0, 0.35, 0.15, -0.4, -0.75]
)

# -------------------------------------------------------------------
# Shader construction helpers
# -------------------------------------------------------------------

class Surface:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.nodes = self.mat.node_tree.nodes
        self.links = self.mat.node_tree.links
        self.nodes.clear()
        self.counter = 0

        self.out = self.node("ShaderNodeOutputMaterial")
        self.bsdf = self.node("ShaderNodeBsdfPrincipled")
        self.links.new(self.bsdf.outputs["BSDF"], self.out.inputs["Surface"])

        tex = self.node("ShaderNodeTexCoord")
        scale = self.node("ShaderNodeVectorMath")
        scale.operation = 'SCALE'
        self.link(tex.outputs["Object"], scale.inputs[0])
        scale.inputs["Scale"].default_value = 1000.0
        self.pos = scale.outputs[0]

        separate = self.node("ShaderNodeSeparateXYZ")
        self.link(self.pos, separate.inputs[0])
        self.x, self.y, self.z = separate.outputs[:3]

    def node(self, kind):
        n = self.nodes.new(kind)
        layer = self.counter // 18
        row = self.counter % 18
        n.location = (-2100 + layer * 205, 1100 - row * 155)
        self.counter += 1
        return n

    def link(self, value, socket):
        if isinstance(value, (float, int)):
            socket.default_value = float(value)
        elif isinstance(value, (tuple, list)):
            socket.default_value = tuple(value)
        else:
            self.links.new(value, socket)

    def math(self, operation, a, b=None, c=None):
        n = self.node("ShaderNodeMath")
        n.operation = operation
        self.link(a, n.inputs[0])
        if b is not None:
            self.link(b, n.inputs[1])
        if c is not None:
            self.link(c, n.inputs[2])
        return n.outputs[0]

    def add(self, a, b):
        return self.math('ADD', a, b)

    def sub(self, a, b):
        return self.math('SUBTRACT', a, b)

    def mul(self, a, b):
        return self.math('MULTIPLY', a, b)

    def minimum(self, a, b):
        return self.math('MINIMUM', a, b)

    def maximum(self, a, b):
        return self.math('MAXIMUM', a, b)

    def absolute(self, a):
        return self.math('ABSOLUTE', a)

    def clamp(self, a):
        return self.minimum(1.0, self.maximum(0.0, a))

    def ramp(self, value, low, high):
        n = self.node("ShaderNodeMapRange")
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        self.link(value, n.inputs[0])
        n.inputs[1].default_value = low
        n.inputs[2].default_value = high
        n.inputs[3].default_value = 0.0
        n.inputs[4].default_value = 1.0
        return n.outputs[0]

    def invert(self, a):
        return self.sub(1.0, a)

    def stripe(self, distance, half_width, feather):
        return self.invert(
            self.ramp(self.absolute(distance), half_width - feather, half_width + feather)
        )

    def wave(self, value, period):
        return self.add(
            0.5, self.mul(0.5, self.math('SINE', self.mul(value, tau / period)))
        )

    def noise(self, scale, detail=3.0, roughness=0.6, vector=None, distortion=0.0):
        n = self.node("ShaderNodeTexNoise")
        n.noise_dimensions = '3D'
        self.link(self.pos if vector is None else vector, n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = roughness
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    def vector(self, x, y, z):
        n = self.node("ShaderNodeCombineXYZ")
        self.link(x, n.inputs[0])
        self.link(y, n.inputs[1])
        self.link(z, n.inputs[2])
        return n.outputs[0]

    def attr(self, name):
        n = self.node("ShaderNodeAttribute")
        n.attribute_type = 'GEOMETRY'
        n.attribute_name = name
        return n.outputs["Fac"]

    def mix(self, fac, a, b):
        n = self.node("ShaderNodeMix")
        n.data_type = 'RGBA'
        n.clamp_factor = True
        self.link(fac, n.inputs[0])
        self.link(a, n.inputs[6])
        self.link(b, n.inputs[7])
        return n.outputs[2]

    def lerp(self, fac, a, b):
        return self.add(a, self.mul(fac, self.sub(b, a)))

    def bump(self, height, distance, strength, normal=None):
        n = self.node("ShaderNodeBump")
        n.inputs["Distance"].default_value = distance
        n.inputs["Strength"].default_value = strength
        self.link(height, n.inputs["Height"])
        if normal is not None:
            self.link(normal, n.inputs["Normal"])
        return n.outputs["Normal"]

    def finish(self, color, metallic, roughness, normal):
        self.link(color, self.bsdf.inputs["Base Color"])
        self.link(metallic, self.bsdf.inputs["Metallic"])
        self.link(roughness, self.bsdf.inputs["Roughness"])
        self.link(normal, self.bsdf.inputs["Normal"])
        self.bsdf.location = (1450, 300)
        self.out.location = (1790, 300)
        return self.mat

# -------------------------------------------------------------------
# Damp cotton, woven elastic, sewn piping, repairs and beach grit
# -------------------------------------------------------------------

s = Surface("Underpants | Salt-soaked cotton")
drop = s.attr("band_drop")
leg = s.attr("leg_edge")
leg_run = s.attr("leg_run")
waist_run = s.attr("waist_run")
fly = s.attr("fly_edge")
frontness = s.attr("front_panel")
flap = s.attr("flap")
depth = s.mul(s.z, -1.0)

large = s.noise(0.0145, 4.0, 0.64, distortion=0.19)
medium = s.noise(0.071, 4.5, 0.67, distortion=0.12)
fine = s.noise(0.64, 3.0, 0.72)
fiber = s.noise(3.8, 2.0, 0.67)

wet_depth = s.add(depth, s.mul(s.sub(large, 0.5), 75.0))
wet = s.ramp(wet_depth, 80.0, 291.0)
wet = s.clamp(s.add(s.mul(wet, 0.83), s.mul(medium, 0.17)))

dry_cotton = s.mix(
    large, (0.545, 0.537, 0.465, 1.0), (0.752, 0.739, 0.661, 1.0)
)
wet_cotton = s.mix(
    large, (0.294, 0.309, 0.270, 1.0), (0.487, 0.499, 0.436, 1.0)
)
color = s.mix(wet, dry_cotton, wet_cotton)

# Irregular traces of old yellow-grey saltwater staining.
stain_field = s.add(
    s.mul(large, 0.69),
    s.add(s.mul(medium, 0.23), s.mul(fine, 0.08))
)
stain = s.mul(s.ramp(stain_field, 0.50, 0.71), 0.32)
color = s.mix(stain, color, (0.335, 0.301, 0.184, 1.0))

band = s.invert(s.ramp(drop, 34.3, 35.6))
leg_mask = s.invert(s.ramp(leg, 9.9, 11.2))
binding = s.maximum(band, leg_mask)

elastic_dry = s.mix(
    medium, (0.576, 0.563, 0.488, 1.0), (0.759, 0.737, 0.647, 1.0)
)
elastic_wet = s.mix(
    medium, (0.365, 0.382, 0.325, 1.0), (0.563, 0.565, 0.484, 1.0)
)
elastic = s.mix(wet, elastic_dry, elastic_wet)
color = s.mix(binding, color, elastic)

# One woven red stripe, continuous around the waistband.
stripe_center = s.add(16.3, s.mul(s.sub(fine, 0.5), 0.34))
red_stripe = s.mul(band, s.stripe(s.sub(drop, stripe_center), 3.05, 0.28))
red = s.mix(
    medium, (0.245, 0.018, 0.017, 1.0), (0.480, 0.051, 0.032, 1.0)
)
red = s.mix(s.mul(fine, 0.13), red, (0.638, 0.331, 0.238, 1.0))
color = s.mix(red_stripe, color, red)

# Piping is shaded across its width, with two stitched margins.
fly_zone = s.mul(
    s.ramp(frontness, 0.74, 0.98),
    s.mul(s.ramp(drop, 33.0, 36.5), s.invert(s.ramp(depth, 273.0, 303.0)))
)
behind = s.invert(s.ramp(frontness, 0.02, 0.22))
fly_zone = s.maximum(fly_zone, s.mul(behind, s.ramp(drop, 33.0, 36.5)))
fly_distance = s.absolute(fly)
fly_tape = s.mul(fly_zone, s.invert(s.ramp(fly_distance, 4.7, 5.8)))
fly_core = s.mul(fly_zone, s.invert(s.ramp(fly_distance, 0.3, 3.9)))
fly_stitch = s.mul(
    fly_zone, s.stripe(s.sub(fly_distance, 3.85), 0.42, 0.22)
)
fly_groove = s.mul(
    fly_zone, s.stripe(s.sub(fly_distance, 5.5), 0.64, 0.32)
)

piping_color = s.mix(
    wet, (0.760, 0.745, 0.665, 1.0), (0.478, 0.486, 0.419, 1.0)
)
color = s.mix(s.mul(fly_tape, 0.86), color, piping_color)
color = s.mix(
    s.mul(fly_groove, 0.26), color, (0.206, 0.203, 0.166, 1.0)
)
color = s.mix(
    s.mul(flap, 0.055), color, (0.755, 0.715, 0.618, 1.0)
)

# Narrow compression lines along both woven bindings.
waist_sew = s.maximum(
    s.stripe(s.sub(drop, 2.1), 0.47, 0.23),
    s.maximum(
        s.stripe(s.sub(drop, 31.7), 0.47, 0.23),
        s.stripe(s.sub(drop, 34.3), 0.40, 0.18)
    )
)
leg_sew = s.maximum(
    s.stripe(s.sub(leg, 1.85), 0.36, 0.19),
    s.stripe(s.sub(leg, 8.8), 0.44, 0.22)
)
waist_sew = s.mul(waist_sew, band)
leg_sew = s.mul(leg_sew, leg_mask)
sewing = s.maximum(fly_stitch, s.maximum(waist_sew, leg_sew))

waist_thread = s.wave(waist_run, 2.35)
leg_thread = s.wave(leg_run, 2.15)
fly_thread = s.wave(s.add(depth, s.mul(s.x, 0.19)), 2.1)
thread = s.maximum(
    s.mul(waist_sew, waist_thread),
    s.maximum(s.mul(leg_sew, leg_thread), s.mul(fly_stitch, fly_thread))
)
color = s.mix(
    s.mul(sewing, 0.24), color, (0.242, 0.227, 0.183, 1.0)
)
color = s.mix(
    s.mul(thread, 0.60), color, (0.774, 0.754, 0.643, 1.0)
)

# A small, irregularly edged cotton repair on the left hip.
px = s.add(s.x, 137.0)
pz = s.sub(depth, 119.0)
patch_u = s.add(s.mul(px, 0.982), s.mul(pz, 0.189))
patch_v = s.sub(s.mul(pz, 0.982), s.mul(px, 0.189))
du = s.sub(s.absolute(patch_u), 16.8)
dv = s.sub(s.absolute(patch_v), 11.4)
rounded = s.add(
    s.math(
        'SQRT',
        s.add(
            s.math('POWER', s.maximum(du, 0.0), 2.0),
            s.math('POWER', s.maximum(dv, 0.0), 2.0)
        )
    ),
    s.minimum(s.maximum(du, dv), 0.0)
)
patch_distance = s.sub(
    s.add(rounded, s.mul(s.sub(fine, 0.5), 1.25)), 3.1
)
patch_front = s.mul(
    s.ramp(frontness, 0.90, 0.99), s.invert(s.ramp(s.y, -12.0, -5.0))
)
patch = s.mul(
    patch_front, s.invert(s.ramp(patch_distance, -0.30, 0.30))
)
patch_border = s.mul(
    patch_front, s.stripe(s.add(patch_distance, 1.85), 0.41, 0.18)
)
patch_dashes = s.mul(
    patch_border,
    s.ramp(s.wave(s.add(patch_u, patch_v), 2.8), 0.28, 0.54)
)
patch_color = s.mix(
    medium, (0.394, 0.397, 0.319, 1.0), (0.594, 0.580, 0.466, 1.0)
)
color = s.mix(s.mul(patch, 0.90), color, patch_color)
color = s.mix(
    s.mul(patch_dashes, 0.83), color, (0.717, 0.686, 0.538, 1.0)
)

# Mineral residue settles into the stitched margins.
seam_dirt = s.maximum(
    fly_groove,
    s.maximum(
        s.stripe(s.sub(drop, 35.4), 1.8, 0.9),
        s.stripe(s.sub(leg, 10.7), 1.4, 0.7)
    )
)
grime = s.mul(
    s.mul(seam_dirt, s.ramp(medium, 0.34, 0.72)), 0.38
)
color = s.mix(grime, color, (0.194, 0.183, 0.126, 1.0))

salt_line = s.stripe(
    s.sub(s.add(depth, s.mul(s.sub(large, 0.5), 70.0)), 223.0),
    4.6, 3.3
)
salt = s.mul(
    s.mul(salt_line, s.ramp(fine, 0.47, 0.67)), 0.25
)
color = s.mix(salt, color, (0.755, 0.751, 0.672, 1.0))

# Sparse grains of sand in the wet lower cloth.
sand_node = s.node("ShaderNodeTexVoronoi")
sand_node.voronoi_dimensions = '3D'
sand_node.feature = 'F1'
sand_node.distance = 'EUCLIDEAN'
s.link(s.pos, sand_node.inputs["Vector"])
sand_node.inputs["Scale"].default_value = 0.49
sand_node.inputs["Randomness"].default_value = 1.0

sand = s.invert(s.ramp(sand_node.outputs["Distance"], 0.086, 0.174))
sand = s.mul(sand, s.ramp(depth, 134.0, 263.0))
sand = s.mul(sand, s.ramp(medium, 0.46, 0.64))
sand_color = s.mix(
    fine, (0.148, 0.113, 0.061, 1.0), (0.675, 0.526, 0.293, 1.0)
)
color = s.mix(sand, color, sand_color)

# Weft and warp. Object-space coordinates keep the weave continuous
# over the sewn sides, rolled openings and underside of the gusset.
warp_coord = s.add(
    s.add(s.x, s.mul(s.y, 0.48)),
    s.mul(s.sub(medium, 0.5), 0.62)
)
weft_coord = s.add(
    s.add(depth, s.mul(s.y, 0.36)),
    s.mul(s.sub(medium, 0.5), 0.44)
)
warp = s.wave(warp_coord, 0.61)
weft = s.wave(weft_coord, 0.49)
weave = s.add(
    s.mul(s.mul(warp, weft), 0.61),
    s.add(s.mul(warp, 0.19), s.mul(fiber, 0.20))
)

waist_ribs = s.wave(
    s.add(waist_run, s.mul(s.sub(fine, 0.5), 0.14)), 1.10
)
leg_ribs = s.wave(
    s.add(leg_run, s.mul(s.sub(fine, 0.5), 0.12)), 0.94
)
ribbing = s.maximum(
    s.mul(waist_ribs, band), s.mul(leg_ribs, leg_mask)
)
color = s.mix(
    s.mul(s.invert(weave), 0.043), color, (0.294, 0.289, 0.239, 1.0)
)
color = s.mix(
    s.mul(ribbing, 0.057), color, (0.820, 0.792, 0.680, 1.0)
)

# Gathered elastic puckers taper into longer, softer wet-cloth creases.
pucker_vector = s.vector(
    s.mul(s.x, 1.0),
    s.mul(s.y, 0.64),
    s.mul(s.z, 0.18)
)
pucker_noise = s.noise(0.147, 3.0, 0.56, pucker_vector, 0.35)
pucker_mask = s.mul(
    s.ramp(drop, 29.0, 39.0), s.invert(s.ramp(drop, 40.0, 82.0))
)
puckers = s.mul(pucker_mask, s.sub(pucker_noise, 0.5))

fold_vector = s.vector(
    s.add(s.x, s.mul(s.z, 0.065)),
    s.mul(s.y, 0.6),
    s.mul(s.z, 0.115)
)
fold_noise = s.noise(0.079, 2.5, 0.59, fold_vector, 0.38)
fold_height = s.mul(
    s.mul(s.sub(fold_noise, 0.5), s.invert(binding)), 0.54
)
fold_height = s.add(fold_height, s.mul(puckers, 1.25))
fan = s.math('ARCTAN2', s.x, s.add(depth, 55.0))
fan = s.add(s.mul(fan, 100.0), s.mul(s.sub(large, 0.5), 34.0))
sag = s.math('POWER', s.wave(fan, 15.5), 2.2)
sag = s.mul(sag, s.ramp(s.noise(0.021, 2.0, 0.5), 0.36, 0.62))
sag = s.mul(s.mul(sag, behind), s.mul(s.ramp(drop, 38.0, 95.0), s.invert(binding)))
fold_height = s.add(fold_height, s.mul(sag, 1.9))
color = s.mix(s.mul(s.mul(s.invert(s.wave(fan, 15.5)), behind), s.mul(s.ramp(drop, 38.0, 95.0), 0.16)), color, (0.230, 0.232, 0.196, 1.0))

broad_normal = s.bump(fold_height, 0.00135, 0.58)

tailoring = s.add(
    s.mul(fly_core, 0.83),
    s.add(
        s.mul(fly_tape, 0.35),
        s.add(s.mul(fly_groove, -0.37), s.mul(binding, 0.38))
    )
)
tailoring = s.add(tailoring, s.mul(patch, 0.67))
tailoring = s.add(tailoring, s.mul(patch_dashes, 0.24))
tailoring = s.add(tailoring, s.mul(sewing, -0.22))
tailoring = s.add(tailoring, s.mul(thread, 0.28))
tailored_normal = s.bump(tailoring, 0.00105, 0.78, broad_normal)

fiber_height = s.add(
    s.mul(weave, 0.62),
    s.add(s.mul(ribbing, 0.94), s.mul(fiber, 0.24))
)
fiber_height = s.add(fiber_height, s.mul(sand, 1.05))
fiber_normal = s.bump(fiber_height, 0.000175, 0.61, tailored_normal)

roughness = s.lerp(wet, 0.842, 0.492)
roughness = s.add(roughness, s.mul(s.sub(fine, 0.5), 0.135))
roughness = s.add(roughness, s.mul(binding, 0.038))
roughness = s.add(roughness, s.mul(sand, 0.16))
roughness = s.clamp(roughness)

cotton_material = s.finish(color, 0.0, roughness, fiber_normal)
cotton_material.diffuse_color = (0.61, 0.60, 0.53, 1.0)

# -------------------------------------------------------------------
# Salt-worn dark steel
# -------------------------------------------------------------------

h = Surface("Underpants | Weathered hook steel")
steel_noise = h.noise(0.63, 4.0, 0.64)
steel_fine = h.noise(4.2, 2.0, 0.63)
steel_bloom = h.noise(0.17, 3.0, 0.68, distortion=0.26)

steel_color = h.mix(
    steel_noise, (0.083, 0.108, 0.121, 1.0), (0.339, 0.390, 0.412, 1.0)
)
oxide = h.mul(
    h.ramp(steel_bloom, 0.575, 0.736),
    h.ramp(steel_noise, 0.41, 0.65)
)
steel_color = h.mix(oxide, steel_color, (0.142, 0.061, 0.024, 1.0))
steel_rough = h.add(
    h.lerp(steel_noise, 0.211, 0.396), h.mul(oxide, 0.29)
)
steel_normal = h.bump(
    h.add(h.mul(steel_fine, 0.53), h.mul(oxide, 0.7)), 0.000052, 0.48
)
steel_material = h.finish(
    steel_color, h.lerp(oxide, 0.96, 0.34), steel_rough, steel_normal
)
steel_material.diffuse_color = (0.19, 0.23, 0.25, 1.0)

# -------------------------------------------------------------------
# Wet olive seaweed
# -------------------------------------------------------------------

w = Surface("Underpants | Wet wrack")
weed_noise = w.noise(0.39, 3.5, 0.65, distortion=0.18)
weed_fine = w.noise(2.6, 2.0, 0.58)
weed_color = w.mix(
    weed_noise, (0.026, 0.039, 0.014, 1.0), (0.181, 0.192, 0.055, 1.0)
)
weed_color = w.mix(
    w.mul(weed_fine, 0.18), weed_color, (0.196, 0.133, 0.037, 1.0)
)
weed_rough = w.lerp(weed_noise, 0.223, 0.401)
weed_normal = w.bump(weed_fine, 0.000095, 0.43)
weed_material = w.finish(weed_color, 0.0, weed_rough, weed_normal)
weed_material.diffuse_color = (0.099, 0.121, 0.031, 1.0)

# -------------------------------------------------------------------
# Assemble a single mesh. All material regions share the object and
# its future texture set. No UV layer is created.
# -------------------------------------------------------------------

triangle_count = sum(len(poly) - 2 for poly in faces)
assert triangle_count <= 1500, "Triangle budget exceeded"

mesh = bpy.data.meshes.new("Underpants")
mesh.from_pydata(
    [tuple(p * 0.001) for p in verts],
    [],
    faces
)
mesh.update(calc_edges=True)

obj = bpy.data.objects.new("Underpants", mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

mesh.materials.append(cotton_material)
mesh.materials.append(steel_material)
mesh.materials.append(weed_material)

for i, poly in enumerate(mesh.polygons):
    poly.material_index = face_materials[i]
    poly.use_smooth = True

for key, values in attributes.items():
    attr = mesh.attributes.new(name=key, type='FLOAT', domain='POINT')
    attr.data.foreach_set("value", values)

detail_attr = mesh.attributes.new(name="detail", type='FLOAT', domain='FACE')
detail_attr.data.foreach_set("value", face_detail)

# Separate normal averaging across cloth thickness prevents the narrow
# edge walls from pulling the shading of the large cotton panels flat.
normal_accum = {}
poly_normals = []

for poly, group in zip(faces, face_groups):
    n = polygon_normal(poly)
    poly_normals.append(n)
    for j, i in enumerate(poly):
        a = unit(verts[poly[j - 1]] - verts[i])
        b = unit(verts[poly[(j + 1) % len(poly)]] - verts[i])
        weight = math.acos(max(-1.0, min(1.0, a.dot(b))))
        key = (i, group)
        normal_accum[key] = normal_accum.get(key, Vector((0, 0, 0))) + n * weight

for key in normal_accum:
    normal_accum[key] = unit(normal_accum[key])

wall_neighbors = {
    "outer": "binding_wall",
    "inner": "binding_wall",
    "flap_outer": "flap_wall",
    "flap_inner": "flap_wall",
}

loop_normals = []
for index, (poly, group) in enumerate(zip(faces, face_groups)):
    for i in poly:
        n = normal_accum[(i, group)].copy()

        if group in wall_neighbors:
            wall = normal_accum.get((i, wall_neighbors[group]))
            if wall is not None:
                n = unit(n * 0.94 + wall * 0.25)

        elif group in ("binding_wall", "flap_wall"):
            neighbors = (
                ("outer", "inner") if group == "binding_wall"
                else ("flap_outer", "flap_inner")
            )
            for neighbor in neighbors:
                surface_n = normal_accum.get((i, neighbor))
                if surface_n is not None:
                    n = unit(n * 0.80 + surface_n * 0.47)
                    break

        elif group.endswith("_cap"):
            n = poly_normals[index]

        elif group == "weed":
            n = unit(n * 0.52 + poly_normals[index] * 0.48)

        if n.dot(poly_normals[index]) < 0.02:
            n = unit(n + poly_normals[index] * 0.85)

        loop_normals.append(tuple(n))

mesh.normals_split_custom_set(loop_normals)
mesh.update()

# Verify that every disconnected solid is closed and has consistently
# oriented edges, including the rolled hems, hook and repair overlap.
check = bmesh.new()
check.from_mesh(mesh)
assert all(edge.is_manifold for edge in check.edges), "Open mesh boundary"
assert all(edge.is_contiguous for edge in check.edges), "Inconsistent winding"
check.free()

mesh.calc_loop_triangles()
assert len(mesh.loop_triangles) <= 1500

obj["triangle_count"] = len(mesh.loop_triangles)
obj["cloth_thickness_m"] = 0.003
obj["waistband_width_m"] = 0.460
obj["waistband_height_m"] = 0.035
obj["garment_height_m"] = 0.320
