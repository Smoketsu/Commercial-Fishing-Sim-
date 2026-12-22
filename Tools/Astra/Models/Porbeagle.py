import bpy
import bmesh
import mathutils
import math
import random

random.seed(73149)

# Porbeagle, Lamna nasus.
# All dimensions in metres. Station s is measured aft from the nose.
# The longitudinal axis is +Y, with the nose at Y = -1.5.

PI = math.pi
V = mathutils.Vector
AXIS_Z = 0.432
HINGE = V((0.0, 0.750, AXIS_Z))
BODY_ORIGIN = V((0.0, 0.0, 0.0))

# --------------------------------------------------------------------
# Closed, triangulated lofts. Each loft is an independent solid.
# The material attributes remain in anatomical coordinates when the
# articulated tail is rotated.
# --------------------------------------------------------------------

def vertex(x, s, z, dorsal=0.5, ivory=-0.20, eye=0.0, edge=0.0):
    return (
        V((x, s - 1.5, z)),
        (float(dorsal), float(ivory), float(eye), float(edge))
    )


class MeshBuilder:
    def __init__(self):
        self.vertices = []
        self.attributes = []
        self.triangles = []
        self.sharp = set()

    def add_vertex(self, v):
        i = len(self.vertices)
        self.vertices.append(v[0])
        self.attributes.append(v[1])
        return i

    def mark_sharp(self, a, b):
        self.sharp.add((min(a, b), max(a, b)))

    def loft(self, start, rings, end, sharp_columns=()):
        n = len(rings[0])
        assert all(len(ring) == n for ring in rings)

        first = self.add_vertex(start)
        rows = [
            [self.add_vertex(v) for v in ring]
            for ring in rings
        ]
        last = self.add_vertex(end)
        faces = []

        for j in range(n):
            k = (j + 1) % n
            faces.append((first, rows[0][k], rows[0][j]))

        for i in range(len(rows) - 1):
            a = rows[i]
            b = rows[i + 1]

            for j in range(n):
                k = (j + 1) % n
                v0, v1, v2, v3 = a[j], a[k], b[k], b[j]

                d02 = (self.vertices[v0] - self.vertices[v2]).length_squared
                d13 = (self.vertices[v1] - self.vertices[v3]).length_squared

                if d02 <= d13:
                    faces.append((v0, v1, v2))
                    faces.append((v0, v2, v3))
                else:
                    faces.append((v0, v1, v3))
                    faces.append((v1, v2, v3))

        for j in range(n):
            k = (j + 1) % n
            faces.append((last, rows[-1][j], rows[-1][k]))

        # Orient each closed component using its signed enclosed volume.
        ref = self.vertices[first]
        volume6 = 0.0

        for ia, ib, ic in faces:
            a = self.vertices[ia] - ref
            b = self.vertices[ib] - ref
            c = self.vertices[ic] - ref
            volume6 += a.dot(b.cross(c))

        assert abs(volume6) > 1.0e-12

        if volume6 < 0.0:
            faces = [(a, c, b) for a, b, c in faces]

        self.triangles.extend(faces)

        for j in sharp_columns:
            self.mark_sharp(first, rows[0][j])
            for a, b in zip(rows[:-1], rows[1:]):
                self.mark_sharp(a[j], b[j])
            self.mark_sharp(rows[-1][j], last)

    def build(self, name, origin, material):
        mesh = bpy.data.meshes.new(name + "_Mesh")
        local_positions = [tuple(p - origin) for p in self.vertices]
        mesh.from_pydata(local_positions, [], self.triangles)
        mesh.update()

        # Use BMesh to establish smooth skin and crisp foil trailing edges.
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.verts.ensure_lookup_table()
        bm.verts.index_update()

        for f in bm.faces:
            f.smooth = True

        for e in bm.edges:
            a, b = e.verts[0].index, e.verts[1].index
            e.smooth = (min(a, b), max(a, b)) not in self.sharp

        bm.normal_update()
        bm.to_mesh(mesh)
        bm.free()

        assert len(mesh.vertices) == len(self.vertices)

        attribute_names = (
            "DorsalTone",
            "Countershade",
            "EyeRadius",
            "FinMargin"
        )

        for col, attr_name in enumerate(attribute_names):
            attr = mesh.attributes.new(
                name=attr_name,
                type='FLOAT',
                domain='POINT'
            )
            attr.data.foreach_set(
                "value",
                [values[col] for values in self.attributes]
            )

        rest = mesh.attributes.new(
            name="AnatomicalPosition",
            type='FLOAT_VECTOR',
            domain='POINT'
        )
        rest_values = []
        for p in self.vertices:
            rest_values.extend((p.x, p.y + 1.5, p.z))
        rest.data.foreach_set("vector", rest_values)

        mesh.materials.append(material)
        mesh.update()

        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = origin
        return obj


body = MeshBuilder()
tail = MeshBuilder()

# --------------------------------------------------------------------
# Main body. The elliptical sections flatten slightly at the snout and
# become narrow at the caudal peduncle.
#
# Station, half breadth, dorsal height, ventral height.
# --------------------------------------------------------------------

