import bpy
import math
import random

# OilskinSleeve
# Dimensions are constructed in millimetres and converted to metres.
# The continuous shell runs from the elbow hem, over the wrist and
# storm cuff, down the lining and back around the lower hem.

random.seed(18473)

pi = math.pi
tau = 2.0 * pi
sin = math.sin
cos = math.cos
exp = math.exp

N = 40
STEP = tau / N
SEAM_ANGLE = -0.61

verts = []
faces = []
handling = []
compression = []
fabric_coordinates = []

film_faces = []
rubber_faces = []
lining_faces = []
weld_faces = []
rib_faces = []


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def bell(x, centre, width):
    return exp(-((x - centre) / width) ** 2)


def angular_bell(a, centre, width):
    return exp((cos(a - centre) - 1.0) / (width * width))


def lerp(a, b, t):
    return a + (b - a) * t


# Uneven longitudinal creases in the coated cloth.
# Their centres drift sideways as the sleeve rises.
long_creases = []

for i in range(13):
    long_creases.append((
        tau * i / 13.0 + random.uniform(-0.15, 0.15),
        random.uniform(0.085, 0.165),
        random.uniform(0.75, 2.45),
        random.uniform(45.0, 315.0),
        random.uniform(64.0, 156.0),
        random.uniform(-0.46, 0.46),
        random.uniform(0.0, tau),
    ))


def compression_shape(s, a):
    # Broad displaced rolls terminate in narrower compression valleys.
    # Angular envelopes keep the folds from forming concentric rings.
    f1 = 0.16 + 0.84 * (0.5 + 0.5 * cos(a - 0.36)) ** 1.6
    f2 = 0.13 + 0.87 * (0.5 + 0.5 * cos(a + 1.02)) ** 1.45
    f3 = 0.10 + 0.90 * (0.5 + 0.5 * cos(a - 1.39)) ** 1.7
    f4 = 0.08 + 0.92 * (0.5 + 0.5 * cos(a + 2.48)) ** 1.65

    f1 += 0.42 * angular_bell(a, 2.95, 0.50)
    f2 += 0.48 * angular_bell(a, 1.90, 0.62)
    f3 += 0.43 * angular_bell(a, -2.30, 0.58)

    d = (
        f1 * (
            2.35 * bell(s, 28.0, 8.7)
            - 7.25 * bell(s, 40.0, 4.45)
            + 1.45 * bell(s, 49.0, 7.7)
        )
        + f2 * (
            3.55 * bell(s, 58.0, 11.8)
            - 8.35 * bell(s, 74.2, 5.35)
            + 2.35 * bell(s, 85.0, 8.5)
        )
        + f3 * (
            3.15 * bell(s, 97.0, 12.0)
            - 7.05 * bell(s, 111.4, 5.9)
            + 1.75 * bell(s, 124.0, 10.0)
        )
        + f4 * (
            2.25 * bell(s, 141.0, 14.0)
            - 5.35 * bell(s, 158.0, 7.8)
            + 1.25 * bell(s, 173.0, 11.0)
        )
    )

    # A smaller returning fold beside the principal elbow pinch.
    d += angular_bell(a, -0.41, 0.42) * (
        1.40 * bell(s, 68.0, 7.0)
        - 2.10 * bell(s, 81.0, 4.8)
    )

    return d


def station_height(s, a):
    # Material stations follow the diagonally compressed fabric.
    # Both edges of the reflective tape share the same displacement.
    tape_wave = (
        2.25 * sin(a + 0.48)
        + 0.83 * sin(3.0 * a - 0.86)
        + 0.32 * cos(5.0 * a + 0.7)
    )

    anchors = (
        (0.0, 0.0),
        (1.45, 0.0),
        (14.0, 0.65 * sin(2.0 * a + 0.37)),
        (40.0, 8.6 * sin(a + 0.70) + 2.65 * sin(3.0 * a - 0.54)),
        (74.0, 12.6 * sin(a - 1.04) + 4.2 * sin(2.0 * a + 0.45)),
        (111.0, 14.3 * sin(a - 2.45) + 4.7 * cos(3.0 * a + 0.28)),
        (158.0, 17.8 * sin(a - 3.58) + 5.4 * sin(2.0 * a - 0.45)),
        (226.0, 11.9 * sin(a - 4.31) + 2.2 * sin(3.0 * a)),
        (296.0, tape_wave),
        (339.0, tape_wave),
        (365.4, 1.55 * sin(a + 0.76) + 0.63 * cos(3.0 * a)),
        (420.0, 0.0),
    )

    for j in range(len(anchors) - 1):
        s0, z0 = anchors[j]
        s1, z1 = anchors[j + 1]
        if s <= s1:
            t = clamp((s - s0) / (s1 - s0))
            return s + lerp(z0, z1, t)

    return s


