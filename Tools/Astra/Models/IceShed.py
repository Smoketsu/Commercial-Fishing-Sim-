import bpy
import math
import random
from mathutils import Vector

random.seed(731904)
rng = random.Random(731904)

V = Vector
PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos

verts = []
faces = []
fmats = []
fdetail = []
fsmooth = []
fcrest = []
vertex_fields = []
triangles = 0

materials = []
recipes = []
fixings = {}
fasteners = []


# ---------------------------------------------------------------------------
# Surface inventory
# ---------------------------------------------------------------------------

def material(name, color, metallic, roughness, kind):
    m = bpy.data.materials.new("IceShed | " + name)
    m.use_nodes = True
    m.diffuse_color = (*color, 1.0)
    index = len(materials)
    materials.append(m)
    recipes.append((color, metallic, roughness, kind))
    fixings[index] = []
    return index


WALL = material("Salt-weathered insulated steel",
                (0.625, 0.662, 0.638), 0.075, 0.59, "wall")
TRIM = material("Folded enamel flashings",
                (0.457, 0.519, 0.514), 0.22, 0.53, "trim")
DOOR = material("Aged ivory cold-room enamel",
                (0.676, 0.681, 0.602), 0.035, 0.395, "door")
FRAME = material("Corroded jamb enamel",
                 (0.340, 0.414, 0.418), 0.30, 0.51, "frame")
ROOF = material("Aged standing-seam zinc",
                (0.218, 0.263, 0.276), 0.65, 0.61, "roof")
ZINC = material("Rolled galvanised steel",
                (0.309, 0.361, 0.367), 0.79, 0.47, "zinc")
GUTTER = material("Salt-eaten gutter and flashings",
                  (0.274, 0.330, 0.338), 0.72, 0.53, "gutter")
BASE = material("Foundation channel",
                (0.146, 0.183, 0.183), 0.66, 0.61, "base")
STEEL = material("Marine stainless hardware",
                 (0.318, 0.357, 0.361), 0.94, 0.35, "steel")
CHROME = material("Worn plated zinc latch and strike",
                  (0.352, 0.383, 0.389), 1.0, 0.55, "chrome")
LEVER = material("Hand-polished chrome lever",
                 (0.451, 0.482, 0.488), 1.0, 0.38, "lever")
PIN = material("Black grease on hinge pins",
               (0.024, 0.028, 0.025), 0.58, 0.32, "pin")
KICK = material("Abraded stainless kick plate",
                (0.286, 0.328, 0.328), 0.92, 0.40, "kick")
SILL = material("Corroded threshold steel",
                (0.265, 0.306, 0.303), 0.85, 0.46, "sill")
RUBBER = material("Cracked compression gasket",
                  (0.013, 0.019, 0.020), 0.0, 0.77, "rubber")
DARK = material("Heat exchanger recess",
                (0.015, 0.022, 0.024), 0.36, 0.73, "dark")
UNIT = material("Refrigeration enamel",
                (0.422, 0.474, 0.458), 0.27, 0.56, "unit")
COPPER = material("Oxidised refrigeration copper",
                  (0.155, 0.073, 0.036), 0.77, 0.55, "copper")
FOAM = material("Torn closed-cell insulation",
                (0.020, 0.024, 0.022), 0.0, 0.83, "foam")
PIPE = material("Chipped galvanised conduit",
                (0.222, 0.270, 0.274), 0.82, 0.48, "conduit")
JBOX = material("Weathered electrical enclosure",
                (0.146, 0.183, 0.183), 0.55, 0.57, "junction")
GLASS = material("Dull opal bulkhead glass",
                 (0.701, 0.684, 0.523), 0.035, 0.34, "glass")
OXIDE = material("Oxidised fastener shoulders",
                 (0.146, 0.046, 0.014), 0.31, 0.72, "oxide")
BOLT = material("Weathered hexagonal bolt heads",
                (0.308, 0.330, 0.315), 0.87, 0.41, "bolt")
WASHER = material("Pressed steel washers",
                  (0.237, 0.264, 0.257), 0.86, 0.48, "washer")
FAN = material("Blackened impeller",
               (0.055, 0.071, 0.073), 0.66, 0.54, "dark")
GUARD = material("Pitted condenser guard",
                 (0.188, 0.216, 0.211), 0.74, 0.53, "guard")


# ---------------------------------------------------------------------------
# Closed solid construction
# ---------------------------------------------------------------------------

def face(indices, mat, detail, smooth=0, crest=0.0):
    global triangles
    faces.append(tuple(indices))
    fmats.append(mat)
    fdetail.append(float(detail))
    fsmooth.append(smooth)
    fcrest.append(float(crest))
    triangles += len(indices) - 2


def loft(rings, mat, detail=1.0, bands=None, caps=None,
         smooth=0, cyclic=False, crests=None, fields=None):
    rings = [[V(p) for p in ring] for ring in rings]
    n = len(rings[0])

    if n < 3 or len(rings) < 2:
        raise ValueError("Invalid solid section")
    if any(len(ring) != n for ring in rings):
        raise ValueError("Mismatched section sizes")

    center = sum(rings[0], V((0, 0, 0))) / n
    following = sum(rings[1], V((0, 0, 0))) / n
    normal = V((0, 0, 0))

    for i in range(n):
        normal += (rings[0][i] - center).cross(
            rings[0][(i + 1) % n] - center
        )

    reverse = normal.dot(following - center) < 0.0
    offsets = []

    for j, ring in enumerate(rings):
        offsets.append(len(verts))
        verts.extend(tuple(p) for p in ring)
        if fields is None:
            vertex_fields.extend([(0.0, 0.0, 0.0)] * n)
        else:
            vertex_fields.extend(fields[j])

    def emit(indices, m, sm, crest=0.0):
        if reverse:
            indices = list(reversed(indices))
        face(indices, m, detail, sm, crest)

    if not cyclic:
        a, b = caps if caps is not None else (mat, mat)
        emit([offsets[0] + i for i in reversed(range(n))], a, 0)
        emit([offsets[-1] + i for i in range(n)], b, 0)

    count = len(rings) if cyclic else len(rings) - 1

    for j in range(count):
        a = offsets[j]
        b = offsets[(j + 1) % len(rings)]
        m = bands[j] if bands is not None else mat

        for i in range(n):
            k = (i + 1) % n
            crest = 1.0 if crests is not None and i in crests else 0.0
            emit([a + i, a + k, b + k, b + i], m, smooth, crest)


def rect(u0, u1, v0, v1, cut=0.0):
    if cut <= 0.0:
        return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]

    c = min(cut, (u1 - u0) * 0.46, (v1 - v0) * 0.46)
    return [
        (u0 + c, v0), (u1 - c, v0),
        (u1, v0 + c), (u1, v1 - c),
        (u1 - c, v1), (u0 + c, v1),
        (u0, v1 - c), (u0, v0 + c)
    ]


def rounded_rect(u0, u1, v0, v1, radius, steps=3):
    r = min(radius, (u1 - u0) * 0.499, (v1 - v0) * 0.499)
    result = []

    for x, y, start in (
        (u1 - r, v0 + r, -PI / 2),
        (u1 - r, v1 - r, 0.0),
        (u0 + r, v1 - r, PI / 2),
        (u0 + r, v0 + r, PI)
    ):
        for i in range(steps + 1):
            a = start + i * PI / (2 * steps)
            result.append((x + r * cos(a), y + r * sin(a)))
    return result


def section(axis, t, profile):
    if axis == 0:
        return [(t, u, v) for u, v in profile]
    if axis == 1:
        return [(u, t, v) for u, v in profile]
    return [(u, v, t) for u, v in profile]


def prism(axis, a, b, profile, mat, detail=1.0, smooth=0):
    loft([section(axis, a, profile), section(axis, b, profile)],
         mat, detail, smooth=smooth)


def block(center, size, mat, detail=1.0, cut=0.0, axis=2):
    x, y, z = center
    w, d, h = size

    if axis == 0:
        prism(0, x - w / 2, x + w / 2,
              rect(y - d / 2, y + d / 2, z - h / 2, z + h / 2, cut),
              mat, detail)
    elif axis == 1:
        prism(1, y - d / 2, y + d / 2,
              rect(x - w / 2, x + w / 2, z - h / 2, z + h / 2, cut),
              mat, detail)
    else:
        prism(2, z - h / 2, z + h / 2,
              rect(x - w / 2, x + w / 2, y - d / 2, y + d / 2, cut),
              mat, detail)


def front_ring(x, y, z, w, h, cut):
    return section(1, y, rect(
        x - w / 2, x + w / 2, z - h / 2, z + h / 2, cut
    ))


def round_front(x, y, z, w, h, radius, steps=3):
    return section(1, y, rounded_rect(
        x - w / 2, x + w / 2, z - h / 2, z + h / 2, radius, steps
    ))


def panel(x, y0, y1, z, w, h, mat, detail=1.0,
          cut=0.012, bevel=0.004, rim=None):
    direction = 1 if y1 > y0 else -1
    b = min(bevel, abs(y1 - y0) * 0.45, w * 0.14, h * 0.14)

    loft([
        front_ring(x, y0, z, w, h, cut),
        front_ring(x, y1 - direction * b, z, w, h, cut),
        front_ring(x, y1, z, w - 2 * b, h - 2 * b,
                   max(0.001, cut - b * 0.55))
    ], mat, detail, bands=[mat, rim if rim is not None else mat])


def rounded_panel(x, y0, y1, z, w, h, radius, mat,
                  detail=1.0, bevel=0.004, rim=None, steps=3):
    direction = 1 if y1 > y0 else -1
    b = min(bevel, abs(y1 - y0) * 0.46, radius * 0.57)

    loft([
        round_front(x, y0, z, w, h, radius, steps),
        round_front(x, y1 - direction * b, z, w, h, radius, steps),
        round_front(x, y1, z, w - 2 * b, h - 2 * b,
                    radius - b, steps)
    ], mat, detail, bands=[mat, rim if rim is not None else mat],
         smooth=4)


def circle(center, normal, radius, sides=8, phase=0.0):
    c = V(center)
    n = V(normal).normalized()
    ref = V((0, 0, 1)) if abs(n.z) < 0.95 else V((0, 1, 0))
    u = n.cross(ref).normalized()
    v = n.cross(u).normalized()

    return [
        c + radius * (u * cos(phase + TAU * i / sides)
                      + v * sin(phase + TAU * i / sides))
        for i in range(sides)
    ]


def cylinder(a, b, radius, mat, detail=1.0, sides=8,
             caps=None, phase=0.0, smooth=1):
    a, b = V(a), V(b)
    n = (b - a).normalized()
    loft([circle(a, n, radius, sides, phase),
          circle(b, n, radius, sides, phase)],
         mat, detail, caps=caps, smooth=smooth)


def tube(path, radius, mat, detail=1.0, sides=8,
         caps=None, phase=0.0, bands=None, tears=None, flatten=1.0):
    pts = [V(p) for p in path]
    directions = [(pts[i + 1] - pts[i]).normalized()
                  for i in range(len(pts) - 1)]

    reference = V((0, 0, 1)) if abs(directions[0].z) < 0.9 else V((0, 1, 0))
    u = directions[0].cross(reference).normalized()
    rings = []

    for i, p in enumerate(pts):
        a = directions[max(i - 1, 0)]
        b = directions[min(i, len(directions) - 1)]
        bisector = (a + b).normalized()
        v = a.cross(u).normalized()
        r = radius[i] if isinstance(radius, (tuple, list)) else radius
        ring = []

        for j in range(sides):
            angle = phase + TAU * j / sides
            off = (u * cos(angle) + v * sin(angle) * flatten) * r
            off -= a * (off.dot(bisector) / a.dot(bisector))

            if tears is not None and i in tears:
                off += a * tears[i][j % len(tears[i])]

            ring.append(p + off)

        rings.append(ring)

        if i < len(pts) - 1:
            u = a.rotation_difference(b) @ u
            u.normalize()

    loft(rings, mat, detail, caps=caps, smooth=1, bands=bands)


def torus_xy(center, major, minor, mat, segments=16, detail=0.25):
    x, y, z = center
    rings = []

    for i in range(segments):
        a = TAU * i / segments
        ring = []
        for j in range(4):
            b = TAU * j / 4
            r = major + minor * cos(b)
            ring.append((x + r * cos(a), y + r * sin(a),
                         z + minor * sin(b)))
        rings.append(ring)

    loft(rings, mat, detail, smooth=2, cyclic=True)


def screw(point, normal, substrate, radius=0.009,
          detail=1.0, priority=1, secondary=None):
    fasteners.append((priority, tuple(point), tuple(normal),
                      substrate, radius, detail, secondary))


def roof_z(y):
    return 3.236 + 0.046 * y


def roof_ring(x0, x1, y0, y1, z, cut=0.016):
    return [(x, y, z + 0.046 * y)
            for x, y in rect(x0, x1, y0, y1, cut)]


# ---------------------------------------------------------------------------
# Insulated core and folded foundation channel
# ---------------------------------------------------------------------------

loft([
    [(x, y, 0.668) for x, y in rect(-1.478, 1.478, -1.167, 1.136)],
    [(x, y, 3.046 + 0.046 * y)
     for x, y in rect(-1.478, 1.478, -1.167, 1.136)]
], WALL, 0.18)

base_sections = [
    (0.645, 1.513, 1.222, 0.026),
    (0.657, 1.545, 1.248, 0.021),
    (0.682, 1.546, 1.249, 0.021),
    (0.696, 1.537, 1.240, 0.018),
    (0.750, 1.537, 1.240, 0.018),
    (0.765, 1.549, 1.250, 0.019),
    (0.780, 1.539, 1.239, 0.018)
]

loft([
    [(x, y, z) for x, y in rect(-w, w, -d, d, c)]
    for z, w, d, c in base_sections
], BASE, 0.95, bands=[BASE, SILL, BASE, BASE, SILL, BASE])


# ---------------------------------------------------------------------------
# Corrugated steel skins and crushed ribs
# ---------------------------------------------------------------------------

def wall_skin(side, start, end, count, bottom=0.736,
              dents=None, levels=None, shift=0.0, centers=None,
              flattened=None):
    if side == "front":
        depth, back = 1.2075 + shift, 1.095
    elif side == "rear":
        depth, back = 1.214 + shift, 1.108
    else:
        depth, back = 1.507 + shift, 1.411

    def position(u, d, z):
        if side == "front":
            return (u, d, z)
        if side == "rear":
            return (u, -d, z)
        if side == "left":
            return (-d, u, z)
        return (d, u, z)

    def wall_coordinate(u):
        if side == "front":
            return u
        if side == "rear":
            return 5.52 + u
        if side == "left":
            return u - 2.76
        return 2.76 - u

    pitch = (end - start) / count
    profile = [(start, depth, 0.0, 0.5, -1)]
    crest_indices = set()

    for i in range(count):
        u = centers[i] if centers else start + (i + 0.5) * pitch
        half = 0.0185 if i % 3 == 1 else 0.0135
        rise = (0.024 if i % 3 == 1 else 0.020) + rng.uniform(-0.0009, 0.0009)
        shoulder = 0.0115 + rng.uniform(-0.0007, 0.0007)
        response = rng.uniform(0.04, 0.97)

        crest_indices.add(len(profile) + 1)
        profile.extend([
            (u - half - shoulder, depth, -1.4, response, i),
            (u - half, depth + rise, -1.0, response, i),
            (u + half, depth + rise, 1.0, response, i),
            (u + half + shoulder, depth, 1.4, response, i)
        ])

    profile.extend([
        (end, depth, 0.0, 0.5, -1),
        (end, back, 0.0, 0.5, -1),
        (start, back, 0.0, 0.5, -1)
    ])

    heights = [bottom] + (levels or []) + [None]
    rings = []
    field_rings = []

    for z in heights:
        ring = []
        attributes = []

        for u, d, across, response, rib in profile:
            uu, dd = u, d

            if z is not None and z > bottom and rib >= 0:
                for du, dz, width, height, amount in (dents or []):
                    a = (u - du) / width
                    b = (z - dz) / height
                    influence = math.exp(-a * a - b * b)
                    flank = math.exp(-0.42 * a * a - 0.54 * b * b)
                    dd -= amount * influence
                    dd += 0.0042 * (flank - influence)
                    uu += 0.0063 * influence * sin(2.3 * a + 0.8 * b)

                for target, strike_z, height in (flattened or []):
                    if rib == target:
                        a = (z - strike_z) / height
                        crush = math.exp(-a * a)
                        if abs(across) <= 1.01:
                            dd -= (d - depth) * 0.94 * crush
                            uu += across * 0.0064 * crush
                            dd -= 0.004 * crush
                        else:
                            dd -= 0.0035 * crush

            p = position(uu, dd, 0.0)
            zz = 3.041 + 0.046 * p[1] if z is None else z
            ring.append((p[0], p[1], zz))
            attributes.append((wall_coordinate(u), across, response))

        rings.append(ring)
        field_rings.append(attributes)

    loft(rings, WALL, 1.0, smooth=3, crests=crest_indices,
         fields=field_rings)


wall_skin(
    "front", -1.479, -0.115, 8,
    dents=[
        (-1.137, 1.029, 0.206, 0.125, 0.032),
        (-0.585, 0.881, 0.139, 0.108, 0.025),
        (-0.934, 1.228, 0.207, 0.105, 0.016)
    ],
    levels=[0.871, 1.029, 1.123, 1.256],
    centers=[-1.395, -1.231, -1.070, -0.908,
             -0.744, -0.583, -0.432, -0.151],
    flattened=[(2, 1.029, 0.078)]
)

wall_skin(
    "front", 1.012, 1.479, 3,
    dents=[(1.330, 1.147, 0.118, 0.112, 0.024)],
    levels=[0.954, 1.147, 1.302],
    centers=[1.051, 1.327, 1.413],
    flattened=[(1, 1.147, 0.085)]
)