body_profile = [
    (0.014, 0.028, 0.466, 0.432),
    (0.044, 0.057, 0.482, 0.414),
    (0.094, 0.091, 0.504, 0.395),
    (0.155, 0.124, 0.526, 0.379),
    (0.204, 0.143, 0.541, 0.365),
    (0.229, 0.153, 0.550, 0.360),
    (0.253, 0.160, 0.559, 0.334),
    (0.297, 0.173, 0.574, 0.307),
    (0.367, 0.190, 0.596, 0.277),
    (0.445, 0.207, 0.622, 0.247),
    (0.550, 0.222, 0.649, 0.218),
    (0.680, 0.240, 0.680, 0.184),
    (0.835, 0.250, 0.707, 0.158),
    (1.000, 0.252, 0.717, 0.148),
    (1.170, 0.245, 0.706, 0.160),
    (1.340, 0.220, 0.672, 0.190),
    (1.500, 0.190, 0.632, 0.233),
    (1.660, 0.159, 0.584, 0.280),
    (1.810, 0.130, 0.550, 0.326),
    (1.940, 0.112, 0.533, 0.347),
    (2.055, 0.098, 0.524, 0.360),
    (2.160, 0.090, 0.510, 0.362),
    (2.222, 0.083, 0.504, 0.364),
    (2.250, 0.080, 0.499, 0.365),
    (2.283, 0.070, 0.490, 0.374),
    (2.313, 0.042, 0.468, 0.396),
]

tail_profile = [
    (2.211, 0.050, 0.473, 0.391),
    (2.235, 0.077, 0.495, 0.369),
    (2.253, 0.080, 0.499, 0.365),
    (2.306, 0.073, 0.492, 0.372),
    (2.355, 0.071, 0.505, 0.359),
    (2.421, 0.064, 0.532, 0.332),
    (2.496, 0.045, 0.513, 0.351),
]


def skin_values(s, t, half_height):
    # t is the vertical coordinate normalized to the local body section.
    boundary = (
        -0.245
        - 0.060 * math.exp(-((s - 0.65) / 0.31) ** 2)
        + 0.052 * math.exp(-((s - 1.32) / 0.42) ** 2)
        - 0.090 * math.exp(-((s - 2.18) / 0.33) ** 2)
    )
    distance = (boundary - t) * max(half_height, 0.045)
    return t, distance


def body_ring(profile, count=20):
    s, w, top, bottom = profile
    mid = 0.5 * (top + bottom)
    h = 0.5 * (top - bottom)
    ring = []

    for j in range(count):
        a = 2.0 * PI * j / count
        t = math.cos(a)
        lateral = math.sin(a)

        # Subtle breadth through the lower jaw and forward flanks.
        fullness = (
            1.0
            + 0.042 * max(0.0, -t)
            * math.exp(-((s - 0.47) / 0.37) ** 2)
        )

        x = w * lateral * fullness
        z = mid + h * t
        tone, pale = skin_values(s, t, h)
        ring.append(vertex(x, s, z, tone, pale))

    return ring


body.loft(
    vertex(0.0, 0.000, 0.448, 0.20, -0.012),
    [body_ring(p) for p in body_profile],
    vertex(0.0, 2.329, AXIS_Z, 0.0, -0.025)
)

# The rounded front cap begins 50 mm forward of the hinge.
# The main body also has a rounded extension behind the hinge.
tail.loft(
    vertex(0.0, 2.200, AXIS_Z, 0.0, -0.025),
    [body_ring(p) for p in tail_profile],
    vertex(0.0, 2.583, AXIS_Z, 0.0, -0.030)
)

# --------------------------------------------------------------------
# Foil sections. Rounded thicker leading edges, narrow trailing edges.
# Both surfaces are part of a closed shell.
# --------------------------------------------------------------------

FOIL_10 = [
    (0.000,  0.00),
    (0.085,  0.67),
    (0.285,  1.00),
    (0.555,  0.79),
    (0.810,  0.40),
    (1.000,  0.00),
    (0.810, -0.40),
    (0.555, -0.79),
    (0.285, -1.00),
    (0.085, -0.67),
]

FOIL_8 = [
    (0.000,  0.00),
    (0.125,  0.76),
    (0.370,  1.00),
    (0.735,  0.56),
    (1.000,  0.00),
    (0.735, -0.56),
    (0.370, -1.00),
    (0.125, -0.76),
]

FOIL_6 = [
    (0.000,  0.00),
    (0.205,  0.94),
    (0.595,  0.72),
    (1.000,  0.00),
    (0.595, -0.72),
    (0.205, -0.94),
]

# --------------------------------------------------------------------
# First dorsal. The free rear corner falls away from the body.
# The small recess in the trailing edge is an old fin nick.
# --------------------------------------------------------------------

dorsal_profile = [
    # Nominal height, leading station, trailing station, half thickness.
    (0.669, 0.849, 1.214, 0.064),
    (0.700, 0.872, 1.285, 0.064),
    (0.711, 0.902, 1.414, 0.061),
    (0.730, 0.946, 1.362, 0.058),
    (0.765, 0.985, 1.281, 0.052),
    (0.825, 1.023, 1.240, 0.043),
    (0.881, 1.061, 1.226, 0.035),
    (0.910, 1.085, 1.224, 0.030),
    (0.918, 1.092, 1.211, 0.029),
    (0.925, 1.097, 1.224, 0.028),
    (0.969, 1.135, 1.227, 0.022),
    (1.009, 1.176, 1.238, 0.015),
    (1.037, 1.210, 1.245, 0.009),
    (1.048, 1.229, 1.245, 0.004),
]

dorsal_rings = []