def raw_body(s, q):
    a = q + SEAM_ANGLE
    t = clamp((s - 13.0) / 352.4)

    twist = (
        0.076 * sin(pi * t)
        - 0.048 * sin(2.0 * pi * t)
        + 0.055 * t
    )

    angle = a + twist

    # Soft triangularity and a slightly flattened section.
    r = 95.0 - 25.0 * t
    r -= 3.85 * (1.0 - exp(-max(0.0, s - 13.0) / 21.0)) * (1.0 - t)
    r += (1.45 - 0.55 * t) * sin(3.0 * a + 0.71 + 1.4 * t)
    r += 0.79 * cos(5.0 * a - 0.32 - 1.9 * t)
    r += 0.42 * sin(7.0 * a + 0.96 + 2.0 * t)

    folds = compression_shape(s, a)
    folds *= smooth(13.0, 25.0, s)

    vertical = 0.0
    for centre, width, depth, mid, extent, drift, phase in long_creases:
        c = centre + drift * (s - mid) / 180.0
        c += 0.079 * sin(0.024 * s + phase)
        strength = depth * bell(s, mid, extent)
        valley = angular_bell(a, c, width)
        shoulder = angular_bell(a, c + 1.47 * width, width * 1.38)
        vertical += strength * (0.39 * shoulder - valley)

    vertical *= smooth(14.0, 48.0, s)
    vertical *= 1.0 - 0.74 * smooth(307.0, 365.0, s)

    # Shallow, long dents between the compressed elbow and wrist.
    vertical -= 2.35 * bell(s, 215.0, 65.0) * angular_bell(
        a, 0.74 + 0.0029 * (s - 215.0), 0.23
    )
    vertical += 1.25 * bell(s, 234.0, 59.0) * angular_bell(
        a, 1.12 + 0.0021 * (s - 215.0), 0.32
    )

    gather_amount = smooth(308.0, 360.0, s)
    gathers = gather_amount * (
        1.45 * cos(10.0 * a + 0.42 * sin(3.0 * a) + 0.014 * s)
        + 0.56 * sin(7.0 * a - 0.86)
        + 0.40 * cos(13.0 * a + 0.51)
    )

    r += folds + vertical + gathers

    cx = (
        3.65 * sin(2.0 * pi * t) * sin(pi * t)
        + 1.65 * sin(pi * t)
    )
    cy = 2.55 * sin(pi * t) - 1.15 * sin(2.0 * pi * t)

    flatten = 0.962 + 0.024 * t + 0.008 * sin(pi * t)

    x = cx + r * sin(angle)
    y = cy - r * cos(angle) * flatten
    z = station_height(s, a)

    return x, y, z, angle, folds, vertical, gathers


def section_fit(s, width, depth):
    samples = [raw_body(s, (i - 0.5) * STEP) for i in range(N)]
    xs = [p[0] for p in samples]
    ys = [p[1] for p in samples]

    x0 = (min(xs) + max(xs)) * 0.5
    y0 = (min(ys) + max(ys)) * 0.5
    sx = width / (max(xs) - min(xs))
    sy = depth / (max(ys) - min(ys))

    return x0, y0, sx, sy


elbow_fit = section_fit(1.45, 190.0, 184.0)
wrist_fit = section_fit(363.0, 140.0, 136.0)


def body_sample(s, q, offset=0.0):
    x, y, z, angle, folds, vertical, gathers = raw_body(s, q)
    f = smooth(16.0, 352.0, s)

    x0 = lerp(elbow_fit[0], wrist_fit[0], f)
    y0 = lerp(elbow_fit[1], wrist_fit[1], f)
    sx = lerp(elbow_fit[2], wrist_fit[2], f)
    sy = lerp(elbow_fit[3], wrist_fit[3], f)

    # Retain the natural lateral bow through the middle of the sleeve.
    x = (x - x0) * sx + offset * sin(angle)
    y = (y - y0) * sy - offset * cos(angle)

    a = q + SEAM_ANGLE

    contact = (
        0.56 * angular_bell(a, 1.03, 0.49)
        + 0.41 * angular_bell(a, -1.63, 0.43)
        + 0.30 * angular_bell(a, 2.73, 0.56)
    )

    abrasion = (
        0.055
        + contact * (0.32 + 0.68 * bell(s, 108.0, 135.0))
        + 0.49 * bell(s, 7.0, 8.7)
        + 0.16 * bell(s, 356.0, 10.0)
        + 0.105 * max(0.0, folds)
        + 0.075 * max(0.0, vertical)
        + 0.055 * max(0.0, gathers)
    )

    dirt = (
        0.055
        + 0.090 * max(0.0, -folds)
        + 0.092 * max(0.0, -vertical)
        + 0.085 * max(0.0, -gathers)
        + 0.31 * bell(s, 13.5, 2.15)
        + 0.19 * bell(s, 352.0, 11.0)
    )

    return (x, y, z, clamp(abrasion), clamp(dirt), angle)


# The welded lap occupies one angular interval. Six extra vertices
# describe the two pressed margins and the raised central overlap.
seam_fractions = (0.0, 0.055, 0.155, 0.245, 0.755, 0.845, 0.945, 1.0)
seam_relief = (0.0, 0.80, 1.08, 0.55, 0.62, 1.13, 0.88, 0.0)
seam_tone = (0.26, 0.56, 0.94, 0.32, 0.97, 0.53, 0.24)


def put_vertex(x, y, z, wear, dirt, q, s):
    index = len(verts)
    verts.append((x * 0.001, y * 0.001, z * 0.001))
    handling.append(clamp(wear))
    compression.append(clamp(dirt))
    fabric_coordinates.append((cos(q), sin(q), s * 0.001))
    return index