wall_skin("front", -0.128, 1.030, 7, bottom=2.673, shift=-0.0017)
wall_skin("rear", -1.479, 1.479, 18)
wall_skin("left", -1.185, 1.185, 15)
wall_skin("right", -1.185, 0.243, 9)

wall_skin(
    "right", 0.228, 1.185, 6,
    dents=[(0.692, 1.157, 0.219, 0.137, 0.037)],
    levels=[1.147, 1.336], shift=-0.0015
)

for sx in (-1, 1):
    for sy in (-1, 1):
        outer_y = 1.246 if sy == 1 else 1.251
        profile = [
            (1.434, 1.184),
            (1.434, outer_y - 0.011),
            (1.445, outer_y),
            (1.524, outer_y),
            (1.546, outer_y - 0.022),
            (1.546, 1.153),
            (1.535, 1.142),
            (1.466, 1.142)
        ]

        profile = [(sx * x, sy * y) for x, y in profile]

        loft([
            [(x, y, 0.743) for x, y in profile],
            [(x, y, 3.039 + 0.046 * y) for x, y in profile]
        ], TRIM, 1.0)

        for z in (0.843, 1.505, 2.225, 2.890):
            screw((sx * 1.481, sy * outer_y, z), (0, sy, 0),
                  TRIM, 0.009, 1.0, 1)

        for z in (0.901, 1.890, 2.819):
            screw((sx * 1.546, sy * 1.187, z), (sx, 0, 0),
                  TRIM, 0.0085, 0.95, 2)

for sy in (-1, 1):
    for x in (-1.312, -0.817, -0.318, 0.185, 0.681, 1.251):
        if sy == 1 and -0.16 < x < 1.06:
            continue
        screw((x, sy * 1.240, 0.722), (0, sy, 0),
              BASE, 0.009, 0.92, 2)

for sx in (-1, 1):
    for y in (-1.002, -0.502, 0.003, 0.498, 1.003):
        screw((sx * 1.537, y, 0.722), (sx, 0, 0),
              BASE, 0.009, 0.92, 2)


# ---------------------------------------------------------------------------
# Insulated door, folded jamb and pulled gasket
# ---------------------------------------------------------------------------

loft([
    front_ring(0.450, 1.104, 1.6705, 1.190, 2.049, 0.025),
    front_ring(0.450, 1.231, 1.6705, 1.190, 2.049, 0.025),
    front_ring(0.450, 1.240, 1.6705, 1.172, 2.031, 0.020),
    front_ring(0.450, 1.240, 1.6705, 1.092, 1.965, 0.019),
    front_ring(0.450, 1.105, 1.6705, 1.092, 1.965, 0.019)
], FRAME, 1.0, bands=[FRAME, SILL, FRAME, FRAME, FRAME], cyclic=True)


def gasket_ring(y, w, h, cut, displacement):
    x0 = 0.450 - w / 2
    x1 = 0.450 + w / 2
    z0 = 1.671 - h / 2
    z1 = 1.671 + h / 2
    d = displacement

    return [
        (x0 + cut, y, z0),
        (x1 - 0.194, y, z0),
        (x1 - 0.098, y + 0.006 * d, z0 - 0.003 * d),
        (x1 - 0.044, y + 0.021 * d, z0 - 0.010 * d),
        (x1 - cut + 0.006 * d, y + 0.025 * d, z0 - 0.009 * d),
        (x1 + 0.011 * d, y + 0.027 * d, z0 + cut),
        (x1 + 0.009 * d, y + 0.018 * d, z0 + 0.077),
        (x1 + 0.003 * d, y + 0.005 * d, z0 + 0.155),
        (x1, y, z1 - cut),
        (x1 - cut, y, z1),
        (x0 + cut, y, z1),
        (x0, y, z1 - cut),
        (x0, y, z0 + cut)
    ]


loft([
    gasket_ring(1.224, 1.112, 1.995, 0.022, 0.15),
    gasket_ring(1.250, 1.112, 1.995, 0.022, 1.0),
    gasket_ring(1.253, 1.049, 1.928, 0.018, 0.82),
    gasket_ring(1.223, 1.049, 1.928, 0.018, 0.10)
], RUBBER, 1.0, cyclic=True)

loft([
    front_ring(0.450, 1.132, 1.670, 1.070, 1.950, 0.025),
    front_ring(0.450, 1.245, 1.670, 1.070, 1.950, 0.025),
    front_ring(0.450, 1.258, 1.670, 1.052, 1.932, 0.020),
    front_ring(0.450, 1.261, 1.670, 1.041, 1.921, 0.017)
], DOOR, 1.0, smooth=4)


# ---------------------------------------------------------------------------
# Surface-mounted chrome latch, strike and cast lever
# ---------------------------------------------------------------------------

rounded_panel(0.053, 1.255, 1.281, 1.666,
              0.185, 0.247, 0.040, CHROME,
              1.0, 0.007, CHROME, 3)

rounded_panel(-0.112, 1.231, 1.282, 1.667,
              0.079, 0.222, 0.022, CHROME,
              1.0, 0.007, CHROME, 3)

cylinder((-0.118, 1.283, 1.669), (0.046, 1.283, 1.669),
         0.0175, LEVER, 1.0, 9)

prism(2, 1.636, 1.701, [
    (-0.139, 1.267), (-0.078, 1.267),
    (-0.078, 1.290), (-0.083, 1.300),
    (-0.094, 1.305), (-0.126, 1.305),
    (-0.137, 1.299), (-0.143, 1.288)
], CHROME, 1.0, 4)

loft([
    circle((0.055, y, 1.678), (0, 1, 0), r, 10)
    for y, r in (
        (1.274, 0.045), (1.287, 0.045),
        (1.296, 0.037), (1.301, 0.029)
    )
], CHROME, 1.0, smooth=1)

cylinder((0.055, 1.293, 1.678), (0.055, 1.313, 1.678),
         0.0185, LEVER, 1.0, 9)

tube([
    (0.055, 1.295, 1.678),
    (0.074, 1.302, 1.674),
    (0.108, 1.307, 1.660),
    (0.159, 1.309, 1.637),
    (0.277, 1.309, 1.589),
    (0.311, 1.308, 1.584),
    (0.329, 1.304, 1.590),
    (0.338, 1.299, 1.600),
    (0.340, 1.296, 1.605)
], [0.021, 0.022, 0.017, 0.0165, 0.0185,
    0.0195, 0.018, 0.013, 0.007],
   LEVER, 1.0, 9, flatten=0.83)

for x, z in (
    (0.000, 1.581), (0.105, 1.581),
    (0.000, 1.751), (0.105, 1.751)
):
    screw((x, 1.281, z), (0, 1, 0), CHROME,
          0.008, 1.0, 0)

for z in (1.589, 1.744):
    screw((-0.112, 1.282, z), (0, 1, 0),
          CHROME, 0.009, 1.0, 0)

panel(0.450, 1.255, 1.272, 0.918, 0.997, 0.390,
      KICK, 1.0, 0.014, 0.004, STEEL)

for x in (-0.022, 0.452, 0.922):
    for z in (0.750, 1.085):
        screw((x, 1.272, z), (0, 1, 0), KICK, 0.0085, 1.0, 0)

prism(0, -0.143, 1.043, [
    (1.178, 0.646), (1.266, 0.646),
    (1.278, 0.654), (1.273, 0.665),
    (1.236, 0.689), (1.178, 0.689)
], SILL, 1.0)

block((0.450, 1.246, 0.696), (1.050, 0.036, 0.028),
      RUBBER, 1.0, 0.005, 0)


# ---------------------------------------------------------------------------
# Tapered hinges and grease-blackened pins
# ---------------------------------------------------------------------------

for z in (1.215, 1.898, 2.442):
    strap = []

    for x, dz in rounded_rect(0.639, 0.995, -0.045, 0.045, 0.025, 2):
        taper = 0.72 + 0.36 * (x - 0.639) / 0.356
        strap.append((x, z + dz * taper))

    prism(1, 1.255, 1.274, strap, STEEL, 1.0, 4)

    prism(1, 1.231, 1.267,
          rounded_rect(0.9815, 1.0525, z - 0.091, z + 0.091,
                       0.015, 2), STEEL, 1.0, 4)

    loft([
        circle((0.990, 1.266, z + dz), (0, 0, 1), r, 8)
        for dz, r in (
            (-0.091, 0.012), (-0.080, 0.018),
            (-0.035, 0.018), (-0.030, 0.014),
            (0.030, 0.014), (0.035, 0.018),
            (0.080, 0.018), (0.091, 0.012)
        )
    ], PIN, 1.0, bands=[
        PIN, PIN, PIN, PIN, PIN, PIN, PIN
    ], caps=(PIN, PIN), smooth=1)

    for x in (0.676, 0.807, 0.924):
        screw((x, 1.274, z), (0, 1, 0), STEEL,
              0.010, 1.0, 0)

    for dz in (-0.063, 0.063):
        screw((1.028, 1.267, z + dz), (0, 1, 0),
              STEEL, 0.0085, 1.0, 0)

for x in (-0.120, 1.020):
    for z in (0.857, 1.413, 2.136, 2.614):
        screw((x, 1.240, z), (0, 1, 0), FRAME, 0.008, 1.0, 2)


# ---------------------------------------------------------------------------
# Pressed louvre surround and slanted blades
# ---------------------------------------------------------------------------

vx, vz = -0.812, 2.043

loft([
    round_front(vx, 1.184, vz, 0.782, 0.646, 0.032),
    round_front(vx, 1.245, vz, 0.782, 0.646, 0.032),
    round_front(vx, 1.256, vz, 0.762, 0.626, 0.023),
    round_front(vx, 1.256, vz, 0.686, 0.551, 0.014),
    round_front(vx, 1.235, vz, 0.664, 0.533, 0.012),
    round_front(vx, 1.233, vz, 0.655, 0.526, 0.010)
], FRAME, 1.0, bands=[FRAME, ZINC, FRAME, FRAME, DARK],
     caps=(FRAME, DARK), smooth=4)

for i in range(9):
    z = 1.809 + i * 0.057
    prism(0, vx - 0.340, vx + 0.340, [
        (1.228, z + 0.036), (1.236, z + 0.041),
        (1.277, z - 0.002), (1.277, z - 0.013),
        (1.266, z - 0.014), (1.227, z + 0.025)
    ], TRIM, 1.0)

for x in (vx - 0.364, vx + 0.364):
    for z in (vz - 0.289, vz + 0.289):
        screw((x, 1.256, z), (0, 1, 0), FRAME,
              0.009, 1.0, 0, (WALL, (x, 1.213, z - 0.023)))

prism(0, vx - 0.389, vx + 0.389, [
    (1.205, 1.714), (1.205, 1.731),
    (1.273, 1.719), (1.281, 1.708),
    (1.281, 1.694), (1.268, 1.694),
    (1.267, 1.708)
], GUTTER, 1.0)


# ---------------------------------------------------------------------------
# Single-slope roof cassette and standing seams
# ---------------------------------------------------------------------------

loft([
    roof_ring(-1.614, 1.617, -1.261, 1.351, 3.009, 0.028),
    roof_ring(-1.630, 1.632, -1.271, 1.366, 3.025, 0.023),
    roof_ring(-1.630, 1.632, -1.271, 1.366, 3.202, 0.023),
    roof_ring(-1.642, 1.645, -1.283, 1.379, 3.215, 0.020)
], TRIM, 0.43, bands=[GUTTER, TRIM, GUTTER])

loft([
    roof_ring(-1.619, 1.621, -1.268, 1.356, 3.002, 0.021),
    roof_ring(-1.635, 1.638, -1.277, 1.374, 3.012, 0.020),
    roof_ring(-1.634, 1.637, -1.276, 1.373, 3.032, 0.020)
], GUTTER, 0.42)

loft([
    roof_ring(-1.644, 1.653, -1.304, 1.386, 3.195, 0.018),
    roof_ring(-1.654, 1.665, -1.316, 1.395, 3.209, 0.016),
    roof_ring(-1.654, 1.665, -1.316, 1.395, 3.226, 0.016),
    roof_ring(-1.646, 1.656, -1.309, 1.387, 3.236, 0.014)
], ROOF, 0.25, bands=[GUTTER, GUTTER, ROOF])

for i in range(10):
    x = -1.493 + i * (2.986 / 9)
    profile = [
        (x - 0.015, -0.004), (x + 0.015, -0.004),
        (x + 0.009, 0.017), (x + 0.005, 0.024),
        (x - 0.005, 0.024), (x - 0.009, 0.017)
    ]

    loft([
        [(xx, y, roof_z(y) + dz) for xx, dz in profile]
        for y in (-1.301, 1.378)
    ], ROOF, 0.25)

prism(0, -1.642, 1.650, [
    (-1.305, 3.164), (-1.319, 3.162),
    (-1.332, 3.140), (-1.337, 3.118),
    (-1.325, 3.114), (-1.309, 3.137)
], GUTTER, 0.30)

for x in (-1.481, -0.972, -0.321, 0.287, 0.951, 1.481):
    screw((x, 1.366, 3.147), (0, 1, 0),
          TRIM, 0.0085, 0.5, 3)


# ---------------------------------------------------------------------------
# Gutter, folded support straps and downpipe
# ---------------------------------------------------------------------------

gutter_profile = [
    (-1.269, 3.123), (-1.269, 3.039),
    (-1.282, 3.001), (-1.311, 2.982),
    (-1.368, 2.982), (-1.395, 3.003),
    (-1.407, 3.043), (-1.407, 3.114),
    (-1.399, 3.124), (-1.385, 3.122),
    (-1.384, 3.107), (-1.394, 3.104),
    (-1.394, 3.045), (-1.383, 3.012),
    (-1.362, 2.995), (-1.316, 2.995),
    (-1.294, 3.010), (-1.282, 3.041),
    (-1.282, 3.123)
]

prism(0, -1.628, 1.628, gutter_profile, GUTTER, 0.40)

end_profile = [
    (-1.269, 3.120), (-1.269, 3.037),
    (-1.282, 3.000), (-1.310, 2.981),
    (-1.369, 2.981), (-1.397, 3.002),
    (-1.407, 3.043), (-1.407, 3.120)
]

for sx in (-1, 1):
    prism(0, sx * 1.619, sx * 1.640, end_profile, GUTTER, 0.38)

strap_profile = [
    (-1.246, 3.060), (-1.282, 2.991),
    (-1.308, 2.975), (-1.370, 2.975),
    (-1.399, 2.997), (-1.414, 3.064),
    (-1.402, 3.070), (-1.389, 3.009),
    (-1.365, 2.988), (-1.313, 2.988),
    (-1.293, 3.011), (-1.246, 3.083)
]

for x in (-1.421, -0.664, 0.121, 0.865, 1.526):
    prism(0, x - 0.013, x + 0.013, strap_profile, BASE, 0.45)

down_x = 1.294

loft([
    circle((down_x, -1.337, z), (0, 0, 1), r, 9)
    for z, r in ((2.922, 0.046), (2.966, 0.056), (2.993, 0.057))
], GUTTER, 0.55, smooth=1)

tube([
    (down_x, -1.337, 2.964),
    (down_x, -1.337, 2.888),
    (down_x, -1.325, 2.848),
    (down_x, -1.293, 2.810),
    (down_x, -1.288, 2.778),
    (down_x, -1.288, 0.893),
    (down_x, -1.298, 0.841),
    (down_x, -1.332, 0.803),
    (down_x, -1.376, 0.784)
], 0.041, GUTTER, 0.90, 9, caps=(GUTTER, DARK))

for z in (0.994, 1.916, 2.672):
    block((down_x, -1.244, z), (0.122, 0.088, 0.044), BASE, 0.9)

    cylinder((down_x, -1.288, z - 0.016),
             (down_x, -1.288, z + 0.016),
             0.048, STEEL, 0.90, 8)

    screw((down_x - 0.051, -1.288, z), (0, -1, 0),
          BASE, 0.008, 0.85, 2,
          (WALL, (down_x - 0.051, -1.214, z - 0.020)))

outlet = V((down_x, -1.383, 0.781))
out_dir = V((0, -0.916, -0.401)).normalized()

loft([
    circle(outlet - out_dir * 0.021, out_dir, 0.045, 9),
    circle(outlet + out_dir * 0.008, out_dir, 0.046, 9),
    circle(outlet + out_dir * 0.010, out_dir, 0.035, 9),
    circle(outlet - out_dir * 0.002, out_dir, 0.034, 9)
], GUTTER, 0.90, bands=[GUTTER, GUTTER, DARK],
     caps=(GUTTER, DARK), smooth=1)


# ---------------------------------------------------------------------------
# Condenser, impeller and wire guard
# ---------------------------------------------------------------------------

cx, cy = -0.800, -0.290

loft([
    roof_ring(-1.186, -0.414, -0.616, 0.036, 3.225, 0.026),
    [(x, y, 3.255) for x, y in rect(
        -1.180, -0.420, -0.610, 0.030, 0.023
    )]
], ROOF, 0.22)

for x in (-1.085, -0.515):
    block((x, cy, 3.269), (0.062, 0.558, 0.048), BASE, 0.22)

unit_profile = rect(-1.164, -0.436, -0.595, 0.015, 0.028)

loft([
    [(x, y, 3.279) for x, y in unit_profile],
    [(x, y, 3.543) for x, y in unit_profile],
    [(x, y, 3.555) for x, y in rect(
        -1.155, -0.445, -0.586, 0.006, 0.024
    )]
], UNIT, 0.28)

block((cx, cy, 3.550), (0.739, 0.619, 0.033),
      ZINC, 0.28, 0.023, 2)

block((-0.844, -0.598, 3.416), (0.536, 0.017, 0.200),
      DARK, 0.28)