for zr, lead, trail, thickness in dorsal_profile:
    ring = []
    for f, q in FOIL_10:
        s = lead + f * (trail - lead)
        z = zr - 0.295 * max(0.0, s - 1.260)
        x = thickness * q

        # Characteristic pale free rear tip of the porbeagle dorsal.
        patch = s - (
            1.232
            + 0.86 * (zr - 0.700)
            + 1.5 * max(0.0, zr - 0.740)
        )
        patch = min(patch, 0.782 - zr)

        tone = 0.88 - 0.13 * f
        margin = max(0.0, (f - 0.78) / 0.22) * 0.46

        ring.append(vertex(x, s, z, tone, patch, 0.0, margin))

    dorsal_rings.append(ring)

body.loft(
    vertex(0.0, 1.041, 0.620, 0.86, -0.18),
    dorsal_rings,
    vertex(0.0, 1.241, 1.052, 0.81, -0.20, 0.0, 0.34),
    sharp_columns=(5,)
)

# --------------------------------------------------------------------
# Crescent caudal fin. The upper lobe is longer and has a subterminal
# notch. The broad central section encloses the end of the peduncle.
# --------------------------------------------------------------------

caudal_profile = [
    (0.007, 2.813, 2.837, 0.0036),
    (0.022, 2.763, 2.830, 0.0070),
    (0.061, 2.690, 2.804, 0.0110),
    (0.120, 2.600, 2.762, 0.0160),
    (0.190, 2.516, 2.716, 0.0220),
    (0.274, 2.441, 2.672, 0.0310),
    (0.332, 2.407, 2.648, 0.0430),
    (0.387, 2.350, 2.637, 0.0570),
    (0.425, 2.321, 2.633, 0.0660),
    (0.472, 2.340, 2.643, 0.0590),
    (0.535, 2.404, 2.673, 0.0440),
    (0.603, 2.446, 2.719, 0.0340),
    (0.680, 2.500, 2.778, 0.0260),
    (0.751, 2.568, 2.844, 0.0200),
    (0.800, 2.631, 2.894, 0.0165),
    (0.816, 2.650, 2.909, 0.0155),
    (0.822, 2.663, 2.898, 0.0150),
    (0.829, 2.670, 2.922, 0.0145),
    (0.850, 2.702, 2.945, 0.0130),
    (0.862, 2.721, 2.957, 0.0120),
    (0.874, 2.743, 2.924, 0.0110),
    (0.911, 2.822, 2.967, 0.0080),
    (0.942, 2.901, 2.990, 0.0055),
    (0.958, 2.964, 2.999, 0.0028),
]

caudal_rings = []

for z, lead, trail, thickness in caudal_profile:
    ring = []
    for f, q in FOIL_8:
        s = lead + (trail - lead) * f
        x = q * thickness

        vertical = (z - AXIS_Z) / 0.532
        tone = 0.36 + 0.42 * vertical + 0.09 * (1.0 - f)

        # Pale ventral continuation fades into the dark lower lobe.
        pale = min(
            0.395 - z,
            2.492 - s,
            0.048 - 0.145 * f
        )
        pale = min(pale, z - 0.245)

        margin = max(0.0, (f - 0.76) / 0.24) * 0.57
        ring.append(vertex(x, s, z, tone, pale, 0.0, margin))

    caudal_rings.append(ring)

tail.loft(
    vertex(0.0, 2.838, 0.000, 0.15, -0.20, 0.0, 0.37),
    caudal_rings,
    vertex(0.0, 3.000, 0.964, 0.76, -0.20, 0.0, 0.37),
    sharp_columns=(4,)
)

# --------------------------------------------------------------------
# Paired pectoral and pelvic fins.
# Spanwise sections carry camber, downward sweep and pale undersides.
# --------------------------------------------------------------------

pectoral_profile = [
    # Span, leading station, trailing station, height, half thickness.
    (0.163, 0.641, 0.914, 0.368, 0.046),
    (0.218, 0.661, 0.997, 0.338, 0.041),
    (0.265, 0.687, 1.021, 0.314, 0.036),
    (0.342, 0.741, 1.042, 0.287, 0.030),
    (0.438, 0.820, 1.073, 0.262, 0.024),
    (0.546, 0.914, 1.119, 0.236, 0.018),
    (0.649, 1.014, 1.171, 0.215, 0.013),
    (0.730, 1.109, 1.219, 0.204, 0.009),
    (0.776, 1.181, 1.245, 0.202, 0.005),
]

pelvic_profile = [
    (0.071, 1.457, 1.657, 0.326, 0.027),
    (0.110, 1.480, 1.735, 0.300, 0.025),
    (0.145, 1.516, 1.769, 0.276, 0.022),
    (0.194, 1.570, 1.774, 0.253, 0.017),
    (0.242, 1.632, 1.783, 0.235, 0.012),
    (0.277, 1.700, 1.794, 0.226, 0.006),
]