def body_ring(s, offset, detailed=True, relief=1.0):
    samples = [
        body_sample(s, (i - 0.5) * STEP, offset)
        for i in range(N)
    ]

    indices = []

    for i, sample in enumerate(samples):
        q = (i - 0.5) * STEP
        x, y, z, wear, dirt, angle = sample

        indices.append(put_vertex(x, y, z, wear, dirt, q, s))

        if i == 0 and detailed:
            other = samples[1]

            for k in range(1, 7):
                t = seam_fractions[k]
                aq = q + STEP * t
                aa = lerp(angle, other[5], t)

                # Restore the slight curvature of the underlying cloth
                # before adding the heat-welded raised margins.
                radius = math.hypot(
                    lerp(x, other[0], t),
                    lerp(y, other[1], t),
                )
                curve = radius * 0.5 * STEP * STEP * t * (1.0 - t)
                bump = curve + relief * seam_relief[k]

                xx = lerp(x, other[0], t) + bump * sin(aa)
                yy = lerp(y, other[1], t) - bump * cos(aa)
                zz = lerp(z, other[2], t)

                ww = lerp(wear, other[3], t)
                ww += relief * (0.26 if k in (1, 2, 5, 6) else 0.05)

                dd = lerp(dirt, other[4], t)
                dd += relief * (0.20 if k in (3, 4) else 0.025)

                indices.append(put_vertex(xx, yy, zz, ww, dd, aq, s))

    return indices


def cuff_ring(s, offset):
    indices = []

    for i in range(N):
        q = (i - 0.5) * STEP
        a = q + SEAM_ANGLE
        x0, y0, z0, wear, dirt, angle = body_sample(365.4, q, 0.0)

        blend = smooth(365.4, 389.0, s)

        cuff_radius = (
            70.0
            + 0.85 * sin(3.0 * a + 0.42)
            + 0.53 * cos(5.0 * a - 0.47)
            + 0.39 * sin(9.0 * a + 0.79)
            + (1.0 - smooth(380.0, 418.0, s))
            * 0.64 * cos(10.0 * a + 0.29)
        )

        tx = cuff_radius * sin(angle) + 0.75
        ty = -cuff_radius * cos(angle) * 0.966 - 0.65

        x = lerp(x0, tx, blend) + offset * sin(angle)
        y = lerp(y0, ty, blend) - offset * cos(angle)

        # The mouth terminates at exactly 420 mm.
        z = s + (z0 - 365.4) * (1.0 - smooth(366.0, 420.0, s))

        wear = (
            0.09
            + 0.24 * bell(s, 417.0, 4.7)
            + 0.13 * bell(s, 371.0, 3.2)
            + 0.11 * angular_bell(a, 0.86, 0.54)
        )
        dirt = (
            0.08
            + 0.32 * bell(s, 365.8, 3.6)
            + 0.16 * bell(s, 411.6, 1.4)
        )

        indices.append(put_vertex(x, y, z, wear, dirt, q, s))

    return indices


def add_face(indices, zone, weld=0.0):
    clean = []
    for v in indices:
        if not clean or clean[-1] != v:
            clean.append(v)

    if len(clean) > 1 and clean[0] == clean[-1]:
        clean.pop()

    if len(clean) < 3:
        return

    faces.append(tuple(clean))

    film_faces.append(1.0 if zone == 'FILM' else 0.0)
    rubber_faces.append(1.0 if zone in ('CUFF', 'RIB', 'CUFF_IN') else 0.0)
    lining_faces.append(1.0 if zone in ('LINING', 'CUFF_IN') else 0.0)
    rib_faces.append(1.0 if zone == 'RIB' else 0.0)
    weld_faces.append(weld if zone == 'PVC' else 0.0)


def expand_coarse_ring(ring):
    # The extra seam vertices terminate in a short triangle fan.
    return (
        [ring[0]] * 4
        + [ring[1]] * 4
        + ring[2:]
    )


def connect_rings(lower, upper, zone='PVC', weld_strength=1.0):
    a = lower
    b = upper

    if len(a) != len(b):
        if len(a) == N:
            a = expand_coarse_ring(a)
        if len(b) == N:
            b = expand_coarse_ring(b)

    assert len(a) == len(b)

    count = len(a)
    for i in range(count):
        j = (i + 1) % count

        weld = 0.0
        if count == N + 6 and i < 7:
            weld = seam_tone[i] * weld_strength

        add_face((a[i], a[j], b[j], b[i]), zone, weld)


ring_history = []


def append_ring(ring, zone='PVC', weld_strength=1.0):
    if ring_history:
        connect_rings(ring_history[-1], ring, zone, weld_strength)
    ring_history.append(ring)


# Rounded, reinforced elbow hem with a compressed upper lip.
hem_profile = (
    (0.00, -1.25, 0.00),
    (0.42, -0.38, 0.18),
    (1.45,  0.00, 0.46),
    (11.60, 0.00, 0.88),
    (12.80, -0.30, 0.86),
    (13.45, -1.03, 0.73),
    (14.35, -1.12, 0.79),
    (17.00, -0.78, 0.96),
)

for s, offset, relief in hem_profile:
    append_ring(body_ring(s, offset, True, relief), 'PVC', relief)


# Matching inner and outer stations maintain the wall through the
# sharp elbow creases without a solidify modifier.
body_stations = (
    23.0, 29.0, 34.0, 38.0, 41.0, 44.0, 50.0, 57.0,
    69.0, 73.0, 76.0, 80.0, 87.0, 96.0, 104.0, 109.0,
    113.0, 118.0, 127.0, 140.0, 151.0, 158.0, 166.0,
    181.0, 204.0, 242.0, 278.0, 296.0,
)

