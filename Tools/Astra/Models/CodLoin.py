import bpy
import bmesh
import math
import random
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

# CodLoin, made by hand from photos of raw, skinless whole loins, bone side up.
# A blunt slab with knife-cut ends, one long valley, and close stepped flakes.
# Lengths are in millimetres until the mesh is written.
random.seed(4127)
LENGTH, WIDTH, HEIGHT = 385.0, 120.0, 44.0
ROWS = 62


def smooth(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


def curve(points, x):
    if x <= points[0][0]:
        return points[0][1]
    for (x0, v0), (x1, v1) in zip(points, points[1:]):
        if x <= x1:
            t = (x - x0) / (x1 - x0)
            return v0 + (v1 - v0) * t * t * (3.0 - 2.0 * t)
    return points[-1][1]


# Section seen from the thick end: the straight belly cut, the tan bone band, the valley, the full back.
# u across, z up, w = how far the flake line has swept towards the tail (mm).
section = [
    (0.020, 0.00, 40), (0.008, 0.10, 36), (0.000, 0.25, 31), (0.004, 0.42, 25), (0.013, 0.58, 20),
    (0.024, 0.69, 16), (0.040, 0.755, 13), (0.064, 0.785, 11), (0.100, 0.812, 9), (0.145, 0.842, 7),
    (0.190, 0.860, 5), (0.235, 0.863, 3), (0.280, 0.848, 1), (0.320, 0.820, 0), (0.355, 0.787, -1),
    (0.385, 0.770, -1), (0.415, 0.784, 1), (0.450, 0.830, 5), (0.490, 0.886, 10), (0.535, 0.940, 16),
    (0.580, 0.978, 22), (0.625, 0.997, 28), (0.670, 1.000, 34), (0.715, 0.985, 39), (0.760, 0.950, 43),
    (0.805, 0.893, 46), (0.850, 0.810, 48), (0.890, 0.705, 48), (0.925, 0.580, 47), (0.955, 0.440, 44),
    (0.978, 0.290, 41), (0.992, 0.150, 38), (0.990, 0.050, 36), (0.975, 0.000, 35),
    (0.660, 0.000, 30), (0.330, 0.000, 30),
]
TOP = 34
NC = len(section)

left = [(0, -58), (60, -60), (150, -58.5), (240, -55), (320, -50), (385, -46)]
right = [(0, 55), (50, 59), (120, 60), (200, 56), (280, 49), (340, 43.5), (385, 39)]
height = [(0, 40.5), (45, 43.5), (110, 44), (190, 41.5), (270, 36), (335, 30), (385, 25)]


def waves(seed, y, scale):
    r = random.Random(seed)
    return sum(math.sin(y / (scale * k) + r.uniform(0, 6.28)) for k in (1.0, 0.61, 0.37)) / 3.0


def point(y, j):
    u, z, w = section[j]
    a = curve(left, y) + 0.7 * waves(1, y, 34)
    b = curve(right, y) + 1.0 * waves(2, y, 38)
    top = curve(height, y) * (1.0 + 0.012 * waves(3, y, 30))
    drift = 0.022 * waves(4, y, 60) * math.sin(math.pi * u)
    x = a + (b - a) * (u + drift)
    lift = math.exp(-((u - 0.385) / 0.075) ** 2)
    z += lift * (0.055 * smooth(250, 385, y) - 0.035 * math.sin(math.pi * y / LENGTH))
    if 0.0 < z:
        z += 0.018 * z * waves(20 + j // 6, y, 24)
    z *= top
    # The knife went across at a slight slant at both ends.
    e0 = 1.0 - smooth(0, 45, y)
    e1 = smooth(330, 385, y)
    yy = y + e0 * 0.07 * x - e1 * 0.17 * x + e0 * 0.10 * z - e1 * 0.14 * z
    return x, yy, z


# Flake borders, 9 to 14 mm apart, closer towards the tail.
borders = [-60.0]
while borders[-1] < 460:
    borders.append(borders[-1] + (13.2 - 4.2 * smooth(60, 400, borders[-1])) * random.uniform(0.80, 1.20))


def flake_number(y):
    for k in range(len(borders) - 1):
        if y < borders[k + 1]:
            return k + max(0.0, (y - borders[k]) / (borders[k + 1] - borders[k]))
    return float(len(borders))


INNER = ROWS - 4
stations = [0.0, 1.3] + [4.0 + (LENGTH - 8.0) * i / (INNER - 1) for i in range(INNER)] + [LENGTH - 1.3, LENGTH]

verts, flake, across = [], [], []
for r, y in enumerate(stations):
    for j in range(NC):
        x, yy, z = point(y, j)
        # The rim of a wet cut is soft, not a sheet-metal corner.
        rim = min(r, ROWS - 1 - r)
        if rim < 2:
            x, z = x * (0.968, 0.992)[rim], z * (0.930, 0.982)[rim]
        verts.append([x, yy, z])
        u, _, w = section[j]
        flake.append(flake_number(yy - w * (0.9 + 0.1 * waves(9, yy, 40)) + 2.0 * waves(40 + j // 3, yy, 34)))
        across.append(u if j < TOP else 0.5)

faces, kinds = [], []
for r in range(ROWS - 1):
    for j in range(NC):
        k = (j + 1) % NC
        a, b, c, d = r * NC + j, r * NC + k, (r + 1) * NC + k, (r + 1) * NC + j
        faces += [(a, b, c), (a, c, d)]
        kinds += ["sole" if j >= TOP - 1 else "flesh"] * 2


def cap(row, front):
    ring = [Vector((verts[row * NC + j][0], verts[row * NC + j][2], 0.0)) for j in range(NC)]
    for tri in tessellate_polygon([ring]):
        faces.append(tuple(row * NC + v for v in tri))
        kinds.append("cut")


cap(0, True)
cap(ROWS - 1, False)

lows = [min(v[a] for v in verts) for a in range(3)]
highs = [max(v[a] for v in verts) for a in range(3)]
size = (WIDTH, LENGTH, HEIGHT)
for v in verts:
    for a in range(3):
        v[a] = (v[a] - lows[a]) * size[a] / (highs[a] - lows[a]) * 0.001
    v[0] -= WIDTH * 0.0005
    v[1] -= LENGTH * 0.0005

mesh = bpy.data.meshes.new("CodLoin")
mesh.from_pydata(verts, [], faces)
mesh.update()
bm = bmesh.new()
bm.from_mesh(mesh)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
assert all(e.is_manifold for e in bm.edges), "open surface"
assert bm.calc_volume(signed=True) > 0, "inside out"
for e in bm.edges:
    e.smooth = len({kinds[f.index] for f in e.link_faces}) == 1
bm.to_mesh(mesh)
bm.free()
assert len(mesh.polygons) <= 5000
for name, values in (("Flake", flake), ("Across", across)):
    mesh.attributes.new(name, "FLOAT", "POINT").data.foreach_set("value", values)
cut = mesh.attributes.new("Cut", "FLOAT", "CORNER")
for p, kind in zip(mesh.polygons, kinds):
    p.use_smooth = True
    for i in p.loop_indices:
        cut.data[i].value = float(kind == "cut")
obj = bpy.data.objects.new("CodLoin", mesh)
bpy.context.scene.collection.objects.link(obj)

# Material ---------------------------------------------------------------
mat = bpy.data.materials.new("CodLoin_WetFlesh")
mat.use_nodes = True
mesh.materials.append(mat)
tree = mat.node_tree
tree.nodes.clear()


def node(kind, **values):
    n = tree.nodes.new(kind)
    for key, value in values.items():
        setattr(n, key, value)
    return n


def put(socket, value):
    if isinstance(value, bpy.types.NodeSocket):
        tree.links.new(value, socket)
    else:
        socket.default_value = value


def calc(op, a, b=0.0):
    n = node("ShaderNodeMath", operation=op)
    put(n.inputs[0], a)
    put(n.inputs[1], b)
    return n.outputs[0]


def add(a, b): return calc("ADD", a, b)
def sub(a, b): return calc("SUBTRACT", a, b)
def mul(a, b): return calc("MULTIPLY", a, b)


def ramp(x, low, high, to_low=0.0, to_high=1.0):
    n = node("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
    for i, v in enumerate((x, low, high, to_low, to_high)):
        put(n.inputs[i], v)
    return n.outputs[0]


def hump(x, centre, radius):
    return ramp(calc("ABSOLUTE", sub(x, centre)), 0.0, radius, 1.0, 0.0)


def mix(t, a, b):
    n = node("ShaderNodeMix", data_type="RGBA")
    put(n.inputs[0], t)
    put(n.inputs[6], a if isinstance(a, bpy.types.NodeSocket) else (*a, 1.0))
    put(n.inputs[7], b if isinstance(b, bpy.types.NodeSocket) else (*b, 1.0))
    return n.outputs[2]


def attribute(name):
    return node("ShaderNodeAttribute", attribute_name=name).outputs["Fac"]


place = node("ShaderNodeTexCoord").outputs["Object"]


def noise(stretch, detail=3.0, shift=0.0):
    m = node("ShaderNodeMapping")
    put(m.inputs["Vector"], place)
    m.inputs["Scale"].default_value = stretch
    m.inputs["Location"].default_value = (shift, shift * 1.7, shift * 0.6)
    n = node("ShaderNodeTexNoise")
    put(n.inputs["Vector"], m.outputs[0])
    n.inputs["Scale"].default_value = 1.0
    n.inputs["Detail"].default_value = detail
    return n.outputs["Fac"]


split = node("ShaderNodeSeparateXYZ")
put(split.inputs[0], place)
X, Y, Z = split.outputs
u = attribute("Across")
end = attribute("Cut")
flesh = sub(1.0, end)
broad = noise((22, 11, 22))
cloud = noise((60, 45, 60), 3, 3.1)
wander = noise((60, 40, 60), 2, 7.7)
fibre = noise((900, 110, 900), 3, 1.3)
grain = noise((1500, 1500, 1500), 2, 5.0)

bone = mul(ramp(u, 0.02, 0.07), ramp(u, 0.40, 0.60, 1.0, 0.0))   # the band where the bones lay
valley = hump(u, 0.385, 0.10)
wall = ramp(u, 0.0, 0.05, 1.0, 0.0)

phase = add(attribute("Flake"), mul(sub(wander, 0.5), 1.5))
p = calc("FRACT", phase)
number = node("ShaderNodeTexWhiteNoise", noise_dimensions="1D")
put(number.inputs["W"], calc("FLOOR", phase))
each = number.outputs["Value"]
# Each flake is a shallow pillow; most borders fade out along their length.
fade = ramp(noise((34, 26, 34), 2, 2.2), 0.36, 0.60, 0.25, 1.0)
tile = mul(ramp(p, 0.0, 0.34), ramp(p, 0.52, 1.0, 1.0, 0.0))
seam = add(ramp(p, 0.80, 0.98), ramp(p, 0.0, 0.10, 1.0, 0.0))
seam = calc("MINIMUM", seam, 1.0)
seam = mul(seam, fade)

# The cut ends show the same muscle as faint nested arcs.
ring = calc("SQRT", add(calc("POWER", sub(X, 0.012), 2.0), calc("POWER", mul(add(Z, 0.006), 1.35), 2.0)))
arcs = calc("FRACT", add(mul(ring, 95.0), mul(cloud, 1.3)))
arc = mul(add(ramp(arcs, 0.88, 0.99), ramp(arcs, 0.0, 0.08, 1.0, 0.0)), ramp(broad, 0.35, 0.6, 0.15, 0.8))

colour = mix(ramp(broad, 0.3, 0.7), (0.79, 0.655, 0.475), (0.86, 0.755, 0.595))
colour = mix(mul(ramp(cloud, 0.45, 0.72), 0.45), colour, (0.65, 0.555, 0.42))
tan = mul(bone, ramp(add(cloud, mul(sub(each, 0.5), 0.22)), 0.30, 0.62, 0.20, 0.80))
tan = mul(tan, ramp(p, 0.05, 0.55, 0.45, 1.0))
colour = mix(tan, colour, (0.66, 0.415, 0.225))
pink = mul(mul(valley, ramp(noise((26, 13, 26), 3, 9.0), 0.40, 0.66)), 0.62)
colour = mix(pink, colour, (0.60, 0.255, 0.20))
colour = mix(mul(hump(u, 0.05, 0.045), 0.42), colour, (0.62, 0.36, 0.20))
# Pale membrane in each border on the bone side; a wetter, see-through line on the rest.
colour = mix(mul(mul(seam, bone), 0.72), colour, (0.86, 0.80, 0.70))
colour = mix(mul(mul(seam, sub(1.0, bone)), 0.34), colour, (0.90, 0.85, 0.75))
colour = mix(mul(mul(hump(p, 0.35, 0.30), sub(1.0, bone)), 0.26), colour, (0.60, 0.515, 0.385))
# Thin flesh lets the dark table through: greyer near the bottom edge and at the tail.
thin = add(ramp(Z, 0.001, 0.012, 0.42, 0.0), mul(ramp(Y, 0.10, 0.19), 0.24))
colour = mix(mul(thin, flesh), colour, (0.45, 0.405, 0.32))
face = mix(ramp(cloud, 0.35, 0.7), (0.83, 0.725, 0.565), (0.74, 0.650, 0.505))
face = mix(mul(arc, 0.30), face, (0.88, 0.82, 0.71))
colour = mix(end, colour, face)

height = mul(mul(mul(tile, fade), add(0.45, mul(each, 0.75))), add(0.30, mul(bone, 0.42)))
height = mul(height, flesh)
height = sub(height, mul(mul(arc, end), 0.10))
height = add(height, add(mul(fibre, 0.07), mul(grain, 0.010)))
height = add(height, mul(cloud, 1.1))
bump = node("ShaderNodeBump")
bump.inputs["Strength"].default_value = 1.0
bump.inputs["Distance"].default_value = 1.0
put(bump.inputs["Height"], mul(height, 0.001))

rough = add(0.15, mul(ramp(cloud, 0.42, 0.75), 0.10))
rough = add(rough, mul(ramp(fibre, 0.4, 0.8), 0.06))
rough = sub(rough, mul(seam, 0.05))

bsdf = node("ShaderNodeBsdfPrincipled")
put(bsdf.inputs["Base Color"], colour)
put(bsdf.inputs["Roughness"], rough)
put(bsdf.inputs["Normal"], bump.outputs[0])
bsdf.inputs["Metallic"].default_value = 0.0
out = node("ShaderNodeOutputMaterial")
put(out.inputs[0], bsdf.outputs[0])