def paired_fin(builder, side, profile, foil, root, tip, pelvic=False):
    rows = []

    for span, lead, trail, zbase, thickness in profile:
        ring = []

        for f, q in foil:
            s = lead + (trail - lead) * f
            x = side * span

            camber = thickness * (
                0.19 * math.sin(PI * f)
                - 0.13 * f
            )
            z = zbase + camber + q * thickness

            if pelvic:
                tone = -0.15 + 0.29 * q
                pale = 0.010 - 0.042 * q - 0.012 * f
            else:
                tone = 0.22 + 0.27 * q
                pale = -0.043 * q - 0.008 - 0.009 * f

            # A dark border wraps around the leading and trailing edges.
            if f == 0.0 or f == 1.0:
                pale = -0.012

            margin = max(0.0, (f - 0.73) / 0.27) * 0.42
            ring.append(vertex(x, s, z, tone, pale, 0.0, margin))

        rows.append(ring)

    builder.loft(
        vertex(side * root[0], root[1], root[2], 0.0, -0.025),
        rows,
        vertex(side * tip[0], tip[1], tip[2],
               0.20, -0.020, 0.0, 0.39),
        sharp_columns=(len(foil) // 2,)
    )


for side in (-1.0, 1.0):
    paired_fin(
        body, side, pectoral_profile, FOIL_8,
        (0.115, 0.783, 0.390),
        (0.802, 1.250, 0.204)
    )
    paired_fin(
        body, side, pelvic_profile, FOIL_6,
        (0.048, 1.550, 0.346),
        (0.295, 1.800, 0.225),
        pelvic=True
    )

# --------------------------------------------------------------------
# Small second dorsal and anal fins.
# --------------------------------------------------------------------

second_dorsal_profile = [
    (0.505, 1.802, 1.950, 0.026),
    (0.535, 1.824, 2.011, 0.024),
    (0.549, 1.849, 2.018, 0.020),
    (0.571, 1.876, 1.969, 0.015),
    (0.599, 1.906, 1.956, 0.010),
    (0.613, 1.930, 1.955, 0.005),
]

anal_profile = [
    (0.375, 1.902, 2.050, 0.024),
    (0.348, 1.924, 2.096, 0.022),
    (0.333, 1.946, 2.107, 0.018),
    (0.311, 1.969, 2.069, 0.014),
    (0.285, 1.998, 2.056, 0.009),
    (0.274, 2.023, 2.054, 0.005),
]


def median_fin(profile, root_s, root_z, tip_s, tip_z, ventral=False):
    rings = []
    for z, lead, trail, thickness in profile:
        ring = []

        for f, q in FOIL_6:
            s = lead + (trail - lead) * f

            if ventral:
                tone = -0.29
                pale = 0.025 - 0.035 * f
            else:
                tone = 0.72 - 0.10 * f
                pale = -0.095

            ring.append(vertex(
                thickness * q, s, z,
                tone, pale, 0.0, 0.32 * f ** 4
            ))

        rings.append(ring)

    body.loft(
        vertex(0.0, root_s, root_z,
               -0.3 if ventral else 0.7,
               0.03 if ventral else -0.1),
        rings,
        vertex(0.0, tip_s, tip_z,
               -0.1 if ventral else 0.6,
               -0.012 if ventral else -0.1,
               0.0, 0.28),
        sharp_columns=(3,)
    )


median_fin(
    second_dorsal_profile,
    1.875, 0.474, 1.948, 0.619
)
median_fin(
    anal_profile,
    1.970, 0.400, 2.047, 0.268,
    ventral=True
)

# --------------------------------------------------------------------
# Caudal keels. The two overlapping primary sections rotate across
# each other. A shorter secondary keel sits below each primary keel.
# --------------------------------------------------------------------

def keel(builder, side, profile, start, end, secondary=False):
    rings = []

    for s, inside, outside, z, thick in profile:
        breadth = outside - inside
        tone = 0.065 if secondary else 0.16

        ring = [
            vertex(side * inside, s, z, tone, -0.035),
            vertex(side * (inside + breadth * 0.38),
                   s, z + thick, tone + 0.14, -0.045),
            vertex(side * outside, s, z,
                   tone + 0.04, -0.022, 0.0, 0.35),
            vertex(side * (inside + breadth * 0.38),
                   s, z - thick, tone - 0.12, -0.015),
        ]
        rings.append(ring)

    builder.loft(
        vertex(side * start[1], start[0], start[2], 0.12, -0.03),
        rings,
        vertex(side * end[1], end[0], end[2], 0.13, -0.03),
        sharp_columns=(2,)
    )


for side in (-1.0, 1.0):
    keel(
        body, side,
        [
            (2.073, 0.071, 0.104, 0.434, 0.009),
            (2.173, 0.062, 0.121, 0.434, 0.014),
            (2.251, 0.051, 0.126, 0.433, 0.013),
        ],
        (1.984, 0.085, 0.435),
        (2.299, 0.058, 0.433)
    )

    keel(
        tail, side,
        [
            (2.219, 0.038, 0.082, 0.432, 0.009),
            (2.257, 0.052, 0.127, 0.432, 0.013),
            (2.319, 0.048, 0.129, 0.432, 0.014),
            (2.405, 0.042, 0.115, 0.433, 0.012),
            (2.471, 0.031, 0.084, 0.436, 0.008),
        ],
        (2.201, 0.012, 0.432),
        (2.544, 0.028, 0.439)
    )

    keel(
        tail, side,
        [
            (2.378, 0.038, 0.074, 0.397, 0.0055),
            (2.432, 0.032, 0.089, 0.394, 0.0070),
            (2.481, 0.026, 0.074, 0.390, 0.0050),
        ],
        (2.344, 0.043, 0.402),
        (2.526, 0.022, 0.388),
        secondary=True
    )

# --------------------------------------------------------------------
# Eyes. The outer edge is buried in the head. The scleral rim, iris
# and pupil are differentiated entirely in the shared skin material.
# --------------------------------------------------------------------

def section_surface_x(profile, z):
    s, w, top, bottom = profile
    mid = (top + bottom) * 0.5
    h = (top - bottom) * 0.5
    t = max(-0.99999, min(0.99999, (z - mid) / h))

    a = math.acos(t)
    step = 2.0 * PI / 20.0
    j = min(9, int(a / step))
    a0 = j * step
    a1 = (j + 1) * step

    def point(theta):
        ct = math.cos(theta)
        fullness = (
            1.0
            + 0.042 * max(0.0, -ct)
            * math.exp(-((s - 0.47) / 0.37) ** 2)
        )
        return w * math.sin(theta) * fullness, ct

    x0, z0 = point(a0)
    x1, z1 = point(a1)
    f = (t - z0) / (z1 - z0)
    return x0 + f * (x1 - x0)


def skin_x(s, z):
    for a, b in zip(body_profile[:-1], body_profile[1:]):
        if a[0] <= s <= b[0]:
            f = (s - a[0]) / (b[0] - a[0])
            return (
                section_surface_x(a, z) * (1.0 - f)
                + section_surface_x(b, z) * f
            )
    return 0.0


eye_s = 0.284
eye_z = 0.472

for side in (-1.0, 1.0):
    rings = []

    for radius, rise, eye_value in [
        (0.0350, -0.0030, 0.000),
        (0.0295,  0.0030, 0.155),
        (0.0230,  0.0070, 0.355),
        (0.0160,  0.0105, 0.565),
    ]:
        ring = []

        for j in range(16):
            a = 2.0 * PI * j / 16.0
            s = eye_s + radius * math.cos(a)
            z = eye_z + radius * 0.956 * math.sin(a)
            x = side * (skin_x(s, z) + rise)
            ring.append(vertex(x, s, z, 0.19, -0.10, eye_value))

        rings.append(ring)

    center_x = skin_x(eye_s, eye_z)

    body.loft(
        vertex(side * (center_x - 0.036),
               eye_s, eye_z, 0.18, -0.10, 0.0),
        rings,
        vertex(side * (center_x + 0.0130),
               eye_s, eye_z, 0.18, -0.10, 1.0)
    )

# --------------------------------------------------------------------
# Shared bake material. All markings, countershading, eye colour,
# sensory pores, closed mouth, gills and old scratches feed a single
# Principled BSDF through the four bakeable channels.
# --------------------------------------------------------------------

material = bpy.data.materials.new("Porbeagle_WetSkin")
material.use_nodes = True
material.diffuse_color = (0.052, 0.081, 0.105, 1.0)

tree = material.node_tree
nodes = tree.nodes
links = tree.links
nodes.clear()

node_columns = {}
node_depths = {}


def new_node(node_type, label=""):
    n = nodes.new(node_type)
    if label:
        n.label = label
    return n


def connect(value, socket):
    if isinstance(value, bpy.types.NodeSocket):
        links.new(value, socket)
    else:
        socket.default_value = value


def math_node(operation, a, b=None, c=None, label=""):
    n = new_node("ShaderNodeMath", label)
    n.operation = operation
    connect(a, n.inputs[0])
    if b is not None:
        connect(b, n.inputs[1])
    if c is not None:
        connect(c, n.inputs[2])
    return n.outputs[0]


def add(a, b):
    return math_node('ADD', a, b)


def sub(a, b):
    return math_node('SUBTRACT', a, b)


def mul(a, b):
    return math_node('MULTIPLY', a, b)


def div(a, b):
    return math_node('DIVIDE', a, b)


def absolute(a):
    return math_node('ABSOLUTE', a)


def minimum(a, b):
    return math_node('MINIMUM', a, b)


def maximum(a, b):
    return math_node('MAXIMUM', a, b)


def square(a):
    return mul(a, a)


def clamp01(a):
    return minimum(1.0, maximum(0.0, a))


def mapping(value, low, high, out_low=0.0, out_high=1.0,
            smooth=False, label=""):
    n = new_node("ShaderNodeMapRange", label)
    n.data_type = 'FLOAT'
    n.interpolation_type = 'SMOOTHSTEP' if smooth else 'LINEAR'
    n.clamp = True
    connect(value, n.inputs[0])
    connect(low, n.inputs[1])
    connect(high, n.inputs[2])
    connect(out_low, n.inputs[3])
    connect(out_high, n.inputs[4])
    return n.outputs[0]


def smooth(value, low, high, label=""):
    return mapping(value, low, high, 0.0, 1.0, True, label)


def falloff(value, low, high):
    return mapping(value, low, high, 1.0, 0.0, True)


def mix_color(factor, a, b, label=""):
    n = new_node("ShaderNodeMix", label)
    n.data_type = 'RGBA'
    n.blend_type = 'MIX'
    n.clamp_factor = True

    factor_socket = next(
        sock for sock in n.inputs
        if sock.name == "Factor" and sock.enabled
    )
    a_socket = next(
        sock for sock in n.inputs
        if sock.name == "A" and sock.enabled
    )
    b_socket = next(
        sock for sock in n.inputs
        if sock.name == "B" and sock.enabled
    )
    result = next(
        sock for sock in n.outputs
        if sock.name == "Result" and sock.enabled
    )

    connect(factor, factor_socket)
    connect(a, a_socket)
    connect(b, b_socket)
    return result


def scale_color(color, scale, label=""):
    n = new_node("ShaderNodeVectorMath", label)
    n.operation = 'SCALE'
    connect(color, n.inputs[0])
    connect(scale, n.inputs["Scale"])
    return n.outputs["Vector"]


def attribute(name, vector=False):
    n = new_node("ShaderNodeAttribute", name)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name
    return n.outputs["Vector" if vector else "Fac"]


def noise(vector, scale, detail, roughness, distortion=0.0, label=""):
    n = new_node("ShaderNodeTexNoise", label)
    n.noise_dimensions = '3D'
    connect(vector, n.inputs["Vector"])
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = roughness
    n.inputs["Distortion"].default_value = distortion
    return n.outputs["Fac"]


def color_ramp(factor, stops, label=""):
    n = new_node("ShaderNodeValToRGB", label)
    ramp = n.color_ramp
    ramp.interpolation = 'EASE'

    ramp.elements[0].position = stops[0][0]
    ramp.elements[0].color = stops[0][1]
    ramp.elements[1].position = stops[-1][0]
    ramp.elements[1].color = stops[-1][1]

    for position, color in stops[1:-1]:
        elem = ramp.elements.new(position)
        elem.color = color

    connect(factor, n.inputs["Fac"])
    return n.outputs["Color"]


def rgba(r, g, b):
    return (r, g, b, 1.0)


rest = attribute("AnatomicalPosition", True)
tone = attribute("DorsalTone")
white_distance = attribute("Countershade")
eye_radius = attribute("EyeRadius")
fin_margin = attribute("FinMargin")

separate = new_node("ShaderNodeSeparateXYZ", "Anatomical axes")
connect(rest, separate.inputs[0])
X = separate.outputs["X"]
S = separate.outputs["Y"]
Z = separate.outputs["Z"]
AX = absolute(X)

broad = noise(rest, 3.8, 4.0, 0.62, 0.19, "Subtle skin marbling")
medium = noise(rest, 29.0, 4.0, 0.68, 0.12, "Pigment variation")
fine = noise(rest, 185.0, 2.8, 0.66, 0.06, "Dermal denticles")
micro = noise(rest, 730.0, 2.0, 0.58, 0.0, "Fine wet skin")

broad_c = sub(broad, 0.5)
medium_c = sub(medium, 0.5)
fine_c = sub(fine, 0.5)

# Blue-grey dorsal pigmentation and subdued silver lateral transition.
tone_var = add(tone, add(mul(broad_c, 0.15), mul(medium_c, 0.065)))
tone_map = mapping(tone_var, -0.65, 1.05)

back_color = color_ramp(
    tone_map,
    [
        (0.00, rgba(0.255, 0.301, 0.304)),
        (0.18, rgba(0.176, 0.226, 0.245)),
        (0.36, rgba(0.106, 0.154, 0.181)),
        (0.54, rgba(0.060, 0.101, 0.132)),
        (0.75, rgba(0.031, 0.061, 0.087)),
        (1.00, rgba(0.017, 0.034, 0.053)),
    ],
    "Slate blue dorsal skin"
)

belly_color = mix_color(
    mapping(broad, 0.20, 0.79),
    rgba(0.535, 0.582, 0.565),
    rgba(0.765, 0.785, 0.716),
    "Warm ivory ventral skin"
)

# A broken, uneven demarcation follows the body and fin anatomy.
ragged = add(
    mul(broad_c, 0.037),
    add(mul(medium_c, 0.048), mul(fine_c, 0.009))
)
pale_field = add(white_distance, ragged)
belly_mask = smooth(pale_field, -0.0055, 0.0065, "Ragged countershading")

skin = mix_color(
    belly_mask,
    back_color,
    belly_color,
    "Dorsal and ventral pigmentation"
)

variation = add(
    1.0,
    add(mul(medium_c, 0.115), mul(fine_c, 0.10))
)
skin = scale_color(skin, variation, "Natural skin variation")

# Slightly polished and desaturated fin margins.
margin_mask = mul(fin_margin, add(0.42, mul(medium, 0.58)))
skin = mix_color(
    mul(margin_mask, 0.29),
    skin,
    rgba(0.248, 0.286, 0.284),
    "Weathered fin margins"
)

# --------------------------------------------------------------------
# Five gently curved gill slits on each flank.
# Their tapered dark grooves are paired with a raised posterior lip.
# --------------------------------------------------------------------

gill_v = div(sub(Z, 0.444), 0.109)
gill_curve = add(mul(square(gill_v), 0.025), mul(gill_v, 0.008))
gill_u = div(sub(sub(S, 0.466), gill_curve), 0.0465)

gill_index = minimum(
    4.0,
    maximum(0.0, math_node('ROUND', gill_u))
)
gill_delta = mul(sub(gill_u, gill_index), 0.0465)
gill_height = div(gill_v, sub(1.0, mul(gill_index, 0.048)))

gill_taper = mul(square(gill_height), 0.0067)
gill_distance = add(absolute(gill_delta), gill_taper)

gill_mask = falloff(gill_distance, 0.0020, 0.0071)
gill_shadow = falloff(gill_distance, 0.0040, 0.0130)
gill_lip = falloff(
    add(absolute(sub(gill_delta, 0.0084)), gill_taper),
    0.0010, 0.0054
)

skin = mix_color(
    mul(gill_shadow, 0.46),
    skin,
    rgba(0.023, 0.039, 0.044),
    "Gill recess shading"
)
skin = mix_color(
    mul(gill_lip, 0.39),
    skin,
    rgba(0.230, 0.268, 0.266),
    "Gill cover edges"
)
skin = mix_color(
    gill_mask,
    skin,
    rgba(0.006, 0.011, 0.014),
    "Five closed gill grooves"
)

# --------------------------------------------------------------------
# Closed jaw seam. The seam runs under the cone of the snout and
# sweeps back to the corners of the mouth.
# --------------------------------------------------------------------

jaw_line = add(
    sub(0.362, mul(0.020, smooth(S, 0.218, 0.325))),
    sub(
        mul(0.007, smooth(S, 0.320, 0.397)),
        mul(0.010, smooth(S, 0.400, 0.438))
    )
)

jaw_plane = sub(Z, jaw_line)
jaw_front = add(
    sub(0.224, S),
    mul(square(AX), 0.90)
)
jaw_signed = maximum(jaw_plane, jaw_front)
jaw_distance = absolute(jaw_signed)

jaw_extent = mul(
    smooth(S, 0.213, 0.235),
    falloff(S, 0.407, 0.434)
)

mouth = mul(
    falloff(jaw_distance, 0.0011, 0.0039),
    jaw_extent
)
mouth_shadow = mul(
    falloff(jaw_distance, 0.0020, 0.0085),
    jaw_extent
)
lower_lip = mul(
    falloff(absolute(add(jaw_signed, 0.0058)), 0.0008, 0.0048),
    jaw_extent
)

skin = mix_color(
    mul(mouth_shadow, 0.47),
    skin,
    rgba(0.105, 0.121, 0.112),
    "Closed jaw crease"
)
skin = mix_color(
    mul(lower_lip, 0.22),
    skin,
    rgba(0.755, 0.745, 0.663),
    "Lower lip"
)
skin = mix_color(
    mouth,
    skin,
    rgba(0.010, 0.015, 0.015),
    "Mouth seam"
)

# Paired oblique nostrils on the underside of the snout.
nostril_x = sub(AX, 0.087)
nostril_s = add(sub(S, 0.143), mul(nostril_x, 0.62))

nostril_distance = add(
    square(div(nostril_x, 0.015)),
    square(div(nostril_s, 0.0055))
)
nostril = mul(
    falloff(nostril_distance, 0.20, 1.18),
    falloff(Z, 0.435, 0.450)
)
skin = mix_color(
    nostril, skin,
    rgba(0.012, 0.018, 0.019),
    "Nasal openings"
)

# Sparse sensory pores around the lower snout.
pores_node = new_node("ShaderNodeTexVoronoi", "Ampullary pores")
pores_node.voronoi_dimensions = '3D'
pores_node.feature = 'F1'
pores_node.distance = 'EUCLIDEAN'
connect(rest, pores_node.inputs["Vector"])
pores_node.inputs["Scale"].default_value = 79.0
pores_node.inputs["Randomness"].default_value = 0.94

pores = mul(
    falloff(pores_node.outputs["Distance"], 0.045, 0.135),
    mul(
        falloff(S, 0.205, 0.355),
        falloff(Z, 0.452, 0.492)
    )
)
skin = mix_color(
    mul(pores, 0.63), skin,
    rgba(0.073, 0.094, 0.096),
    "Sensory pore pigmentation"
)

# A restrained lateral line follows the changing body profile.
lateral_z = add(
    0.450,
    add(
        mul(0.026, smooth(S, 0.46, 0.95)),
        mul(-0.041, smooth(S, 1.04, 2.24))
    )
)
lateral_dist = absolute(
    add(sub(Z, lateral_z), mul(broad_c, 0.009))
)
lateral = mul(
    falloff(lateral_dist, 0.0007, 0.0029),
    mul(
        smooth(S, 0.680, 0.910),
        falloff(S, 2.100, 2.315)
    )
)
skin = mix_color(
    mul(lateral, 0.125),
    skin,
    rgba(0.270, 0.309, 0.312),
    "Subtle lateral line"
)

# --------------------------------------------------------------------
# Healed pale scratches. Each is a tapered, slightly curved pigment
# mark defined in anatomical coordinates, with no open tissue.
# --------------------------------------------------------------------

def old_scratch(s0, z0, length, rise, width, bow,
                side=0, fin=False):
    t = div(sub(S, s0), length)
    tc = clamp01(t)
    arch = mul(4.0, mul(tc, sub(1.0, tc)))

    line = add(
        z0,
        add(
            mul(tc, rise),
            add(mul(arch, bow), mul(fine_c, 0.0013))
        )
    )

    distance = absolute(sub(Z, line))
    effective_width = mul(
        width,
        add(0.12, mul(0.88, arch))
    )

    coverage = falloff(
        div(distance, maximum(effective_width, 0.0001)),
        0.23, 1.12
    )

    end_mask = mul(
        smooth(t, 0.0, 0.068),
        falloff(t, 0.928, 1.0)
    )

    if fin:
        surface_mask = falloff(AX, 0.065, 0.095)
    elif side > 0:
        surface_mask = smooth(X, 0.075, 0.132)
    elif side < 0:
        surface_mask = smooth(mul(X, -1.0), 0.075, 0.132)
    else:
        surface_mask = smooth(AX, 0.075, 0.132)

    return mul(
        mul(coverage, end_mask),
        mul(surface_mask, add(0.52, mul(medium, 0.48)))
    )


scratch_specs = [
    (0.782, 0.510, 0.164,  0.052, 0.0021,  0.0045,  1, False),
    (0.806, 0.502, 0.119,  0.037, 0.0014,  0.0020,  1, False),
    (1.273, 0.496, 0.193, -0.071, 0.0024, -0.0040, -1, False),
    (1.297, 0.508, 0.111, -0.045, 0.0015, -0.0020, -1, False),
    (1.607, 0.480, 0.102,  0.014, 0.0015,  0.0030,  1, False),
    (1.078, 0.837, 0.090,  0.058, 0.0017,  0.0035,  0, True),
]

scars = 0.0
for spec in scratch_specs:
    scars = maximum(scars, old_scratch(*spec))

skin = mix_color(
    mul(scars, 0.61),
    skin,
    rgba(0.435, 0.479, 0.454),
    "Old healed scratches"
)

# A little pale wear on the cut edges of the two fin nicks.
dorsal_nick = mul(
    falloff(
        add(square(div(sub(S, 1.215), 0.012)),
            square(div(sub(Z, 0.918), 0.009))),
        0.25, 1.6
    ),
    falloff(AX, 0.025, 0.052)
)
tail_nick = mul(
    falloff(
        add(square(div(sub(S, 2.905), 0.015)),
            square(div(sub(Z, 0.822), 0.010))),
        0.25, 1.5
    ),
    falloff(AX, 0.020, 0.044)
)

nick_wear = maximum(dorsal_nick, tail_nick)
skin = mix_color(
    mul(nick_wear, 0.38),
    skin,
    rgba(0.321, 0.372, 0.368),
    "Pale healed fin edges"
)

# --------------------------------------------------------------------
# Dark eye with a muted slate iris, deep pupil and wet corneal finish.
# --------------------------------------------------------------------

eye_mask = smooth(eye_radius, 0.025, 0.140)
eye_color = color_ramp(
    eye_radius,
    [
        (0.000, rgba(0.080, 0.100, 0.106)),
        (0.140, rgba(0.010, 0.016, 0.017)),
        (0.245, rgba(0.024, 0.034, 0.034)),
        (0.354, rgba(0.076, 0.087, 0.075)),
        (0.420, rgba(0.037, 0.051, 0.049)),
        (0.505, rgba(0.010, 0.016, 0.017)),
        (0.565, rgba(0.002, 0.004, 0.005)),
        (1.000, rgba(0.0015, 0.0025, 0.0035)),
    ],
    "Dark porbeagle eye"
)

skin = mix_color(eye_mask, skin, eye_color, "Eye and skin")

# --------------------------------------------------------------------
# Wet skin roughness and fine surface relief.
# --------------------------------------------------------------------

rough_skin = add(
    0.264,
    add(
        mul(broad_c, 0.096),
        add(mul(fine_c, 0.105), mul(belly_mask, 0.036))
    )
)

rough_skin = add(
    rough_skin,
    add(
        mul(scars, 0.074),
        add(mul(gill_mask, 0.044), mul(fin_margin, 0.022))
    )
)

roughness = add(
    mul(rough_skin, sub(1.0, eye_mask)),
    mul(eye_mask, 0.085)
)

micro_height = add(
    mul(fine, 0.24),
    mul(micro, 0.76)
)

micro_bump = new_node("ShaderNodeBump", "Fine dermal denticles")
micro_bump.inputs["Distance"].default_value = 0.00019
connect(mul(0.26, sub(1.0, eye_mask)), micro_bump.inputs["Strength"])
connect(micro_height, micro_bump.inputs["Height"])

relief = add(
    0.50,
    add(
        mul(gill_lip, 0.23),
        add(
            mul(lower_lip, 0.075),
            add(
                mul(gill_mask, -0.46),
                add(
                    mul(mouth, -0.30),
                    add(
                        mul(nostril, -0.34),
                        add(mul(pores, -0.058), mul(scars, -0.018))
                    )
                )
            )
        )
    )
)

detail_bump = new_node("ShaderNodeBump", "Gills and facial relief")
detail_bump.inputs["Strength"].default_value = 0.85
detail_bump.inputs["Distance"].default_value = 0.0050
connect(relief, detail_bump.inputs["Height"])
connect(micro_bump.outputs["Normal"], detail_bump.inputs["Normal"])

principled = new_node("ShaderNodeBsdfPrincipled", "Wet porbeagle skin")
connect(skin, principled.inputs["Base Color"])
principled.inputs["Metallic"].default_value = 0.0
connect(roughness, principled.inputs["Roughness"])
connect(detail_bump.outputs["Normal"], principled.inputs["Normal"])

output = new_node("ShaderNodeOutputMaterial", "Surface")
connect(principled.outputs["BSDF"], output.inputs["Surface"])

# Arrange the procedural graph by dependency depth.
def depth_of(n):
    key = n.name
    if key in node_depths:
        return node_depths[key]

    depth = 0
    for socket in n.inputs:
        for link in socket.links:
            depth = max(depth, depth_of(link.from_node) + 1)

    node_depths[key] = depth
    return depth


for n in nodes:
    depth = depth_of(n)
    row = node_columns.get(depth, 0)
    n.location = (depth * 235.0, -row * 285.0)
    node_columns[depth] = row + 1

# --------------------------------------------------------------------
# Final scene. Exactly two mesh objects and one shared material.
# No subdivision, UVs, unapplied modifiers or auxiliary objects.
# --------------------------------------------------------------------

total_triangles = len(body.triangles) + len(tail.triangles)
assert total_triangles <= 3000, total_triangles

porbeagle = body.build("Porbeagle", BODY_ORIGIN, material)
moving_tail = tail.build("Move_Tail", HINGE, material)

moving_tail.parent = porbeagle
moving_tail.matrix_parent_inverse = mathutils.Matrix.Identity(4)
moving_tail.location = HINGE
moving_tail.rotation_mode = 'XYZ'
moving_tail.rotation_euler = (0.0, 0.0, 0.0)

# Both objects share their rest-space texture coordinates and material.
# Local Z rotation on Move_Tail provides the lateral swimming stroke.

porbeagle.data.calc_loop_triangles()
moving_tail.data.calc_loop_triangles()

assert (
    len(porbeagle.data.loop_triangles)
    + len(moving_tail.data.loop_triangles)
) <= 3000

assert len(porbeagle.data.uv_layers) == 0
assert len(moving_tail.data.uv_layers) == 0

bpy.context.view_layer.update()
