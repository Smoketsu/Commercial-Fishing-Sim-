import bpy
import bmesh
import mathutils
import math
import random

random.seed(73149)

# Porbeagle, Lamna nasus
# Metres, Z up. Anatomical station s runs aft from the nose.
# The articulated caudal section rotates about local Z.

V = mathutils.Vector
PI = math.pi
RAD = PI / 180.0
AXIS_Z = 0.432
HINGE = V((0.0, 0.750, AXIS_Z))
ORIGIN = V((0.0, 0.0, 0.0))

# --------------------------------------------------------------------
# Scalar utilities
# --------------------------------------------------------------------

def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def lerp(a, b, t):
    return a + (b - a) * t


def ease(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def gaussian(x, center, width):
    return math.exp(-((x - center) / width) ** 2)


def interpolate_profile(profile, s):
    if s <= profile[0][0]:
        return profile[0][1:]
    if s >= profile[-1][0]:
        return profile[-1][1:]

    for i in range(len(profile) - 1):
        a = profile[i]
        b = profile[i + 1]

        if a[0] <= s <= b[0]:
            p = profile[max(0, i - 1)]
            q = profile[min(len(profile) - 1, i + 2)]
            length = b[0] - a[0]
            t = (s - a[0]) / length
            t2 = t * t
            t3 = t2 * t

            result = []

            for k in range(1, len(a)):
                m0 = (b[k] - p[k]) / (b[0] - p[0])
                m1 = (q[k] - a[k]) / (q[0] - a[0])

                value = (
                    (2.0 * t3 - 3.0 * t2 + 1.0) * a[k]
                    + (t3 - 2.0 * t2 + t) * length * m0
                    + (-2.0 * t3 + 3.0 * t2) * b[k]
                    + (t3 - t2) * length * m1
                )
                result.append(value)

            return tuple(result)

    return profile[-1][1:]


# --------------------------------------------------------------------
# Anatomy
#
# Station, half breadth, dorsal height, ventral height.
# --------------------------------------------------------------------

body_profile = [
    (0.014, 0.028, 0.466, 0.432),
    (0.044, 0.057, 0.482, 0.414),
    (0.094, 0.091, 0.504, 0.395),
    (0.155, 0.124, 0.526, 0.379),
    (0.228, 0.153, 0.550, 0.360),
    (0.254, 0.160, 0.559, 0.334),
    (0.302, 0.174, 0.576, 0.305),
    (0.351, 0.186, 0.591, 0.284),
    (0.445, 0.207, 0.622, 0.247),
    (0.550, 0.222, 0.649, 0.218),
    (0.607, 0.231, 0.663, 0.202),
    (0.680, 0.240, 0.680, 0.184),
    (0.800, 0.249, 0.702, 0.163),
    (0.920, 0.252, 0.714, 0.151),
    (1.040, 0.251, 0.716, 0.149),
    (1.155, 0.246, 0.708, 0.158),
    (1.266, 0.232, 0.689, 0.175),
    (1.404, 0.209, 0.657, 0.206),
    (1.500, 0.190, 0.632, 0.233),
    (1.650, 0.161, 0.587, 0.277),
    (1.780, 0.136, 0.556, 0.317),
    (1.870, 0.121, 0.541, 0.336),
    (1.975, 0.107, 0.530, 0.351),
    (2.070, 0.097, 0.522, 0.360),
    (2.162, 0.090, 0.510, 0.362),
    (2.220, 0.083, 0.504, 0.364),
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

# The cross section concentrates vertices across the rounded back.
# Near the caudal peduncle the same topology follows the raised keels.

BODY_ANGLES = [
    0.0, 11.0, 24.0, 39.0, 55.0, 71.0, 86.0,
    100.0, 115.0, 133.0, 148.0, 164.0, 180.0
]

STALK_ANGLES = [
    0.0, 16.0, 33.0, 54.0, 73.0, 84.0, 90.0,
    96.0, 106.0, 119.0, 140.0, 160.0, 180.0
]


def angular_position(s, j):
    j %= 24
    sign = 1.0 if j <= 12 else -1.0
    k = j if j <= 12 else 24 - j
    blend = ease(1.975, 2.220, s)
    return sign * lerp(BODY_ANGLES[k], STALK_ANGLES[k], blend)


def keel_amplitude(s, moving=False):
    if moving:
        return (
            0.0235
            * ease(2.200, 2.257, s)
            * (1.0 - ease(2.336, 2.525, s))
        )

    return (
        0.0230
        * ease(1.985, 2.233, s)
        * (1.0 - ease(2.252, 2.326, s))
    )


def skin_values(s, t, h):
    boundary = (
        -0.245
        - 0.060 * gaussian(s, 0.65, 0.31)
        + 0.052 * gaussian(s, 1.32, 0.42)
        - 0.090 * gaussian(s, 2.18, 0.33)
    )
    return t, (boundary - t) * max(h, 0.045)


def section_point(s, angle, moving=False):
    profile = tail_profile if moving else body_profile
    w, top, bottom = interpolate_profile(profile, s)
    mid = (top + bottom) * 0.5
    h = (top - bottom) * 0.5

    a = angle * RAD
    t = math.cos(a)
    side = math.sin(a)

    fullness = (
        1.0
        + 0.042 * max(0.0, -t)
        * gaussian(s, 0.47, 0.37)
    )

    x = w * side * fullness
    z = mid + h * t

    # Low continuous horizontal ridges sculpted into the body itself.
    # The cross section is rounded above and below the crest.
    ridge_amp = keel_amplitude(s, moving)
    angle_from_side = abs(math.degrees(math.asin(clamp(t, -1.0, 1.0))))
    section_weight = math.exp(-((angle_from_side / 9.5) ** 2))

    if abs(side) > 0.000001:
        x += math.copysign(ridge_amp * section_weight, side)

    # A restrained secondary swelling on the rear stalk.
    if moving:
        secondary = (
            0.0054
            * ease(2.345, 2.418, s)
            * (1.0 - ease(2.434, 2.508, s))
            * math.exp(-((t + 0.265) / 0.115) ** 2)
        )
        if abs(side) > 0.000001:
            x += math.copysign(secondary, side)

    ridge = clamp(
        (ridge_amp / 0.0235)
        * math.exp(-((angle_from_side / 18.5) ** 2))
    )

    tone, pale = skin_values(s, t, h)
    tone = lerp(tone, 0.58 + 0.18 * t, ridge)
    pale = lerp(pale, -0.105, ridge)

    return (
        V((x, s - 1.5, z)),
        (tone, pale, 0.0, 0.0, ridge)
    )


def surface_normal(s, a):
    ds = 0.00025
    da = 0.055

    left = section_point(s - ds, a)[0]
    right = section_point(s + ds, a)[0]
    low = section_point(s, a - da)[0]
    high = section_point(s, a + da)[0]

    n = (high - low).cross(right - left)

    if n.length_squared < 1.0e-15:
        return V((0.0, 0.0, 1.0))

    return n.normalized()


def angle_for_height(s, z, side):
    w, top, bottom = interpolate_profile(body_profile, s)
    t = (z - 0.5 * (top + bottom)) / (0.5 * (top - bottom))
    return side * math.degrees(math.acos(clamp(t, -0.9999, 0.9999)))


def point(x, s, z, tone=0.5, pale=-0.20,
          eye=0.0, edge=0.0, ridge=0.0):
    return (
        V((x, s - 1.5, z)),
        (float(tone), float(pale), float(eye), float(edge), float(ridge))
    )


# --------------------------------------------------------------------
# Mesh construction
#
# The body and the fin roots share vertices. Openings in the body
# surface are bridged to the flared anatomical root of each fin.
# --------------------------------------------------------------------

class MeshBuilder:
    def __init__(self):
        self.positions = []
        self.values = []
        self.faces = []
        self.sharp = set()
        self.normal_overrides = {}

    def add(self, item, normal=None):
        index = len(self.positions)
        self.positions.append(item[0].copy())
        self.values.append(tuple(item[1]))

        if normal is not None:
            self.normal_overrides[index] = normal.normalized()

        return index

    def triangle(self, a, b, c):
        if a == b or b == c or c == a:
            return

        p, q, r = self.positions[a], self.positions[b], self.positions[c]
        assert (q - p).cross(r - p).length_squared > 1.0e-22
        self.faces.append((a, b, c))

    def quad(self, a, b, c, d):
        p = self.positions

        d_ac = (p[a] - p[c]).length_squared
        d_bd = (p[b] - p[d]).length_squared

        if d_ac <= d_bd:
            self.triangle(a, b, c)
            self.triangle(a, c, d)
        else:
            self.triangle(a, b, d)
            self.triangle(b, c, d)

    def sharp_edge(self, a, b):
        self.sharp.add(tuple(sorted((a, b))))

    def bridge(self, row_a, row_b, sharp_column=None):
        assert len(row_a) == len(row_b)
        count = len(row_a)

        for j in range(count):
            k = (j + 1) % count
            self.quad(row_a[j], row_a[k], row_b[k], row_b[j])

        if sharp_column is not None:
            self.sharp_edge(row_a[sharp_column], row_b[sharp_column])

    def cap(self, row, end, sharp_column=None):
        count = len(row)
        for j in range(count):
            self.triangle(row[j], row[(j + 1) % count], end)

        if sharp_column is not None:
            self.sharp_edge(row[sharp_column], end)

    def annulus(self, outer, inner):
        # Both loops are clockwise in their local anatomical chart.
        # Dynamic programming finds a short, non-folding triangulation
        # between loops with different vertex counts.

        n = len(outer)
        m = len(inner)

        def signed_area(a, b, c):
            return (
                (b[0] - a[0]) * (c[1] - a[1])
                - (b[1] - a[1]) * (c[0] - a[0])
            )

        def distance2(a, b):
            return (
                (a[0] - b[0]) ** 2
                + (a[1] - b[1]) ** 2
            )

        inf = float("inf")
        cost = [[inf for j in range(m + 1)] for i in range(n + 1)]
        previous = [[None for j in range(m + 1)] for i in range(n + 1)]

        cost[0][0] = 0.0

        for i in range(n + 1):
            for j in range(m + 1):
                if cost[i][j] == inf:
                    continue

                oi, op = outer[i % n]
                ij, ip = inner[j % m]

                if i < n:
                    ok, oq = outer[(i + 1) % n]
                    area = signed_area(op, oq, ip)

                    if area < -1.0e-12:
                        penalty = distance2(oq, ip)
                        proposal = cost[i][j] + penalty

                        if proposal < cost[i + 1][j]:
                            cost[i + 1][j] = proposal
                            previous[i + 1][j] = (
                                i, j, (oi, ok, ij)
                            )

                if j < m:
                    ik, iq = inner[(j + 1) % m]
                    area = signed_area(ip, iq, op)

                    if area > 1.0e-12:
                        penalty = distance2(op, iq)
                        proposal = cost[i][j] + penalty

                        if proposal < cost[i][j + 1]:
                            cost[i][j + 1] = proposal
                            previous[i][j + 1] = (
                                i, j, (oi, ik, ij)
                            )

        assert previous[n][m] is not None, "Unbridgeable anatomical opening"

        i, j = n, m

        while i or j:
            i0, j0, tri = previous[i][j]
            self.triangle(*tri)
            i, j = i0, j0

    def orient(self):
        # Propagate winding over each connected closed shell, then use
        # the enclosed volume to choose its outward orientation.

        edge_faces = {}

        for fi, face in enumerate(self.faces):
            for j in range(3):
                a = face[j]
                b = face[(j + 1) % 3]
                key = tuple(sorted((a, b)))
                edge_faces.setdefault(key, []).append((fi, a < b))

        for key, linked in edge_faces.items():
            assert len(linked) == 2, (
                "Non-manifold edge", key, len(linked)
            )

        adjacency = [[] for face in self.faces]

        for linked in edge_faces.values():
            (i, d0), (j, d1) = linked
            flip = d0 == d1
            adjacency[i].append((j, flip))
            adjacency[j].append((i, flip))

        orientation = {}
        result = list(self.faces)

        for start in range(len(self.faces)):
            if start in orientation:
                continue

            stack = [start]
            orientation[start] = False
            component = []

            while stack:
                fi = stack.pop()
                component.append(fi)

                for other, flip in adjacency[fi]:
                    expected = orientation[fi] ^ flip

                    if other not in orientation:
                        orientation[other] = expected
                        stack.append(other)
                    else:
                        assert orientation[other] == expected

            ref = self.positions[self.faces[start][0]]
            volume6 = 0.0

            for fi in component:
                a, b, c = self.faces[fi]

                if orientation[fi]:
                    b, c = c, b

                result[fi] = (a, b, c)

                p = self.positions[a] - ref
                q = self.positions[b] - ref
                r = self.positions[c] - ref

                volume6 += p.dot(q.cross(r))

            assert abs(volume6) > 1.0e-12

            if volume6 < 0.0:
                for fi in component:
                    a, b, c = result[fi]
                    result[fi] = (a, c, b)

        self.faces = result

    def build(self, name, origin, material):
        self.orient()

        # Remove unused grid vertices inside the welded openings.
        used = sorted({i for f in self.faces for i in f})
        remap = {old: new for new, old in enumerate(used)}

        positions = [
            tuple(self.positions[i] - origin)
            for i in used
        ]

        faces = [
            tuple(remap[i] for i in face)
            for face in self.faces
        ]

        sharp = {
            tuple(sorted((remap[a], remap[b])))
            for a, b in self.sharp
            if a in remap and b in remap
        }

        mesh = bpy.data.meshes.new(name + "_Mesh")
        mesh.from_pydata(positions, [], faces)
        mesh.update()

        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.verts.ensure_lookup_table()
        bm.verts.index_update()

        for f in bm.faces:
            f.smooth = True

        for e in bm.edges:
            a, b = e.verts[0].index, e.verts[1].index
            e.smooth = tuple(sorted((a, b))) not in sharp
            assert e.is_manifold

        bm.normal_update()
        bm.to_mesh(mesh)
        bm.free()

        assert len(mesh.vertices) == len(used)

        attribute_names = (
            "DorsalTone",
            "Countershade",
            "EyeRadius",
            "FinMargin",
            "KeelBlend"
        )

        for column, attribute_name in enumerate(attribute_names):
            attr = mesh.attributes.new(
                name=attribute_name,
                type='FLOAT',
                domain='POINT'
            )
            attr.data.foreach_set(
                "value",
                [self.values[i][column] for i in used]
            )

        rest = mesh.attributes.new(
            name="AnatomicalPosition",
            type='FLOAT_VECTOR',
            domain='POINT'
        )

        coordinates = []
        for i in used:
            p = self.positions[i]
            coordinates.extend((p.x, p.y + 1.5, p.z))

        rest.data.foreach_set("vector", coordinates)

        mesh.materials.append(material)
        mesh.update()

        # Analytic skin normals preserve the tangent across flared roots
        # and prevent shading seams at the shallow orbital sockets.
        custom = {
            remap[i]: tuple(n)
            for i, n in self.normal_overrides.items()
            if i in remap
        }

        if custom:
            loop_normals = [
                custom.get(loop.vertex_index, (0.0, 0.0, 0.0))
                for loop in mesh.loops
            ]
            mesh.normals_split_custom_set(loop_normals)

        mesh.update()

        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = origin

        return obj


body = MeshBuilder()
tail = MeshBuilder()

# --------------------------------------------------------------------
# Main body grid and anatomical openings.
# Angles measured from the spine toward positive X.
# --------------------------------------------------------------------

openings = {
    "Dorsal": (12, 17, -2, 2),
    "SecondDorsal": (20, 23, -2, 2),
    "Anal": (21, 24, 10, 14),
    "PectoralR": (10, 15, 6, 9),
    "PectoralL": (10, 15, -9, -6),
    "PelvicR": (17, 20, 8, 11),
    "PelvicL": (17, 20, -11, -8),
    "EyeR": (4, 7, 3, 7),
    "EyeL": (4, 7, -7, -3),
}

body_grid = []

for i, profile in enumerate(body_profile):
    s = profile[0]
    ring = []

    for j in range(24):
        a = angular_position(s, j)
        item = section_point(s, a)

        # Keep the original tapered end sections naturally rounded.
        normal = None
        if 2 <= i <= 24:
            normal = surface_normal(s, a)

        ring.append(body.add(item, normal))

    body_grid.append(ring)


def body_cell_removed(i, j):
    for i0, i1, j0, j1 in openings.values():
        if i0 <= i < i1:
            for k in range(j0, j1):
                if k % 24 == j % 24:
                    return True
    return False


for i in range(len(body_grid) - 1):
    for j in range(24):
        if body_cell_removed(i, j):
            continue

        k = (j + 1) % 24
        body.quad(
            body_grid[i][j],
            body_grid[i][k],
            body_grid[i + 1][k],
            body_grid[i + 1][j]
        )

nose = body.add(point(0.0, 0.0, 0.448, 0.20, -0.012))
body_end = body.add(point(0.0, 2.329, AXIS_Z, 0.08, -0.035))

body.cap(body_grid[0], nose)
body.cap(body_grid[-1], body_end)


def unwrapped_angle(s, j):
    angle = angular_position(s, j)
    expected = j * 15.0

    while angle - expected > 180.0:
        angle -= 360.0
    while angle - expected < -180.0:
        angle += 360.0

    return angle


def opening_boundary(name, center_angle, direction, scale):
    i0, i1, j0, j1 = openings[name]

    def chart(i, j):
        s = body_profile[i][0]
        angle = unwrapped_angle(s, j)
        return (
            body_grid[i][j % 24],
            (s, direction * (angle - center_angle) * RAD * scale)
        )

    # Positive chart height is the upper surface of each foil.
    j_hi = j1 if direction > 0 else j0
    j_lo = j0 if direction > 0 else j1
    step = 1 if direction > 0 else -1

    candidates = list(range(j0, j1 + 1))
    j_mid = min(
        candidates,
        key=lambda j: abs(chart(i0, j)[1][1])
    )

    loop = []

    for j in range(j_mid, j_hi, step):
        loop.append(chart(i0, j))

    for i in range(i0, i1):
        loop.append(chart(i, j_hi))

    for j in range(j_hi, j_lo, -step):
        loop.append(chart(i1, j))

    for i in range(i1, i0, -1):
        loop.append(chart(i, j_lo))

    for j in range(j_lo, j_mid, step):
        loop.append(chart(i0, j))

    return loop


# --------------------------------------------------------------------
# Rounded rotating peduncle.
# Its front pole reaches 50 mm forward of the hinge.
# --------------------------------------------------------------------

tail_grid = []

for profile in tail_profile:
    s = profile[0]
    row = []

    for j in range(24):
        k = j if j <= 12 else 24 - j
        a = STALK_ANGLES[k] * (1.0 if j <= 12 else -1.0)
        row.append(tail.add(section_point(s, a, True)))

    tail_grid.append(row)

for a, b in zip(tail_grid[:-1], tail_grid[1:]):
    tail.bridge(a, b)

tail_front = tail.add(point(0.0, 2.200, AXIS_Z, 0.10, -0.040))
tail_end = tail.add(point(0.0, 2.583, AXIS_Z, 0.20, -0.060))

tail.cap(tail_grid[0], tail_front)
tail.cap(tail_grid[-1], tail_end)

# --------------------------------------------------------------------
# Hydrodynamic foil sections.
# --------------------------------------------------------------------

FOIL_10 = [
    (0.000,  0.00),
    (0.085,  0.67),
    (0.285,  1.00),
    (0.555,  0.79),
    (0.810,  0.39),
    (1.000,  0.00),
    (0.810, -0.39),
    (0.555, -0.79),
    (0.285, -1.00),
    (0.085, -0.67),
]

FOIL_8 = [
    (0.000,  0.00),
    (0.125,  0.76),
    (0.370,  1.00),
    (0.735,  0.54),
    (1.000,  0.00),
    (0.735, -0.54),
    (0.370, -1.00),
    (0.125, -0.76),
]

FOIL_6 = [
    (0.000,  0.00),
    (0.205,  0.96),
    (0.635,  0.56),
    (1.000,  0.00),
    (0.635, -0.56),
    (0.205, -0.96),
]

PELVIC_FOIL = [
    (0.000,  0.00),
    (0.215,  0.98),
    (0.665,  0.39),
    (1.000,  0.00),
    (0.665, -0.39),
    (0.215, -0.98),
]


def welded_root(name, foil, lead, trail, center_angle,
                half_angle, direction, scale):
    outline = opening_boundary(
        name, center_angle, direction, scale
    )

    inner = []
    ids = []

    for f, q in foil:
        s = lerp(lead, trail, f)
        a = center_angle + direction * half_angle * q

        index = body.add(
            section_point(s, a),
            surface_normal(s, a)
        )

        ids.append(index)
        inner.append((index, (s, q * half_angle * RAD * scale)))

    body.annulus(outline, inner)
    return ids


def curved_root_row(foil, lead, trail, center_angle,
                    half_angle, direction, lift,
                    target_tone, target_pale, blend):
    row = []

    for f, q in foil:
        s = lerp(lead, trail, f)
        a = center_angle + direction * half_angle * q
        p, values = section_point(s, a)
        n = surface_normal(s, a)

        p += n * lift

        tone = lerp(values[0], target_tone(f, q), blend)
        pale = lerp(values[1], target_pale(f, q), blend)

        row.append(body.add((
            p, (tone, pale, 0.0, 0.0, 0.0)
        )))

    return row


# --------------------------------------------------------------------
# First dorsal fin.
# The first two rings form a continuous flared fillet from the back.
# The posterior corner is free, pale, and slightly downturned.
# --------------------------------------------------------------------

dorsal_rows = []

dorsal_rows.append(welded_root(
    "Dorsal", FOIL_10,
    0.824, 1.257, 0.0, 21.0, 1.0, 0.246
))

dorsal_rows.append(curved_root_row(
    FOIL_10, 0.868, 1.250, 0.0, 15.6, 1.0, 0.0085,
    lambda f, q: 0.91 - 0.11 * f,
    lambda f, q: min(0.055, lerp(0.868, 1.250, f) - 1.229),
    0.44
))

dorsal_profile = [
    (0.733, 0.904, 1.414, 0.059),
    (0.747, 0.946, 1.362, 0.055),
    (0.765, 0.985, 1.281, 0.051),
    (0.825, 1.023, 1.240, 0.043),
    (0.881, 1.061, 1.226, 0.035),
    (0.910, 1.085, 1.224, 0.030),
    (0.918, 1.092, 1.213, 0.029),
    (0.925, 1.097, 1.224, 0.028),
    (0.969, 1.135, 1.227, 0.022),
    (1.009, 1.176, 1.238, 0.015),
    (1.037, 1.210, 1.245, 0.009),
    (1.048, 1.229, 1.245, 0.004),
]

for ri, (zr, lead, trail, thickness) in enumerate(dorsal_profile):
    row = []

    for f, q in FOIL_10:
        s = lerp(lead, trail, f)
        x = q * thickness

        if ri == 0:
            z = zr - 0.352 * max(0.0, s - 1.240)
        elif ri == 1:
            z = zr - 0.322 * max(0.0, s - 1.240)
        else:
            z = zr - 0.295 * max(0.0, s - 1.260)

        patch = min(
            s - (
                1.232
                + 0.86 * (zr - 0.700)
                + 1.5 * max(0.0, zr - 0.740)
            ),
            0.782 - zr
        )

        tone = 0.88 - 0.13 * f
        trailing_wear = 0.43 * ease(0.76, 1.0, f)
        tip_wear = 0.73 * ease(0.951, 1.052, zr)

        row.append(body.add(point(
            x, s, z, tone, patch, 0.0,
            max(trailing_wear, tip_wear)
        )))

    dorsal_rows.append(row)

for i, (a, b) in enumerate(zip(dorsal_rows[:-1], dorsal_rows[1:])):
    body.bridge(a, b, 5 if i >= 2 else None)

dorsal_tip = body.add(point(
    0.0, 1.241, 1.052, 0.81, -0.20, 0.0, 0.86
))

body.cap(dorsal_rows[-1], dorsal_tip, 5)

# --------------------------------------------------------------------
# Pectoral fins.
# The outer root lies on the flank. The next section turns gradually
# into the projecting fin and inherits the body's countershading.
# --------------------------------------------------------------------

pectoral_profile = [
    (0.278, 0.696, 1.026, 0.310, 0.0350),
    (0.342, 0.741, 1.042, 0.287, 0.0300),
    (0.438, 0.820, 1.073, 0.262, 0.0240),
    (0.546, 0.914, 1.119, 0.236, 0.0180),
    (0.649, 1.014, 1.171, 0.215, 0.0130),
    (0.730, 1.109, 1.219, 0.204, 0.0090),
    (0.776, 1.181, 1.245, 0.202, 0.0050),
]


def pectoral_pale(f, q):
    if f == 0.0 or f == 1.0:
        return -0.012
    return -0.043 * q - 0.008 - 0.009 * f


for side in (-1.0, 1.0):
    name = "PectoralR" if side > 0.0 else "PectoralL"
    center = side * 109.0
    direction = -side

    rows = [
        welded_root(
            name, FOIL_8,
            0.626, 1.064, center,
            17.2, direction, 0.245
        ),
        curved_root_row(
            FOIL_8, 0.660, 1.012,
            center, 10.2, direction, 0.012,
            lambda f, q: 0.22 + 0.27 * q,
            pectoral_pale, 0.52
        )
    ]

    for span, lead, trail, zbase, thickness in pectoral_profile:
        row = []

        for f, q in FOIL_8:
            s = lerp(lead, trail, f)
            camber = thickness * (
                0.19 * math.sin(PI * f) - 0.13 * f
            )

            z = zbase + camber + q * thickness
            tone = 0.22 + 0.27 * q
            pale = pectoral_pale(f, q)

            edge = max(
                0.37 * ease(0.73, 1.0, f),
                0.68 * ease(0.635, 0.804, span)
            )

            row.append(body.add(point(
                side * span, s, z, tone, pale, 0.0, edge
            )))

        rows.append(row)

    for i, (a, b) in enumerate(zip(rows[:-1], rows[1:])):
        body.bridge(a, b, 4 if i >= 2 else None)

    tip = body.add(point(
        side * 0.802, 1.250, 0.204,
        0.20, -0.020, 0.0, 0.78
    ))

    body.cap(rows[-1], tip, 4)

# --------------------------------------------------------------------
# Pelvic fins.
# Swept leading edges and progressively narrowing rear corners.
# --------------------------------------------------------------------

pelvic_profile = [
    (0.159, 1.527, 1.718, 0.265, 0.0185),
    (0.205, 1.588, 1.739, 0.245, 0.0135),
    (0.250, 1.665, 1.765, 0.232, 0.0080),
    (0.282, 1.749, 1.790, 0.226, 0.0038),
]


def pelvic_pale(f, q):
    if f == 0.0 or f == 1.0:
        return -0.009
    return 0.012 - 0.040 * q - 0.009 * f


for side in (-1.0, 1.0):
    name = "PelvicR" if side > 0.0 else "PelvicL"
    center = side * 143.0
    direction = -side

    rows = [
        welded_root(
            name, PELVIC_FOIL,
            1.446, 1.695,
            center, 14.0, direction, 0.172
        ),
        curved_root_row(
            PELVIC_FOIL, 1.482, 1.686,
            center, 7.5, direction, 0.012,
            lambda f, q: -0.15 + 0.29 * q,
            pelvic_pale, 0.50
        )
    ]

    for span, lead, trail, zbase, thickness in pelvic_profile:
        row = []

        for f, q in PELVIC_FOIL:
            s = lerp(lead, trail, f)
            z = (
                zbase + thickness * q
                + thickness * 0.16 * math.sin(PI * f)
                - 0.002 * f
            )

            tone = -0.15 + 0.29 * q
            pale = pelvic_pale(f, q)

            edge = max(
                0.30 * ease(0.76, 1.0, f),
                0.58 * ease(0.230, 0.295, span)
            )

            row.append(body.add(point(
                side * span, s, z, tone, pale, 0.0, edge
            )))

        rows.append(row)

    for i, (a, b) in enumerate(zip(rows[:-1], rows[1:])):
        body.bridge(a, b, 3 if i >= 2 else None)

    tip = body.add(point(
        side * 0.295, 1.800, 0.225,
        -0.06, -0.016, 0.0, 0.67
    ))

    body.cap(rows[-1], tip, 3)

# --------------------------------------------------------------------
# Small second dorsal and anal fins.
# --------------------------------------------------------------------

def small_median_fin(ventral):
    if ventral:
        name = "Anal"
        center = 180.0
        direction = -1.0
        root_lead, root_trail = 1.895, 2.069
        transition_lead, transition_trail = 1.925, 2.064

        sections = [
            (0.333, 1.946, 2.107, 0.018),
            (0.311, 1.969, 2.069, 0.014),
            (0.282, 2.005, 2.056, 0.008),
        ]

        tip_s, tip_z = 2.047, 0.268
    else:
        name = "SecondDorsal"
        center = 0.0
        direction = 1.0
        root_lead, root_trail = 1.795, 1.984
        transition_lead, transition_trail = 1.827, 1.981

        sections = [
            (0.554, 1.849, 2.018, 0.020),
            (0.577, 1.882, 1.965, 0.014),
            (0.606, 1.917, 1.956, 0.008),
        ]

        tip_s, tip_z = 1.948, 0.619

    def tone_value(f, q):
        return -0.29 if ventral else 0.72 - 0.10 * f

    def pale_value(f, q):
        return 0.025 - 0.035 * f if ventral else -0.095

    rows = [
        welded_root(
            name, FOIL_6, root_lead, root_trail,
            center, 17.0, direction, 0.115
        ),
        curved_root_row(
            FOIL_6, transition_lead, transition_trail,
            center, 11.2, direction, 0.0065,
            tone_value, pale_value, 0.43
        )
    ]

    for ri, (z, lead, trail, thickness) in enumerate(sections):
        row = []

        for f, q in FOIL_6:
            s = lerp(lead, trail, f)

            # Slightly relaxed posterior free edge.
            dz = (0.003 if ventral else -0.003) * f ** 3

            row.append(body.add(point(
                thickness * q, s, z + dz,
                tone_value(f, q), pale_value(f, q),
                0.0, max(0.29 * f ** 4, 0.22 * ri)
            )))

        rows.append(row)

    for i, (a, b) in enumerate(zip(rows[:-1], rows[1:])):
        body.bridge(a, b, 3 if i >= 2 else None)

    tip = body.add(point(
        0.0, tip_s, tip_z,
        -0.10 if ventral else 0.60,
        -0.012 if ventral else -0.10,
        0.0, 0.62
    ))

    body.cap(rows[-1], tip, 3)


small_median_fin(False)
small_median_fin(True)

# --------------------------------------------------------------------
# Recessed orbital sockets and nearly flush eyes.
# The skin rim and corneal surface are part of the head topology.
# --------------------------------------------------------------------

EYE_S = 0.284
EYE_Z = 0.472

for side in (-1.0, 1.0):
    name = "EyeR" if side > 0.0 else "EyeL"

    center_angle = angle_for_height(EYE_S, EYE_Z, side)
    direction = -side
    scale = 0.126

    outer = opening_boundary(
        name, center_angle, direction, scale
    )

    rows = []

    # Broad tangent transition, soft skin rim, recessed corneal edge.
    orbital_sections = [
        (0.0380, 0.0358,  0.00000, 0.000),
        (0.0317, 0.0298,  0.00110, 0.020),
        (0.0286, 0.0269, -0.00065, 0.275),
    ]

    for ri, (rs, rz, rise, eye_value) in enumerate(orbital_sections):
        row = []
        chart = []

        for j in range(16):
            # Leading point first, then the upper half of the orbit.
            a = 2.0 * PI * j / 16.0
            s = EYE_S - rs * math.cos(a)
            z = EYE_Z + rz * math.sin(a)
            theta = angle_for_height(s, z, side)

            p, values = section_point(s, theta)
            n = surface_normal(s, theta)
            p += n * rise

            # Blend the normal smoothly through the socket.
            if ri == 0:
                override = n
            elif ri == 2:
                tangent = V((
                    0.0,
                    -math.cos(a) * 0.065,
                    math.sin(a) * 0.065
                ))
                override = (n + tangent).normalized()
            else:
                override = None

            idx = body.add((
                p,
                (values[0], values[1], eye_value, 0.0, 0.0)
            ), override)

            row.append(idx)
            chart.append((
                idx,
                (
                    s,
                    direction * (theta - center_angle) * RAD * scale
                )
            ))

        if ri == 0:
            body.annulus(outer, chart)

        rows.append(row)

    body.bridge(rows[0], rows[1])
    body.bridge(rows[1], rows[2])

    p, values = section_point(EYE_S, center_angle)
    n = surface_normal(EYE_S, center_angle)

    # Only 1.5 mm of crown above the recessed corneal margin.
    p += n * 0.00085

    center_idx = body.add((
        p, (values[0], values[1], 1.0, 0.0, 0.0)
    ), n)

    body.cap(rows[-1], center_idx)

# --------------------------------------------------------------------
# Crescent caudal fin.
# One shallow 10 mm interruption in an otherwise continuous rear arc.
# --------------------------------------------------------------------

caudal_profile = [
    (0.007, 2.813, 2.8370, 0.0036),
    (0.022, 2.763, 2.8300, 0.0070),
    (0.061, 2.690, 2.8040, 0.0110),
    (0.120, 2.600, 2.7620, 0.0160),
    (0.190, 2.516, 2.7160, 0.0220),
    (0.274, 2.441, 2.6720, 0.0310),
    (0.332, 2.407, 2.6480, 0.0430),
    (0.387, 2.350, 2.6370, 0.0570),
    (0.425, 2.321, 2.6330, 0.0660),
    (0.472, 2.340, 2.6430, 0.0590),
    (0.535, 2.404, 2.6730, 0.0440),
    (0.603, 2.446, 2.7190, 0.0340),
    (0.680, 2.500, 2.7780, 0.0260),
    (0.751, 2.568, 2.8440, 0.0200),
    (0.800, 2.631, 2.8930, 0.0165),
    (0.815, 2.650, 2.9080, 0.0155),
    (0.822, 2.661, 2.9050, 0.0150),
    (0.833, 2.676, 2.9260, 0.0142),
    (0.890, 2.775, 2.9720, 0.0100),
    (0.932, 2.874, 2.9940, 0.0065),
    (0.956, 2.955, 2.9995, 0.0030),
]

caudal_rows = []

for z, lead, trail, thickness in caudal_profile:
    row = []

    for f, q in FOIL_8:
        s = lerp(lead, trail, f)
        x = q * thickness

        vertical = (z - AXIS_Z) / 0.532
        tone = 0.37 + 0.42 * vertical + 0.09 * (1.0 - f)

        pale = min(
            0.395 - z,
            2.492 - s,
            0.048 - 0.145 * f,
            z - 0.245
        )

        ridge = (
            gaussian(z, AXIS_Z, 0.040)
            * (1.0 - ease(2.370, 2.520, s))
        )

        tone = lerp(tone, 0.57, ridge)
        pale = lerp(pale, -0.105, ridge)

        edge = max(
            0.43 * ease(0.76, 1.0, f),
            0.78 * ease(0.845, 0.964, z),
            0.62 * (1.0 - ease(0.0, 0.096, z))
        )

        row.append(tail.add(point(
            x, s, z, tone, pale, 0.0, edge, ridge
        )))

    caudal_rows.append(row)

for a, b in zip(caudal_rows[:-1], caudal_rows[1:]):
    tail.bridge(a, b, 4)

lower_tip = tail.add(point(
    0.0, 2.838, 0.000,
    0.15, -0.20, 0.0, 0.70
))

upper_tip = tail.add(point(
    0.0, 3.000, 0.964,
    0.76, -0.20, 0.0, 0.84
))

tail.cap(caudal_rows[0], lower_tip, 4)
tail.cap(caudal_rows[-1], upper_tip, 4)

# --------------------------------------------------------------------
# Shared bake material.
# Single Principled surface with four bakeable channels.
# All coordinates are carried in the unarticulated anatomical space.
# --------------------------------------------------------------------

material = bpy.data.materials.new("Porbeagle_WetSkin")
material.use_nodes = True
material.diffuse_color = (0.044, 0.075, 0.096, 1.0)

tree = material.node_tree
nodes = tree.nodes
links = tree.links
nodes.clear()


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


def power(a, b):
    return math_node('POWER', a, b)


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


def falloff(value, low, high, label=""):
    return mapping(value, low, high, 1.0, 0.0, True, label)


def blend_float(factor, a, b):
    return add(a, mul(factor, sub(b, a)))


def bell(value, width):
    return math_node(
        'EXPONENT',
        mul(-1.0, square(div(value, width)))
    )


def mix_color(factor, a, b, label=""):
    n = new_node("ShaderNodeMix", label)
    n.data_type = 'RGBA'
    n.blend_type = 'MIX'
    n.clamp_factor = True

    connect(factor, n.inputs[0])
    connect(a, n.inputs[6])
    connect(b, n.inputs[7])

    return n.outputs[2]


def scale_color(color, scale, label=""):
    n = new_node("ShaderNodeVectorMath", label)
    n.operation = 'SCALE'
    connect(color, n.inputs[0])
    connect(scale, n.inputs["Scale"])
    return n.outputs["Vector"]


def vector_multiply(a, b, label=""):
    n = new_node("ShaderNodeVectorMath", label)
    n.operation = 'MULTIPLY'
    connect(a, n.inputs[0])
    connect(b, n.inputs[1])
    return n.outputs["Vector"]


def attribute(name, vector=False):
    n = new_node("ShaderNodeAttribute", name)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name
    return n.outputs["Vector" if vector else "Fac"]


def noise(vector, scale, detail, roughness,
          distortion=0.0, label=""):
    n = new_node("ShaderNodeTexNoise", label)
    n.noise_dimensions = '3D'
    connect(vector, n.inputs["Vector"])

    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = roughness
    n.inputs["Distortion"].default_value = distortion

    return n.outputs["Fac"]


def rgba(r, g, b):
    return (r, g, b, 1.0)


def color_ramp(factor, stops, label=""):
    n = new_node("ShaderNodeValToRGB", label)
    ramp = n.color_ramp
    ramp.interpolation = 'EASE'

    ramp.elements[0].position = stops[0][0]
    ramp.elements[0].color = stops[0][1]
    ramp.elements[1].position = stops[-1][0]
    ramp.elements[1].color = stops[-1][1]

    for position, color in stops[1:-1]:
        element = ramp.elements.new(position)
        element.color = color

    connect(factor, n.inputs["Fac"])
    return n.outputs["Color"]


rest = attribute("AnatomicalPosition", True)
tone = attribute("DorsalTone")
white_distance = attribute("Countershade")
eye_radius = attribute("EyeRadius")
fin_margin = attribute("FinMargin")
keel = attribute("KeelBlend")

separate = new_node("ShaderNodeSeparateXYZ", "Anatomical axes")
connect(rest, separate.inputs[0])

X = separate.outputs["X"]
S = separate.outputs["Y"]
Z = separate.outputs["Z"]
AX = absolute(X)

# --------------------------------------------------------------------
# Subdued longitudinal pigment variation and dermal texture.
# --------------------------------------------------------------------

long_coordinates = vector_multiply(
    rest, (1.45, 0.62, 1.28), "Longitudinal pigmentation"
)

broad = noise(
    long_coordinates, 3.6, 4.3, 0.62, 0.27,
    "Broad blue-grey pigment variation"
)
clouds = noise(
    rest, 8.5, 4.1, 0.59, 0.34,
    "Soft irregular mottling"
)
medium = noise(
    rest, 29.0, 4.0, 0.67, 0.12,
    "Pigment breakup"
)
fine = noise(
    rest, 175.0, 2.8, 0.64, 0.05,
    "Dermal grain"
)
micro = noise(
    rest, 610.0, 2.0, 0.55, 0.0,
    "Fine denticles"
)

broad_c = sub(broad, 0.5)
clouds_c = sub(clouds, 0.5)
medium_c = sub(medium, 0.5)
fine_c = sub(fine, 0.5)

keel_mask = smooth(keel, 0.08, 0.78, "Smooth peduncle ridges")
ordinary_skin = sub(1.0, keel_mask)

tone_var = add(
    tone,
    mul(
        ordinary_skin,
        add(
            mul(broad_c, 0.31),
            add(mul(clouds_c, 0.17), mul(medium_c, 0.045))
        )
    )
)

tone_map = mapping(tone_var, -0.65, 1.05)

back_color = color_ramp(
    tone_map,
    [
        (0.000, rgba(0.245, 0.294, 0.298)),
        (0.180, rgba(0.169, 0.218, 0.239)),
        (0.360, rgba(0.103, 0.149, 0.176)),
        (0.540, rgba(0.057, 0.096, 0.126)),
        (0.730, rgba(0.032, 0.061, 0.085)),
        (0.880, rgba(0.022, 0.044, 0.064)),
        (1.000, rgba(0.016, 0.032, 0.049)),
    ],
    "Cold Atlantic dorsal pigmentation"
)

# Dark longitudinal cap along the spine.
spine = mul(
    smooth(tone, 0.60, 0.985),
    falloff(AX, 0.020, 0.150)
)

spine = mul(
    spine,
    add(0.77, mul(broad, 0.38))
)

back_color = scale_color(
    back_color,
    sub(1.0, mul(spine, 0.245)),
    "Darker spine"
)

# Faint, irregular patches of lighter pigment beneath the wet surface.
mottle = mul(
    smooth(clouds, 0.42, 0.72),
    mul(smooth(tone, -0.16, 0.74), ordinary_skin)
)

back_color = mix_color(
    mul(mottle, 0.075),
    back_color,
    rgba(0.120, 0.163, 0.177),
    "Faint dorsal mottling"
)

belly_color = mix_color(
    mapping(broad, 0.20, 0.79),
    rgba(0.535, 0.582, 0.565),
    rgba(0.765, 0.785, 0.716),
    "Warm ivory underside"
)

ragged = add(
    mul(broad_c, 0.037),
    add(mul(medium_c, 0.048), mul(fine_c, 0.009))
)

ragged = mul(ragged, ordinary_skin)
pale_field = add(white_distance, ragged)

belly_mask = mul(
    smooth(pale_field, -0.0055, 0.0065, "Broken ventral boundary"),
    sub(1.0, keel_mask)
)

skin = mix_color(
    belly_mask,
    back_color,
    belly_color,
    "Ragged countershading"
)

variation = add(
    1.0,
    mul(
        ordinary_skin,
        add(
            mul(broad_c, 0.155),
            add(mul(medium_c, 0.095), mul(fine_c, 0.060))
        )
    )
)

skin = scale_color(skin, variation, "Living skin variation")

# Worn, gently desaturated fin extremities.
margin_mask = mul(
    fin_margin,
    add(0.62, mul(medium, 0.38))
)

skin = mix_color(
    mul(margin_mask, 0.31),
    skin,
    rgba(0.236, 0.279, 0.282),
    "Paler worn fin tips"
)

# Keel crests remain dark and softly shaded.
keel_color = mix_color(
    mapping(broad, 0.25, 0.78),
    rgba(0.037, 0.066, 0.083),
    rgba(0.061, 0.093, 0.109),
    "Peduncle pigment"
)

skin = mix_color(
    mul(keel_mask, 0.83),
    skin,
    keel_color,
    "Continuous dark keel skin"
)

# --------------------------------------------------------------------
# Five individual gill openings.
# Each slit follows a smooth asymmetric curve. A raised anterior flap
# rolls over a narrow recess, followed by a broad, soft shadow.
# --------------------------------------------------------------------

gill_specs = [
    # Station, centre Z, half-length, bow, lean, asymmetry, fold width.
    (0.4620, 0.444, 0.111, 0.0235, 0.0115, -0.0040, 0.0058),
    (0.5070, 0.446, 0.114, 0.0250, 0.0095, -0.0030, 0.0060),
    (0.5545, 0.445, 0.110, 0.0240, 0.0070, -0.0010, 0.0061),
    (0.6030, 0.442, 0.104, 0.0215, 0.0040,  0.0015, 0.0058),
    (0.6465, 0.438, 0.096, 0.0185, 0.0020,  0.0025, 0.0053),
]

gill_flank = mul(
    smooth(AX, 0.115, 0.172),
    falloff(AX, 0.253, 0.290)
)

gill_fold = 0.0
gill_recess = 0.0
gill_shadow = 0.0
gill_roll = 0.0

for station, center_z, half_length, bow, lean, asymmetry, width in gill_specs:
    v = div(sub(Z, center_z), half_length)
    v2 = square(v)
    v3 = mul(v2, v)

    curve = add(
        station,
        add(
            mul(bow, v2),
            add(mul(lean, v), mul(asymmetry, v3))
        )
    )

    d = sub(S, curve)
    end_fade = falloff(absolute(v), 0.72, 1.055)
    taper = sub(1.0, mul(0.40, clamp01(v2)))
    local_width = mul(width, taper)
    coverage = mul(end_fade, gill_flank)

    # The anterior skin rises gradually and falls steeply at its edge.
    front_distance = add(d, mul(local_width, 1.17))

    fold = mul(
        coverage,
        mul(
            bell(front_distance, mul(local_width, 1.58)),
            falloff(d, -0.0010, 0.0026)
        )
    )

    recess = mul(
        coverage,
        bell(
            sub(d, mul(local_width, 0.27)),
            mul(local_width, 0.62)
        )
    )

    shadow = mul(
        coverage,
        bell(
            sub(d, mul(local_width, 0.62)),
            mul(local_width, 1.85)
        )
    )

    roll = mul(
        coverage,
        bell(
            add(d, mul(local_width, 0.83)),
            mul(local_width, 0.90)
        )
    )

    gill_fold = maximum(gill_fold, fold)
    gill_recess = maximum(gill_recess, recess)
    gill_shadow = maximum(gill_shadow, shadow)
    gill_roll = maximum(gill_roll, roll)

skin = scale_color(
    skin,
    sub(
        1.0,
        add(mul(gill_shadow, 0.255), mul(gill_recess, 0.355))
    ),
    "Soft shadows beneath gill flaps"
)

skin = mix_color(
    mul(gill_roll, 0.105),
    skin,
    rgba(0.245, 0.285, 0.277),
    "Rolled anterior gill margins"
)

# --------------------------------------------------------------------
# Closed mouth.
# A wide shallow U-shaped fold runs underneath the pointed snout.
# --------------------------------------------------------------------

jaw_x = div(AX, 0.190)

jaw_station = add(
    0.222,
    mul(0.182, power(jaw_x, 2.55))
)

jaw_gradient = mul(
    2.443,
    power(jaw_x, 1.55)
)

jaw_signed = div(
    sub(S, jaw_station),
    math_node('SQRT', add(1.0, square(jaw_gradient)))
)

jaw_underside = mul(
    falloff(Z, 0.361, 0.388),
    mul(
        smooth(S, 0.201, 0.220),
        falloff(S, 0.385, 0.417)
    )
)

mouth_fold = mul(
    jaw_underside,
    bell(jaw_signed, 0.00275)
)

mouth_shadow = mul(
    jaw_underside,
    bell(jaw_signed, 0.0074)
)

upper_lip = mul(
    jaw_underside,
    bell(add(jaw_signed, 0.0052), 0.0057)
)

lower_lip = mul(
    jaw_underside,
    bell(sub(jaw_signed, 0.0065), 0.0060)
)

skin = scale_color(
    skin,
    sub(
        1.0,
        add(
            mul(mouth_shadow, 0.185),
            mul(mouth_fold, 0.405)
        )
    ),
    "Soft closed mouth crease"
)

skin = mix_color(
    mul(upper_lip, 0.095),
    skin,
    rgba(0.400, 0.438, 0.406),
    "Upper lip fold"
)

skin = mix_color(
    mul(lower_lip, 0.16),
    skin,
    rgba(0.765, 0.761, 0.690),
    "Rounded lower lip"
)

# Paired oblique nostrils beneath the snout.
nostril_x = sub(AX, 0.087)
nostril_s = add(sub(S, 0.143), mul(nostril_x, 0.62))

nostril_distance = add(
    square(div(nostril_x, 0.015)),
    square(div(nostril_s, 0.0055))
)

nostril = mul(
    falloff(nostril_distance, 0.15, 1.28),
    falloff(Z, 0.435, 0.450)
)

skin = mix_color(
    mul(nostril, 0.86),
    skin,
    rgba(0.014, 0.020, 0.020),
    "Nasal openings"
)

# Fine ampullary pores.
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
    mul(pores, 0.49),
    skin,
    rgba(0.073, 0.094, 0.096),
    "Sensory pores"
)

# Restrained lateral sensory line.
lateral_z = add(
    0.450,
    add(
        mul(0.026, smooth(S, 0.46, 0.95)),
        mul(-0.041, smooth(S, 1.04, 2.24))
    )
)

lateral_distance = absolute(
    add(sub(Z, lateral_z), mul(broad_c, 0.009))
)

lateral = mul(
    falloff(lateral_distance, 0.0007, 0.0030),
    mul(
        smooth(S, 0.680, 0.910),
        falloff(S, 1.985, 2.215)
    )
)

skin = mix_color(
    mul(lateral, 0.105),
    skin,
    rgba(0.270, 0.309, 0.312),
    "Subtle lateral line"
)

# --------------------------------------------------------------------
# Old pale scratches and healed fin-edge wear.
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

for specification in scratch_specs:
    scars = maximum(scars, old_scratch(*specification))

skin = mix_color(
    mul(scars, 0.56),
    skin,
    rgba(0.435, 0.479, 0.454),
    "Healed pale scratches"
)

dorsal_nick = mul(
    falloff(
        add(
            square(div(sub(S, 1.216), 0.011)),
            square(div(sub(Z, 0.918), 0.009))
        ),
        0.22, 1.55
    ),
    falloff(AX, 0.025, 0.052)
)

tail_nick = mul(
    falloff(
        add(
            square(div(sub(S, 2.907), 0.010)),
            square(div(sub(Z, 0.822), 0.008))
        ),
        0.22, 1.40
    ),
    falloff(AX, 0.020, 0.044)
)

nick_wear = maximum(dorsal_nick, tail_nick)

skin = mix_color(
    mul(nick_wear, 0.32),
    skin,
    rgba(0.321, 0.372, 0.368),
    "Healed fin-edge nicks"
)

# --------------------------------------------------------------------
# Recessed black eyes.
# Nearly uniform black corneal surface with a faint brown periphery.
# No visible iris rings or painted highlights.
# --------------------------------------------------------------------

eye_mask = smooth(
    eye_radius, 0.033, 0.245,
    "Soft orbital skin transition"
)

brown_edge = falloff(
    eye_radius, 0.15, 0.50,
    "Faint brown corneal edge"
)

eye_color = mix_color(
    brown_edge,
    rgba(0.0014, 0.0017, 0.0019),
    rgba(0.0062, 0.0043, 0.0029),
    "Nearly black eye"
)

skin = mix_color(
    eye_mask,
    skin,
    eye_color,
    "Flush black cornea"
)

# --------------------------------------------------------------------
# Wet roughness and surface normals.
# The caudal ridges retain a broad smooth specular response.
# --------------------------------------------------------------------

rough_skin = add(
    0.265,
    add(
        mul(broad_c, 0.092),
        add(
            mul(fine_c, 0.074),
            mul(belly_mask, 0.033)
        )
    )
)

rough_skin = add(
    rough_skin,
    add(
        mul(scars, 0.062),
        add(
            mul(gill_recess, 0.032),
            mul(fin_margin, 0.024)
        )
    )
)

rough_skin = blend_float(
    keel_mask, rough_skin, 0.250
)

roughness = blend_float(
    eye_mask, rough_skin, 0.095
)

micro_height = add(
    mul(fine, 0.31),
    mul(micro, 0.69)
)

texture_strength = mul(
    0.195,
    mul(
        sub(1.0, eye_mask),
        sub(1.0, keel_mask)
    )
)

micro_bump = new_node(
    "ShaderNodeBump", "Fine wet dermal denticles"
)

micro_bump.inputs["Distance"].default_value = 0.000145
connect(texture_strength, micro_bump.inputs["Strength"])
connect(micro_height, micro_bump.inputs["Height"])

gill_height = add(
    mul(gill_fold, 0.52),
    add(
        mul(gill_roll, 0.085),
        mul(gill_recess, -0.37)
    )
)

jaw_height = add(
    mul(upper_lip, 0.145),
    add(
        mul(lower_lip, 0.17),
        mul(mouth_fold, -0.31)
    )
)

facial_relief = add(
    0.5,
    add(
        gill_height,
        add(
            jaw_height,
            add(
                mul(nostril, -0.30),
                add(
                    mul(pores, -0.040),
                    mul(scars, -0.012)
                )
            )
        )
    )
)

detail_bump = new_node(
    "ShaderNodeBump", "Overlapping gill folds and closed lips"
)

detail_bump.inputs["Strength"].default_value = 0.85
detail_bump.inputs["Distance"].default_value = 0.0047

connect(facial_relief, detail_bump.inputs["Height"])
connect(micro_bump.outputs["Normal"], detail_bump.inputs["Normal"])

principled = new_node(
    "ShaderNodeBsdfPrincipled", "Wet porbeagle skin"
)

connect(skin, principled.inputs["Base Color"])
principled.inputs["Metallic"].default_value = 0.0
connect(roughness, principled.inputs["Roughness"])
connect(detail_bump.outputs["Normal"], principled.inputs["Normal"])

output = new_node("ShaderNodeOutputMaterial", "Surface")
connect(principled.outputs["BSDF"], output.inputs["Surface"])

# Arrange the material graph by dependency depth.
depth_cache = {}
columns = {}


def node_depth(node):
    key = node.name

    if key in depth_cache:
        return depth_cache[key]

    depth = 0

    for socket in node.inputs:
        for link in socket.links:
            depth = max(depth, node_depth(link.from_node) + 1)

    depth_cache[key] = depth
    return depth


for node in nodes:
    depth = node_depth(node)
    row = columns.get(depth, 0)
    node.location = (depth * 235.0, -row * 285.0)
    columns[depth] = row + 1

# --------------------------------------------------------------------
# Final scene.
# Exactly two mesh objects, one shared material, no UV layers.
# --------------------------------------------------------------------

triangle_count = len(body.faces) + len(tail.faces)
assert triangle_count <= 3000, triangle_count

porbeagle = body.build("Porbeagle", ORIGIN, material)
moving_tail = tail.build("Move_Tail", HINGE, material)

moving_tail.parent = porbeagle
moving_tail.matrix_parent_inverse = mathutils.Matrix.Identity(4)
moving_tail.location = HINGE
moving_tail.rotation_mode = 'XYZ'
moving_tail.rotation_euler = (0.0, 0.0, 0.0)

# The rounded articulation overlaps the body on both sides of the
# hinge and permits a lateral swimming stroke of +/- 25 degrees.

porbeagle.data.calc_loop_triangles()
moving_tail.data.calc_loop_triangles()

final_triangles = (
    len(porbeagle.data.loop_triangles)
    + len(moving_tail.data.loop_triangles)
)

assert final_triangles == triangle_count
assert final_triangles <= 3000
assert len(porbeagle.data.uv_layers) == 0
assert len(moving_tail.data.uv_layers) == 0
assert len(porbeagle.data.materials) == 1
assert len(moving_tail.data.materials) == 1
assert porbeagle.data.materials[0] == moving_tail.data.materials[0]

bpy.context.view_layer.update()