for s in body_stations:
    append_ring(body_ring(s, 0.0))


# Bonded reflective film, 25 mm wide, with a shallow real edge.
append_ring(body_ring(307.0, 0.00, True, 1.00))

for s, offset, relief in (
    (307.45, 0.43, 0.83),
    (308.30, 0.55, 0.70),
    (319.50, 0.55, 0.66),
    (330.70, 0.55, 0.70),
    (331.55, 0.43, 0.83),
    (332.00, 0.00, 1.00),
):
    append_ring(body_ring(s, offset, True, relief), 'FILM')


# Gathered yellow wrist housing and its rolled edge.
for s, offset, relief in (
    (339.00,  0.00, 1.00),
    (347.00, -0.70, 0.95),
    (355.00, -0.80, 0.83),
    (360.00, -0.28, 0.70),
    (363.00,  0.00, 0.51),
    (364.30, -0.32, 0.31),
    (365.00, -1.00, 0.12),
    (365.40, -2.00, 0.00),
):
    append_ring(body_ring(s, offset, True, relief), 'PVC', relief)

append_ring(cuff_ring(365.35, -3.70), 'PVC', 0.0)
append_ring(cuff_ring(364.85, -5.25), 'PVC', 0.0)


# The storm cuff is a continuous elastic insert. Its binding folds
# around the opening, then returns down the inside of the sleeve.
cuff_profile = (
    (365.50,  -5.95, 'CUFF'),
    (370.00,  -6.35, 'CUFF'),
    (371.40,  -6.65, 'CUFF'),
    (372.25,  -7.25, 'CUFF'),
    (378.00,  -8.35, 'RIB'),
    (389.00, -10.55, 'RIB'),
    (402.00, -11.10, 'RIB'),
    (411.00, -10.30, 'RIB'),
    (412.30,  -9.51, 'CUFF'),
    (413.30,  -9.22, 'CUFF'),
    (418.70,  -9.38, 'CUFF'),
    (419.70, -10.08, 'CUFF'),
    (420.00, -11.32, 'CUFF'),
    (419.60, -12.77, 'CUFF_IN'),
    (418.55, -13.30, 'CUFF_IN'),
    (412.00, -13.35, 'CUFF_IN'),
    (402.00, -13.65, 'CUFF_IN'),
    (389.00, -13.10, 'CUFF_IN'),
    (378.00, -10.90, 'CUFF_IN'),
    (367.00,  -8.84, 'CUFF_IN'),
    (362.00,  -8.20, 'CUFF_IN'),
    (360.60,  -6.50, 'CUFF_IN'),
    (360.50,  -4.00, 'LINING'),
)

for s, offset, zone in cuff_profile:
    append_ring(cuff_ring(s, offset), zone)

append_ring(body_ring(359.50, -2.35, False), 'LINING')


# PVC-backed textile lining. The reinforcement at the wrist and
# turned elbow hem is thicker than the main fabric.
for s, offset in (
    (355.0, -2.30),
    (347.0, -2.20),
    (339.0, -1.55),
    (332.0, -1.50),
    (319.5, -1.50),
    (307.0, -1.50),
):
    append_ring(body_ring(s, offset, False), 'LINING')

for s in reversed(body_stations):
    append_ring(body_ring(s, -1.50, False), 'LINING')

for s, offset in (
    (17.0, -2.26),
    (14.0, -2.65),
    (12.0, -3.15),
    (3.0,  -3.40),
    (1.0,  -3.10),
    (0.0,  -2.35),
):
    append_ring(body_ring(s, offset, False), 'LINING')

# Close only the annular thickness of the elbow hem.
connect_rings(ring_history[-1], ring_history[0], 'PVC', 0.0)


# ------------------------------------------------------------------
# Mesh and material-space attributes
# ------------------------------------------------------------------

mesh = bpy.data.meshes.new("OilskinSleeve")
mesh.from_pydata(verts, [], faces)
mesh.update()

for polygon in mesh.polygons:
    polygon.use_smooth = True


def float_attribute(name, domain, values):
    attr = mesh.attributes.new(name=name, type='FLOAT', domain=domain)
    attr.data.foreach_set("value", values)
    return attr


float_attribute("HandlingWear", 'POINT', handling)
float_attribute("FoldResidue", 'POINT', compression)
float_attribute("ReflectiveFilm", 'FACE', film_faces)
float_attribute("StormRubber", 'FACE', rubber_faces)
float_attribute("TextileBacking", 'FACE', lining_faces)
float_attribute("WeldPressure", 'FACE', weld_faces)
float_attribute("ElasticRibs", 'FACE', rib_faces)

fabric_attr = mesh.attributes.new(
    name="FabricDirection",
    type='FLOAT_VECTOR',
    domain='POINT',
)
fabric_attr.data.foreach_set(
    "vector",
    [component for vector in fabric_coordinates for component in vector],
)

mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= 10000
assert abs(min(v.co.z for v in mesh.vertices)) < 0.000001
assert abs(max(v.co.z for v in mesh.vertices) - 0.420) < 0.000001

# Verify that the complete shell is watertight and consistently wound.
edge_uses = {}

for polygon in faces:
    for i, a in enumerate(polygon):
        b = polygon[(i + 1) % len(polygon)]
        key = (min(a, b), max(a, b))

        if key not in edge_uses:
            edge_uses[key] = [0, 0]

        edge_uses[key][0] += 1
        edge_uses[key][1] += 1 if a < b else -1