for i in range(8):
    z = 3.332 + i * 0.024
    prism(0, -1.107, -0.581, [
        (-0.598, z + 0.008), (-0.606, z + 0.010),
        (-0.619, z - 0.002), (-0.614, z - 0.007)
    ], UNIT, 0.27)

block((-0.434, -0.313, 3.414), (0.016, 0.434, 0.192),
      DARK, 0.27)

for i in range(8):
    y = -0.501 + i * 0.054
    prism(2, 3.329, 3.499, [
        (-0.436, y - 0.012), (-0.426, y - 0.014),
        (-0.412, y + 0.005), (-0.419, y + 0.012)
    ], UNIT, 0.26)

panel(-0.806, 0.006, 0.028, 3.414, 0.576, 0.202,
      UNIT, 0.3, 0.013, 0.005, ZINC)

for x in (-1.064, -0.548):
    for z in (3.343, 3.485):
        screw((x, 0.028, z), (0, 1, 0), UNIT, 0.008, 0.3, 3)

loft([
    circle((cx, cy, z), (0, 0, 1), r, 16)
    for z, r in (
        (3.553, 0.190), (3.578, 0.190),
        (3.588, 0.178), (3.588, 0.158),
        (3.573, 0.150)
    )
], ZINC, 0.28, bands=[UNIT, GUARD, GUARD, DARK],
     caps=(DARK, DARK), smooth=1)

for i in range(5):
    a = TAU * i / 5 + 0.21
    radial = V((cos(a), sin(a), 0))
    tangent = V((-sin(a), cos(a), 0))
    origin = V((cx, cy, 3.585))
    rings = []

    for r, shift, width, pitch in (
        (0.024, -0.007, 0.024, 0.006),
        (0.144, 0.032, 0.051, 0.011)
    ):
        mid = origin + radial * r + tangent * shift
        rings.append([
            mid - tangent * width / 2 + V((0, 0, -pitch / 2 - 0.003)),
            mid + tangent * width / 2 + V((0, 0, pitch / 2 - 0.003)),
            mid + tangent * width / 2 + V((0, 0, pitch / 2 + 0.003)),
            mid - tangent * width / 2 + V((0, 0, -pitch / 2 + 0.003))
        ])

    loft(rings, FAN, 0.25)

cylinder((cx, cy, 3.570), (cx, cy, 3.609),
         0.039, GUARD, 0.25, 9)

for r, z, wire, segments in (
    (0.172, 3.607, 0.0060, 16),
    (0.128, 3.619, 0.0047, 14),
    (0.084, 3.630, 0.0045, 12),
    (0.043, 3.639, 0.0042, 10)
):
    torus_xy((cx, cy, z), r, wire, GUARD, segments, 0.25)

for i in range(3):
    a = PI * i / 3 + 0.17
    dx, dy = cos(a), sin(a)

    tube([
        (cx - 0.179 * dx, cy - 0.179 * dy, 3.580),
        (cx - 0.173 * dx, cy - 0.173 * dy, 3.607),
        (cx - 0.043 * dx, cy - 0.043 * dy, 3.639),
        (cx + 0.043 * dx, cy + 0.043 * dy, 3.639),
        (cx + 0.173 * dx, cy + 0.173 * dy, 3.607),
        (cx + 0.179 * dx, cy + 0.179 * dy, 3.580)
    ], 0.0055, GUARD, 0.25, 4, phase=PI / 4)


# ---------------------------------------------------------------------------
# Refrigeration lines and torn insulation
# ---------------------------------------------------------------------------

tube([
    (-1.151, -0.443, 3.412),
    (-1.233, -0.443, 3.412),
    (-1.330, -0.443, 3.381),
    (-1.631, -0.443, 3.381),
    (-1.665, -0.443, 3.367),
    (-1.678, -0.443, 3.333),
    (-1.678, -0.443, 2.853),
    (-1.663, -0.443, 2.817),
    (-1.631, -0.443, 2.803),
    (-1.490, -0.443, 2.803)
], 0.0125, COPPER, 0.62, 7)

tear_a = [-0.008, 0.006, 0.014, -0.004, 0.007, -0.012, 0.002]
tear_b = [0.004, -0.013, 0.006, 0.016, -0.006, 0.009, -0.003]

tube([
    (-1.151, -0.344, 3.350),
    (-1.205, -0.344, 3.350),
    (-1.222, -0.344, 3.348),
    (-1.330, -0.344, 3.319),
    (-1.624, -0.344, 3.319),
    (-1.660, -0.344, 3.303),
    (-1.676, -0.344, 3.266),
    (-1.676, -0.344, 3.056),
    (-1.676, -0.344, 3.044),
    (-1.676, -0.344, 2.994),
    (-1.676, -0.344, 2.982),
    (-1.676, -0.344, 2.758),
    (-1.660, -0.344, 2.721),
    (-1.624, -0.344, 2.704),
    (-1.579, -0.344, 2.704),
    (-1.566, -0.344, 2.704),
    (-1.490, -0.344, 2.704)
], [
    0.0175, 0.0175, 0.029, 0.0295, 0.029,
    0.0285, 0.027, 0.028, 0.0175,
    0.0175, 0.029, 0.029, 0.0285,
    0.029, 0.028, 0.0175, 0.0175
], COPPER, 0.67, 7,
    bands=[
        COPPER, FOAM, FOAM, FOAM, FOAM, FOAM, FOAM, FOAM,
        COPPER, FOAM, FOAM, FOAM, FOAM, FOAM, FOAM, COPPER
    ],
    tears={
        7: tear_a, 8: tear_a, 9: tear_b, 10: tear_b,
        14: [v * 0.55 for v in tear_a],
        15: [v * 0.55 for v in tear_a]
    })

for y, rad, high, low in (
    (-0.443, 0.0125, 3.412, 2.803),
    (-0.344, 0.0185, 3.350, 2.704)
):
    cylinder((-1.171, y, high), (-1.199, y, high),
             rad + 0.009, STEEL, 0.45, 7)
    cylinder((-1.493, y, low), (-1.546, y, low),
             rad + 0.015, RUBBER, 0.7, 7)

block((-1.592, -0.393, 2.906), (0.188, 0.163, 0.025), BASE, 0.6)

for y, r in ((-0.443, 0.024), (-0.344, 0.033)):
    cylinder((-1.676, y, 2.892), (-1.676, y, 2.922),
             r, STEEL, 0.6, 7)


# ---------------------------------------------------------------------------
# Bulkhead lamp, rounded cage and electrical conduit
# ---------------------------------------------------------------------------

lamp_x, lamp_z = 0.452, 2.888

rounded_panel(lamp_x, 1.189, 1.263, lamp_z,
              0.369, 0.191, 0.065, BASE, 0.85, 0.009, ZINC, 3)

loft([
    round_front(lamp_x, 1.252, lamp_z, 0.312, 0.148, 0.060),
    round_front(lamp_x, 1.284, lamp_z, 0.312, 0.148, 0.060),
    round_front(lamp_x, 1.319, lamp_z, 0.285, 0.134, 0.056),
    round_front(lamp_x, 1.339, lamp_z, 0.249, 0.104, 0.044),
    round_front(lamp_x, 1.344, lamp_z, 0.217, 0.079, 0.035)
], GLASS, 0.85, bands=[RUBBER, GLASS, GLASS, GLASS], smooth=1)

for dx in (-0.103, 0.0, 0.103):
    x = lamp_x + dx
    tube([
        (x, 1.248, lamp_z - 0.077),
        (x, 1.299, lamp_z - 0.080),
        (x, 1.326, lamp_z - 0.073),
        (x, 1.346, lamp_z - 0.054),
        (x, 1.355, lamp_z - 0.027),
        (x, 1.355, lamp_z + 0.027),
        (x, 1.346, lamp_z + 0.054),
        (x, 1.326, lamp_z + 0.073),
        (x, 1.299, lamp_z + 0.080),
        (x, 1.248, lamp_z + 0.077)
    ], 0.0065, STEEL, 0.85, 4, phase=PI / 4)

for dz in (-0.031, 0.031):
    tube([
        (lamp_x - 0.173, 1.258, lamp_z + dz),
        (lamp_x - 0.165, 1.301, lamp_z + dz),
        (lamp_x - 0.150, 1.333, lamp_z + dz),
        (lamp_x - 0.124, 1.352, lamp_z + dz),
        (lamp_x + 0.124, 1.352, lamp_z + dz),
        (lamp_x + 0.150, 1.333, lamp_z + dz),
        (lamp_x + 0.165, 1.301, lamp_z + dz),
        (lamp_x + 0.173, 1.258, lamp_z + dz)
    ], 0.0060, STEEL, 0.85, 4, phase=PI / 4)

for dx in (-0.157, 0.157):
    screw((lamp_x + dx, 1.263, lamp_z), (0, 1, 0),
          BASE, 0.008, 0.85, 1)

conduit = [(0.285, 1.239, 2.889)]

for i in range(5):
    a = PI / 2 + i * PI / 8
    conduit.append((-0.226 + 0.047 * cos(a),
                    1.239, 2.842 + 0.047 * sin(a)))

for i in range(5):
    a = -i * PI / 8
    conduit.append((-0.320 + 0.047 * cos(a),
                    1.239, 2.591 + 0.047 * sin(a)))

conduit.append((-0.487, 1.239, 2.544))
tube(conduit, 0.012, PIPE, 0.85, 7)

rounded_panel(-0.527, 1.194, 1.263, 2.544,
              0.127, 0.137, 0.026, JBOX, 0.85, 0.006, JBOX, 3)

for x in (-0.567, -0.487):
    screw((x, 1.263, 2.544), (0, 1, 0),
          JBOX, 0.007, 0.9, 1)

for x, z, vertical in (
    (0.106, 2.889, False),
    (-0.158, 2.889, False),
    (-0.273, 2.705, True),
    (-0.411, 2.544, False)
):
    size = (0.057, 0.051, 0.020) if vertical else (0.020, 0.051, 0.057)
    block((x, 1.230, z), size, PIPE, 0.85)


# ---------------------------------------------------------------------------
# Hexagonal fasteners, washers and individual corrosion histories
# ---------------------------------------------------------------------------

for x in (-1.312, -0.984, -0.651, -0.320, 0.012,
          0.340, 0.669, 1.000, 1.331):
    for z in (0.845, 2.860):
        screw((x, -1.214, z), (0, -1, 0), WALL, 0.008, 0.85, 4)

for sx in (-1, 1):
    for y in (-1.024, -0.550, -0.076, 0.398, 0.872):
        for z in (0.850, 2.864):
            screw((sx * 1.507, y, z), (sx, 0, 0),
                  WALL, 0.008, 0.85, 4)

for x in (-1.309, -0.966, -0.627, -0.287, 1.245, 1.380):
    screw((x, 1.2075, 2.790), (0, 1, 0), WALL, 0.008, 0.85, 4)


def build_hex(point, normal, radius, detail, phase, washer=False):
    p = V(point)
    n = V(normal).normalized()
    if washer:
        cylinder(p - n * 0.0016, p + n * 0.0024,
                 radius * 1.43, WASHER, detail, 8,
                 phase=phase * 0.53)
        bottom = 0.0017
    else:
        bottom = -0.0024

    loft([
        circle(p + n * bottom, n, radius, 6, phase),
        circle(p + n * 0.0071, n, radius * 0.96, 6, phase)
    ], BOLT, detail, smooth=5)


weather_rng = random.Random(870136)
fasteners.sort(key=lambda item: (item[0], weather_rng.random()))

eligible = [
    i for i, item in enumerate(fasteners)
    if item[1][2] > 0.94
    and item[3] not in (CHROME, UNIT, STEEL, JBOX)
]

run_ids = set(weather_rng.sample(
    eligible, min(len(eligible), max(0, round(len(fasteners) * 0.10) - 2))
))

prepared = []

for i, item in enumerate(fasteners):
    priority, point, normal, substrate, radius, detail, secondary = item
    chance = weather_rng.random()

    if i in run_ids:
        mode = 2
    elif chance < 0.365:
        mode = 0
    elif chance < 0.947 or priority == 0 or substrate == JBOX:
        mode = 1
    else:
        mode = 3

    length = weather_rng.uniform(0.105, 0.553)
    strength = weather_rng.uniform(0.145, 0.385)
    hue = weather_rng.random()
    width = weather_rng.uniform(0.0031, 0.0093)
    drift = weather_rng.uniform(-0.018, 0.021)

    hinge_run = (
        substrate == STEEL and
        ((abs(point[0] - 0.807) < 0.001 and
          abs(point[2] - 1.898) < 0.001) or
         (abs(point[0] - 0.676) < 0.001 and
          abs(point[2] - 2.442) < 0.001))
    )

    if hinge_run:
        mode = 2
        if point[2] < 2.0:
            length, strength, hue = 0.253, 0.68, 0.23
            width, drift = 0.0063, -0.012
        else:
            length, strength, hue = 0.171, 0.56, 0.68
            width, drift = 0.0044, 0.009

    if substrate == CHROME:
        mode = 1 if chance > 0.39 else 0

    phase = rng.uniform(0.0, PI / 3)
    prepared.append((item, mode, length, strength, hue,
                     width, drift, phase, hinge_run))


def physical_priority(i):
    item, mode, length, strength, hue, width, drift, phase, hinge_run = prepared[i]
    priority, point, normal, substrate, radius, detail, secondary = item

    if substrate == CHROME:
        return (0, i)
    if substrate == STEEL and point[0] < 0.98:
        return (1, i)
    if substrate == JBOX:
        return (2, i)
    if substrate == FRAME and priority == 0:
        return (3, i)
    if substrate == STEEL:
        return (4, i)
    if substrate == KICK:
        return (5, i)
    return (6 + priority, i)


candidates = [
    i for i, entry in enumerate(prepared) if entry[1] != 3
]
candidates.sort(key=physical_priority)

physical_ids = set()
washer_ids = set()
available = 7998 - triangles

if available < 0:
    raise RuntimeError("Main geometry exceeds triangle allowance")

# The closest six latch screws receive separate steel washer solids.
# The other washers use the same circular profile in the baked normal.
for i in candidates:
    substrate = prepared[i][0][3]
    if substrate == CHROME and available >= 48:
        physical_ids.add(i)
        washer_ids.add(i)
        available -= 48

for i in candidates:
    if i not in physical_ids and available >= 20:
        physical_ids.add(i)
        available -= 20

if available >= 28:
    for i in candidates:
        if i in physical_ids and i not in washer_ids:
            washer_ids.add(i)
            available -= 28
            if available < 28:
                break

for i, entry in enumerate(prepared):
    item, mode, length, strength, hue, width, drift, phase, hinge_run = entry
    priority, point, normal, substrate, radius, detail, secondary = item
    physical = i in physical_ids
    solid_washer = i in washer_ids

    if physical:
        build_hex(point, normal, radius, detail, phase, solid_washer)

    fixings[substrate].append(
        (point, normal, radius, mode, length, strength, hue,
         width, drift, not physical, phase, solid_washer, False)
    )

    if secondary is not None and mode == 2:
        other_mat, other_point = secondary
        fixings[other_mat].append(
            (other_point, normal, radius * 0.76, 2,
             length * 0.89, strength * 0.82, hue,
             width * 0.86, drift, False, phase, False, True)
        )

    if hinge_run:
        fixings[DOOR].append(
            ((point[0], 1.261, point[2]), normal, radius, 2,
             length, strength * 0.95, hue, width, drift,
             False, phase, False, True)
        )


# ---------------------------------------------------------------------------
# Procedural surface graph helpers
# ---------------------------------------------------------------------------

class Field:
    def __init__(self, graph, socket):
        self.g = graph
        self.socket = socket

    def __add__(self, other):
        return self.g.op('ADD', self, other)

    def __radd__(self, other):
        return self.g.op('ADD', other, self)

    def __sub__(self, other):
        return self.g.op('SUBTRACT', self, other)

    def __rsub__(self, other):
        return self.g.op('SUBTRACT', other, self)

    def __mul__(self, other):
        return self.g.op('MULTIPLY', self, other)

    def __rmul__(self, other):
        return self.g.op('MULTIPLY', other, self)

    def __truediv__(self, other):
        return self.g.op('DIVIDE', self, other)

    def __rtruediv__(self, other):
        return self.g.op('DIVIDE', other, self)

    def __neg__(self):
        return self.g.op('MULTIPLY', self, -1.0)

    def __abs__(self):
        return self.g.op('ABSOLUTE', self)


