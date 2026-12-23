import bpy
import bmesh
import mathutils
import math
import random

random.seed(73149)

# Porbeagle, Lamna nasus
# Metres, Z up, nose toward -Y.
# Anatomical station s measures distance aft from the nose.

V = mathutils.Vector
PI = math.pi
RAD = PI / 180.0

AXIS_Z = 0.432
ORIGIN = V((0.0, 0.0, 0.0))
HINGE = V((0.0, 0.750, AXIS_Z))
JOINT_S = 2.250


# --------------------------------------------------------------------
# Scalar utilities
# --------------------------------------------------------------------

def clamp(x, low=0.0, high=1.0):
    return max(low, min(high, x))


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

                result.append(
                    (2.0 * t3 - 3.0 * t2 + 1.0) * a[k]
                    + (t3 - 2.0 * t2 + t) * length * m0
                    + (-2.0 * t3 + 3.0 * t2) * b[k]
                    + (t3 - t2) * length * m1
                )

            return tuple(result)

    return profile[-1][1:]


# --------------------------------------------------------------------
# Approved anatomical sections
# Station, half breadth, upper surface, lower surface.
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
    (2.250, 0.080, 0.499, 0.365),
    (2.306, 0.073, 0.492, 0.372),
    (2.355, 0.071, 0.505, 0.359),
    (2.384, 0.068, 0.519, 0.345),
]

exterior_profile = body_profile[:27] + tail_profile[3:]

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

    return sign * lerp(
        BODY_ANGLES[k],
        STALK_ANGLES[k],
        blend
    )


def skin_values(s, t, h):
    boundary = (
        -0.245
        - 0.060 * gaussian(s, 0.65, 0.31)
        + 0.052 * gaussian(s, 1.32, 0.42)
        - 0.090 * gaussian(s, 2.18, 0.33)
    )

    distance = (boundary - t) * max(h, 0.045)
    distance -= 0.088 * ease(2.300, 2.470, s)

    return t, distance


def exterior_keel(s):
    return (
        (0.0200 + 0.0005 * ease(2.250, 2.306, s))
        * ease(1.988, 2.236, s)
        * (1.0 - ease(2.320, 2.461, s))
    )


def keel_amplitude(s, moving=False, exterior=False):
    if exterior:
        return exterior_keel(s)

    if moving:
        if s >= JOINT_S:
            return exterior_keel(s)

        return 0.0200 * ease(2.200, JOINT_S, s)

    if s <= JOINT_S:
        return exterior_keel(s)

    return (
        0.0200
        * (1.0 - ease(2.252, 2.326, s))
    )


def section_point(s, angle, moving=False, exterior=False):
    if exterior or (
        2.162 <= s <= 2.355
        and (
            (moving and s >= JOINT_S)
            or (not moving and s <= JOINT_S)
        )
    ):
        profile = exterior_profile
    else:
        profile = tail_profile if moving else body_profile

    w, top, bottom = interpolate_profile(profile, s)
    mid = (top + bottom) * 0.5
    h = (top - bottom) * 0.5

    a = angle * RAD
    t = math.cos(a)
    lateral = math.sin(a)

    fullness = (
        1.0
        + 0.042 * max(0.0, -t)
        * gaussian(s, 0.47, 0.37)
    )

    x = w * lateral * fullness
    z = mid + h * t

    amplitude = keel_amplitude(s, moving, exterior)

    angle_from_side = abs(
        math.degrees(math.asin(clamp(t, -1.0, 1.0)))
    )

    ridge_shape = math.exp(-((angle_from_side / 11.2) ** 2))

    if abs(lateral) > 0.000001:
        x += math.copysign(amplitude * ridge_shape, lateral)

    if moving or exterior:
        secondary = (
            0.0038
            * ease(2.327, 2.384, s)
            * math.exp(-((t + 0.255) / 0.145) ** 2)
        )

        if abs(lateral) > 0.000001:
            x += math.copysign(secondary, lateral)

    ridge = clamp(
        (amplitude / 0.0205)
        * math.exp(-((angle_from_side / 21.0) ** 2))
    )

    tone, pale = skin_values(s, t, h)

    tone = lerp(tone, 0.52 + 0.23 * t, ridge)
    pale = lerp(pale, -0.100, ridge)

    return (
        V((x, s - 1.5, z)),
        (tone, pale, 0.0, 0.0, ridge, 0.0)
    )


def surface_normal(s, a):
    ds = 0.00025
    da = 0.055

    p0 = section_point(s - ds, a)[0]
    p1 = section_point(s + ds, a)[0]
    q0 = section_point(s, a - da)[0]
    q1 = section_point(s, a + da)[0]

    normal = (q1 - q0).cross(p1 - p0)

    if normal.length_squared < 1.0e-15:
        return V((0.0, 0.0, 1.0))

    return normal.normalized()


def exterior_normal(s, a):
    ds = 0.00050
    da = 0.100

    p0 = section_point(s - ds, a, exterior=True)[0]
    p1 = section_point(s + ds, a, exterior=True)[0]
    q0 = section_point(s, a - da, exterior=True)[0]
    q1 = section_point(s, a + da, exterior=True)[0]

    return (q1 - q0).cross(p1 - p0).normalized()


def angle_for_height(s, z, side):
    w, top, bottom = interpolate_profile(body_profile, s)

    t = (z - 0.5 * (top + bottom)) / (0.5 * (top - bottom))

    return side * math.degrees(
        math.acos(clamp(t, -0.9999, 0.9999))
    )


def point(x, s, z, tone=0.5, pale=-0.20,
          eye=0.0, edge=0.0, ridge=0.0, fin=0.0):
    return (
        V((x, s - 1.5, z)),
        (
            float(tone),
            float(pale),
            float(eye),
            float(edge),
            float(ridge),
            float(fin)
        )
    )


# --------------------------------------------------------------------
# Watertight triangulated mesh builder
# --------------------------------------------------------------------