assert all(count == 2 and winding == 0
           for count, winding in edge_uses.values())

obj = bpy.data.objects.new("OilskinSleeve", mesh)
bpy.context.scene.collection.objects.link(obj)


# ------------------------------------------------------------------
# One baking material, one Principled BSDF.
# Object-space weathering and fabric-space grain require no UV map.
# ------------------------------------------------------------------

mat = bpy.data.materials.new("OilskinSleeve | Wet Atlantic PVC")
mat.use_nodes = True
mat.diffuse_color = (0.75, 0.43, 0.018, 1.0)
mesh.materials.append(mat)

tree = mat.node_tree
nodes = tree.nodes
links = tree.links
nodes.clear()


def node(kind, label=""):
    n = nodes.new(kind)
    if label:
        n.label = label
    return n


def assign(socket, value):
    if isinstance(value, (int, float)):
        socket.default_value = float(value)
    elif isinstance(value, (tuple, list)):
        socket.default_value = value
    else:
        links.new(value, socket)


def operation(mode, a, b=None, label=""):
    n = node("ShaderNodeMath", label)
    n.operation = mode
    assign(n.inputs[0], a)
    if b is not None:
        assign(n.inputs[1], b)
    return n.outputs[0]


def add(a, b):
    return operation('ADD', a, b)


def sub(a, b):
    return operation('SUBTRACT', a, b)


def mul(a, b):
    return operation('MULTIPLY', a, b)


def absolute(a):
    return operation('ABSOLUTE', a)


def minimum(a, b):
    return operation('MINIMUM', a, b)


def maximum(a, b):
    return operation('MAXIMUM', a, b)


def saturate(a):
    return minimum(maximum(a, 0.0), 1.0)


def invert(a):
    return sub(1.0, a)


def scalar_mix(a, b, factor):
    return add(a, mul(sub(b, a), factor))


def remap(value, low, high, out_low=0.0, out_high=1.0, label=""):
    n = node("ShaderNodeMapRange", label)
    n.data_type = 'FLOAT'
    n.interpolation_type = 'SMOOTHSTEP'
    n.clamp = True
    assign(n.inputs["Value"], value)
    assign(n.inputs["From Min"], low)
    assign(n.inputs["From Max"], high)
    assign(n.inputs["To Min"], out_low)
    assign(n.inputs["To Max"], out_high)
    return n.outputs["Result"]


def mix_color(a, b, factor, label=""):
    n = node("ShaderNodeMixRGB", label)
    n.blend_type = 'MIX'
    n.use_clamp = False
    assign(n.inputs[0], factor)
    assign(n.inputs[1], a)
    assign(n.inputs[2], b)
    return n.outputs[0]


def vector_math(mode, a, b, label=""):
    n = node("ShaderNodeVectorMath", label)
    n.operation = mode
    assign(n.inputs[0], a)
    assign(n.inputs[1], b)
    return n.outputs["Vector"]


def scaled_vector(v, scale):
    return vector_math('MULTIPLY', v, scale)


def noise(v, scale, detail, roughness, distortion=0.0, label=""):
    n = node("ShaderNodeTexNoise", label)
    n.noise_dimensions = '3D'
    assign(n.inputs["Vector"], v)
    assign(n.inputs["Scale"], scale)
    assign(n.inputs["Detail"], detail)
    assign(n.inputs["Roughness"], roughness)
    assign(n.inputs["Distortion"], distortion)
    return n.outputs["Fac"]


def attr(name, vector=False):
    n = node("ShaderNodeAttribute", name)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name
    return n.outputs["Vector" if vector else "Fac"]


def cosine_pattern(phase):
    return add(0.5, mul(0.5, operation('COSINE', phase)))


def bump_node(height, distance, strength, previous=None, label=""):
    n = node("ShaderNodeBump", label)
    assign(n.inputs["Height"], height)
    assign(n.inputs["Distance"], distance)
    assign(n.inputs["Strength"], strength)
    if previous is not None:
        assign(n.inputs["Normal"], previous)
    return n.outputs["Normal"]


coords = node("ShaderNodeTexCoord", "Metre-scale surface coordinates")
position = coords.outputs["Object"]

wear = attr("HandlingWear")
fold_dirt = attr("FoldResidue")
film = attr("ReflectiveFilm")
rubber = attr("StormRubber")
inside = attr("TextileBacking")
weld = attr("WeldPressure")
ribs = attr("ElasticRibs")

cloth = attr("FabricDirection", True)
separate = node("ShaderNodeSeparateXYZ", "Circumferential fabric direction")
links.new(cloth, separate.inputs[0])

angle = operation(
    'ARCTAN2',
    separate.outputs["Y"],
    separate.outputs["X"],
    "Continuous angular grain",
)
station = separate.outputs["Z"]

exterior = mul(invert(inside), invert(rubber))
yellow_area = mul(exterior, invert(film))

# A hierarchy of material-scale variation. The main pigment variation
# is restrained so the oilskin continues to read as yellow PVC.
cloud = noise(position, 12.5, 4.0, 0.63, 0.19, "Weathered pigment")
mottle = noise(position, 57.0, 4.5, 0.67, 0.28, "Coating mottling")
fine = noise(position, 365.0, 3.5, 0.69, 0.08, "Fine embedded grit")
grain = noise(position, 1630.0, 2.0, 0.59, 0.0, "PVC micrograin")