class Surface:
    def __init__(self, mat):
        self.tree = mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()
        self.serial = 0

        self.output = self.node("ShaderNodeOutputMaterial")
        self.bsdf = self.node("ShaderNodeBsdfPrincipled")
        self.links.new(self.bsdf.outputs["BSDF"],
                       self.output.inputs["Surface"])

        self.coord = self.node("ShaderNodeTexCoord").outputs["Object"]
        self.x, self.y, self.z = self.split(self.coord)

    def node(self, kind):
        n = self.nodes.new(kind)
        n.location = (-5500 + (self.serial % 28) * 190,
                      2200 - (self.serial // 28) * 190)
        self.serial += 1
        return n

    def put(self, socket, value):
        if isinstance(value, Field):
            value = value.socket

        if hasattr(value, "is_output"):
            self.links.new(value, socket)
        else:
            if isinstance(value, tuple) and len(value) == 3:
                if socket.type == 'RGBA':
                    value = (*value, 1.0)
            socket.default_value = value

    def op(self, operation, a, b=None):
        n = self.node("ShaderNodeMath")
        n.operation = operation
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        return Field(self, n.outputs[0])

    def vop(self, operation, a, b=None):
        n = self.node("ShaderNodeVectorMath")
        n.operation = operation
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        if operation in {'LENGTH', 'DISTANCE', 'DOT_PRODUCT'}:
            return Field(self, n.outputs["Value"])
        return n.outputs["Vector"]

    def combine(self, x, y, z):
        n = self.node("ShaderNodeCombineXYZ")
        for i, value in enumerate((x, y, z)):
            self.put(n.inputs[i], value)
        return n.outputs[0]

    def split(self, vector):
        n = self.node("ShaderNodeSeparateXYZ")
        self.put(n.inputs[0], vector)
        return tuple(Field(self, n.outputs[i]) for i in range(3))

    def attr(self, name, vector=False):
        n = self.node("ShaderNodeAttribute")
        n.attribute_type = 'GEOMETRY'
        n.attribute_name = name
        if vector:
            return self.split(n.outputs["Vector"])
        return Field(self, n.outputs["Fac"])

    def maximum(self, a, b):
        return self.op('MAXIMUM', a, b)

    def minimum(self, a, b):
        return self.op('MINIMUM', a, b)

    def allmax(self, values):
        values = list(values)
        if not values:
            return 0.0

        while len(values) > 1:
            values = [
                self.maximum(values[i], values[i + 1])
                if i + 1 < len(values) else values[i]
                for i in range(0, len(values), 2)
            ]
        return values[0]

    def allmin(self, values):
        values = list(values)
        if not values:
            return 100.0

        while len(values) > 1:
            values = [
                self.minimum(values[i], values[i + 1])
                if i + 1 < len(values) else values[i]
                for i in range(0, len(values), 2)
            ]
        return values[0]

    def clamp(self, a):
        n = self.node("ShaderNodeClamp")
        self.put(n.inputs["Value"], a)
        n.inputs["Min"].default_value = 0.0
        n.inputs["Max"].default_value = 1.0
        return Field(self, n.outputs[0])

    def ramp(self, a, low, high):
        n = self.node("ShaderNodeMapRange")
        n.clamp = True
        n.interpolation_type = 'SMOOTHERSTEP'
        self.put(n.inputs["Value"], a)
        self.put(n.inputs["From Min"], low)
        self.put(n.inputs["From Max"], high)
        n.inputs["To Min"].default_value = 0.0
        n.inputs["To Max"].default_value = 1.0
        return Field(self, n.outputs[0])

    def below(self, a, low, high):
        return 1.0 - self.ramp(a, low, high)

    def interval(self, a, low, high, feather):
        return (self.ramp(a, low - feather, low)
                * self.below(a, high, high + feather))

    def noise(self, scale, detail=4.0, rough=0.65,
              vector=None, distortion=0.0):
        n = self.node("ShaderNodeTexNoise")
        n.noise_dimensions = '3D'
        self.put(n.inputs["Vector"], self.coord if vector is None else vector)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = distortion
        return Field(self, n.outputs["Fac"])

    def stretch(self, xyz):
        return self.vop('MULTIPLY', self.coord, xyz)

    def mix(self, fac, a, b):
        n = self.node("ShaderNodeMix")
        n.data_type = 'RGBA'
        n.blend_type = 'MIX'
        n.clamp_factor = True
        self.put(n.inputs[0], fac)
        self.put(n.inputs[6], a)
        self.put(n.inputs[7], b)
        return n.outputs[2]

    def tint(self, color, amount):
        n = self.node("ShaderNodeVectorMath")
        n.operation = 'SCALE'
        self.put(n.inputs[0], color)
        self.put(n.inputs["Scale"], amount)
        return n.outputs["Vector"]

    def ellipse(self, center, radii, inner=0.52, outer=1.0):
        delta = self.vop('SUBTRACT', self.coord, center)
        metric = self.vop('MULTIPLY', delta, tuple(1.0 / r for r in radii))
        return self.below(self.vop('LENGTH', metric), inner, outer)

    def distance(self, point):
        return self.vop('DISTANCE', self.coord, point)

    def finish(self, color, metal, rough, height, strength, distance):
        self.put(self.bsdf.inputs["Base Color"], color)
        self.put(self.bsdf.inputs["Metallic"], self.clamp(metal))
        self.put(self.bsdf.inputs["Roughness"], self.clamp(rough))

        bump = self.node("ShaderNodeBump")
        bump.inputs["Strength"].default_value = strength
        bump.inputs["Distance"].default_value = distance
        self.put(bump.inputs["Height"], height)
        self.links.new(bump.outputs["Normal"], self.bsdf.inputs["Normal"])

        self.bsdf.location = (420, 220)
        self.output.location = (760, 220)


# ---------------------------------------------------------------------------
# Corrosion, lifted enamel and runoff
# ---------------------------------------------------------------------------

def corrosion(s, state, signal, amount=1.0, blister=1.0):
    color, metal, rough, height = state
    fine, micro, middle = s.fine, s.micro, s.middle

    irregular = signal + (fine - 0.5) * 0.0064 + (micro - 0.5) * 0.0033

    oxide = s.ramp(irregular, -0.0015, 0.0013) * amount
    core = s.ramp(irregular, 0.0018, 0.0068) * amount
    edge = s.clamp(oxide - core * 0.94)

    dark = s.mix(middle, (0.041, 0.011, 0.004),
                 (0.139, 0.039, 0.010))
    warm = s.mix(fine, (0.244, 0.062, 0.010),
                 (0.407, 0.129, 0.020))

    core_color = s.mix(s.ramp(fine, 0.35, 0.70), dark,
                       (0.188, 0.053, 0.012))

    color = s.mix(oxide, color, warm)
    color = s.mix(core, color, core_color)

    fringe = s.interval(irregular, -0.012, -0.001, 0.004)
    bubbles = fringe * s.ramp(
        fine + (middle - 0.5) * 0.42, 0.518, 0.676
    ) * amount * blister

    color = s.mix(bubbles * 0.40, color, (0.313, 0.246, 0.136))
    metal = metal * (1.0 - oxide * 0.89)
    rough = rough + oxide * 0.30 + bubbles * 0.09
    height = height - core * 0.44 + edge * 0.22
    height = height + bubbles * 0.70 + oxide * (fine - 0.5) * 0.62

    return color, metal, rough, height


def streak_line(s, lateral, start_z, length, width,
                drift=0.0, offset=0.0, breakup=0.25):
    dz = start_z - s.z
    progress = s.clamp(dz / length)
    lateral = lateral + drift * dz
    lateral = lateral + (s.runs - 0.5) * (0.0020 + offset)
    taper = width * (1.0 - progress * 0.71) + 0.00055
    line = s.below(abs(lateral) / taper, 0.12, 1.23)
    fade = s.ramp(dz, -0.003, 0.008) * s.below(dz, length * 0.37, length)
    return line * fade * (1.0 - breakup + s.runs * breakup * 1.7)


def fixing_weather(s, state, points, kind):
    color, metal, rough, height = state
    rings = []
    holes = []
    heads = []
    head_edges = []
    washers = []
    washer_edges = []
    undercuts = []
    dirt_fields = []
    dark_runs = []
    pale_runs = []

    for data in points:
        p, n, radius, mode, length, intensity, hue, width, drift, baked, phase, solid_washer, run_only = data

        if not run_only:
            d = s.distance(p)
            irregular = d + (s.fine - 0.5) * 0.0021

            if mode == 3:
                holes.append(s.below(irregular, radius * 0.36, radius * 0.82))
            else:
                shadow = s.below(d, radius * 1.32, radius * 1.87)
                undercuts.append(shadow)

                if not solid_washer:
                    washer = s.below(d, radius * 1.33, radius * 1.49)
                    washer_edge = s.interval(
                        d, radius * 1.27, radius * 1.39, radius * 0.12
                    )
                    washers.append(washer)
                    washer_edges.append(washer_edge)

                if baked:
                    u = s.y - p[1] if abs(n[0]) > 0.5 else s.x - p[0]
                    v = s.z - p[2]

                    a = u * cos(phase) + v * sin(phase)
                    b = v * cos(phase) - u * sin(phase)

                    # Three pairs of opposing flats form an exact hexagon.
                    hex_d = s.maximum(
                        abs(b),
                        abs(a) * 0.8660254038 + abs(b) * 0.5
                    )
                    hex_d = s.maximum(hex_d, d - radius * 0.15)
                    head = s.below(hex_d, radius * 0.78, radius * 0.91)
                    edge = s.interval(
                        hex_d, radius * 0.69, radius * 0.81,
                        radius * 0.11
                    )

                    heads.append(head)
                    head_edges.append(edge)

            if mode in (1, 2, 3):
                inner = radius * (0.54 if mode == 3 else 1.24)
                outer = radius * (1.63 + hue * 0.78)

                ring = (s.ramp(irregular, inner * 0.72, inner)
                        * s.below(irregular, inner + 0.0012, outer))
                rings.append(ring * (0.49 + hue * 0.48))

            if kind in {"chrome", "junction", "steel"}:
                grime = s.below(
                    d + (s.middle - 0.5) * 0.008,
                    radius * 1.10, radius * 3.04
                )
                dirt_fields.append(grime * (0.73 + hue * 0.26))

        if mode == 2:
            if abs(n[0]) > 0.5:
                lateral = s.y - p[1]
                depth = abs(s.x - p[0])
            else:
                lateral = s.x - p[0]
                depth = abs(s.y - p[1])

            run = streak_line(
                s, lateral, p[2] - 0.002, length, width,
                drift, offset=hue * 0.0019, breakup=0.25 + hue * 0.36
            )

            run = run * s.below(depth, 0.014, 0.041) * intensity

            if hue < 0.51:
                dark_runs.append(run)
            else:
                pale_runs.append(run)

    if dark_runs:
        brown = s.allmax(dark_runs)
        color = s.mix(brown, color, (0.120, 0.034, 0.008))
        rough = rough + brown * 0.13

    if pale_runs:
        pale = s.allmax(pale_runs)
        color = s.mix(pale, color, (0.302, 0.104, 0.023))
        rough = rough + pale * 0.12

    if dirt_fields:
        grime = s.allmax(dirt_fields)
        grime = grime * (0.58 + s.fine * 0.69)
        color = s.mix(grime * 0.70, color, (0.033, 0.029, 0.020))
        rough = rough + grime * 0.09

    if rings:
        ring = s.allmax(rings)
        color = s.mix(ring, color, (0.137, 0.036, 0.009))
        color = s.mix(ring * s.ramp(s.fine, 0.50, 0.68) * 0.67,
                      color, (0.394, 0.117, 0.018))
        metal = metal * (1.0 - ring * 0.62)
        rough = rough + ring * 0.21
        height = height + ring * 0.28

    if undercuts:
        shadow = s.allmax(undercuts)
        color = s.mix(shadow * 0.44, color, (0.028, 0.032, 0.028))
        height = height - shadow * 0.23

    if washers:
        washer = s.allmax(washers)
        edge = s.allmax(washer_edges)
        washer_color = s.mix(s.fine, (0.124, 0.142, 0.137),
                             (0.314, 0.345, 0.337))
        color = s.mix(washer, color, washer_color)
        color = s.mix(edge * 0.70, color, (0.391, 0.414, 0.392))
        metal = metal * (1.0 - washer) + washer * 0.87
        rough = rough * (1.0 - washer) + washer * 0.48
        height = height + washer * 1.23 + edge * 0.23

    if heads:
        head = s.allmax(heads)
        edge = s.allmax(head_edges)
        bolt_color = s.mix(s.fine, (0.237, 0.262, 0.254),
                           (0.381, 0.408, 0.390))
        color = s.mix(head, color, bolt_color)
        color = s.mix(edge * 0.75, color, (0.493, 0.520, 0.499))
        metal = metal * (1.0 - head) + head * 0.89
        rough = rough * (1.0 - head) + head * 0.41
        height = height + head * 2.46 + edge * 0.19

    if holes:
        hole = s.allmax(holes)
        color = s.mix(hole, color, (0.010, 0.013, 0.012))
        metal = metal * (1.0 - hole)
        rough = rough + hole * 0.18
        height = height - hole * 2.42

    return color, metal, rough, height


# ---------------------------------------------------------------------------
# Forklift impacts on the rib crests
# ---------------------------------------------------------------------------

def impact_weather(s, state, kind):
    color, metal, rough, height = state
    x, y, z = s.x, s.y, s.z

    if kind == "wall":
        u, across, response = s.attr("sheet_field", True)
        crest = s.attr("rib_crest")
    else:
        u = x + s.op('SIGN', x) * s.maximum(1.22 - y, 0.0)
        across = 0.0
        response = s.middle
        crest = s.ramp(y, 1.112, 1.167)

    strikes = [
        (-2.476, -0.301, 1.029, 0.0084, 1.00, 0.90),
        (-1.904, -0.637, 1.047, 0.0036, 0.72, 0.27),
        (-1.363, -0.223, 1.228, 0.0058, 0.92, 0.61),
        (-0.935, -0.298, 0.883, 0.0047, 0.75, 0.42),
        (1.067, 2.501, 1.147, 0.0078, 0.98, 0.18),
        (1.248, 2.074, 0.936, 0.0043, 0.82, 0.78)
    ]

    outside_fields = []
    core_fields = []
    dent_fields = []
    old_fields = []

    for i, (start, end, level, width, weight, oxidation) in enumerate(strikes):
        footprint = s.interval(u, start, end, 0.022 + 0.006 * (i % 3))
        distance = abs(z - level)

        if kind == "wall":
            variation = s.op('FRACT', response * (1.17 + i * 0.283)
                             + 0.187 * i)
            span = 0.34 + variation * 1.08
            bias = (response - 0.5) * 0.94
            hit = s.below(abs(across - bias), span * 0.68, span + 0.17)
            hit = hit * (0.53 + variation * 0.47)
            thickness = width * (0.49 + variation * 1.06)
        else:
            hit = 1.0
            thickness = width

        edge = distance + (s.fine - 0.5) * 0.0030
        edge = edge + (s.micro - 0.5) * 0.0015
        field = footprint * hit * crest

        outside = s.below(edge / thickness, 0.62, 1.40) * field * weight
        inside = s.below(edge / thickness, 0.12, 0.77) * field * weight

        outside_fields.append(outside)
        core_fields.append(inside)

        aging = s.ramp(s.middle + (s.fine - 0.5) * 0.49,
                       0.565 - oxidation * 0.23, 0.757 - oxidation * 0.24)
        old_fields.append(outside * aging)

        if width > 0.0045:
            dent_fields.append(
                s.below(distance, width, width * 3.4) * field
            )

    wear = s.allmax(outside_fields)
    raw = s.allmax(core_fields)
    rust = s.allmax(old_fields)
    dent = s.allmax(dent_fields)

    torn_lip = s.clamp(wear - raw * 0.92)
    exposed = s.mix(s.fine, (0.292, 0.326, 0.317),
                    (0.702, 0.728, 0.692))

    color = s.mix(wear, color, (0.092, 0.108, 0.101))
    color = s.mix(raw, color, exposed)
    color = s.mix(rust * 0.94, color,
                  s.mix(s.fine, (0.071, 0.021, 0.006),
                        (0.308, 0.085, 0.013)))

    metal = metal + wear * 0.80 - rust * 0.69
    rough = rough - raw * 0.27 + rust * 0.35
    height = height - dent * 1.23 - raw * 0.92 + torn_lip * 0.34

    return color, metal, rough, height


# ---------------------------------------------------------------------------
# Panel history, sharp sheet overlaps and bottom-edge corrosion
# ---------------------------------------------------------------------------

def wall_sign_space(s):
    # These masks only suppress heavy deposits on naturally flat sheet pans.
    # They never introduce a separate color or a rectangular repaint.
    x, y, z = s.x, s.y, s.z
    space = s.maximum(
        s.interval(x, -0.393, -0.184, 0.009),
        s.interval(x, -1.362, -1.260, 0.007)
    )
    return (space * s.ramp(y, 1.16, 1.20)
            * s.interval(z, 2.015, 2.477, 0.032))


def sheet_weather(s, state):
    color, metal, rough, height = state
    x, y, z = s.x, s.y, s.z
    u, across, response = s.attr("sheet_field", True)

    rear = s.ramp(u, 4.00, 4.03)
    side = s.ramp(abs(u), 1.49, 1.57) * (1.0 - rear)
    front = 1.0 - s.maximum(side, rear)

    front_p = (u + 1.479) / 0.493
    side_p = (abs(u) - 1.575) / 0.474
    rear_p = (u - 4.041) / 0.493

    p = front_p * front + side_p * side + rear_p * rear
    sheet_no = s.op('FLOOR', p)
    fraction = s.op('FRACT', p)
    seam_distance = s.minimum(fraction, 1.0 - fraction) * 0.487

    seed = sheet_no + side * 13.0 + rear * 27.0
    seed = seed + s.below(u, -1.58, -1.50) * 8.0

    sheet_value = s.op('FRACT', s.op('SINE', seed * 16.713 + 7.038) * 157.31)
    yellowed = s.ramp(sheet_value, 0.35, 0.91)

    aged_paint = s.mix(yellowed, (0.657, 0.689, 0.666),
                       (0.661, 0.624, 0.463))

    color = s.mix(0.57, color, aged_paint)
    color = s.tint(color, 0.918 + sheet_value * 0.143)
    rough = rough + (sheet_value - 0.5) * 0.125

    replacement = s.interval(u, -3.471, -2.997, 0.0011)
    zinc_bloom = s.noise(36.0, 3.6, 0.72)
    zinc_color = s.mix(zinc_bloom, (0.206, 0.241, 0.241),
                       (0.405, 0.456, 0.448))
    zinc_color = s.tint(zinc_color, 0.91 + s.middle * 0.16)

    color = s.mix(replacement, color, zinc_color)
    metal = metal * (1.0 - replacement) + replacement * 0.74
    rough = rough * (1.0 - replacement) + replacement * 0.53

    clear = wall_sign_space(s)

    seam = s.below(seam_distance, 0.00075, 0.0038)
    seam_lip = s.interval(seam_distance, 0.0029, 0.0054, 0.0011)

    color = s.mix(seam * 0.76, color, (0.074, 0.088, 0.077))
    color = s.mix(seam_lip * 0.32, color, (0.712, 0.729, 0.696))
    height = height - seam * 0.91 + seam_lip * 0.24

    geometry = s.node("ShaderNodeNewGeometry")
    nx, ny, nz = s.split(geometry.outputs["Normal"])
    shoulder = s.ramp(s.minimum(abs(nx), abs(ny)), 0.13, 0.52)
    trapped = shoulder * (0.32 + s.streak * 0.65)

    color = s.mix(trapped * 0.23, color, (0.162, 0.195, 0.175))
    rough = rough + trapped * 0.065

    slow = s.noise(
        1.0, 3.8, 0.66,
        s.combine(u * 1.73 + 14.32, z * 0.72, 6.43), 0.16
    )
    column = s.noise(
        1.0, 4.7, 0.71,
        s.combine(u * 7.37, z * 1.05, 3.87), 0.17
    )
    coarse = s.noise(
        1.0, 4.1, 0.69,
        s.combine(u * 23.2, z * 9.4, 7.41), 0.24
    )
    flake = s.noise(
        1.0, 3.7, 0.72,
        s.combine(u * 52.4, z * 38.6, 2.98), 0.27
    )

    moisture = s.ramp(slow + (s.macro - 0.5) * 0.26, 0.316, 0.674)

    attack = s.ramp(
        column + (s.middle - 0.5) * 0.55
        + (slow - 0.5) * 0.72, 0.344, 0.722
    )

    bite_height = 0.019 + attack * (0.061 + moisture * 0.069)
    bite_height = bite_height * (0.81 + coarse * 0.38)
    bite_height = bite_height * (1.0 - replacement * 0.71)

    continuity = s.ramp(
        coarse + (flake - 0.5) * 0.55
        + (slow - 0.5) * 0.58, 0.296, 0.501
    )

    bottom = 0.770 + bite_height - z
    bottom = bottom + (coarse - 0.5) * 0.032
    bottom = bottom + (flake - 0.5) * 0.017
    bottom = bottom - (1.0 - continuity) * 0.093

    cut_line = 0.779 + (s.fine - 0.5) * 0.014 - z
    cut_line = cut_line - (1.0 - s.ramp(
        coarse + (slow - 0.5) * 0.53, 0.31, 0.57
    )) * 0.023

    bottom = s.maximum(bottom, cut_line)

    overlap_noise = s.noise(
        1.0, 4.1, 0.69,
        s.combine(u * 5.1, z * 5.7, 1.29)
    )
    lap_history = s.noise(
        1.0, 2.6, 0.62,
        s.combine(seed * 4.7, z * 1.23, 9.27)
    )

    overlap_gate = s.ramp(
        overlap_noise + (s.fine - 0.5) * 0.31
        + (lap_history - 0.5) * 0.66
        + s.below(z, 0.84, 1.45) * 0.14,
        0.559, 0.686
    )

    overlap = 0.0028 + s.fine * 0.0081 - seam_distance
    overlap = overlap - (1.0 - overlap_gate) * 0.037
    overlap = overlap - clear * 0.10 - replacement * 0.009

    color, metal, rough, height = corrosion(
        s, (color, metal, rough, height),
        s.maximum(bottom, overlap), 0.94, 1.0
    )

    lap_run = s.below(seam_distance, 0.0012, 0.0105)
    lap_run = lap_run * s.ramp(
        s.streak + (s.middle - 0.5) * 0.31
        + (lap_history - 0.5) * 0.48, 0.49, 0.71
    )

    lap_run = lap_run * (1.0 - clear) * (1.0 - replacement * 0.69)
    color = s.mix(lap_run * 0.21, color, (0.189, 0.081, 0.029))

    under = 3.011 + y * 0.046 - z
    chalk = s.noise(
        1.0, 4.5, 0.67, s.stretch((18.2, 18.7, 0.94)), 0.12
    )

    chalk_depth = 0.23 + s.macro * 1.14 + (s.streak - 0.5) * 0.70
    chalk_mask = s.ramp(chalk_depth - under, -0.28, 0.23)
    chalk_mask = chalk_mask * s.ramp(under, 0.012, 0.11)
    chalk_mask = chalk_mask * s.ramp(chalk + s.runs * 0.25, 0.51, 0.76)
    chalk_mask = chalk_mask * (1.0 - clear * 0.42)

    color = s.mix(chalk_mask * 0.31, color, (0.810, 0.825, 0.765))
    rough = rough + chalk_mask * 0.105

    joint_runs = []

    for px, py, start_z, length, width, drift, opacity in (
        (-1.421, -1.214, 2.961, 0.62, 0.013, 0.008, 0.36),
        (-0.664, -1.214, 2.957, 0.93, 0.008, -0.006, 0.27),
        (0.121, -1.214, 2.954, 0.44, 0.006, 0.012, 0.22),
        (0.865, -1.214, 2.960, 0.75, 0.016, -0.011, 0.33),
        (1.286, -1.214, 2.963, 1.02, 0.011, 0.005, 0.30),
        (-1.274, 1.208, 3.049, 0.58, 0.009, 0.016, 0.27),
        (-0.932, 1.208, 3.056, 0.49, 0.007, -0.009, 0.24),
        (1.368, 1.208, 3.054, 0.72, 0.012, -0.010, 0.29)
    ):
        mask = streak_line(s, x - px, start_z, length, width,
                           drift, 0.0013, 0.57)
        mask = mask * s.below(abs(y - py), 0.032, 0.065)
        joint_runs.append(mask * opacity)

    runoff = s.allmax(joint_runs) * (1.0 - clear)
    color = s.mix(runoff, color, (0.245, 0.086, 0.021))

    return color, metal, rough, height


# ---------------------------------------------------------------------------
# Ground splash, shaded algae and roof-edge runoff
# ---------------------------------------------------------------------------

def lower_weather(s, state, kind):
    color, metal, rough, height = state
    x, y, z = s.x, s.y, s.z

    shaded = s.maximum(
        s.below(y, -1.19, -0.38),
        s.below(x, -1.47, -0.23)
    )

    damp_level = (0.907 + (s.macro - 0.5) * 0.72
                  + (s.streak - 0.5) * 0.26 + shaded * 0.143)

    damp = s.ramp(damp_level - z, -0.175, 0.139)

    colony = s.noise(
        1.0, 4.6, 0.70, s.stretch((12.3, 11.6, 8.1)), 0.23
    )

    growth_mask = s.ramp(
        s.middle + s.fine * 0.28 + (colony - 0.5) * 0.53,
        0.444, 0.724
    )

    growth = damp * (0.09 + shaded * 0.91) * growth_mask

    if kind in {"door", "kick", "sill", "frame"}:
        growth = growth * 0.32

    color = s.mix(damp * 0.21, color, (0.144, 0.155, 0.115))

    biological = s.mix(s.fine, (0.027, 0.057, 0.024),
                       (0.119, 0.156, 0.060))
    color = s.mix(growth * 0.88, color, biological)
    rough = rough + growth * 0.19
    height = height + growth * 0.34

    splash_level = 1.045 + (s.middle - 0.5) * 0.146
    splash = s.below(z - splash_level, -0.212, 0.073)

    scatter = s.noise(91.0, 3.1, 0.69)
    spatter = s.ramp(
        scatter + (s.fine - 0.5) * 0.48 + (s.middle - 0.5) * 0.37,
        0.522, 0.694
    )

    dirt = splash * (0.115 + spatter * 0.47)
    dirt = dirt * (0.69 + s.streak * 0.42)

    color = s.mix(dirt, color, (0.106, 0.105, 0.066))
    rough = rough + dirt * 0.12
    height = height + dirt * 0.21

    return color, metal, rough, height


def roof_runoff(s, state, kind):
    color, metal, rough, height = state
    under = 3.015 + s.y * 0.046 - s.z
    broad = s.noise(1.0, 3.8, 0.65, s.stretch((4.2, 4.8, 0.76)), 0.22)

    run_length = 0.067 + s.streak * 0.54 + (broad - 0.46) * 0.97
    runs = s.ramp(run_length - under, -0.070, 0.116)
    runs = runs * s.ramp(under, -0.09, 0.024)
    runs = runs * s.ramp(s.streak + s.runs * 0.47, 0.579, 0.927)

    soot = s.below(under, 0.012, 0.171) * s.ramp(under, -0.085, 0.022)
    soot = soot * (0.45 + broad * 0.78)

    color = s.mix(soot * 0.40, color, (0.068, 0.082, 0.077))
    color = s.mix(runs * 0.43, color, (0.094, 0.112, 0.098))
    rough = rough - runs * 0.085

    return color, metal, rough, height


# ---------------------------------------------------------------------------
# Dirt caught behind the electrical fittings
# ---------------------------------------------------------------------------

def electrical_shadow(s, state):
    color, metal, rough, height = state
    x, y, z = s.x, s.y, s.z
    face_mask = s.ramp(y, 1.17, 1.202)

    def segment_distance(x0, z0, x1, z1):
        dx, dz = x1 - x0, z1 - z0
        t = s.clamp(((x - x0) * dx + (z - z0) * dz) /
                    (dx * dx + dz * dz))
        return s.vop('LENGTH', s.combine(
            x - x0 - t * dx, z - z0 - t * dz, 0.0
        ))

    distances = [
        segment_distance(0.282, 2.881, -0.226, 2.881),
        segment_distance(-0.226, 2.881, -0.260, 2.867),
        segment_distance(-0.260, 2.867, -0.280, 2.839),
        segment_distance(-0.280, 2.839, -0.280, 2.582),
        segment_distance(-0.280, 2.582, -0.292, 2.551),
        segment_distance(-0.292, 2.551, -0.320, 2.535),
        segment_distance(-0.320, 2.535, -0.485, 2.535)
    ]
    conduit_d = s.allmin(distances)

    bx = s.maximum(abs(x + 0.534) - 0.043, 0.0)
    bz = s.maximum(abs(z - 2.534) - 0.047, 0.0)
    box_d = s.vop('LENGTH', s.combine(bx, bz, 0.0)) - 0.019

    lint = s.noise(
        1.0, 4.3, 0.73, s.stretch((62.0, 31.0, 47.0)), 0.28
    )
    filament = s.noise(
        1.0, 3.2, 0.65, s.stretch((173.0, 125.0, 141.0)), 0.42
    )

    variation = (lint - 0.5) * 0.020 + (s.middle - 0.5) * 0.019
    wire_halo = s.below(conduit_d + variation, 0.008, 0.057)
    box_halo = s.below(box_d + variation, 0.002, 0.078)
    core = s.maximum(
        s.below(conduit_d, 0.006, 0.026),
        s.below(box_d, -0.001, 0.024)
    )

    trapped = s.maximum(wire_halo * 0.72, box_halo)
    trapped = trapped * (0.48 + lint * 0.76) * face_mask
    dark = core * face_mask * (0.68 + s.fine * 0.48)

    color = s.mix(trapped * 0.44, color, (0.173, 0.183, 0.168))
    color = s.mix(dark * 0.39, color, (0.078, 0.086, 0.080))

    cobweb = s.ramp(filament + (lint - 0.5) * 0.38, 0.59, 0.70)
    cobweb = cobweb * trapped

    color = s.mix(cobweb * 0.38, color, (0.342, 0.353, 0.327))
    rough = rough + trapped * 0.095 + cobweb * 0.08
    height = height + cobweb * 0.16

    return color, metal, rough, height


# ---------------------------------------------------------------------------
# Short curved boot and rubber transfer marks
# ---------------------------------------------------------------------------

BOOT_STROKES = [
    (0.107, 0.866, 0.069, 0.0084, -0.35, 0.0090, 0.61),
    (0.121, 0.880, 0.050, 0.0041, -0.30, 0.0056, 0.37),
    (0.201, 0.946, 0.101, 0.0102, 0.19, -0.0160, 0.76),
    (0.213, 0.960, 0.086, 0.0043, 0.20, -0.0120, 0.46),
    (0.276, 0.816, 0.058, 0.0064, -0.18, 0.0100, 0.53),
    (0.337, 1.029, 0.082, 0.0096, -0.48, 0.0150, 0.70),
    (0.346, 1.043, 0.066, 0.0048, -0.44, 0.0120, 0.45),
    (0.422, 0.900, 0.111, 0.0110, 0.10, 0.0180, 0.68),
    (0.426, 0.916, 0.072, 0.0050, 0.13, 0.0110, 0.45),
    (0.489, 1.073, 0.071, 0.0051, 0.29, -0.0090, 0.48),
    (0.562, 0.974, 0.052, 0.0080, -0.62, -0.0070, 0.48),
    (0.655, 0.872, 0.071, 0.0068, 0.41, 0.0100, 0.56),
    (0.751, 1.027, 0.084, 0.0075, -0.14, 0.0130, 0.57),
    (0.771, 1.039, 0.046, 0.0037, -0.20, 0.0060, 0.32),
    (0.865, 0.902, 0.044, 0.0052, 0.51, -0.0060, 0.34),
    (0.047, 1.156, 0.042, 0.0054, 0.53, -0.0070, 0.47),
    (0.134, 1.184, 0.067, 0.0080, -0.23, 0.0130, 0.74),
    (0.145, 1.196, 0.050, 0.0040, -0.23, 0.0090, 0.43),
    (0.254, 1.139, 0.097, 0.0069, 0.18, -0.0120, 0.65),
    (0.266, 1.151, 0.065, 0.0036, 0.19, -0.0090, 0.50),
    (0.350, 1.205, 0.058, 0.0061, -0.42, 0.0090, 0.52),
    (0.437, 1.166, 0.075, 0.0092, -0.09, 0.0140, 0.64),
    (0.444, 1.182, 0.045, 0.0038, -0.07, 0.0065, 0.38),
    (0.579, 1.139, 0.047, 0.0048, 0.39, -0.0070, 0.44),
    (0.703, 1.161, 0.063, 0.0063, -0.35, 0.0100, 0.52),
    (0.812, 1.132, 0.051, 0.0041, 0.26, -0.0055, 0.32)
]


def boot_weather(s, state, kind):
    color, metal, rough, height = state
    x, y, z = s.x, s.y, s.z

    strokes = []
    rubbed = []

    rubber_grain = s.noise(
        1.0, 3.0, 0.65, s.stretch((91.0, 62.0, 168.0)), 0.21
    )
    abrasion = s.noise(
        1.0, 3.7, 0.69, s.stretch((36.0, 46.0, 79.0)), 0.27
    )

    for px, pz, half, width, angle, curvature, opacity in BOOT_STROKES:
        if kind == "door" and pz < 1.095:
            continue
        if kind == "kick" and pz > 1.115:
            continue

        dx, dz = x - px, z - pz
        along = (dx * cos(angle) + dz * sin(angle)) / half
        across = dz * cos(angle) - dx * sin(angle)
        bend = curvature * (along * along - 0.38)
        across = across - bend

        taper = s.below(abs(along), 0.48, 1.09)
        taper = taper * (0.83 + 0.17 * s.clamp(along + 0.5))

        radius = width * (0.29 + taper * 0.79)
        distance = abs(across + (rubber_grain - 0.5) * width * 0.50)
        ink = s.below(distance / radius, 0.22, 1.19)
        ink = ink * taper * opacity

        strokes.append(ink)
        rubbed.append(
            s.below(distance / radius, 0.50, 2.85) * taper * opacity
        )

    ink = s.allmax(strokes)
    rub = s.allmax(rubbed)
    coverage = s.interval(z, 0.795, 1.238, 0.012)

    breakup = s.ramp(
        rubber_grain + (abrasion - 0.5) * 0.56,
        0.245, 0.558
    )

    ink = ink * coverage * (0.31 + breakup * 0.69)
    rub = rub * coverage * (0.48 + abrasion * 0.79)

    traffic = s.ellipse((0.339, 1.263, 1.059),
                        (0.606, 0.066, 0.278), 0.18, 1.13)
    traffic = traffic * coverage
    traffic = traffic * s.ramp(
        abrasion + (s.middle - 0.5) * 0.49,
        0.355, 0.667
    )

    transfer = s.mix(rubber_grain, (0.016, 0.020, 0.018),
                     (0.082, 0.076, 0.054))

    color = s.mix(traffic * 0.18, color, (0.184, 0.169, 0.121))
    color = s.mix(rub * 0.32, color, (0.116, 0.108, 0.078))
    color = s.mix(ink * 0.91, color, transfer)

    metal = metal * (1.0 - ink * 0.91)
    rough = rough + ink * 0.19 - rub * 0.048
    height = height + ink * 0.12 - rub * 0.10

    return color, metal, rough, height


# ---------------------------------------------------------------------------
# Door enamel, greasy hand wear and two shallow impact dents
# ---------------------------------------------------------------------------

def door_weather(s, state):
    color, metal, rough, height = state
    x, y, z = s.x, s.y, s.z
    front = s.ramp(y, 1.245, 1.259)

    clear = s.interval(x, 0.161, 0.605, 0.055)
    clear = clear * s.interval(z, 2.083, 2.544, 0.055)

    age = s.noise(
        1.0, 4.2, 0.66, s.stretch((2.83, 3.5, 2.04)), 0.12
    )
    grain = s.noise(121.0, 3.4, 0.70)
    enamel = s.noise(385.0, 2.4, 0.68)

    yellowing = s.ramp(
        age + (s.macro - 0.5) * 0.43 + (s.streak - 0.5) * 0.18,
        0.282, 0.717
    )

    chalk = s.noise(
        1.0, 4.9, 0.69, s.stretch((13.8, 15.3, 3.7)), 0.16
    )
    chalk = s.ramp(chalk + (grain - 0.5) * 0.37,
                   0.434, 0.685)

    ivory = s.mix(yellowing, (0.710, 0.728, 0.690),
                  (0.653, 0.620, 0.462))
    color = s.mix(0.71, color, ivory)
    color = s.mix(chalk * 0.22, color, (0.779, 0.791, 0.731))
    color = s.tint(color, 0.958 + grain * 0.051 + enamel * 0.033)

    rough = 0.321 + yellowing * 0.061 + chalk * 0.185
    rough = rough + (grain - 0.5) * 0.11
    height = grain * 0.25 + enamel * 0.21 + s.fine * 0.18

    # Fine rain tracks start at the upper return of the door skin.
    rain = s.noise(
        1.0, 3.7, 0.66, s.stretch((113.0, 103.0, 1.62)), 0.055
    )
    rain_wide = s.noise(
        1.0, 4.0, 0.64, s.stretch((25.3, 29.2, 1.06)), 0.095
    )
    rain_fine = s.noise(
        1.0, 2.6, 0.61, s.stretch((227.0, 189.0, 3.31)), 0.07
    )

    depth = 2.631 - z
    length_field = 0.195 + rain_wide * 1.48 + (s.macro - 0.5) * 0.66
    wash = s.ramp(length_field - depth, -0.12, 0.24)
    wash = wash * s.ramp(depth, -0.007, 0.016)
    wash = wash * s.ramp(rain + (rain_fine - 0.5) * 0.25, 0.490, 0.657)

    wash = wash * front * (1.0 - clear * 0.88)

    color = s.mix(wash * 0.20, color, (0.244, 0.242, 0.178))
    rough = rough - wash * 0.065

    water_runs = []

    for px, length, width, drift, opacity in (
        (-0.049, 0.937, 0.0042, 0.0037, 0.41),
        (-0.016, 0.612, 0.0023, -0.0064, 0.27),
        (0.037, 0.470, 0.0032, 0.0050, 0.24),
        (0.121, 1.034, 0.0026, -0.0021, 0.25),
        (0.184, 0.304, 0.0019, 0.0062, 0.20),
        (0.327, 0.482, 0.0032, -0.0030, 0.19),
        (0.542, 0.593, 0.0020, 0.0032, 0.17),
        (0.650, 0.763, 0.0026, -0.0044, 0.31),
        (0.706, 0.521, 0.0035, 0.0053, 0.24),
        (0.783, 0.901, 0.0020, -0.0028, 0.33),
        (0.855, 0.745, 0.0041, 0.0042, 0.30),
        (0.884, 0.321, 0.0026, -0.0048, 0.26),
        (0.936, 1.158, 0.0038, 0.0019, 0.38)
    ):
        water_runs.append(
            streak_line(s, x - px, 2.636, length,
                        width, drift, 0.0006, 0.39) * opacity
        )

    runoff = s.allmax(water_runs) * front * (1.0 - clear * 0.94)
    color = s.mix(runoff, color, (0.163, 0.156, 0.113))
    rough = rough - runoff * 0.095
    height = height + runoff * 0.055

    # The hand-contact area follows the casting and the lever's travel.
    along = (x - 0.134) * 0.940 - (z - 1.637) * 0.341
    across = (x - 0.134) * 0.341 + (z - 1.637) * 0.940

    smear_noise = s.noise(
        1.0, 3.7, 0.64,
        s.combine(along * 9.4, across * 25.8, y * 11.3), 0.19
    )
    dragged = s.noise(
        1.0, 3.2, 0.61,
        s.combine(along * 4.2, across * 72.1, y * 8.4), 0.15
    )

    hand_field = s.combine(
        (along + (s.middle - 0.5) * 0.027) / 0.190,
        (across + (smear_noise - 0.5) * 0.048) / 0.132,
        (y - 1.261) / 0.058
    )

    smear = s.below(s.vop('LENGTH', hand_field), 0.24, 1.15)
    smear = smear * (0.44 + smear_noise * 0.79)
    smear = smear * (0.72 + dragged * 0.49)

    free_dist = abs(x + 0.069)
    edge_contact = s.below(free_dist, 0.006, 0.078)
    edge_contact = edge_contact * s.interval(z, 1.468, 1.842, 0.105)
    edge_contact = edge_contact * (0.44 + s.streak * 0.72)

    plate = s.ellipse((0.048, 1.261, 1.668),
                      (0.137, 0.043, 0.180), 0.39, 1.09)

    grease = s.maximum(smear, s.maximum(edge_contact, plate * 0.87))
    grease = grease * front

    dirt_color = s.mix(smear_noise, (0.042, 0.041, 0.026),
                       (0.152, 0.137, 0.089))

    color = s.mix(grease * 0.65, color, dirt_color)
    rough = rough - grease * 0.146
    height = height + grease * (dragged - 0.5) * 0.19

    fingers = []

    for ax, az, length, width, slope, curvature, opacity in (
        (0.143, 1.548, 0.122, 0.0090, -0.42, 0.012, 0.36),
        (0.158, 1.569, 0.152, 0.0079, -0.39, 0.009, 0.39),
        (0.184, 1.594, 0.137, 0.0097, -0.34, 0.012, 0.31),
        (0.203, 1.614, 0.094, 0.0063, -0.29, 0.006, 0.27),
        (0.006, 1.753, 0.069, 0.0100, 0.42, -0.008, 0.28)
    ):
        dx = x - ax
        t = s.clamp(dx / length)
        dz = z - az - dx * slope - curvature * t * (1.0 - t) * 4.0
        dz = dz + (smear_noise - 0.5) * 0.009

        w = width * (1.0 - t * 0.42)
        stroke = s.below(abs(dz) / w, 0.28, 1.49)
        stroke = stroke * s.interval(dx, 0.007, length * 0.83, 0.022)
        fingers.append(stroke * opacity)

    finger_wear = s.allmax(fingers) * front
    color = s.mix(finger_wear, color, (0.059, 0.053, 0.033))
    rough = rough - finger_wear * 0.086

    # The free edge is polished through the enamel to grey-ochre primer.
    rub_noise = s.noise(
        1.0, 4.0, 0.69, s.stretch((68.0, 71.0, 24.0)), 0.18
    )
    rub_zone = s.interval(z, 1.489, 1.817, 0.073)
    rub_width = 0.008 + rub_noise * 0.024 + (s.middle - 0.5) * 0.015

    primer = s.below(
        free_dist + (grain - 0.5) * 0.005,
        rub_width * 0.39, rub_width
    )
    primer = primer * rub_zone * s.ramp(
        rub_noise + (grain - 0.5) * 0.28, 0.273, 0.504
    )

    polished = primer * s.ramp(
        grain + (s.fine - 0.5) * 0.42, 0.503, 0.657
    )
    primer_color = s.mix(grain, (0.229, 0.211, 0.151),
                         (0.402, 0.375, 0.266))
    color = s.mix(primer, color, primer_color)
    color = s.mix(polished * 0.78, color, (0.293, 0.311, 0.288))
    metal = metal + polished * 0.72
    rough = rough + primer * 0.11 - polished * 0.14
    height = height - primer * 0.55

    # Two broad shallow dished impacts. Their rims are part of the normal.
    dents = [
        (0.356, 1.280, 0.146, 0.074, -0.137, 6.10, 0.73),
        (0.749, 1.561, 0.084, 0.048, 0.397, 3.70, 0.51)
    ]

    for px, pz, rx, rz, angle, depth_value, rim_value in dents:
        dx, dz = x - px, z - pz
        u = (dx * cos(angle) + dz * sin(angle)) / rx
        v = (dz * cos(angle) - dx * sin(angle)) / rz
        d = s.vop('LENGTH', s.combine(u, v, 0.0))
        d = d + (s.middle - 0.5) * 0.092

        basin = s.below(d, 0.035, 1.095) * front
        rim = s.interval(d, 0.81, 0.985, 0.211) * front

        height = height - basin * depth_value + rim * rim_value
        color = s.tint(color, 1.0 - basin * 0.026 + rim * 0.014)
        rough = rough + basin * 0.031

    # Rust bubbles concentrate on the free edge and above the kick plate.
    blister_noise = s.noise(
        1.0, 4.5, 0.73, s.stretch((64.1, 73.5, 54.0)), 0.24
    )
    blister_cluster = s.noise(
        1.0, 4.4, 0.71, s.stretch((16.4, 20.7, 9.8)), 0.21
    )

    edge_gate = s.ramp(
        blister_cluster + (blister_noise - 0.5) * 0.37,
        0.392, 0.655
    )
    edge_gate = edge_gate * (1.0 - rub_zone * 0.76)

    free_signal = 0.0030 + edge_gate * 0.020 - free_dist
    free_signal = free_signal + (blister_noise - 0.5) * 0.014
    free_signal = free_signal - (1.0 - edge_gate) * 0.018

    low = s.below(z, 1.105, 1.151)
    kick_seam = abs(z - 1.112)
    seam_damage = s.ramp(
        blister_cluster + (s.streak - 0.5) * 0.52,
        0.361, 0.657
    )

    low_signal = 0.002 + seam_damage * 0.021 - kick_seam
    low_signal = low_signal + (blister_noise - 0.5) * 0.014
    low_signal = low_signal - (1.0 - low) * 0.065
    low_signal = low_signal - (1.0 - seam_damage) * 0.027

    side_dist = s.minimum(abs(x + 0.067), abs(x - 0.968))
    wet_side = 0.007 + blister_cluster * 0.039 - side_dist
    wet_side = wet_side - (1.0 - low) * 0.10
    wet_side = wet_side - (1.0 - edge_gate) * 0.043

    patches = [
        (-0.056, 2.048, 0.012, 0.025),
        (-0.058, 1.928, 0.016, 0.031),
        (-0.055, 1.384, 0.018, 0.028),
        (-0.047, 1.246, 0.018, 0.015),
        (0.054, 1.119, 0.032, 0.016),
        (0.236, 1.124, 0.022, 0.012),
        (0.621, 1.118, 0.042, 0.013),
        (0.882, 1.125, 0.022, 0.014),
        (0.963, 0.942, 0.012, 0.036),
        (0.954, 1.085, 0.019, 0.026)
    ]

    patch_signals = []

    for px, pz, rx, rz in patches:
        d = s.vop('LENGTH', s.combine(
            (x - px) / rx, (z - pz) / rz, 0.0
        ))
        d = d + (blister_noise - 0.5) * 0.86
        d = d + (s.micro - 0.5) * 0.29
        patch_signals.append((0.88 - d) * min(rx, rz))

    signal = s.allmax(
        [free_signal, low_signal, wet_side] + patch_signals
    )

    color, metal, rough, height = corrosion(
        s, (color, metal, rough, height),
        signal, 0.96, 1.0
    )

    lifting = s.interval(signal, -0.016, -0.001, 0.004)
    lifting = lifting * s.ramp(
        blister_noise + (s.micro - 0.5) * 0.28,
        0.496, 0.641
    )
    height = height + lifting * 0.92
    color = s.mix(lifting * 0.23, color, (0.510, 0.446, 0.301))

    # Two narrow rivulets below separate breaks in the free-edge enamel.
    rust_a = streak_line(
        s, x + 0.051, 2.041, 0.293, 0.0037,
        -0.0063, 0.0009, 0.38
    ) * front
    rust_b = streak_line(
        s, x + 0.047, 1.378, 0.218, 0.0025,
        0.0104, 0.0012, 0.43
    ) * front

    color = s.mix(rust_a * 0.60, color, (0.211, 0.072, 0.015))
    color = s.mix(rust_b * 0.69, color, (0.139, 0.036, 0.007))
    rough = rough + rust_a * 0.086 + rust_b * 0.09

    perimeter = s.maximum(
        s.ramp(abs(x - 0.450), 0.503, 0.521),
        s.ramp(abs(z - 1.670), 0.944, 0.960)
    )
    grime = perimeter * s.ramp(
        s.streak + s.runs * 0.27, 0.399, 0.745
    )
    color = s.mix(grime * 0.28, color, (0.092, 0.106, 0.081))

    return boot_weather(s, (color, metal, rough, height), "door")


# ---------------------------------------------------------------------------
# Fine crossing abrasion and corroded kick plate edges
# ---------------------------------------------------------------------------

def kick_weather(s, state):
    color, metal, rough, height = state
    x, y, z = s.x, s.y, s.z
    scratch_fields = []
    bright_fields = []

    for index, (angle, long_scale, thin_scale, threshold) in enumerate((
        (0.019, 5.5, 367.0, 0.601),
        (-0.082, 7.0, 483.0, 0.620),
        (0.143, 10.0, 391.0, 0.627),
        (-0.245, 13.0, 515.0, 0.649),
        (0.443, 19.0, 417.0, 0.650),
        (-0.621, 23.0, 512.0, 0.661),
        (1.274, 25.0, 393.0, 0.673)
    )):
        u = x * cos(angle) + z * sin(angle)
        v = z * cos(angle) - x * sin(angle)

        coordinates = s.combine(
            u * long_scale + index * 7.329, y * 11.0, v * thin_scale
        )

        noise = s.noise(1.0, 2.0, 0.53, coordinates)
        scratch = s.ramp(noise, threshold, threshold + 0.073)

        patch = s.noise(
            1.0, 3.0, 0.63,
            s.combine(u * 6.8, index * 2.317, v * 14.0)
        )

        scratch = scratch * s.ramp(patch, 0.316, 0.561)
        scratch_fields.append(scratch)

        if index % 2 == 0:
            bright_fields.append(scratch)

    scratches = s.allmax(scratch_fields)
    bright = s.allmax(bright_fields)

    scuff = s.noise(1.0, 4.0, 0.69, s.stretch((8.3, 9.0, 67.0)))
    scuff = s.ramp(scuff, 0.424, 0.651) * s.ramp(s.middle, 0.266, 0.605)

    color = s.mix(scuff * 0.34, color, (0.139, 0.158, 0.152))
    color = s.mix(scratches * 0.68, color, (0.068, 0.082, 0.081))
    color = s.mix(bright * 0.86, color, (0.643, 0.668, 0.643))

    height = height - scratches * 0.78
    rough = rough + scuff * 0.14 - bright * 0.24

    edge_distance = s.minimum(
        0.4985 - abs(x - 0.450),
        0.195 - abs(z - 0.918)
    )

    corrosion_depth = (0.004 + s.middle * 0.012
                       + s.below(z, 0.741, 0.803) * 0.011)

    signal = corrosion_depth - edge_distance
    signal = signal - (1.0 - s.ramp(
        s.fine + (s.middle - 0.5) * 0.60, 0.337, 0.562
    )) * 0.023

    color, metal, rough, height = corrosion(
        s, (color, metal, rough, height), signal, 0.93, 0.50
    )

    return boot_weather(s, (color, metal, rough, height), "kick")


# ---------------------------------------------------------------------------
# Roof weathering
# ---------------------------------------------------------------------------

def roof_weather(s, state):
    color, metal, rough, height = state
    x, y, z = s.x, s.y, s.z
    spacing = 2.986 / 9.0

    wash = s.noise(
        1.0, 4.7, 0.71, s.stretch((34.0, 2.23, 7.0)), 0.12
    )
    wide_wash = s.noise(
        1.0, 4.0, 0.66, s.stretch((6.3, 1.12, 5.6)), 0.11
    )

    color = s.mix(s.ramp(wash, 0.47, 0.71) * 0.25,
                  color, (0.078, 0.101, 0.101))
    color = s.tint(color, 0.93 + wide_wash * 0.12)

    seam = s.op('PINGPONG', x + 1.493, spacing * 0.5)
    foot = abs(seam - 0.015)

    seam_dirt = s.below(foot, 0.003, 0.028)
    seam_dirt = seam_dirt * (0.33 + wide_wash * 0.82)

    color = s.mix(seam_dirt * (0.13 + wash * 0.32),
                  color, (0.052, 0.073, 0.066))

    moss_noise = s.noise(
        1.0, 4.7, 0.72, s.stretch((17.2, 3.1, 11.3)), 0.23
    )

    moss_width = (0.0035 + s.fine * 0.0085
                  + s.below(y, -1.23, -0.54) * 0.006)

    moss = s.below(foot / moss_width, 0.18, 1.23)
    moss = moss * s.ramp(
        moss_noise + (s.fine - 0.5) * 0.43
        + (wide_wash - 0.5) * 0.47, 0.405, 0.633
    )
    moss = moss * s.ramp(z - (3.236 + y * 0.046), -0.008, 0.002)

    moss_color = s.mix(s.fine, (0.025, 0.041, 0.015),
                       (0.102, 0.127, 0.037))

    color = s.mix(moss * 0.84, color, moss_color)
    rough = rough + moss * 0.23
    metal = metal * (1.0 - moss * 0.91)
    height = height + moss * 0.61

    growth = s.noise(
        1.0, 4.7, 0.72, s.stretch((28.3, 17.7, 7.1)), 0.25
    )
    islands = s.noise(
        1.0, 4.2, 0.71, s.stretch((64.2, 39.7, 2.9)), 0.38
    )
    branches = s.noise(
        1.0, 3.9, 0.69, s.stretch((91.4, 12.8, 5.3)), 0.19
    )

    rust_fields = []
    rust_washes = []

    for index, y0, y1, direction, spread, offset, fade in (
        (2, -1.046, -0.783, 1.0, 0.066, 0.007, 0.048),
        (7, 0.483, 0.676, -1.0, 0.044, 0.013, 0.029)
    ):
        seam_x = -1.493 + index * spacing
        lateral = (x - seam_x) * direction

        shifted_y = y + (growth - 0.5) * 0.062
        shifted_y = shifted_y + (islands - 0.5) * 0.019

        along = s.interval(shifted_y, y0, y1, fade)
        local_growth = s.ramp(
            growth + (islands - 0.5) * 0.67
            + (branches - 0.5) * 0.31, 0.312, 0.683
        )

        reach = 0.006 + spread * local_growth
        reach = reach * (0.34 + along * 0.66)

        near_fold = 0.012 + (s.fine - 0.5) * 0.009 - abs(lateral - offset)
        near_fold = near_fold - (1.0 - along) * 0.064
        near_fold = near_fold - (1.0 - s.ramp(
            branches + (growth - 0.5) * 0.50, 0.275, 0.498
        )) * 0.021

        advancing = reach - lateral
        advancing = s.minimum(advancing, lateral + 0.003)
        advancing = advancing - (1.0 - along) * 0.093

        fragment = s.ramp(
            islands + (growth - 0.5) * 0.71
            + (s.fine - 0.5) * 0.43, 0.381, 0.567
        )

        advancing = advancing - (1.0 - fragment) * 0.044
        advancing = advancing + (branches - 0.5) * 0.012

        rust_fields.append(s.maximum(near_fold, advancing))

        wash_width = 0.009 + wash * 0.019
        tail = s.below(abs(lateral - 0.017) / wash_width, 0.14, 1.22)
        tail = tail * s.interval(y, y0 - spread * 3.7, y1, 0.064)
        tail = tail * s.ramp(wash + (growth - 0.5) * 0.32, 0.31, 0.65)
        rust_washes.append(tail)

    for index, py, side_offset, length, width in (
        (2, -0.952, 0.033, 0.202, 0.0072),
        (2, -0.816, 0.009, 0.127, 0.0048),
        (2, -1.008, -0.008, 0.096, 0.0031),
        (7, 0.521, -0.023, 0.158, 0.0054),
        (7, 0.649, -0.007, 0.088, 0.0037)
    ):
        px = -1.493 + index * spacing + side_offset
        progress = s.clamp((py - y) / length)
        width_field = width * (1.0 - progress * 0.66)
        lateral = x - px + (branches - 0.5) * 0.005

        trail = s.below(abs(lateral) / width_field, 0.12, 1.22)
        trail = trail * s.interval(y, py - length, py, 0.016)
        trail = trail * s.ramp(islands + (wash - 0.5) * 0.52, 0.34, 0.58)

        rust_washes.append(trail * 0.84)

    wash_mask = s.allmax(rust_washes)
    color = s.mix(wash_mask * 0.41, color, (0.204, 0.066, 0.015))

    color, metal, rough, height = corrosion(
        s, (color, metal, rough, height),
        s.allmax(rust_fields), 0.96, 0.92
    )

    shadow = s.ellipse((-0.800, -0.510, 3.219),
                       (0.488, 0.885, 0.223), 0.52, 1.21)
    shadow = shadow * s.below(y, -0.570, -0.270)
    color = s.mix(shadow * wash * 0.58, color, (0.085, 0.104, 0.078))

    deposits = []
    cores = []

    for px, py, rx, ry, angle in (
        (0.458, -0.687, 0.031, 0.055, 0.31),
        (0.489, -0.638, 0.010, 0.015, -0.18),
        (0.423, -0.730, 0.008, 0.012, 0.46),
        (0.466, -0.760, 0.006, 0.014, 0.09),
        (0.472, -0.674, 0.014, 0.029, 0.94),
        (1.074, 0.924, 0.032, 0.043, -0.27),
        (1.043, 0.954, 0.013, 0.011, 0.04),
        (1.083, 0.884, 0.007, 0.017, 0.18),
        (-1.288, 0.661, 0.018, 0.027, 0.36)
    ):
        dx, dy = x - px, y - py
        u = (dx * cos(angle) + dy * sin(angle)) / rx
        v = (dy * cos(angle) - dx * sin(angle)) / ry
        dist = s.vop('LENGTH', s.combine(u, v, 0.0))
        dist = dist + (islands - 0.5) * 0.96 + (s.micro - 0.5) * 0.30

        deposits.append(s.below(dist, 0.62, 1.05))
        if rx > 0.025:
            cores.append(s.below(dist, 0.16, 0.57))

    deposit = s.allmax(deposits)
    core = s.allmax(cores)

    color = s.mix(deposit * 0.86, color, (0.696, 0.690, 0.543))
    color = s.mix(core * 0.80, color, (0.159, 0.155, 0.082))
    metal = metal * (1.0 - deposit)
    rough = rough + deposit * 0.22
    height = height + deposit * 0.51 + core * 0.30

    return color, metal, rough, height


# ---------------------------------------------------------------------------
# Plated hardware and electrical enclosure finishes
# ---------------------------------------------------------------------------

def chrome_weather(s, state, kind):
    color, metal, rough, height = state
    x, y, z = s.x, s.y, s.z

    plating = s.noise(38.5, 4.0, 0.66)
    micro_pits = s.noise(294.0, 2.7, 0.69)
    pinholes = s.noise(177.0, 3.2, 0.71)

    cluster = s.ramp(
        plating + (s.middle - 0.5) * 0.51,
        0.403, 0.658
    )

    pits = s.ramp(
        pinholes + (micro_pits - 0.5) * 0.39,
        0.623, 0.706
    ) * (0.22 + cluster * 0.78)

    pit_core = s.ramp(
        pinholes + (micro_pits - 0.5) * 0.39,
        0.684, 0.755
    ) * cluster

    brushed = s.noise(
        1.0, 2.8, 0.60, s.stretch((15.0, 41.0, 324.0)), 0.025
    )
    color = s.tint(color, 0.839 + brushed * 0.305)
    height = height * 0.37 + brushed * 0.24

    if kind == "lever":
        grip = s.ellipse((0.238, 1.309, 1.608),
                         (0.146, 0.045, 0.079), 0.22, 1.06)
        grip = grip * s.ramp(y, 1.280, 1.300)

        color = s.mix(grip * 0.84, color, (0.639, 0.671, 0.668))

        end = s.ramp(x, 0.261, 0.327)
        end_wear = s.noise(
            1.0, 3.8, 0.71, s.stretch((78.3, 96.1, 71.0)), 0.22
        )
        exposed = s.ramp(
            end_wear + (s.fine - 0.5) * 0.36
            + end * 0.17, 0.594, 0.708
        )
        exposed = exposed * end

        copper_undercoat = s.mix(s.fine, (0.293, 0.194, 0.070),
                                 (0.611, 0.456, 0.215))

        color = s.mix(exposed * 0.92, color, copper_undercoat)

        pits = pits * (1.0 - grip * 0.48)
        pit_core = pit_core * (1.0 - grip * 0.48)

        rough = (0.425 + (brushed - 0.5) * 0.075
                 + (plating - 0.5) * 0.073
                 - grip * 0.094 + exposed * 0.061 + pits * 0.082)

        rough = s.maximum(0.30, s.minimum(0.50, rough))
        height = height - exposed * 0.29
    else:
        # The cast backplate retains a duller finish than the lever.
        cast_wear = s.ramp(
            plating + (s.fine - 0.5) * 0.43,
            0.475, 0.691
        )
        color = s.mix(cast_wear * 0.39, color, (0.227, 0.248, 0.242))
        rough = 0.55

    brown = s.mix(s.fine, (0.074, 0.022, 0.005),
                  (0.247, 0.074, 0.013))
    color = s.mix(pits * 0.96, color, brown)
    color = s.mix(pit_core * 0.87, color, (0.030, 0.013, 0.006))

    height = height - pits * 0.89 - pit_core * 0.66

    return color, 1.0, rough, height


def electrical_weather(s, state, kind):
    color, metal, rough, height = state
    x, y, z = s.x, s.y, s.z

    geom = s.node("ShaderNodeNewGeometry")
    nx, ny, nz = s.split(geom.outputs["Normal"])

    upward = s.ramp(nz, 0.12, 0.89)
    deposits = s.noise(
        1.0, 4.0, 0.71, s.stretch((59.0, 72.0, 37.0)), 0.24
    )
    dust = upward * (0.32 + deposits * 0.67)
    dust = dust * (0.49 + s.middle * 0.81)

    fine_chips = s.noise(
        1.0, 3.5, 0.71, s.stretch((156.0, 139.0, 121.0)), 0.34
    )

    if kind == "junction":
        edge_x = abs(x + 0.527)
        edge_z = abs(z - 2.544)
        edge = s.maximum(s.ramp(edge_x, 0.044, 0.062),
                         s.ramp(edge_z, 0.048, 0.067))

        cover_edge = s.ramp(y, 1.250, 1.261)
        edge = s.maximum(edge, cover_edge * 0.29)

        wear = s.ramp(
            fine_chips + (deposits - 0.5) * 0.54,
            0.553, 0.656
        )
        wear = wear * (0.19 + edge * 0.81)
        dust = dust * 0.92
    else:
        bend_wear = s.maximum(
            s.ellipse((-0.259, 1.239, 2.859),
                      (0.069, 0.055, 0.066), 0.12, 1.08),
            s.ellipse((-0.291, 1.239, 2.562),
                      (0.071, 0.055, 0.070), 0.12, 1.08)
        )
        wear = s.ramp(
            fine_chips + (deposits - 0.5) * 0.51,
            0.586, 0.698
        )
        wear = wear * (0.43 + bend_wear * 0.57)
        dust = dust * 0.77

    rust = wear * s.ramp(
        s.middle + (s.fine - 0.5) * 0.45,
        0.422, 0.623
    )
    color = s.mix(wear, color, (0.383, 0.410, 0.388))
    color = s.mix(rust, color, (0.171, 0.051, 0.010))
    metal = metal + wear * 0.23 - rust * 0.68
    rough = rough - wear * 0.13 + rust * 0.31
    height = height - wear * 0.53 + rust * 0.21

    dust_color = s.mix(s.fine, (0.151, 0.150, 0.120),
                       (0.345, 0.343, 0.282))
    color = s.mix(dust * 0.71, color, dust_color)
    metal = metal * (1.0 - dust * 0.79)
    rough = rough + dust * 0.31
    height = height + dust * 0.27

    return color, metal, rough, height


# ---------------------------------------------------------------------------
# Principled materials
# ---------------------------------------------------------------------------

def build_material(index):
    base_color, metallic, roughness, kind = recipes[index]
    s = Surface(materials[index])
    x, y, z = s.x, s.y, s.z

    s.macro = s.noise(1.39, 5.4, 0.685, distortion=0.20)
    s.middle = s.noise(8.15, 5.2, 0.705)
    s.fine = s.noise(61.0, 3.6, 0.70)
    s.micro = s.noise(267.0, 2.6, 0.65)
    s.streak = s.noise(
        1.0, 4.4, 0.68, s.stretch((31.0, 34.7, 2.13)), 0.18
    )
    s.runs = s.noise(
        1.0, 3.8, 0.69, s.stretch((115.0, 109.0, 7.4)), 0.14
    )

    macro, middle, fine, micro = s.macro, s.middle, s.fine, s.micro
    streak, runs = s.streak, s.runs

    if kind == "door":
        shade = ((macro - 0.5) * 0.066 + (middle - 0.5) * 0.061
                 + (fine - 0.5) * 0.052)
    elif kind == "roof":
        shade = ((macro - 0.5) * 0.23 + (middle - 0.5) * 0.14
                 + (fine - 0.5) * 0.075)
    else:
        shade = ((macro - 0.5) * 0.34 + (middle - 0.5) * 0.205
                 + (fine - 0.5) * 0.105)

    color = s.tint(base_color, 0.965 + shade)
    metal = metallic
    rough = roughness + (middle - 0.5) * 0.23 + (micro - 0.5) * 0.14
    height = fine * 0.43 + micro * 0.57
    strength, distance = 0.25, 0.00085

    if kind == "glass":
        cloud = s.noise(12.0, 4.6, 0.72)
        color = s.mix(cloud, (0.455, 0.457, 0.365),
                      (0.793, 0.777, 0.605))
        salt = s.ramp(fine, 0.592, 0.774)
        color = s.mix(salt * 0.24, color, (0.823, 0.830, 0.731))
        rough = 0.28 + cloud * 0.23
        s.finish(color, 0.035, rough, height, 0.13, 0.00031)
        return

    if kind == "dark":
        grime = s.ramp(middle, 0.451, 0.737)
        color = s.mix(grime * 0.17, color, (0.075, 0.086, 0.071))
        s.finish(color, metal, rough, height, 0.23, 0.00052)
        return

    if kind == "rubber":
        corner = s.ellipse((0.990, 1.260, 0.754),
                           (0.195, 0.108, 0.227), 0.21, 1.0)
        age = 0.21 + corner * 0.79

        brittle = s.noise(
            1.0, 3.0, 0.68, s.stretch((121.0, 147.0, 221.0)), 0.24
        )
        creases = s.noise(
            1.0, 2.4, 0.59, s.stretch((43.0, 65.0, 396.0)), 0.19
        )

        cracks = s.maximum(s.ramp(brittle, 0.649, 0.725),
                           s.ramp(creases, 0.644, 0.705)) * age
        chalk = age * s.ramp(middle, 0.312, 0.649)

        color = s.mix(chalk * 0.56, color, (0.078, 0.085, 0.077))
        color = s.mix(cracks * 0.91, color, (0.002, 0.004, 0.004))
        height = height - cracks * 0.94
        rough = rough + chalk * 0.14

        s.finish(color, 0.0, rough, height, 0.44, 0.0014)
        return

    if kind == "foam":
        cell = s.noise(426.0, 2.8, 0.72)
        voids = s.ramp(cell, 0.605, 0.735)
        splits = s.noise(
            1.0, 3.0, 0.69, s.stretch((106.0, 170.0, 24.0)), 0.64
        )
        splits = s.ramp(splits, 0.637, 0.710)

        exposed = s.maximum(
            s.below(abs(z - 3.046), 0.003, 0.030),
            s.below(abs(z - 2.991), 0.004, 0.032)
        ) * s.below(x, -1.657, -1.601)

        bleached = s.ramp(middle + fine * 0.30, 0.515, 0.798)

        color = s.mix(bleached * 0.39, color, (0.064, 0.068, 0.059))
        color = s.mix(exposed * 0.52, color, (0.087, 0.086, 0.069))
        color = s.mix(splits * 0.70, color, (0.005, 0.006, 0.005))

        height = cell * 0.79 - voids * 0.58 - splits * 0.83
        rough = 0.74 + fine * 0.19

        s.finish(color, 0.0, rough, height, 0.44, 0.0016)
        return

    if kind == "pin":
        grease = s.noise(
            1.0, 4.0, 0.68, s.stretch((52.0, 59.0, 19.0)), 0.17
        )
        polished = s.ramp(grease + (fine - 0.5) * 0.27, 0.542, 0.701)
        color = s.mix(grease, (0.007, 0.009, 0.008),
                      (0.044, 0.049, 0.038))
        color = s.mix(polished * 0.42, color, (0.105, 0.116, 0.103))

        joint_distance = s.allmin([
            abs(z - (center + delta))
            for center in (1.215, 1.898, 2.442)
            for delta in (-0.033, 0.033)
        ])

        collar = s.below(joint_distance, 0.003, 0.014)
        color = s.mix(collar * 0.87, color, (0.004, 0.005, 0.004))
        metal = 0.36 + polished * 0.51 - collar * 0.23
        rough = 0.365 - grease * 0.143 + fine * 0.065 - collar * 0.041
        height = fine * 0.21 + micro * 0.16 + collar * 0.39

        s.finish(color, metal, rough, height, 0.29, 0.00072)
        return

    if kind in {"wall", "trim", "frame", "unit"}:
        # Sheet colors remain continuous through the full height of each pan.
        # Localized maintenance paint is confined to non-wall fittings.
        if kind != "wall":
            patch = s.ramp(macro + (middle - 0.5) * 0.25, 0.547, 0.586)

            fresh = (
                min(0.95, base_color[0] * 1.092),
                min(0.95, base_color[1] * 1.054),
                min(0.95, base_color[2] * 1.011)
            )

            color = s.mix(patch * 0.46, color, fresh)

        chalk = s.ramp(middle + fine * 0.27, 0.622, 0.85)
        color = s.mix(chalk * 0.15, color, (0.808, 0.820, 0.762))

    if kind in {"wall", "trim", "frame"}:
        color, metal, rough, height = roof_runoff(
            s, (color, metal, rough, height), kind
        )

    if kind == "wall":
        color, metal, rough, height = sheet_weather(
            s, (color, metal, rough, height)
        )
        color, metal, rough, height = electrical_shadow(
            s, (color, metal, rough, height)
        )
        strength, distance = 0.39, 0.00165

    if kind == "trim":
        corner = s.ramp(abs(x), 1.392, 1.443)
        corner = corner * s.ramp(abs(y), 1.102, 1.161)

        foot_noise = s.noise(
            1.0, 4.1, 0.72, s.stretch((24.0, 25.0, 12.0)), 0.18
        )
        foot = (0.805 + s.ramp(middle + (streak - 0.5) * 0.52,
                               0.329, 0.70) * 0.117 - z)
        foot = foot + (foot_noise - 0.5) * 0.054
        foot = foot - (1.0 - corner) * 0.40
        foot = foot - (1.0 - s.ramp(fine + (middle - 0.5) * 0.43,
                                    0.284, 0.499)) * 0.095

        roof_base = 3.012 + y * 0.046
        fascia = abs(z - roof_base)
        roof_edge = 0.004 + fine * 0.010 - fascia
        roof_edge = roof_edge - (1.0 - s.ramp(
            middle + (streak - 0.5) * 0.56, 0.417, 0.594
        )) * 0.037

        color, metal, rough, height = corrosion(
            s, (color, metal, rough, height),
            s.maximum(foot, roof_edge), 0.97, 1.0
        )
        strength, distance = 0.37, 0.00145

    if kind == "frame":
        jamb_distance = s.minimum(abs(x + 0.131), abs(x - 1.031))
        jamb = s.below(jamb_distance, 0.019, 0.061)
        jamb = jamb * s.below(z, 1.171, 1.419)
        jamb = jamb * s.ramp(y, 1.197, 1.233)

        rough_edge = 0.008 + fine * 0.013 - jamb_distance
        localized = s.ramp(
            middle + (fine - 0.5) * 0.53
            + s.below(z, 0.717, 1.163) * 0.18, 0.382, 0.614
        )

        signal = rough_edge - (1.0 - jamb * localized) * 0.051
        lower = 0.741 + (middle - 0.5) * 0.158 + (fine - 0.5) * 0.046 - z

        color, metal, rough, height = corrosion(
            s, (color, metal, rough, height), s.maximum(signal, lower),
            0.94, 1.0
        )

        vent_edge = s.below(abs(z - 1.729), 0.005, 0.033)
        vent_edge = vent_edge * s.interval(x, -1.195, -0.432, 0.018)
        vent_edge = vent_edge * s.ramp(fine + (middle - 0.5) * 0.45,
                                       0.478, 0.626)

        color = s.mix(vent_edge * 0.76, color, (0.151, 0.048, 0.012))
        rough = rough + vent_edge * 0.14
        height = height + vent_edge * 0.24

        strength, distance = 0.36, 0.00135

    if kind == "base":
        bottom = s.below(z, 0.686, 0.804)
        crust = s.ramp(
            middle + (fine - 0.5) * 0.64 + bottom * 0.16,
            0.414, 0.651
        )

        seam = s.minimum(abs(z - 0.668), abs(z - 0.757))
        rim = 0.010 + fine * 0.014 - seam
        rim = rim - (1.0 - s.below(z, 0.748, 0.801)) * 0.18
        patches = (crust - 0.55) * 0.036
        patches = patches - (1.0 - bottom) * 0.027

        color, metal, rough, height = corrosion(
            s, (color, metal, rough, height),
            s.maximum(rim, patches), 0.96, 0.84
        )

        high_bracket = s.ramp(z, 2.94, 2.99)
        joint = s.ramp(middle + (fine - 0.5) * 0.59, 0.418, 0.604)
        color = s.mix(high_bracket * joint * 0.70, color,
                      (0.132, 0.041, 0.012))
        strength, distance = 0.43, 0.00155

    if kind == "sill":
        threshold = s.below(z, 0.713, 0.804)
        seam = s.minimum(abs(z - 0.657), abs(z - 0.682))
        corrosion_mask = s.ramp(
            middle + (fine - 0.5) * 0.67, 0.343, 0.583
        )

        signal = 0.005 + fine * 0.012 - seam
        signal = signal - (1.0 - threshold * corrosion_mask) * 0.039

        color, metal, rough, height = corrosion(
            s, (color, metal, rough, height), signal, 0.96, 0.74
        )

        scuffed = s.ramp(
            s.noise(1.0, 3.0, 0.65, s.stretch((14.0, 171.0, 93.0))),
            0.499, 0.690
        )
        color = s.mix(scuffed * threshold * 0.49, color,
                      (0.490, 0.511, 0.484))
        rough = rough - scuffed * threshold * 0.19
        strength, distance = 0.35, 0.0011

    if kind in {"wall", "trim", "frame", "base",
                "kick", "zinc", "gutter", "sill"}:
        color, metal, rough, height = lower_weather(
            s, (color, metal, rough, height), kind
        )

    if kind in {"wall", "trim"}:
        color, metal, rough, height = impact_weather(
            s, (color, metal, rough, height), kind
        )

    if kind == "door":
        color, metal, rough, height = door_weather(
            s, (color, metal, rough, height)
        )
        color, metal, rough, height = lower_weather(
            s, (color, metal, rough, height), kind
        )
        strength, distance = 0.54, 0.00185

    if kind in {"steel", "kick", "zinc", "roof",
                "bolt", "washer", "gutter", "guard"}:
        grain = s.noise(1.0, 2.5, 0.60, s.stretch((12.0, 15.0, 330.0)))
        color = s.tint(color, 0.868 + grain * 0.262)
        rough = rough + (grain - 0.5) * 0.18
        height = height * 0.67 + grain * 0.33

        pits = s.ramp(micro + (middle - 0.5) * 0.33, 0.656, 0.785)
        color = s.mix(pits * 0.39, color, (0.065, 0.075, 0.067))
        height = height - pits * 0.46

        strength, distance = 0.23, 0.00052

    if kind in {"chrome", "lever"}:
        color, metal, rough, height = chrome_weather(
            s, (color, metal, rough, height), kind
        )
        strength, distance = 0.35, 0.00068

    if kind in {"junction", "conduit"}:
        color, metal, rough, height = electrical_weather(
            s, (color, metal, rough, height), kind
        )
        strength, distance = 0.33, 0.00091

    if kind == "steel":
        hinge_zone = s.ramp(y, 1.241, 1.260)
        hinge_zone = hinge_zone * s.interval(x, 0.638, 1.054, 0.010)
        near_pin = s.below(abs(x - 0.990), 0.008, 0.059)

        pin_height = s.allmax([
            s.below(abs(z - pz), 0.043, 0.104)
            for pz in (1.215, 1.898, 2.442)
        ])

        hinge_grease = near_pin * pin_height * hinge_zone
        hinge_grease = hinge_grease * (
            0.45 + s.ramp(middle + (fine - 0.5) * 0.41,
                          0.347, 0.634) * 0.55
        )

        color = s.mix(hinge_grease * 0.71, color, (0.024, 0.027, 0.020))
        rough = rough - hinge_grease * 0.071
        metal = metal * (1.0 - hinge_grease * 0.54)
        strength, distance = 0.31, 0.00086

    if kind == "kick":
        color, metal, rough, height = kick_weather(
            s, (color, metal, rough, height)
        )
        strength, distance = 0.44, 0.00104

    if kind in {"roof", "zinc", "unit", "gutter"}:
        bloom = s.ramp(middle + (fine - 0.5) * 0.42, 0.450, 0.671)

        amount = 0.125 if kind == "roof" else 0.205
        color = s.mix(bloom * amount, color, (0.423, 0.476, 0.448))
        rough = rough + bloom * 0.108

    if kind == "roof":
        color, metal, rough, height = roof_weather(
            s, (color, metal, rough, height)
        )
        strength, distance = 0.35, 0.00117

    if kind == "gutter":
        rear = s.below(y, -1.332, -1.257)
        high = s.ramp(z, 2.896, 2.978)

        joint_fields = []
        joint_stains = []

        for px, width, corrosion_amount in (
            (-1.619, 0.011, 0.83),
            (-1.421, 0.008, 0.52),
            (-0.664, 0.023, 0.98),
            (0.121, 0.006, 0.42),
            (0.865, 0.016, 0.81),
            (1.294, 0.021, 0.94),
            (1.526, 0.009, 0.63),
            (1.619, 0.015, 0.77)
        ):
            lateral = abs(x - px + (fine - 0.5) * 0.005)
            spread = width * (0.46 + middle * 1.03)
            broken = s.ramp(
                fine + (middle - 0.5) * 0.52
                + (corrosion_amount - 0.65) * 0.33,
                0.328, 0.573
            )

            joint_signal = spread - lateral
            joint_signal = joint_signal - (1.0 - broken) * 0.021
            joint_signal = joint_signal - (1.0 - rear * high) * 0.19
            joint_fields.append(joint_signal)

            stain = s.below(lateral, width * 0.51, width * 2.53)
            stain = stain * rear * high * corrosion_amount
            joint_stains.append(stain)

        joint_signal = s.allmax(joint_fields)

        gutter_bottom = 2.995 + (middle - 0.5) * 0.045 - z
        gutter_bottom = gutter_bottom - (1.0 - rear * high) * 3.0

        folded_z = z - y * 0.046
        lip = s.minimum(abs(folded_z - 3.009), abs(folded_z - 3.206))
        lip_signal = 0.0035 + fine * 0.0082 - lip
        lip_signal = lip_signal - (1.0 - s.ramp(
            middle + (streak - 0.5) * 0.65, 0.432, 0.609
        )) * 0.041

        lower_pipe = s.below(z, 0.814, 0.981)
        pipe_rust = (s.ramp(middle + (fine - 0.5) * 0.62,
                            0.415, 0.615) - 0.64) * 0.025
        pipe_rust = pipe_rust - (1.0 - lower_pipe) * 0.13

        signal = s.allmax([joint_signal, gutter_bottom, lip_signal, pipe_rust])

        color, metal, rough, height = corrosion(
            s, (color, metal, rough, height), signal, 0.94, 0.79
        )

        joint_stain = s.allmax(joint_stains) * s.ramp(streak, 0.32, 0.65)
        color = s.mix(joint_stain * 0.37, color, (0.166, 0.058, 0.016))
        strength, distance = 0.36, 0.00118

    if kind == "guard":
        rust_noise = s.noise(26.0, 4.5, 0.71)
        rust_field = (rust_noise + (fine - 0.5) * 0.50
                      + (macro - 0.5) * 0.27 - 0.557) * 0.055

        color, metal, rough, height = corrosion(
            s, (color, metal, rough, height), rust_field, 0.89, 0.37
        )

        rough = s.maximum(rough, 0.43)
        metal = s.minimum(metal, 0.79)
        strength, distance = 0.39, 0.00091

    if kind == "unit":
        casing_edge = s.maximum(
            s.ramp(abs(x - cx), 0.315, 0.367),
            s.ramp(abs(y - cy), 0.260, 0.306)
        )

        chips = casing_edge * s.ramp(
            fine + (micro - 0.5) * 0.46, 0.545, 0.685
        )

        color = s.mix(chips, color, (0.174, 0.190, 0.171))
        rust = chips * s.ramp(middle, 0.42, 0.64)
        color = s.mix(rust, color, (0.183, 0.050, 0.012))
        height = height - chips * 0.44

    if kind == "copper":
        tarnish = s.ramp(middle + (fine - 0.5) * 0.32, 0.305, 0.684)

        color = s.mix(tarnish, (0.204, 0.089, 0.039),
                      (0.073, 0.039, 0.021))

        patina = s.ramp(middle + (fine - 0.5) * 0.53, 0.507, 0.686)
        verdigris = s.mix(fine, (0.025, 0.071, 0.043),
                          (0.068, 0.173, 0.126))

        color = s.mix(patina * 0.94, color, verdigris)
        metal = 0.78 - patina * 0.59
        rough = 0.49 + patina * 0.27
        height = height + patina * 0.31

    if kind == "oxide":
        rust = s.ramp(fine + (middle - 0.5) * 0.46, 0.423, 0.688)
        color = s.mix(rust * 0.74, color, (0.286, 0.081, 0.013))
        rough = rough + rust * 0.24
        metal = metal - rust * 0.29

    if kind in {"bolt", "washer"}:
        worn = s.ramp(fine + (middle - 0.5) * 0.51, 0.598, 0.757)
        color = s.mix(worn * 0.56, color, (0.141, 0.106, 0.057))
        rough = rough + worn * 0.17

        if kind == "washer":
            trapped_oxide = s.ramp(
                fine + (micro - 0.5) * 0.48 + (middle - 0.5) * 0.41,
                0.531, 0.679
            )
            color = s.mix(trapped_oxide * 0.73, color,
                          (0.115, 0.038, 0.009))
            metal = metal - trapped_oxide * 0.42
            rough = rough + trapped_oxide * 0.16

    if fixings[index]:
        color, metal, rough, height = fixing_weather(
            s, (color, metal, rough, height), fixings[index], kind
        )

    salt_field = micro + (fine - 0.5) * 0.44
    salt = s.ramp(salt_field, 0.649, 0.772)
    salt = salt * s.ramp(middle + macro * 0.40, 0.548, 0.877)

    salt_strength = 0.29
    if kind in {"chrome", "lever"}:
        salt_strength = 0.073
    elif kind == "door":
        salt_strength = 0.15
    elif kind == "guard":
        salt_strength = 0.16
    elif kind == "roof":
        salt_strength = 0.21

    color = s.mix(salt * salt_strength, color, (0.797, 0.810, 0.746))
    height = height + salt * 0.24
    rough = rough + salt * 0.12

    wet_field = s.ramp(streak + (macro - 0.5) * 0.48, 0.493, 0.711)
    wet_height = s.below(z, 0.793, 1.554)
    wet = wet_field * (0.21 + wet_height * 0.79)

    if kind in {"chrome", "lever"}:
        wet = wet * 0.34
    elif kind == "guard":
        wet = wet * 0.23
    elif kind == "door":
        wet = wet * 0.53

    rough = rough - wet * 0.21
    color = s.tint(color, 1.0 - wet * 0.145)

    if kind == "roof":
        rough = s.maximum(rough, 0.49)

    if kind == "chrome":
        metal = 1.0
        rough = 0.55

    if kind == "lever":
        metal = 1.0
        rough = s.maximum(0.30, s.minimum(0.50, rough))

    if kind == "door":
        # Preserve the continuous enamel color through the decal area.
        clear = s.interval(x, 0.161, 0.605, 0.055)
        clear = clear * s.interval(z, 2.083, 2.544, 0.055)
        clear = clear * s.ramp(y, 1.245, 1.259)
        height = height * (1.0 - clear * 0.34) + micro * clear * 0.08
        rough = s.maximum(0.20, s.minimum(0.88, rough))

    s.finish(color, metal, rough, height, strength, distance)


for i in range(len(materials)):
    build_material(i)


# ---------------------------------------------------------------------------
# One mesh with face-domain texture priorities
# ---------------------------------------------------------------------------

if triangles > 8000:
    raise RuntimeError("Triangle budget exceeded")

if len(vertex_fields) != len(verts):
    raise RuntimeError("Invalid material coordinate count")

mesh = bpy.data.meshes.new("IceShed")
mesh.from_pydata(verts, [], faces)
mesh.update(calc_edges=True)

if len(mesh.polygons) != len(fmats):
    raise RuntimeError("Unexpected polygon count")

for m in materials:
    mesh.materials.append(m)

mesh.attributes.new(name="detail", type='FLOAT', domain='FACE')
mesh.attributes.new(name="rib_crest", type='FLOAT', domain='FACE')
mesh.attributes.new(name="sheet_field", type='FLOAT_VECTOR', domain='POINT')

detail_attr = mesh.attributes["detail"]
crest_attr = mesh.attributes["rib_crest"]
sheet_attr = mesh.attributes["sheet_field"]

for i, values in enumerate(vertex_fields):
    sheet_attr.data[i].vector = values

for i, poly in enumerate(mesh.polygons):
    poly.material_index = fmats[i]
    d = fdetail[i]
    z = poly.center.z
    normal = poly.normal

    if z > 3.24:
        d = min(d, 0.25)
    elif z > 3.00:
        d = min(d, 0.45)

    if normal.z < -0.85:
        d = min(d, 0.22)
    elif normal.z > 0.85 and z > 2.91:
        d = min(d, 0.25)

    if z < 0.656 and normal.z < -0.45:
        d = 0.15

    detail_attr.data[i].value = max(0.15, min(1.0, d))
    crest_attr.data[i].value = fcrest[i]
    poly.use_smooth = True

mesh.update()


# ---------------------------------------------------------------------------
# Custom split normals for folded steel, cast hardware and hexagonal flats
# ---------------------------------------------------------------------------

adjacent = [[] for _ in mesh.vertices]

for poly in mesh.polygons:
    for vi in poly.vertices:
        adjacent[vi].append(poly.index)

loop_normals = [(0.0, 0.0, 1.0)] * len(mesh.loops)

for poly in mesh.polygons:
    n = poly.normal.copy()
    mode = fsmooth[poly.index]

    for li in poly.loop_indices:
        vi = mesh.loops[li].vertex_index

        if mode == 5:
            loop_normals[li] = tuple(n)
            continue

        acc = V((0, 0, 0))

        for other_index in adjacent[vi]:
            other = mesh.polygons[other_index]
            other_mode = fsmooth[other_index]
            on = other.normal
            dot = n.dot(on)

            if mode == 2:
                if other_mode != 2 or dot < -0.14:
                    continue
                weight = 1.0

            elif mode == 1:
                if other_mode != 1 or dot < 0.12:
                    continue
                weight = 1.0

            elif mode == 3:
                if other_mode != 3 or dot < 0.865:
                    continue
                weight = max(other.area, 0.000001) ** 0.32

            elif mode == 4:
                if other_mode != 4 or dot < 0.43:
                    continue
                weight = max(other.area, 0.000001) ** 0.24

            else:
                if other_mode != 0 or dot < 0.645:
                    continue
                weight = max(other.area, 0.000001) ** 0.72

            acc += on * weight

        if acc.length_squared < 1.0e-15:
            acc = n
        else:
            acc.normalize()

        loop_normals[li] = tuple(acc)

mesh.normals_split_custom_set(loop_normals)
mesh.update()
mesh.calc_loop_triangles()

actual_triangles = len(mesh.loop_triangles)

if actual_triangles > 8000:
    raise RuntimeError("Final triangulation exceeds 8,000 triangles")

if min(v.co.z for v in mesh.vertices) < 0.64499:
    raise RuntimeError("Geometry extends below the dock datum")

obj = bpy.data.objects.new("IceShed", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

obj["texture_set"] = "IceShed"
obj["texture_resolution"] = 2048
obj["triangle_count"] = actual_triangles
obj["dock_datum_m"] = 0.645
obj["door_elevation"] = "+Y"

# From where she is looked at: low corner, high corner, how closely
EYES = [((-2.69, -7.4, 1.2), (2.69, -1.8, 2.7), 1), ((-7.69, -1.4, 1.2), (-2.09, 1.4, 2.7), 1), ((-2.69, 1.8, 1.2), (2.69, 7.4, 2.7), 1), ((2.09, -1.4, 1.2), (7.69, 1.4, 2.7), 1), ((-3.69, -3.4, 6.5), (3.69, 3.4, 8), 0.7)]