class MeshBuilder:
    def __init__(self):
        self.positions = []
        self.values = []
        self.faces = []
        self.sharp = set()
        self.normal_overrides = {}
        self.cornea_normals = {}
        self.cornea_faces = set()

    def add(self, item, normal=None):
        index = len(self.positions)

        self.positions.append(item[0].copy())
        self.values.append(tuple(item[1]))

        if normal is not None:
            self.normal_overrides[index] = normal.normalized()

        return index

    def triangle(self, a, b, c):
        assert a != b and b != c and c != a

        p = self.positions[a]
        q = self.positions[b]
        r = self.positions[c]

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
            self.sharp_edge(
                row_a[sharp_column],
                row_b[sharp_column]
            )

    def bridge_reduced(self, fine, coarse):
        n = len(fine)
        m = len(coarse)

        assert n % m == 0

        ratio = n // m

        if ratio == 2:
            for j in range(m):
                a = coarse[j]
                b = coarse[(j + 1) % m]

                p = fine[(2 * j) % n]
                q = fine[(2 * j + 1) % n]
                r = fine[(2 * j + 2) % n]

                self.triangle(p, q, a)
                self.triangle(q, b, a)
                self.triangle(q, r, b)

        elif ratio == 3:
            for j in range(m):
                a = coarse[j]
                b = coarse[(j + 1) % m]

                p = fine[(3 * j) % n]
                q = fine[(3 * j + 1) % n]
                r = fine[(3 * j + 2) % n]
                t = fine[(3 * j + 3) % n]

                self.triangle(p, q, a)
                self.quad(q, r, b, a)
                self.triangle(r, t, b)

        else:
            raise ValueError("Unsupported ring reduction")

    def cap(self, row, end, sharp_column=None):
        count = len(row)

        for j in range(count):
            self.triangle(
                row[j],
                row[(j + 1) % count],
                end
            )

        if sharp_column is not None:
            self.sharp_edge(row[sharp_column], end)

    def annulus(self, outer, inner):
        n = len(outer)
        m = len(inner)

        def area(a, b, c):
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

        cost = [
            [inf for j in range(m + 1)]
            for i in range(n + 1)
        ]

        previous = [
            [None for j in range(m + 1)]
            for i in range(n + 1)
        ]

        cost[0][0] = 0.0

        for i in range(n + 1):
            for j in range(m + 1):
                if cost[i][j] == inf:
                    continue

                oi, op = outer[i % n]
                ij, ip = inner[j % m]

                if i < n:
                    ok, oq = outer[(i + 1) % n]

                    if area(op, oq, ip) < -1.0e-12:
                        proposal = cost[i][j] + distance2(oq, ip)

                        if proposal < cost[i + 1][j]:
                            cost[i + 1][j] = proposal
                            previous[i + 1][j] = (
                                i, j, (oi, ok, ij)
                            )

                if j < m:
                    ik, iq = inner[(j + 1) % m]

                    if area(ip, iq, op) > 1.0e-12:
                        proposal = cost[i][j] + distance2(op, iq)

                        if proposal < cost[i][j + 1]:
                            cost[i][j + 1] = proposal
                            previous[i][j + 1] = (
                                i, j, (oi, ik, ij)
                            )

        assert previous[n][m] is not None, "Invalid anatomical opening"

        i, j = n, m

        while i or j:
            i0, j0, tri = previous[i][j]
            self.triangle(*tri)
            i, j = i0, j0

    def orient(self):
        edge_faces = {}

        for fi, face in enumerate(self.faces):
            for j in range(3):
                a = face[j]
                b = face[(j + 1) % 3]

                key = tuple(sorted((a, b)))

                edge_faces.setdefault(key, []).append(
                    (fi, a < b)
                )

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
        components = 0

        for start in range(len(self.faces)):
            if start in orientation:
                continue

            components += 1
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

        assert components == 1, "Disconnected anatomical component"

        self.faces = result

    def build(self, name, origin, material):
        self.orient()

        used = sorted({i for face in self.faces for i in face})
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

        for polygon in mesh.polygons:
            polygon.use_smooth = True

        for edge in mesh.edges:
            key = tuple(sorted(edge.vertices))
            edge.use_edge_sharp = key in sharp

        bm = bmesh.new()
        bm.from_mesh(mesh)

        for edge in bm.edges:
            assert edge.is_manifold

        bm.free()

        assert len(mesh.vertices) == len(used)

        names = (
            "DorsalTone",
            "Countershade",
            "EyeRadius",
            "FinMargin",
            "KeelBlend",
            "FinSurface"
        )

        for column, attr_name in enumerate(names):
            attr = mesh.attributes.new(
                name=attr_name,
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

        custom = {
            remap[i]: tuple(n)
            for i, n in self.normal_overrides.items()
            if i in remap
        }

        corneal = {
            remap[i]: tuple(n)
            for i, n in self.cornea_normals.items()
            if i in remap
        }

        corneal_faces = {
            tuple(sorted(remap[i] for i in self.faces[fi]))
            for fi in self.cornea_faces
        }

        if custom or corneal:
            loop_normals = [
                (0.0, 0.0, 0.0)
                for loop in mesh.loops
            ]

            for polygon in mesh.polygons:
                on_cornea = (
                    tuple(sorted(polygon.vertices)) in corneal_faces
                )

                for li in polygon.loop_indices:
                    vi = mesh.loops[li].vertex_index

                    if on_cornea and vi in corneal:
                        loop_normals[li] = corneal[vi]
                    elif vi in custom:
                        loop_normals[li] = custom[vi]

            mesh.normals_split_custom_set(loop_normals)

        mesh.update()

        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = origin

        return obj


body = MeshBuilder()
tail = MeshBuilder()


# --------------------------------------------------------------------
# Main body and welded anatomical openings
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
joint_samples = []

for j in range(24):
    a = angular_position(JOINT_S, j)

    joint_samples.append((
        section_point(JOINT_S, a, exterior=True),
        exterior_normal(JOINT_S, a)
    ))

for i, profile in enumerate(body_profile):
    s = profile[0]
    ring = []

    columns = range(0, 24, 3) if i == 28 else range(24)

    for j in columns:
        a = angular_position(s, j)

        normal = None

        if i == 26:
            item, normal = joint_samples[j]
        else:
            item = section_point(s, a)

            if 2 <= i <= 23:
                normal = surface_normal(s, a)
            elif 24 <= i <= 25:
                normal = exterior_normal(s, a)
            elif i == 27:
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
    if i == 27:
        body.bridge_reduced(body_grid[i], body_grid[i + 1])
        continue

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

nose = body.add(point(
    0.0, 0.000, 0.448, 0.20, -0.012
))

body_end = body.add(point(
    0.0, 2.329, AXIS_Z, 0.08, -0.035
))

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
            (
                s,
                direction * (angle - center_angle) * RAD * scale
            )
        )

    j_hi = j1 if direction > 0 else j0
    j_lo = j0 if direction > 0 else j1

    step = 1 if direction > 0 else -1

    j_mid = min(
        range(j0, j1 + 1),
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
# Foil sections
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
    indices = []

    for f, q in foil:
        s = lerp(lead, trail, f)
        a = center_angle + direction * half_angle * q

        index = body.add(
            section_point(s, a),
            surface_normal(s, a)
        )

        indices.append(index)

        inner.append((
            index,
            (s, q * half_angle * RAD * scale)
        ))

    body.annulus(outline, inner)

    return indices


def curved_root_row(foil, lead, trail, center_angle,
                    half_angle, direction, lift,
                    target_tone, target_pale, blend):
    row = []

    for f, q in foil:
        s = lerp(lead, trail, f)
        a = center_angle + direction * half_angle * q

        p, values = section_point(s, a)
        normal = surface_normal(s, a)

        p += normal * lift

        tone = lerp(values[0], target_tone(f, q), blend)
        pale = lerp(values[1], target_pale(f, q), blend)

        row.append(body.add((
            p, (tone, pale, 0.0, 0.0, 0.0, blend)
        )))

    return row


# --------------------------------------------------------------------
# Broad side-fin fillets
# Surface-tangent cubic paths leave the body and turn smoothly into
# the free foil. Their derivatives also control the shading normals.
# --------------------------------------------------------------------

def side_fin_fillet(root, free_rows, side):
    n = len(root)
    positions = body.positions

    mid_positions = []
    mid_derivatives = []
    end_derivatives = []

    for j in range(n):
        prev_j = (j - 1) % n
        next_j = (j + 1) % n

        p0 = positions[root[j]]
        p1 = positions[free_rows[0][j]]
        p2 = positions[free_rows[1][j]]

        n0 = body.normal_overrides[root[j]]

        along = (
            positions[root[next_j]]
            - positions[root[prev_j]]
        ).normalized()

        delta = p1 - p0
        length = delta.length

        inward = along.cross(n0) * side

        if inward.length_squared < 1.0e-12:
            inward = delta - n0 * delta.dot(n0)

        inward.normalize()

        projected = delta - n0 * delta.dot(n0)
        chord_component = along * projected.dot(along)

        root_direction = (
            inward * max(0.26 * length, projected.dot(inward))
            + chord_component * 0.74
        )

        if root_direction.length_squared < 1.0e-12:
            root_direction = inward.copy()

        tangent0 = root_direction.normalized() * length * 1.06

        outer_direction = (p2 - p1).normalized()
        tangent1 = outer_direction * length * 0.96

        middle = (
            (p0 + p1) * 0.5
            + (tangent0 - tangent1) * 0.125
        )

        derivative = (
            (p1 - p0) * 1.5
            - (tangent0 + tangent1) * 0.25
        )

        mid_positions.append(middle)
        mid_derivatives.append(derivative)
        end_derivatives.append(outer_direction)

    middle_row = []

    for j in range(n):
        prev_j = (j - 1) % n
        next_j = (j + 1) % n

        root_values = body.values[root[j]]
        free_values = body.values[free_rows[0][j]]

        chord = (
            mid_positions[next_j]
            - mid_positions[prev_j]
        )

        normal = mid_derivatives[j].cross(chord) * side

        if normal.length_squared < 1.0e-12:
            normal = body.normal_overrides[root[j]].copy()

        normal.normalize()

        root_normal = body.normal_overrides[root[j]]

        if normal.dot(root_normal) < -0.40:
            normal.negate()

        normal = (normal * 0.86 + root_normal * 0.14).normalized()

        values = (
            lerp(root_values[0], free_values[0], 0.40),
            lerp(root_values[1], free_values[1], 0.40),
            0.0,
            0.0,
            0.0,
            0.36
        )

        middle_row.append(body.add(
            (mid_positions[j], values),
            normal
        ))

    # Keep the first exposed section tangent to the length of the fin.
    for j in range(n):
        if j == n // 2:
            continue

        prev_j = (j - 1) % n
        next_j = (j + 1) % n

        chord = (
            positions[free_rows[0][next_j]]
            - positions[free_rows[0][prev_j]]
        )

        direction = (
            end_derivatives[j]
            + mid_derivatives[j].normalized() * 0.22
        ).normalized()

        normal = direction.cross(chord) * side

        if normal.length_squared > 1.0e-12:
            body.normal_overrides[
                free_rows[0][j]
            ] = normal.normalized()

    return middle_row


# --------------------------------------------------------------------
# First dorsal
# --------------------------------------------------------------------

def dorsal_patch(s, z):
    front = (
        1.228
        + 0.48 * (z - 0.700)
        + 1.22 * max(0.0, z - 0.739)
    )

    upper = 0.777 - 0.18 * max(0.0, 1.307 - s)

    return min(s - front, 1.15 * (upper - z))


dorsal_rows = []

dorsal_rows.append(welded_root(
    "Dorsal", FOIL_10,
    0.824, 1.386, 0.0, 21.0, 1.0, 0.246
))

row = []

for f, q in FOIL_10:
    s = lerp(0.865, 1.373, f)
    a = 15.3 * q

    p, values = section_point(s, a)
    normal = surface_normal(s, a)

    p += normal * (0.0095 - 0.0030 * f ** 4)

    tone = lerp(values[0], 0.91 - 0.11 * f, 0.52)
    pale = lerp(values[1], dorsal_patch(s, p.z), 0.58)

    if f >= 0.80:
        pale = max(pale, dorsal_patch(s, p.z) - 0.020)

    row.append(body.add((
        p, (tone, pale, 0.0, 0.0, 0.0, 0.45)
    )))

dorsal_rows.append(row)

row = []

for f, q in FOIL_10:
    s = lerp(0.907, 1.351, f)
    w, top, bottom = interpolate_profile(body_profile, s)

    x = 0.058 * q * (1.0 - 0.18 * ease(0.50, 1.0, f))

    z = (
        top + 0.0235
        - 0.0065 * q * q
        - 0.0070 * f ** 4
    )

    row.append(body.add(point(
        x, s, z,
        0.90 - 0.13 * f,
        dorsal_patch(s, z),
        0.0, 0.0, 0.0, 0.82
    )))

dorsal_rows.append(row)

dorsal_profile = [
    (0.750, 0.946, 1.3210, 0.0550, 0.0320),
    (0.765, 0.985, 1.2810, 0.0510, 0.0170),
    (0.792, 1.004, 1.2544, 0.0470, 0.0050),
    (0.825, 1.023, 1.2408, 0.0430, 0.0000),
    (0.881, 1.061, 1.2254, 0.0350, 0.0000),
    (0.910, 1.085, 1.2243, 0.0300, 0.0000),
    (0.918, 1.092, 1.2207, 0.0290, 0.0000),
    (0.925, 1.097, 1.2235, 0.0280, 0.0000),
    (0.969, 1.135, 1.2264, 0.0220, 0.0000),
    (1.009, 1.176, 1.2385, 0.0150, 0.0000),
    (1.037, 1.210, 1.2442, 0.0090, 0.0000),
    (1.048, 1.229, 1.2450, 0.0040, 0.0000),
]

for zr, lead, trail, thickness, rear_fall in dorsal_profile:
    row = []

    for f, q in FOIL_10:
        s = lerp(lead, trail, f)
        z = zr - rear_fall * ease(0.48, 1.0, f)

        thinning = (
            1.0
            - 0.125 * ease(0.746, 0.904, zr)
            - 0.35 * ease(0.48, 1.0, f)
        )

        x = thickness * q * thinning

        tone = 0.88 - 0.13 * f

        trailing_wear = (
            0.32 * ease(0.76, 1.0, f)
            * ease(0.750, 0.825, z)
        )

        tip_wear = 0.66 * ease(0.951, 1.052, zr)

        row.append(body.add(point(
            x, s, z,
            tone, dorsal_patch(s, z),
            0.0, max(trailing_wear, tip_wear),
            0.0, 1.0
        )))

    dorsal_rows.append(row)

for i, (a, b) in enumerate(zip(dorsal_rows[:-1], dorsal_rows[1:])):
    body.bridge(a, b, 5 if i >= 3 else None)

dorsal_tip = body.add(point(
    0.0, 1.241, 1.052,
    0.81, -0.20, 0.0, 0.74, 0.0, 1.0
))

body.cap(dorsal_rows[-1], dorsal_tip, 5)


# --------------------------------------------------------------------
# Long swept pectorals
# --------------------------------------------------------------------

pectoral_profile = [
    (0.280, 0.696, 1.028, 0.313, 0.0350),
    (0.342, 0.741, 1.042, 0.287, 0.0300),
    (0.438, 0.820, 1.073, 0.262, 0.0240),
    (0.546, 0.914, 1.119, 0.236, 0.0180),
    (0.649, 1.014, 1.171, 0.215, 0.0130),
    (0.730, 1.109, 1.219, 0.204, 0.0090),
    (0.776, 1.181, 1.245, 0.202, 0.0050),
]


def pectoral_pale(f, q):
    if f == 0.0 or f == 1.0:
        return -0.009

    return -0.046 * q - 0.009 - 0.006 * f


for side in (-1.0, 1.0):
    name = "PectoralR" if side > 0.0 else "PectoralL"

    center = side * 109.0
    direction = -side

    root = welded_root(
        name, FOIL_8,
        0.626, 1.042,
        center, 17.2, direction, 0.245
    )

    free_rows = []

    for ri, (span, lead, trail, zbase, thickness) in enumerate(
        pectoral_profile
    ):
        row = []

        for j, (f, q) in enumerate(FOIL_8):
            s = lerp(lead, trail, f)

            camber = thickness * (
                0.19 * math.sin(PI * f) - 0.13 * f
            )

            z = zbase + camber + q * thickness

            root_turn = 1.0 - ease(0.278, 0.415, span)
            x = side * (span + 0.011 * root_turn * q)

            tone = 0.22 + 0.27 * q
            pale = pectoral_pale(f, q)

            if ri == 0:
                values = body.values[root[j]]
                tone = lerp(values[0], tone, 0.78)
                pale = lerp(values[1], pale, 0.78)

            edge = max(
                0.30 * ease(0.73, 1.0, f)
                * ease(0.278, 0.430, span),
                0.59 * ease(0.635, 0.804, span)
            )

            row.append(body.add(point(
                x, s, z, tone, pale,
                0.0, edge, 0.0, 0.82 if ri == 0 else 1.0
            )))

        free_rows.append(row)

    fillet = side_fin_fillet(root, free_rows, side)
    rows = [root, fillet] + free_rows

    for i, (a, b) in enumerate(zip(rows[:-1], rows[1:])):
        body.bridge(a, b, 4 if i >= 2 else None)

    tip = body.add(point(
        side * 0.802, 1.250, 0.204,
        0.20, -0.020, 0.0, 0.67, 0.0, 1.0
    ))

    body.cap(rows[-1], tip, 4)


# --------------------------------------------------------------------
# Pelvic fins
# --------------------------------------------------------------------

pelvic_profile = [
    (0.173, 1.531, 1.719, 0.261, 0.0180),
    (0.210, 1.594, 1.741, 0.244, 0.0130),
    (0.251, 1.667, 1.766, 0.231, 0.0078),
    (0.282, 1.749, 1.790, 0.226, 0.0036),
]


def pelvic_pale(f, q):
    return 0.021 - 0.026 * q - 0.006 * f


for side in (-1.0, 1.0):
    name = "PelvicR" if side > 0.0 else "PelvicL"

    center = side * 141.0
    direction = -side

    root = welded_root(
        name, PELVIC_FOIL,
        1.443, 1.697,
        center, 15.5, direction, 0.172
    )

    free_rows = []

    for ri, (span, lead, trail, zbase, thickness) in enumerate(
        pelvic_profile
    ):
        row = []

        for j, (f, q) in enumerate(PELVIC_FOIL):
            s = lerp(lead, trail, f)

            root_turn = 1.0 - ease(0.170, 0.240, span)

            x = side * (
                span + 0.010 * root_turn * q
            )

            z = (
                zbase
                + thickness * q
                + thickness * 0.14 * math.sin(PI * f)
                + root_turn * 0.013 * f * f
                - 0.0015 * f
            )

            tone = -0.23 + 0.25 * q

            pale = lerp(
                pelvic_pale(f, q),
                -0.012,
                0.78 * ease(0.210, 0.300, span)
            )

            if ri == 0:
                values = body.values[root[j]]
                tone = lerp(values[0], tone, 0.76)
                pale = lerp(values[1], pale, 0.76)

            edge = max(
                0.23 * ease(0.76, 1.0, f),
                0.48 * ease(0.230, 0.295, span)
            )

            row.append(body.add(point(
                x, s, z, tone, pale,
                0.0, edge, 0.0, 0.82 if ri == 0 else 1.0
            )))

        free_rows.append(row)

    fillet = side_fin_fillet(root, free_rows, side)
    rows = [root, fillet] + free_rows

    for i, (a, b) in enumerate(zip(rows[:-1], rows[1:])):
        body.bridge(a, b, 3 if i >= 2 else None)

    tip = body.add(point(
        side * 0.295, 1.800, 0.225,
        -0.12, -0.014, 0.0, 0.55, 0.0, 1.0
    ))

    body.cap(rows[-1], tip, 3)


# --------------------------------------------------------------------
# Small second dorsal and anal fins
# --------------------------------------------------------------------

def small_median_fin(ventral):
    if ventral:
        name = "Anal"
        center = 180.0
        direction = -1.0

        root_lead, root_trail = 1.892, 2.114
        transition_lead, transition_trail = 1.920, 2.098

        sections = [
            (0.337, 1.941, 2.082, 0.0185, 0.010),
            (0.315, 1.965, 2.067, 0.0145, 0.005),
            (0.289, 1.995, 2.057, 0.0095, 0.002),
            (0.275, 2.022, 2.053, 0.0048, 0.000),
        ]

        tip_s, tip_z = 2.047, 0.268

    else:
        name = "SecondDorsal"
        center = 0.0
        direction = 1.0

        root_lead, root_trail = 1.795, 2.033
        transition_lead, transition_trail = 1.827, 2.015

        sections = [
            (0.555, 1.849, 1.998, 0.0200, -0.012),
            (0.574, 1.876, 1.975, 0.0150, -0.005),
            (0.599, 1.906, 1.960, 0.0100, -0.002),
            (0.613, 1.930, 1.955, 0.0050, 0.000),
        ]

        tip_s, tip_z = 1.948, 0.619

    def tone_value(f, q):
        return -0.30 if ventral else 0.76 - 0.10 * f

    def pale_value(f, q):
        return 0.031 - 0.013 * f if ventral else -0.105

    rows = [
        welded_root(
            name, FOIL_6,
            root_lead, root_trail,
            center, 17.0, direction, 0.115
        ),
        curved_root_row(
            FOIL_6,
            transition_lead, transition_trail,
            center, 11.4, direction, 0.0060,
            tone_value, pale_value, 0.48
        )
    ]

    for ri, (zbase, lead, trail, thickness, fall) in enumerate(sections):
        row = []

        for f, q in FOIL_6:
            s = lerp(lead, trail, f)
            z = zbase + fall * ease(0.48, 1.0, f)

            edge = max(
                0.24 * f ** 4 * ease(0.0, 2.0, ri),
                0.16 * ri
            )

            pale = pale_value(f, q)

            if ventral:
                pale -= 0.010 * ease(0.0, 3.0, ri)

            row.append(body.add(point(
                thickness * q, s, z,
                tone_value(f, q), pale,
                0.0, edge, 0.0, 1.0
            )))

        rows.append(row)

    for i, (a, b) in enumerate(zip(rows[:-1], rows[1:])):
        body.bridge(a, b, 3 if i >= 2 else None)

    tip = body.add(point(
        0.0, tip_s, tip_z,
        -0.16 if ventral else 0.64,
        0.004 if ventral else -0.10,
        0.0, 0.58, 0.0, 1.0
    ))

    body.cap(rows[-1], tip, 3)


small_median_fin(False)
small_median_fin(True)


# --------------------------------------------------------------------
# Recessed eye sockets and domed corneas
# A shared welded boundary retains the soft orbital skin fold.
# Corneal normals follow the continuous convex surface.
# --------------------------------------------------------------------

EYE_S = 0.284
EYE_Z = 0.472

EYE_RS = 0.0254
EYE_RZ = 0.0238

CORNEA_APEX = 0.0061
CORNEA_RECESS = 0.0014
CORNEA_DEPTH = CORNEA_APEX + CORNEA_RECESS


def head_at_height(s, z, side):
    theta = angle_for_height(s, z, side)
    p, values = section_point(s, theta)
    n = surface_normal(s, theta)

    return p, n, values, theta


def corneal_position(s, z, side, axis):
    p, n, values, theta = head_at_height(s, z, side)

    u = (s - EYE_S) / EYE_RS
    v = (z - EYE_Z) / EYE_RZ

    radial_squared = u * u + v * v

    curvature = (
        0.86 * radial_squared
        + 0.14 * radial_squared * radial_squared
    )

    lift = CORNEA_APEX - CORNEA_DEPTH * curvature

    return p + axis * lift


def corneal_normal(s, z, side, axis):
    delta = 0.00017

    ds = (
        corneal_position(s + delta, z, side, axis)
        - corneal_position(s - delta, z, side, axis)
    )

    dz = (
        corneal_position(s, z + delta, side, axis)
        - corneal_position(s, z - delta, side, axis)
    )

    n = ds.cross(dz).normalized()

    if n.dot(axis) < 0.0:
        n.negate()

    return n


for side in (-1.0, 1.0):
    name = "EyeR" if side > 0.0 else "EyeL"

    center_angle = angle_for_height(EYE_S, EYE_Z, side)
    direction = -side
    scale = 0.126

    eye_axis = surface_normal(EYE_S, center_angle)

    outer = opening_boundary(
        name, center_angle, direction, scale
    )

    rows = []

    orbital_sections = [
        (0.0365, 0.0342, 0.00000, 0.000),
        (0.0292, 0.0275, 0.00165, 0.075),
        (EYE_RS, EYE_RZ, -CORNEA_RECESS, 0.300),
    ]

    for ri, (rs, rz, rise, eye_value) in enumerate(orbital_sections):
        row = []
        chart = []

        for j in range(16):
            a = 2.0 * PI * j / 16.0

            s = EYE_S - rs * math.cos(a)
            z = EYE_Z + rz * math.sin(a)

            p, normal, values, theta = head_at_height(s, z, side)

            radial = V((0.0, -math.cos(a), math.sin(a)))
            radial -= normal * radial.dot(normal)
            radial.normalize()

            if ri == 0:
                override = normal

            elif ri == 1:
                local_rise = rise * (
                    1.0 + 0.22 * math.sin(a)
                )

                p += normal * local_rise
                override = (normal - radial * 0.085).normalized()

            else:
                p = corneal_position(s, z, side, eye_axis)
                override = (normal - radial * 0.47).normalized()

            idx = body.add((
                p,
                (
                    values[0], values[1], eye_value,
                    0.0, 0.0, 0.0
                )
            ), override)

            if ri == 2:
                body.cornea_normals[idx] = corneal_normal(
                    s, z, side, eye_axis
                )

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

    for j in range(16):
        body.sharp_edge(rows[2][j], rows[2][(j + 1) % 16])

    inner_cornea = []

    for j in range(8):
        a = 2.0 * PI * j / 8.0

        s = EYE_S - EYE_RS * 0.54 * math.cos(a)
        z = EYE_Z + EYE_RZ * 0.54 * math.sin(a)

        _, _, values, _ = head_at_height(s, z, side)

        p = corneal_position(s, z, side, eye_axis)
        n = corneal_normal(s, z, side, eye_axis)

        idx = body.add((
            p,
            (
                values[0], values[1], 0.720,
                0.0, 0.0, 0.0
            )
        ), n)

        body.cornea_normals[idx] = n
        inner_cornea.append(idx)

    _, _, values, _ = head_at_height(EYE_S, EYE_Z, side)

    apex_position = corneal_position(
        EYE_S, EYE_Z, side, eye_axis
    )

    apex_normal = corneal_normal(
        EYE_S, EYE_Z, side, eye_axis
    )

    center_idx = body.add((
        apex_position,
        (values[0], values[1], 1.0, 0.0, 0.0, 0.0)
    ), apex_normal)

    body.cornea_normals[center_idx] = apex_normal

    first_cornea_face = len(body.faces)

    body.bridge_reduced(rows[2], inner_cornea)
    body.cap(inner_cornea, center_idx)

    body.cornea_faces.update(
        range(first_cornea_face, len(body.faces))
    )


# --------------------------------------------------------------------
# Articulated peduncle
# The rounded front extends 50 mm inside the stationary body.
# Both exterior rings use identical positions, normals and attributes.
# --------------------------------------------------------------------

tail_grid = []

for i, profile in enumerate(tail_profile):
    s = profile[0]
    row = []

    for j in range(24):
        k = j if j <= 12 else 24 - j
        a = STALK_ANGLES[k] * (1.0 if j <= 12 else -1.0)

        if i == 2:
            item, normal = joint_samples[j]
        else:
            item = section_point(s, a, True)
            normal = None

            if i in (3, 4):
                normal = exterior_normal(s, a)

        row.append(tail.add(item, normal))

    tail_grid.append(row)

for a, b in zip(tail_grid[:-1], tail_grid[1:]):
    tail.bridge(a, b)

tail_front = tail.add(point(
    0.0, 2.200, AXIS_Z, 0.10, -0.040
))

tail.cap(tail_grid[0], tail_front)

for j in range(24):
    bi = body_grid[26][j]
    ti = tail_grid[2][j]

    assert (body.positions[bi] - tail.positions[ti]).length < 1.0e-8
    assert body.values[bi] == tail.values[ti]

    assert (
        body.normal_overrides[bi]
        - tail.normal_overrides[ti]
    ).length < 1.0e-7


# --------------------------------------------------------------------
# Crescent caudal fin
# Thin flexible trailing margin with a small recovered nick.
# --------------------------------------------------------------------

caudal_profile = [
    (0.007, 2.813, 2.8370, 0.0036),
    (0.022, 2.763, 2.8300, 0.0070),
    (0.061, 2.690, 2.8035, 0.0110),
    (0.120, 2.600, 2.7627, 0.0160),
    (0.190, 2.516, 2.7155, 0.0220),
    (0.274, 2.441, 2.6723, 0.0310),
    (0.332, 2.407, 2.6480, 0.0430),
    (0.387, 2.350, 2.6370, 0.0570),
    (0.425, 2.321, 2.6330, 0.0660),
    (0.472, 2.340, 2.6430, 0.0590),
    (0.535, 2.404, 2.6730, 0.0440),
    (0.603, 2.446, 2.7185, 0.0340),
    (0.680, 2.500, 2.7787, 0.0260),
    (0.751, 2.568, 2.8435, 0.0200),
    (0.800, 2.631, 2.8930, 0.0165),
    (0.815, 2.650, 2.9077, 0.0155),
    (0.822, 2.661, 2.9103, 0.0150),
    (0.833, 2.676, 2.9258, 0.0142),
    (0.862, 2.721, 2.9504, 0.0120),
    (0.890, 2.775, 2.9723, 0.0100),
    (0.915, 2.830, 2.9867, 0.0080),
    (0.932, 2.874, 2.9940, 0.0065),
    (0.956, 2.955, 2.9995, 0.0030),
]

caudal_rows = []

for z, lead, trail, thickness in caudal_profile:
    row = []

    for f, q in FOIL_8:
        s = lerp(lead, trail, f)

        away_from_stalk = ease(
            0.092, 0.245, abs(z - AXIS_Z)
        )

        thinning = (
            1.0
            - 0.14 * away_from_stalk
            - 0.39 * ease(0.43, 1.0, f)
        )

        x = q * thickness * thinning

        vertical = (z - AXIS_Z) / 0.532

        tone = (
            0.39 + 0.41 * vertical
            + 0.09 * (1.0 - f)
        )

        pale = (
            -0.063
            + 0.054 * gaussian(z, 0.326, 0.078)
            * (1.0 - ease(2.395, 2.548, s))
            * (1.0 - f)
        )

        ridge = (
            0.78
            * gaussian(z, AXIS_Z, 0.049)
            * (1.0 - ease(2.410, 2.550, s))
        )

        tone = lerp(tone, 0.54, ridge)
        pale = lerp(pale, -0.100, ridge)

        edge = max(
            0.34 * ease(0.76, 1.0, f),
            0.67 * ease(0.845, 0.964, z),
            0.54 * (1.0 - ease(0.0, 0.096, z))
        )

        row.append(tail.add(point(
            x, s, z, tone, pale,
            0.0, edge, ridge, 1.0
        )))

    caudal_rows.append(row)

for i in range(len(caudal_rows) - 1):
    a = caudal_rows[i]
    b = caudal_rows[i + 1]

    for j in range(8):
        if 6 <= i < 10 and j in (6, 7, 0, 1):
            continue

        k = (j + 1) % 8
        tail.quad(a[j], a[k], b[k], b[j])

    tail.sharp_edge(a[4], b[4])

lower_tip = tail.add(point(
    0.0, 2.838, 0.000,
    0.15, -0.20, 0.0, 0.61, 0.0, 1.0
))

upper_tip = tail.add(point(
    0.0, 3.000, 0.964,
    0.76, -0.20, 0.0, 0.73, 0.0, 1.0
))

tail.cap(caudal_rows[0], lower_tip, 4)
tail.cap(caudal_rows[-1], upper_tip, 4)

caudal_opening = [
    caudal_rows[10][0],
    caudal_rows[10][1],
    caudal_rows[10][2],
    caudal_rows[9][2],
    caudal_rows[8][2],
    caudal_rows[7][2],
    caudal_rows[6][2],
    caudal_rows[6][1],
    caudal_rows[6][0],
    caudal_rows[6][7],
    caudal_rows[6][6],
    caudal_rows[7][6],
    caudal_rows[8][6],
    caudal_rows[9][6],
    caudal_rows[10][6],
    caudal_rows[10][7],
]

stalk_correspondence = [
    0, 1, 2, 4, 6, 8, 10, 11,
    12, 13, 14, 16, 18, 20, 22, 23
]

last_stalk = tail_grid[-1]

for j in range(16):
    next_j = (j + 1) % 16

    a_index = stalk_correspondence[j]
    b_index = (
        stalk_correspondence[next_j]
        if next_j != 0 else 24
    )

    a = last_stalk[a_index % 24]
    b = last_stalk[b_index % 24]
    c = caudal_opening[next_j]
    d = caudal_opening[j]

    if b_index - a_index == 1:
        tail.quad(a, b, c, d)
    else:
        mid = last_stalk[(a_index + 1) % 24]

        tail.triangle(a, mid, d)
        tail.triangle(mid, c, d)
        tail.triangle(mid, b, c)


# --------------------------------------------------------------------
# Shared bake material
# All procedural fields use anatomical rest-space coordinates.
# The material has one Principled BSDF and four retained channels.
# --------------------------------------------------------------------

material = bpy.data.materials.new("Porbeagle_WetSharkskin")
material.use_nodes = True
material.diffuse_color = (0.034, 0.041, 0.046, 1.0)

tree = material.node_tree
nodes = tree.nodes
links = tree.links

nodes.clear()


def new_node(node_type, label=""):
    node = nodes.new(node_type)

    if label:
        node.label = label

    return node


def connect(value, socket):
    if isinstance(value, bpy.types.NodeSocket):
        links.new(value, socket)
    else:
        socket.default_value = value


def math_node(operation, a, b=None, c=None, label=""):
    node = new_node("ShaderNodeMath", label)
    node.operation = operation

    connect(a, node.inputs[0])

    if b is not None:
        connect(b, node.inputs[1])

    if c is not None:
        connect(c, node.inputs[2])

    return node.outputs[0]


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


def sqrt_node(a):
    return math_node('SQRT', a)


def clamp01(a):
    return minimum(1.0, maximum(0.0, a))


def mapping(value, low, high, out_low=0.0, out_high=1.0,
            smooth=False, label=""):
    node = new_node("ShaderNodeMapRange", label)

    node.data_type = 'FLOAT'
    node.interpolation_type = 'SMOOTHSTEP' if smooth else 'LINEAR'
    node.clamp = True

    connect(value, node.inputs[0])
    connect(low, node.inputs[1])
    connect(high, node.inputs[2])
    connect(out_low, node.inputs[3])
    connect(out_high, node.inputs[4])

    return node.outputs[0]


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
    node = new_node("ShaderNodeMix", label)

    node.data_type = 'RGBA'
    node.blend_type = 'MIX'
    node.clamp_factor = True

    connect(factor, node.inputs[0])
    connect(a, node.inputs[6])
    connect(b, node.inputs[7])

    return node.outputs[2]


def scale_color(color, scale, label=""):
    node = new_node("ShaderNodeVectorMath", label)
    node.operation = 'SCALE'

    connect(color, node.inputs[0])
    connect(scale, node.inputs["Scale"])

    return node.outputs["Vector"]


def vector_multiply(a, b, label=""):
    node = new_node("ShaderNodeVectorMath", label)
    node.operation = 'MULTIPLY'

    connect(a, node.inputs[0])
    connect(b, node.inputs[1])

    return node.outputs["Vector"]


def vector_add(a, b, label=""):
    node = new_node("ShaderNodeVectorMath", label)
    node.operation = 'ADD'

    connect(a, node.inputs[0])
    connect(b, node.inputs[1])

    return node.outputs["Vector"]


def attribute(name, vector=False):
    node = new_node("ShaderNodeAttribute", name)

    node.attribute_type = 'GEOMETRY'
    node.attribute_name = name

    return node.outputs["Vector" if vector else "Fac"]


def noise(vector, scale, detail, roughness,
          distortion=0.0, label=""):
    node = new_node("ShaderNodeTexNoise", label)

    node.noise_dimensions = '3D'

    connect(vector, node.inputs["Vector"])

    node.inputs["Scale"].default_value = scale
    node.inputs["Detail"].default_value = detail
    node.inputs["Roughness"].default_value = roughness
    node.inputs["Distortion"].default_value = distortion

    return node.outputs["Fac"]


def voronoi_distance(vector, scale, randomness, label=""):
    node = new_node("ShaderNodeTexVoronoi", label)

    node.voronoi_dimensions = '3D'
    node.feature = 'F1'
    node.distance = 'EUCLIDEAN'

    connect(vector, node.inputs["Vector"])

    node.inputs["Scale"].default_value = scale
    node.inputs["Randomness"].default_value = randomness

    return node.outputs["Distance"]


def rgba(r, g, b):
    return (r, g, b, 1.0)


def color_ramp(factor, stops, label=""):
    node = new_node("ShaderNodeValToRGB", label)

    ramp = node.color_ramp
    ramp.interpolation = 'EASE'

    ramp.elements[0].position = stops[0][0]
    ramp.elements[0].color = stops[0][1]

    ramp.elements[1].position = stops[-1][0]
    ramp.elements[1].color = stops[-1][1]

    for position, color in stops[1:-1]:
        element = ramp.elements.new(position)
        element.color = color

    connect(factor, node.inputs["Fac"])

    return node.outputs["Color"]


rest = attribute("AnatomicalPosition", True)

tone = attribute("DorsalTone")
white_distance = attribute("Countershade")
eye_radius = attribute("EyeRadius")
fin_margin = attribute("FinMargin")
keel = attribute("KeelBlend")
fin_surface = attribute("FinSurface")

separate = new_node("ShaderNodeSeparateXYZ", "Anatomical axes")
connect(rest, separate.inputs[0])

X = separate.outputs["X"]
S = separate.outputs["Y"]
Z = separate.outputs["Z"]

AX = absolute(X)


# --------------------------------------------------------------------
# Common skin field across the articulated join
# --------------------------------------------------------------------

joint_distance = absolute(sub(S, JOINT_S))

joint_blend = falloff(
    joint_distance, 0.012, 0.052,
    "Shared peduncle surface"
)

joint_vertical = div(sub(Z, AXIS_Z), 0.067)

joint_ridge = mul(
    smooth(AX, 0.055, 0.082),
    bell(joint_vertical, 0.365)
)

joint_base_tone = mapping(
    joint_vertical, -1.0, 1.0, -1.0, 1.0
)

joint_tone = blend_float(
    joint_ridge,
    joint_base_tone,
    add(0.52, mul(joint_base_tone, 0.23))
)

joint_boundary = sub(
    -0.245,
    mul(0.090, bell(sub(S, 2.18), 0.33))
)

joint_pale = blend_float(
    joint_ridge,
    mul(sub(joint_boundary, joint_vertical), 0.067),
    -0.100
)

tone = blend_float(joint_blend, tone, joint_tone)

white_distance = blend_float(
    joint_blend, white_distance, joint_pale
)

keel = blend_float(joint_blend, keel, joint_ridge)


# --------------------------------------------------------------------
# Charcoal slate pigmentation and dermal grain
# Colours are linear RGB.
# Signed transverse coordinates provide different patterns on each side.
# --------------------------------------------------------------------

long_coordinates = vector_multiply(
    rest, (1.32, 0.62, 1.18),
    "Longitudinal pigment structure"
)

grain_coordinates = vector_multiply(
    rest, (1.20, 0.72, 1.18),
    "Directional dermal texture"
)

wet_coordinates = vector_add(
    vector_multiply(rest, (1.10, 0.66, 1.23)),
    (4.73, 2.19, 8.53),
    "Independent wetness coordinates"
)

edge_coordinates = vector_add(
    vector_multiply(rest, (1.43, 0.82, 1.11)),
    (7.17, 13.48, 3.27),
    "Asymmetric flank pigmentation"
)

broad = noise(
    long_coordinates, 3.1, 4.7, 0.62, 0.25,
    "Broad charcoal variation"
)

clouds = noise(
    rest, 8.3, 4.2, 0.61, 0.30,
    "Soft dorsal mottling"
)

medium = noise(
    rest, 27.0, 3.8, 0.63, 0.15,
    "Pigment variation"
)

fine = noise(
    grain_coordinates, 182.0, 2.6, 0.59, 0.04,
    "Fine dermal grain"
)

micro = noise(
    grain_coordinates, 685.0, 2.1, 0.54, 0.0,
    "Dermal denticles"
)

wet_broad = noise(
    wet_coordinates, 5.3, 3.4, 0.58, 0.21,
    "Irregular film of water"
)

wet_detail = noise(
    wet_coordinates, 38.0, 2.7, 0.58, 0.10,
    "Small wet patches"
)

edge_broad = noise(
    edge_coordinates, 6.0, 3.3, 0.57, 0.28,
    "Clouded countershading"
)

edge_medium = noise(
    edge_coordinates, 23.0, 3.6, 0.60, 0.14,
    "Pigment drifting into the belly"
)

broad_c = sub(broad, 0.5)
clouds_c = sub(clouds, 0.5)
medium_c = sub(medium, 0.5)
fine_c = sub(fine, 0.5)
micro_c = sub(micro, 0.5)

keel_mask = smooth(
    keel, 0.035, 0.68,
    "Rounded peduncle ridges"
)

ordinary_skin = sub(1.0, keel_mask)

tone_var = add(
    tone,
    mul(
        ordinary_skin,
        add(
            mul(broad_c, 0.26),
            add(
                mul(clouds_c, 0.17),
                mul(medium_c, 0.044)
            )
        )
    )
)

tone_map = mapping(tone_var, -0.65, 1.05)

back_color = color_ramp(
    tone_map,
    [
        (0.000, rgba(0.2390, 0.2560, 0.2530)),
        (0.180, rgba(0.1510, 0.1660, 0.1660)),
        (0.360, rgba(0.0840, 0.0990, 0.1030)),
        (0.540, rgba(0.0410, 0.0510, 0.0570)),
        (0.730, rgba(0.0230, 0.0290, 0.0335)),
        (0.880, rgba(0.0155, 0.0200, 0.0235)),
        (1.000, rgba(0.0115, 0.0150, 0.0180)),
    ],
    "Dark charcoal slate"
)

spine = mul(
    smooth(tone, 0.52, 0.985),
    falloff(AX, 0.018, 0.157)
)

spine = mul(
    spine,
    mul(
        add(0.76, mul(broad, 0.40)),
        sub(1.0, mul(fin_surface, 0.71))
    )
)

back_color = scale_color(
    back_color,
    sub(1.0, mul(spine, 0.285)),
    "Deep charcoal spine"
)

mottle = mul(
    smooth(clouds, 0.445, 0.705),
    mul(smooth(tone, -0.22, 0.72), ordinary_skin)
)

back_color = mix_color(
    mul(mottle, 0.086),
    back_color,
    rgba(0.088, 0.102, 0.106),
    "Soft pale mottling beneath the skin"
)

dark_mottle = mul(
    falloff(clouds, 0.257, 0.485),
    smooth(tone, 0.02, 0.78)
)

back_color = scale_color(
    back_color,
    sub(1.0, mul(dark_mottle, 0.145)),
    "Deeper pigment clouds"
)

belly_color = mix_color(
    mapping(broad, 0.22, 0.78),
    rgba(0.525, 0.559, 0.536),
    rgba(0.735, 0.752, 0.701),
    "Natural ivory underside"
)


# --------------------------------------------------------------------
# Soft irregular grey-to-white transition
# A broad blend carries scattered pigment into the ventral skin.
# --------------------------------------------------------------------

boundary_breakup = add(
    mul(sub(edge_broad, 0.5), 0.069),
    add(
        mul(sub(edge_medium, 0.5), 0.028),
        mul(fine_c, 0.0031)
    )
)

boundary_breakup = mul(
    boundary_breakup,
    mul(
        ordinary_skin,
        sub(1.0, mul(fin_surface, 0.78))
    )
)

pale_field = add(white_distance, boundary_breakup)

blend_width = blend_float(
    fin_surface,
    add(0.0245, mul(sub(edge_broad, 0.5), 0.012)),
    0.0105
)

belly_mask = mul(
    smooth(
        pale_field,
        mul(-1.0, blend_width),
        blend_width,
        "Soft irregular countershading"
    ),
    ordinary_skin
)

skin = mix_color(
    belly_mask,
    back_color,
    belly_color,
    "Diffuse transition to the white belly"
)

ventral_drift = mul(
    smooth(pale_field, -0.004, 0.016),
    falloff(pale_field, 0.034, 0.112)
)

ventral_drift = mul(
    ventral_drift,
    mul(
        sub(1.0, mul(fin_surface, 0.94)),
        ordinary_skin
    )
)

smudges = mul(
    ventral_drift,
    mul(
        smooth(edge_medium, 0.445, 0.698),
        smooth(edge_broad, 0.33, 0.67)
    )
)

skin = mix_color(
    mul(smudges, 0.245),
    skin,
    rgba(0.192, 0.215, 0.213),
    "Faint grey smudges in the white"
)

freckle_distance = voronoi_distance(
    edge_coordinates, 91.0, 0.97,
    "Scattered flank freckles"
)

freckles = mul(
    ventral_drift,
    mul(
        falloff(freckle_distance, 0.062, 0.237),
        smooth(medium, 0.455, 0.675)
    )
)

skin = mix_color(
    mul(freckles, 0.27),
    skin,
    rgba(0.123, 0.145, 0.147),
    "Sparse pigment freckles"
)

variation = add(
    1.0,
    mul(
        ordinary_skin,
        add(
            mul(broad_c, 0.185),
            add(
                mul(medium_c, 0.123),
                mul(fine_c, 0.050)
            )
        )
    )
)

skin = scale_color(
    skin, variation,
    "Layered natural pigmentation"
)


# --------------------------------------------------------------------
# Pale free rear corner of the first dorsal and subtle fin wear
# --------------------------------------------------------------------

dorsal_region = mul(
    mul(
        smooth(S, 1.191, 1.228),
        falloff(S, 1.371, 1.405)
    ),
    mul(
        smooth(Z, 0.658, 0.687),
        falloff(Z, 0.750, 0.783)
    )
)

dorsal_region = mul(
    dorsal_region,
    mul(
        falloff(AX, 0.032, 0.074),
        smooth(fin_surface, 0.13, 0.82)
    )
)

patch_front = add(
    1.228,
    add(
        mul(sub(Z, 0.700), 0.48),
        mul(maximum(0.0, sub(Z, 0.739)), 1.22)
    )
)

patch_edge = add(
    sub(S, patch_front),
    mul(medium_c, 0.009)
)

ivory_patch = mul(
    dorsal_region,
    smooth(patch_edge, -0.012, 0.014)
)

skin = mix_color(
    mul(ivory_patch, 0.89),
    skin,
    rgba(0.628, 0.651, 0.601),
    "Soft white first dorsal patch"
)

margin_mask = mul(
    fin_margin,
    add(0.48, mul(medium, 0.52))
)

skin = mix_color(
    mul(margin_mask, 0.235),
    skin,
    rgba(0.183, 0.202, 0.205),
    "Paler worn fin extremities"
)

keel_color = mix_color(
    mapping(broad, 0.25, 0.78),
    rgba(0.026, 0.034, 0.037),
    rgba(0.048, 0.058, 0.061),
    "Slate peduncle pigment"
)

skin = mix_color(
    mul(keel_mask, 0.81),
    skin,
    keel_color,
    "Continuous keel pigmentation"
)


# --------------------------------------------------------------------
# Five curved gill openings
#
# Each slit has an independent smooth profile. The posterior margin
# of the anterior flap rises gently and rolls over a narrow recess.
# Relief is expressed in metres for the normal-map bake.
# --------------------------------------------------------------------

gill_specs = [
    (0.4565, 0.439, 0.108, 0.0270, 0.0135, -0.0043, 0.0059),
    (0.5010, 0.445, 0.117, 0.0305, 0.0100, -0.0047, 0.0064),
    (0.5505, 0.447, 0.115, 0.0265, 0.0060, -0.0018, 0.0061),
    (0.6000, 0.444, 0.107, 0.0220, 0.0030,  0.0015, 0.0057),
    (0.6460, 0.437, 0.094, 0.0175, 0.0005,  0.0030, 0.0053),
]

gill_flank = mul(
    smooth(AX, 0.112, 0.166),
    falloff(AX, 0.249, 0.281)
)

gill_flank = mul(
    gill_flank,
    falloff(fin_surface, 0.08, 0.64)
)

gill_fold = 0.0
gill_recess = 0.0
gill_shadow = 0.0
gill_roll = 0.0
gill_rear = 0.0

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

    slope = div(
        add(
            mul(2.0 * bow, v),
            add(lean, mul(3.0 * asymmetry, v2))
        ),
        half_length
    )

    d = div(
        sub(S, curve),
        sqrt_node(add(1.0, square(slope)))
    )

    end_fade = falloff(absolute(v), 0.68, 1.055)
    taper = sub(1.0, mul(0.52, clamp01(v2)))

    local_width = mul(width, taper)
    coverage = mul(end_fade, gill_flank)

    # Broad lift of the skin over the cartilaginous flap.
    fold = mul(
        coverage,
        mul(
            bell(
                add(d, mul(local_width, 1.48)),
                mul(local_width, 2.08)
            ),
            falloff(
                d,
                mul(local_width, -0.34),
                mul(local_width, 0.49)
            )
        )
    )

    # Rounded, raised free edge over the opening.
    roll = mul(
        coverage,
        bell(
            add(d, mul(local_width, 0.46)),
            mul(local_width, 0.70)
        )
    )

    # Narrow opening immediately behind the overlapping edge.
    recess = mul(
        coverage,
        bell(
            sub(d, mul(local_width, 0.35)),
            mul(local_width, 0.60)
        )
    )

    shadow = mul(
        coverage,
        bell(
            sub(d, mul(local_width, 0.84)),
            mul(local_width, 1.69)
        )
    )

    rear = mul(
        coverage,
        bell(
            sub(d, mul(local_width, 1.78)),
            mul(local_width, 1.05)
        )
    )

    gill_fold = maximum(gill_fold, fold)
    gill_recess = maximum(gill_recess, recess)
    gill_shadow = maximum(gill_shadow, shadow)
    gill_roll = maximum(gill_roll, roll)
    gill_rear = maximum(gill_rear, rear)

skin = scale_color(
    skin,
    sub(
        1.0,
        add(
            mul(gill_shadow, 0.205),
            mul(gill_recess, 0.315)
        )
    ),
    "Shallow occlusion beneath gill flaps"
)

skin = scale_color(
    skin,
    add(
        1.0,
        add(
            mul(gill_roll, 0.067),
            mul(gill_fold, 0.025)
        )
    ),
    "Soft reflected tone on raised gill skin"
)

gill_height = add(
    mul(gill_fold, 0.00215),
    add(
        mul(gill_roll, 0.00136),
        add(
            mul(gill_recess, -0.00174),
            mul(gill_rear, 0.00039)
        )
    )
)


# --------------------------------------------------------------------
# Closed mouth, lip fold and small corner creases
# --------------------------------------------------------------------

jaw_x = div(AX, 0.181)

jaw_station = add(
    0.224,
    mul(0.162, power(jaw_x, 2.32))
)

jaw_gradient = mul(
    2.07646,
    power(jaw_x, 1.32)
)

jaw_signed = div(
    sub(S, jaw_station),
    sqrt_node(add(1.0, square(jaw_gradient)))
)

jaw_underside = mul(
    falloff(Z, 0.376, 0.397),
    mul(
        smooth(S, 0.202, 0.219),
        falloff(S, 0.380, 0.399)
    )
)

jaw_underside = mul(
    jaw_underside,
    falloff(AX, 0.1785, 0.1875)
)

mouth_fold = mul(
    jaw_underside,
    bell(jaw_signed, 0.00255)
)

mouth_shadow = mul(
    jaw_underside,
    bell(jaw_signed, 0.0078)
)

upper_lip = mul(
    jaw_underside,
    bell(add(jaw_signed, 0.0052), 0.0058)
)

lower_lip = mul(
    jaw_underside,
    bell(sub(jaw_signed, 0.0064), 0.0064)
)

corner_t = div(sub(S, 0.368), 0.044)
corner_tc = clamp01(corner_t)

corner_z = add(
    0.363,
    add(
        mul(corner_tc, 0.0125),
        mul(square(corner_tc), -0.0060)
    )
)

corner_crease = mul(
    mul(
        smooth(AX, 0.157, 0.176),
        mul(
            smooth(corner_t, 0.0, 0.25),
            falloff(corner_t, 0.52, 1.0)
        )
    ),
    bell(
        sub(Z, corner_z),
        sub(0.0037, mul(corner_tc, 0.0014))
    )
)

skin = scale_color(
    skin,
    sub(
        1.0,
        add(
            mul(mouth_shadow, 0.20),
            add(
                mul(mouth_fold, 0.51),
                mul(corner_crease, 0.22)
            )
        )
    ),
    "Closed mouth and corner creases"
)

skin = mix_color(
    mul(upper_lip, 0.115),
    skin,
    rgba(0.340, 0.367, 0.340),
    "Muted upper lip"
)

skin = mix_color(
    mul(lower_lip, 0.135),
    skin,
    rgba(0.714, 0.714, 0.653),
    "Soft lower lip fold"
)

# Small, partly concealed tooth tips along a limited part of the seam.
tooth_phase = add(
    div(AX, 0.0107),
    add(
        mul(medium_c, 0.115),
        mul(X, 0.73)
    )
)

tooth_repeat = absolute(
    sub(math_node('FRACT', tooth_phase), 0.5)
)

tooth_depth = div(
    add(jaw_signed, 0.00125),
    0.00345
)

tooth_width = mul(
    0.152,
    sub(1.0, clamp01(tooth_depth))
)

tooth_shape = mul(
    falloff(
        tooth_repeat,
        mul(tooth_width, 0.50),
        add(tooth_width, 0.028)
    ),
    mul(
        smooth(tooth_depth, -0.04, 0.17),
        falloff(tooth_depth, 0.68, 1.0)
    )
)

tooth_region = mul(
    jaw_underside,
    mul(
        smooth(AX, 0.036, 0.063),
        falloff(AX, 0.111, 0.135)
    )
)

tooth_tips = mul(
    tooth_region,
    mul(
        tooth_shape,
        mapping(medium, 0.300, 0.685, 0.35, 1.0, True)
    )
)

skin = mix_color(
    mul(tooth_tips, 0.71),
    skin,
    rgba(0.688, 0.665, 0.555),
    "Few concealed ivory tooth tips"
)

jaw_height = add(
    mul(upper_lip, 0.00108),
    add(
        mul(lower_lip, 0.00125),
        add(
            mul(mouth_fold, -0.00168),
            add(
                mul(corner_crease, -0.00068),
                mul(tooth_tips, 0.00027)
            )
        )
    )
)


# --------------------------------------------------------------------
# Paired curved nasal openings and small skin flaps
# --------------------------------------------------------------------

nostril_u = div(sub(AX, 0.0865), 0.0174)

nostril_curve = add(
    0.145,
    add(
        mul(nostril_u, -0.0096),
        mul(square(nostril_u), 0.0045)
    )
)

nostril_d = div(
    sub(S, nostril_curve),
    sqrt_node(
        add(
            1.0,
            square(add(-0.5517, mul(nostril_u, 0.5172)))
        )
    )
)

nostril_extent = mul(
    falloff(absolute(nostril_u), 0.61, 1.045),
    falloff(Z, 0.422, 0.441)
)

nostril_width = mul(
    0.00365,
    sub(1.0, mul(0.44, clamp01(square(nostril_u))))
)

nostril = mul(
    nostril_extent,
    bell(nostril_d, nostril_width)
)

nasal_shadow = mul(
    nostril_extent,
    bell(
        sub(nostril_d, 0.0019),
        0.0067
    )
)

nasal_flap = mul(
    nostril_extent,
    mul(
        bell(add(nostril_d, 0.0037), 0.0041),
        falloff(nostril_u, 0.07, 0.89)
    )
)

nasal_rim = mul(
    nostril_extent,
    bell(sub(nostril_d, 0.0055), 0.0040)
)

skin = scale_color(
    skin,
    sub(1.0, mul(nasal_shadow, 0.29)),
    "Nasal recess"
)

skin = mix_color(
    mul(nostril, 0.91),
    skin,
    rgba(0.0090, 0.0110, 0.0100),
    "Short curved nostril slits"
)

skin = scale_color(
    skin,
    add(1.0, mul(nasal_flap, 0.083)),
    "Small raised anterior nasal flaps"
)

nasal_height = add(
    mul(nostril, -0.00185),
    add(
        mul(nasal_flap, 0.00163),
        mul(nasal_rim, 0.00053)
    )
)

pore_distance = voronoi_distance(
    rest, 87.0, 0.94,
    "Ampullary pores"
)

pores = mul(
    falloff(pore_distance, 0.038, 0.124),
    mul(
        falloff(S, 0.204, 0.352),
        falloff(Z, 0.450, 0.486)
    )
)

pores = mul(
    pores,
    sub(1.0, maximum(nostril, mouth_shadow))
)

skin = mix_color(
    mul(pores, 0.39),
    skin,
    rgba(0.071, 0.084, 0.081),
    "Small sensory pores around the snout"
)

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

lateral = mul(lateral, sub(1.0, fin_surface))

skin = mix_color(
    mul(lateral, 0.062),
    skin,
    rgba(0.210, 0.225, 0.224),
    "Faint lateral sensory line"
)


# --------------------------------------------------------------------
# Three short, distinct healed scratches
# --------------------------------------------------------------------

def old_scratch(s0, z0, length, rise, width, bow,
                side, fin=False):
    t = div(sub(S, s0), length)
    tc = clamp01(t)

    arch = mul(4.0, mul(tc, sub(1.0, tc)))

    line = add(
        z0,
        add(
            mul(tc, rise),
            add(mul(arch, bow), mul(fine_c, 0.00075))
        )
    )

    distance = absolute(sub(Z, line))

    effective_width = mul(
        width,
        add(0.10, mul(0.90, arch))
    )

    coverage = falloff(
        div(distance, maximum(effective_width, 0.0001)),
        0.15, 1.16
    )

    end_mask = mul(
        smooth(t, 0.0, 0.095),
        falloff(t, 0.904, 1.0)
    )

    signed_side = mul(X, float(side))

    if fin:
        surface_mask = mul(
            smooth(signed_side, 0.001, 0.009),
            mul(
                falloff(AX, 0.060, 0.090),
                smooth(fin_surface, 0.55, 0.95)
            )
        )
    else:
        surface_mask = mul(
            smooth(signed_side, 0.075, 0.132),
            falloff(fin_surface, 0.10, 0.65)
        )

    return mul(
        mul(coverage, end_mask),
        mul(
            surface_mask,
            add(0.40, mul(medium, 0.60))
        )
    )


scratch_specs = [
    (0.809, 0.514, 0.083,  0.027, 0.00135,  0.0032,  1, False),
    (1.305, 0.500, 0.104, -0.037, 0.00165, -0.0027, -1, False),
    (1.091, 0.850, 0.051,  0.032, 0.00110,  0.0018,  1, True),
]

scars = 0.0

for specification in scratch_specs:
    scars = maximum(
        scars,
        old_scratch(*specification)
    )

skin = mix_color(
    mul(scars, 0.285),
    skin,
    rgba(0.301, 0.322, 0.302),
    "Three faint healed scratches"
)

dorsal_nick = mul(
    falloff(
        add(
            square(div(sub(S, 1.221), 0.008)),
            square(div(sub(Z, 0.918), 0.006))
        ),
        0.18, 1.33
    ),
    falloff(AX, 0.016, 0.035)
)

tail_nick = mul(
    falloff(
        add(
            square(div(sub(S, 2.911), 0.008)),
            square(div(sub(Z, 0.822), 0.006))
        ),
        0.18, 1.32
    ),
    falloff(AX, 0.014, 0.032)
)

nick_wear = maximum(dorsal_nick, tail_nick)

skin = mix_color(
    mul(nick_wear, 0.175),
    skin,
    rgba(0.211, 0.234, 0.226),
    "Healed irregular trailing margins"
)


# --------------------------------------------------------------------
# Dark brown iris, near-black pupil and soft orbital occlusion
# The wet highlight is entirely a reflection on the convex cornea.
# --------------------------------------------------------------------

eye_mask = smooth(
    eye_radius, 0.237, 0.296,
    "Corneal boundary"
)

eye_smooth_mask = smooth(
    eye_radius, 0.177, 0.293,
    "Polished wet cornea"
)

orbital_shadow = mul(
    smooth(eye_radius, 0.023, 0.183),
    falloff(eye_radius, 0.215, 0.305)
)

skin = scale_color(
    skin,
    sub(1.0, mul(orbital_shadow, 0.32)),
    "Natural shadow within the shallow socket"
)

eye_u = div(sub(S, EYE_S), EYE_RS)
eye_v = div(sub(Z, EYE_Z), EYE_RZ)

iris_distance = sqrt_node(
    add(square(eye_u), square(eye_v))
)

pupil_to_iris = smooth(
    iris_distance, 0.42, 0.84,
    "Soft pupil-to-iris transition"
)

iris_color = mix_color(
    mapping(clouds, 0.28, 0.72),
    rgba(0.0057, 0.0035, 0.0024),
    rgba(0.0082, 0.0050, 0.0031),
    "Very dark brown iris"
)

eye_color = mix_color(
    pupil_to_iris,
    rgba(0.00065, 0.00078, 0.00087),
    iris_color,
    "Near-black pupil"
)

eye_color = scale_color(
    eye_color,
    sub(
        1.0,
        mul(smooth(iris_distance, 0.80, 1.02), 0.23)
    ),
    "Soft peripheral eye shadow"
)

skin = mix_color(
    eye_mask,
    skin,
    eye_color,
    "Dark wet porbeagle eye"
)


# --------------------------------------------------------------------
# Variable roughness
# Fine matte denticles interrupt reflections across the back.
# Irregular water films locally smooth the wet surface.
# --------------------------------------------------------------------

wet_patch = smooth(
    add(
        wet_broad,
        mul(sub(wet_detail, 0.5), 0.42)
    ),
    0.431, 0.655,
    "Uneven water coverage"
)

wet_patch = mul(
    wet_patch,
    add(0.80, mul(medium, 0.20))
)

rough_base = add(
    0.405,
    add(
        mul(broad_c, 0.090),
        add(
            mul(clouds_c, 0.064),
            mul(medium_c, 0.094)
        )
    )
)

rough_grain = add(
    mul(fine_c, 0.145),
    mul(micro_c, 0.091)
)

rough_skin = add(
    rough_base,
    add(
        rough_grain,
        mul(belly_mask, 0.020)
    )
)

rough_skin = sub(
    rough_skin,
    mul(wet_patch, 0.122)
)

rough_skin = add(
    rough_skin,
    add(
        mul(scars, 0.041),
        add(
            mul(gill_recess, 0.030),
            mul(fin_margin, 0.023)
        )
    )
)

rough_skin = add(
    rough_skin,
    mul(orbital_shadow, -0.043)
)

keel_roughness = sub(
    add(0.347, mul(broad_c, 0.051)),
    mul(wet_patch, 0.068)
)

rough_skin = blend_float(
    keel_mask,
    rough_skin,
    keel_roughness
)

rough_skin = minimum(
    0.565,
    maximum(0.225, rough_skin)
)

rough_skin = blend_float(
    tooth_tips,
    rough_skin,
    0.251
)

roughness = blend_float(
    eye_smooth_mask,
    rough_skin,
    0.034
)


# --------------------------------------------------------------------
# Fine dermal relief and anatomical relief
# All detail contributes to the baked normal channel.
# --------------------------------------------------------------------

micro_height = add(
    mul(fine, 0.36),
    mul(micro, 0.64)
)

texture_strength = mul(
    0.355,
    mul(
        sub(1.0, eye_smooth_mask),
        sub(1.0, mul(keel_mask, 0.94))
    )
)

texture_strength = mul(
    texture_strength,
    sub(1.0, mul(wet_patch, 0.36))
)

# Smoothly suppress derivative-sensitive microrelief at the common
# cross-section. Both parts retain the same rest-space roughness field.
joint_normal_fade = smooth(
    joint_distance, 0.0035, 0.026,
    "Matched articulated surface normals"
)

texture_strength = mul(
    texture_strength,
    joint_normal_fade
)

micro_bump = new_node(
    "ShaderNodeBump",
    "Fine matte sharkskin denticles"
)

micro_bump.inputs["Distance"].default_value = 0.000245

connect(
    texture_strength,
    micro_bump.inputs["Strength"]
)

connect(
    micro_height,
    micro_bump.inputs["Height"]
)

facial_relief = add(
    gill_height,
    add(
        jaw_height,
        add(
            nasal_height,
            add(
                mul(pores, -0.000132),
                mul(scars, -0.000068)
            )
        )
    )
)

detail_bump = new_node(
    "ShaderNodeBump",
    "Gill flaps, nasal folds and closed lips"
)

detail_bump.inputs["Distance"].default_value = 1.0

detail_strength = mul(
    0.83,
    mul(
        sub(1.0, eye_smooth_mask),
        joint_normal_fade
    )
)

connect(
    detail_strength,
    detail_bump.inputs["Strength"]
)

connect(
    facial_relief,
    detail_bump.inputs["Height"]
)

connect(
    micro_bump.outputs["Normal"],
    detail_bump.inputs["Normal"]
)

principled = new_node(
    "ShaderNodeBsdfPrincipled",
    "Wet charcoal porbeagle skin"
)

connect(skin, principled.inputs["Base Color"])

principled.inputs["Metallic"].default_value = 0.0

connect(
    roughness,
    principled.inputs["Roughness"]
)

connect(
    detail_bump.outputs["Normal"],
    principled.inputs["Normal"]
)

output = new_node(
    "ShaderNodeOutputMaterial",
    "Surface"
)

connect(
    principled.outputs["BSDF"],
    output.inputs["Surface"]
)


# --------------------------------------------------------------------
# Arrange the procedural graph by dependency depth
# --------------------------------------------------------------------

depth_cache = {}
columns = {}
dependencies = {}

for node in nodes:
    dependencies[node.name] = []

for link in links:
    dependencies[link.to_node.name].append(link.from_node)


def node_depth(node):
    key = node.name

    if key in depth_cache:
        return depth_cache[key]

    depth = 0

    for parent in dependencies[key]:
        depth = max(depth, node_depth(parent) + 1)

    depth_cache[key] = depth

    return depth


for node in nodes:
    depth = node_depth(node)
    row = columns.get(depth, 0)

    node.location = (
        depth * 235.0,
        -row * 285.0
    )

    columns[depth] = row + 1


# --------------------------------------------------------------------
# Final scene
# Two closed mesh objects, one shared material, no UV layers.
# --------------------------------------------------------------------

triangle_count = len(body.faces) + len(tail.faces)

assert triangle_count <= 3000, triangle_count

porbeagle = body.build(
    "Porbeagle", ORIGIN, material
)

moving_tail = tail.build(
    "Move_Tail", HINGE, material
)

moving_tail.parent = porbeagle
moving_tail.matrix_parent_inverse = mathutils.Matrix.Identity(4)

moving_tail.location = HINGE
moving_tail.rotation_mode = 'XYZ'
moving_tail.rotation_euler = (0.0, 0.0, 0.0)

# Local Z rotation of Move_Tail provides the lateral swimming stroke.
# The rounded overlapping joint accommodates +/- 25 degrees.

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

assert (
    porbeagle.data.materials[0]
    == moving_tail.data.materials[0]
)

assert sum(
    node.type == 'BSDF_PRINCIPLED'
    for node in material.node_tree.nodes
) == 1

bpy.context.view_layer.update()

world_vertices = [
    obj.matrix_world @ vertex.co
    for obj in (porbeagle, moving_tail)
    for vertex in obj.data.vertices
]

minimum_x = min(p.x for p in world_vertices)
maximum_x = max(p.x for p in world_vertices)

minimum_y = min(p.y for p in world_vertices)
maximum_y = max(p.y for p in world_vertices)

minimum_z = min(p.z for p in world_vertices)
maximum_z = max(p.z for p in world_vertices)

assert abs(minimum_z) < 0.00001
assert abs(maximum_z - 1.052) < 0.00001
assert abs(maximum_y - minimum_y - 3.000) < 0.00001
assert abs(maximum_x - minimum_x - 1.604) < 0.00001
assert abs(maximum_x + minimum_x) < 0.00001
assert abs(maximum_y + minimum_y) < 0.00001

assert (porbeagle.matrix_world.translation - ORIGIN).length < 0.00001

assert (
    moving_tail.matrix_world.translation - HINGE
).length < 0.00001

assert abs(
    min(
        (moving_tail.matrix_world @ vertex.co).y
        for vertex in moving_tail.data.vertices
    ) - 0.700
) < 0.00001