pigment = add(mul(cloud, 0.63), mul(mottle, 0.37))
pigment = remap(pigment, 0.27, 0.74, 0.0, 1.0)

color = mix_color(
    (0.535, 0.284, 0.008, 1.0),
    (0.935, 0.594, 0.026, 1.0),
    pigment,
    "Heavy commercial yellow PVC",
)

# A narrow, darkened heat-pressed lap. The two press margins also
# differ slightly in gloss from the surrounding sheet.
color = mix_color(
    color,
    (0.475, 0.243, 0.009, 1.0),
    mul(weld, 0.43),
    "Heat-welded overlap",
)

# Trapped grime and ingrained discolouration in compressed valleys.
dirt_breakup = remap(
    add(mul(mottle, 0.72), mul(fine, 0.28)),
    0.27, 0.70,
    0.17, 0.92,
)
dirt = mul(fold_dirt, dirt_breakup)
dirt = mul(dirt, yellow_area)

color = mix_color(
    color,
    (0.155, 0.112, 0.031, 1.0),
    mul(dirt, 0.68),
    "Residue in fold valleys",
)

# Woven backing visible through both open ends.
backing_color = mix_color(
    (0.190, 0.125, 0.042, 1.0),
    (0.405, 0.283, 0.103, 1.0),
    remap(pigment, 0.12, 0.88),
    "Dull textile backing",
)

color = mix_color(color, backing_color, inside)


# ------------------------------------------------------------------
# White microprismatic wrist tape
# ------------------------------------------------------------------

tape_phase_a = add(mul(angle, 286.0), mul(station, 3680.0))
tape_phase_b = sub(mul(angle, 286.0), mul(station, 3680.0))
prism_a = cosine_pattern(tape_phase_a)
prism_b = cosine_pattern(tape_phase_b)
prisms = mul(prism_a, prism_b)

tape_white = mix_color(
    (0.595, 0.631, 0.625, 1.0),
    (0.875, 0.903, 0.866, 1.0),
    remap(mottle, 0.23, 0.78),
    "Silver-white reflective film",
)
tape_white = mix_color(
    tape_white,
    (0.935, 0.960, 0.929, 1.0),
    mul(prisms, 0.27),
    "Fine prismatic array",
)

tape_distance = minimum(
    absolute(sub(station, 0.307)),
    absolute(sub(station, 0.332)),
)
tape_border = invert(remap(tape_distance, 0.00016, 0.00090))

tape_white = mix_color(
    tape_white,
    (0.361, 0.380, 0.344, 1.0),
    mul(tape_border, 0.31),
    "Sealed tape margins",
)

color = mix_color(color, tape_white, film)


# ------------------------------------------------------------------
# Elastic storm cuff
# ------------------------------------------------------------------

rib_phase = add(mul(angle, 128.0), mul(mottle, 0.43))
rib_wave = cosine_pattern(rib_phase)
rib_peak = operation('POWER', rib_wave, 2.3)
rib_pattern = mul(ribs, rib_peak)

knit_phase = add(mul(angle, 256.0), mul(station, 6310.0))
knit = cosine_pattern(knit_phase)

cuff_color = mix_color(
    (0.010, 0.014, 0.015, 1.0),
    (0.043, 0.053, 0.055, 1.0),
    remap(mottle, 0.19, 0.83),
    "Graphite elastic rubber",
)
cuff_color = mix_color(
    cuff_color,
    (0.070, 0.080, 0.077, 1.0),
    mul(rib_pattern, 0.34),
    "Stretch-knit ridges",
)
cuff_color = mix_color(
    cuff_color,
    (0.078, 0.084, 0.079, 1.0),
    mul(mul(wear, fine), 0.49),
    "Polished binding edges",
)
cuff_color = mix_color(
    cuff_color,
    (0.008, 0.011, 0.012, 1.0),
    mul(inside, 0.25),
)

color = mix_color(color, cuff_color, rubber)


# ------------------------------------------------------------------
# Grey handling scuffs and pale abrasion fringes
# ------------------------------------------------------------------

# A low-frequency patch mask limits scratches to plausible contact
# areas. Anisotropic noise gives the scuffs a wiped, dragged shape.
scratch_xyz = node("ShaderNodeSeparateXYZ", "Oblique abrasion direction")
links.new(position, scratch_xyz.inputs[0])

scratch_vector = node("ShaderNodeCombineXYZ", "Dragged surface scratches")
assign(
    scratch_vector.inputs["X"],
    add(scratch_xyz.outputs["X"], mul(scratch_xyz.outputs["Z"], 0.58)),
)
assign(
    scratch_vector.inputs["Y"],
    sub(scratch_xyz.outputs["Y"], mul(scratch_xyz.outputs["Z"], 0.27)),
)
assign(scratch_vector.inputs["Z"], scratch_xyz.outputs["Z"])

scratch_coords = scaled_vector(
    scratch_vector.outputs["Vector"],
    (2.1, 2.8, 13.5),
)

scratches = noise(
    scratch_coords, 57.0, 3.0, 0.59, 0.17,
    "Directional deck-gear scuffs",
)
scrape_field = noise(position, 81.0, 4.0, 0.69, 0.34, "Abrasion islands")

contact = saturate(add(mul(wear, 1.43), mul(weld, 0.16)))
scrape_density = add(
    add(mul(scrape_field, 0.55), mul(scratches, 0.33)),
    add(mul(fine, 0.12), mul(contact, 0.235)),
)

scuff_fringe = remap(scrape_density, 0.720, 0.795)
scuff_core = remap(scrape_density, 0.781, 0.860)

scratch_lines = mul(
    remap(scratches, 0.685, 0.785),
    remap(scrape_field, 0.43, 0.65),
)

scuff_fringe = mul(scuff_fringe, contact)
scuff_core = mul(
    saturate(add(scuff_core, mul(scratch_lines, 0.78))),
    contact,
)

scuff_support = mul(exterior, sub(1.0, mul(film, 0.44)))
scuff_fringe = mul(scuff_fringe, scuff_support)
scuff_core = mul(scuff_core, scuff_support)

color = mix_color(
    color,
    (0.627, 0.578, 0.351, 1.0),
    mul(scuff_fringe, 0.66),
    "Rubbed pigment fringe",
)

grey_scuff = mix_color(
    (0.094, 0.108, 0.102, 1.0),
    (0.333, 0.352, 0.325, 1.0),
    remap(fine, 0.29, 0.72),
    "Transferred grey deck grime",
)
color = mix_color(color, grey_scuff, mul(scuff_core, 0.89))


# ------------------------------------------------------------------
# Salt tide marks and dried crystalline residue
# ------------------------------------------------------------------

salt_coords = scaled_vector(position, (1.08, 1.17, 0.79))

salt_cloud = noise(
    salt_coords, 31.0, 5.0, 0.69, 0.39,
    "Evaporated seawater boundaries",
)
salt_breakup = noise(
    position, 178.0, 3.5, 0.68, 0.21,
    "Fragmented salt crust",
)

salt_field = add(mul(salt_cloud, 0.84), mul(salt_breakup, 0.16))
salt_boundary = absolute(sub(salt_field, 0.575))
salt_ring = invert(remap(salt_boundary, 0.005, 0.026))
salt_patches = remap(salt_field, 0.555, 0.665)

salt_distribution = remap(
    add(mul(cloud, 0.69), mul(mottle, 0.31)),
    0.455, 0.655,
)
salt_distribution = mul(
    salt_distribution,
    remap(salt_breakup, 0.32, 0.64, 0.13, 1.0),
)

low_splash = invert(remap(station, 0.015, 0.183))
salt_exposure = saturate(
    add(
        add(0.22, mul(low_splash, 0.49)),
        add(mul(wear, 0.34), mul(fold_dirt, 0.38)),
    )
)

salt = mul(
    add(mul(salt_ring, 0.84), mul(salt_patches, 0.24)),
    mul(salt_distribution, salt_exposure),
)

salt = mul(
    salt,
    mul(invert(inside), sub(1.0, mul(rubber, 0.63))),
)
salt = saturate(salt)

salt_color = mix_color(
    (0.550, 0.550, 0.450, 1.0),
    (0.853, 0.850, 0.751, 1.0),
    fine,
    "Chalky marine salt",
)
color = mix_color(color, salt_color, salt)


# ------------------------------------------------------------------
# Wet fish slime, drainage streaks and sparse water beads
# ------------------------------------------------------------------

drain_coords = scaled_vector(position, (1.65, 1.65, 0.32))
drainage = noise(
    drain_coords, 44.0, 4.0, 0.62, 0.24,
    "Vertical drainage streaks",
)
slime_cloud = noise(
    position, 22.0, 4.0, 0.68, 0.36,
    "Fish residue smears",
)

slime_field = add(
    add(mul(drainage, 0.49), mul(slime_cloud, 0.38)),
    mul(mottle, 0.13),
)
slime = remap(slime_field, 0.535, 0.677)
slime = mul(
    slime,
    saturate(add(0.43, add(mul(fold_dirt, 0.52), mul(wear, 0.46)))),
)
slime = mul(slime, exterior)

slime_color = mix_color(
    (0.132, 0.161, 0.078, 1.0),
    (0.420, 0.437, 0.233, 1.0),
    remap(mottle, 0.24, 0.72),
    "Thin olive-grey organic residue",
)
color = mix_color(color, slime_color, mul(slime, 0.39))

wet_field = add(
    mul(noise(position, 26.0, 4.0, 0.62, 0.12, "Wet coating"), 0.68),
    mul(drainage, 0.32),
)
wet = remap(wet_field, 0.31, 0.66, 0.18, 1.0)
wet = mul(wet, invert(inside))

bead_coords = scaled_vector(position, (1.0, 1.0, 0.82))
vor = node("ShaderNodeTexVoronoi", "Small surface water beads")
vor.voronoi_dimensions = '3D'
vor.feature = 'F1'
vor.distance = 'EUCLIDEAN'
assign(vor.inputs["Vector"], bead_coords)
assign(vor.inputs["Scale"], 312.0)
assign(vor.inputs["Randomness"], 1.0)

bead_radius = remap(mottle, 0.31, 0.72, 0.083, 0.238)
bead_dist = operation('DIVIDE', vor.outputs["Distance"], bead_radius)
bead_profile = invert(remap(bead_dist, 0.04, 1.0))
bead_profile = mul(bead_profile, remap(fine, 0.30, 0.64, 0.16, 1.0))
beads = mul(bead_profile, mul(wet, invert(inside)))

# Slight saturation changes under water are kept in base colour.
damp_tint = mix_color(
    color,
    (0.218, 0.173, 0.044, 1.0),
    mul(mul(wet, yellow_area), 0.047),
)
color = damp_tint


# ------------------------------------------------------------------
# Roughness and metallic
# ------------------------------------------------------------------

roughness = add(
    0.281,
    add(mul(sub(mottle, 0.5), 0.129), mul(sub(grain, 0.5), 0.070)),
)
roughness = sub(roughness, mul(wet, 0.096))
roughness = sub(roughness, mul(weld, 0.034))
roughness = add(roughness, mul(dirt, 0.15))

roughness = scalar_mix(
    roughness,
    add(0.56, mul(sub(fine, 0.5), 0.16)),
    inside,
)

film_roughness = add(
    0.239,
    add(mul(sub(prisms, 0.25), 0.063), mul(tape_border, 0.075)),
)
film_roughness = sub(film_roughness, mul(wet, 0.061))
roughness = scalar_mix(roughness, film_roughness, film)

rubber_roughness = add(
    0.352,
    add(mul(sub(grain, 0.5), 0.115), mul(ribs, 0.058)),
)
rubber_roughness = sub(rubber_roughness, mul(wet, 0.093))
rubber_roughness = add(rubber_roughness, mul(inside, 0.11))
roughness = scalar_mix(roughness, rubber_roughness, rubber)

roughness = scalar_mix(roughness, 0.48, scuff_fringe)
roughness = scalar_mix(roughness, 0.535, scuff_core)
roughness = scalar_mix(roughness, 0.629, salt)
roughness = scalar_mix(roughness, 0.098, slime)
roughness = scalar_mix(roughness, 0.071, beads)
roughness = minimum(maximum(roughness, 0.065), 0.75)

# A small metallic response is confined to the reflective film.
metallic = mul(film, add(0.105, mul(prisms, 0.081)))
metallic = mul(metallic, invert(scuff_core))
metallic = mul(metallic, invert(salt))


# ------------------------------------------------------------------
# Fine normal structure
# ------------------------------------------------------------------

# The coated weave is nearly buried on the outside and considerably
# more apparent on the exposed fabric backing.
warp = cosine_pattern(mul(angle, 438.0))
weft = cosine_pattern(mul(station, 6540.0))
weave = add(mul(warp, 0.46), mul(weft, 0.54))
weave = mul(weave, add(0.19, mul(inside, 0.81)))
weave = mul(weave, mul(invert(film), invert(rubber)))

micro_height = add(mul(grain, 0.43), mul(fine, 0.16))
micro_height = add(micro_height, mul(weave, 0.42))
micro_height = add(micro_height, mul(mul(film, prisms), 0.31))

normal = bump_node(
    micro_height, 0.000072, 0.36,
    label="Coated fabric and reflective microstructure",
)

elastic_height = add(
    mul(rib_pattern, 0.82),
    mul(mul(ribs, knit), 0.18),
)
normal = bump_node(
    elastic_height, 0.000255, 0.59, normal,
    "Moulded elastic cuff ribs",
)

damage_height = add(
    mul(salt, 0.73),
    sub(mul(slime, 0.25), mul(scuff_core, 0.47)),
)
normal = bump_node(
    damage_height, 0.000118, 0.43, normal,
    "Salt crystals and abraded coating",
)

normal = bump_node(
    beads, 0.000235, 0.68, normal,
    "Rounded moisture beads",
)


# ------------------------------------------------------------------
# Single surface output
# ------------------------------------------------------------------

bsdf = node("ShaderNodeBsdfPrincipled", "Wet PVC, tape and elastic")
assign(bsdf.inputs["Base Color"], color)
assign(bsdf.inputs["Metallic"], metallic)
assign(bsdf.inputs["Roughness"], roughness)
assign(bsdf.inputs["Normal"], normal)

output = node("ShaderNodeOutputMaterial", "OilskinSleeve")
links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])


# Lay out the procedural graph by dependency depth.
node_depths = {}


def dependency_depth(n):
    key = n.as_pointer()
    if key in node_depths:
        return node_depths[key]

    upstream = [
        link.from_node
        for socket in n.inputs
        for link in socket.links
    ]

    depth = 0 if not upstream else 1 + max(
        dependency_depth(parent) for parent in upstream
    )
    node_depths[key] = depth
    return depth


columns = {}

for n in nodes:
    depth = dependency_depth(n)
    columns.setdefault(depth, []).append(n)

for depth, column in columns.items():
    y = 0.0
    for n in column:
        n.location = (depth * 238.0, y)
        if n.bl_idname == "ShaderNodeBsdfPrincipled":
            y -= 590.0
        elif n.bl_idname in {
            "ShaderNodeTexNoise",
            "ShaderNodeTexVoronoi",
            "ShaderNodeMapRange",
        }:
            y -= 335.0
        elif n.bl_idname in {
            "ShaderNodeMixRGB",
            "ShaderNodeVectorMath",
            "ShaderNodeBump",
        }:
            y -= 245.0
        else:
            y -= 190.0

        n.select = False

nodes.active = bsdf

obj["asset_name"] = "OilskinSleeve"
obj["height_m"] = 0.420
obj["elbow_width_m"] = 0.190
obj["wrist_housing_width_m"] = 0.140
obj["reflective_band_width_m"] = 0.025
obj["triangle_count"] = len(mesh.loop_triangles)
obj["construction"] = "Continuous open sleeve with integral lining and elastic cuff"
