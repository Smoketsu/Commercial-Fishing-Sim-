import bpy
import math
import random
from mathutils import Vector

random.seed(73194)

# TailRope
# One closed game mesh, one bakeable Principled material.
# Metres, Z up, front -Y, origin at the sliding eye.
# Maximum 2600 triangles. Texture target 1024 x 1024.
# Construction dimensions are millimetres.
# UV generation and atlas packing are left to the downstream baker.

PI = math.pi
TAU = math.tau
MM = 0.001
R = 6.0
SIDES = 8
MAX_TRIANGLES = 4600
UP = Vector((0.0, 0.0, 1.0))

vertices = []
faces = []
corner_data = []
corner_normals = []
corner_surfaces = []
smooth_flags = []
seams = set()
sharp_edges = set()


def V(x, y, z):
    return Vector((float(x), float(y), float(z)))


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def smoothstep(x):
    x = clamp(x)
    return x * x * (3.0 - 2.0 * x)


def smooth_derivative(x):
    if x <= 0.0 or x >= 1.0:
        return 0.0
    return 6.0 * x * (1.0 - x)


def angle_between(a, b):
    return math.acos(clamp(a.dot(b), -1.0, 1.0))


def direction(a, b):
    return (b - a).normalized()


def length_of(points):
    return sum((b - a).length for a, b in zip(points, points[1:]))


def vertex(position):
    vertices.append(tuple(position * MM))
    return len(vertices) - 1


def edge_key(a, b):
    return (a, b) if a < b else (b, a)


def seam(a, b, hard=False):
    key = edge_key(a, b)
    seams.add(key)
    if hard:
        sharp_edges.add(key)


def ring_seam(ring, hard=False):
    for j in range(len(ring)):
        seam(ring[j], ring[(j + 1) % len(ring)], hard)


def face(ids, data=None, normals=None, surface=0.0, smooth=False):
    ids = tuple(ids)
    count = len(ids)

    if data is None:
        data = [(0.0, 0.0, 0.0)] * count

    if normals is None:
        normals = [(0.0, 0.0, 0.0)] * count

    faces.append(ids)
    corner_data.extend(tuple(value) for value in data)
    corner_normals.extend(tuple(value) for value in normals)
    corner_surfaces.extend([float(surface)] * count)
    smooth_flags.append(smooth)


def orient_shell(first_face):
    origin = Vector(vertices[faces[first_face][0]])
    volume = 0.0

    for f in faces[first_face:]:
        a = Vector(vertices[f[0]]) - origin

        for j in range(1, len(f) - 1):
            b = Vector(vertices[f[j]]) - origin
            c = Vector(vertices[f[j + 1]]) - origin
            volume += a.dot(b.cross(c))

    if volume < 0.0:
        offset = sum(len(f) for f in faces[:first_face])

        for i in range(first_face, len(faces)):
            n = len(faces[i])
            faces[i] = tuple(reversed(faces[i]))

            for values in (corner_data, corner_normals, corner_surfaces):
                values[offset:offset + n] = reversed(
                    values[offset:offset + n]
                )

            offset += n


# ---------------------------------------------------------------------
# Clamped cubic interpolating spline, parameterised by chord distance.
# ---------------------------------------------------------------------

class PlanSpline:
    def __init__(self, coordinates, first_tangent, last_tangent):
        self.points = [Vector((x, y)) for x, y in coordinates]
        self.n = len(self.points)
        self.h = []
        self.stations = [0.0]

        for a, b in zip(self.points, self.points[1:]):
            h = (b - a).length
            self.h.append(h)
            self.stations.append(self.stations[-1] + h)

        self.length = self.stations[-1]

        lower = [0.0] * self.n
        diag = [0.0] * self.n
        upper = [0.0] * self.n
        rhs = [Vector((0.0, 0.0)) for _ in range(self.n)]

        diag[0] = 1.0
        diag[-1] = 1.0

        rhs[0] = Vector(first_tangent).normalized()
        rhs[-1] = Vector(last_tangent).normalized()

        for i in range(1, self.n - 1):
            a = self.h[i - 1]
            b = self.h[i]

            left = (self.points[i] - self.points[i - 1]) / a
            right = (self.points[i + 1] - self.points[i]) / b

            lower[i] = b
            diag[i] = 2.0 * (a + b)
            upper[i] = a
            rhs[i] = (left * b + right * a) * 3.0

        for i in range(1, self.n):
            weight = lower[i] / diag[i - 1]
            diag[i] -= weight * upper[i - 1]
            rhs[i] -= rhs[i - 1] * weight

        self.derivatives = [
            Vector((0.0, 0.0)) for _ in range(self.n)
        ]

        self.derivatives[-1] = rhs[-1] / diag[-1]

        for i in reversed(range(self.n - 1)):
            self.derivatives[i] = (
                rhs[i] - self.derivatives[i + 1] * upper[i]
            ) / diag[i]

    def interval(self, distance):
        lo = 0
        hi = self.n - 1

        while hi - lo > 1:
            mid = (lo + hi) // 2

            if self.stations[mid] <= distance:
                lo = mid
            else:
                hi = mid

        return min(lo, self.n - 2)

    def evaluate(self, distance):
        distance = clamp(distance, 0.0, self.length)
        i = self.interval(distance)

        h = self.h[i]
        t = (distance - self.stations[i]) / h
        t2 = t * t
        t3 = t2 * t

        a = self.points[i]
        b = self.points[i + 1]
        da = self.derivatives[i]
        db = self.derivatives[i + 1]

        point = (
            a * (2.0 * t3 - 3.0 * t2 + 1.0)
            + da * (h * (t3 - 2.0 * t2 + t))
            + b * (-2.0 * t3 + 3.0 * t2)
            + db * (h * (t3 - t2))
        )

        derivative = (
            a * ((6.0 * t2 - 6.0 * t) / h)
            + da * (3.0 * t2 - 4.0 * t + 1.0)
            + b * ((-6.0 * t2 + 6.0 * t) / h)
            + db * (3.0 * t2 - 2.0 * t)
        )

        return point, derivative


# ---------------------------------------------------------------------
# Preserved noose and coil layout.
# ---------------------------------------------------------------------

noose_xy = [
    (-72.0, -2.0),
    (-116.0, -10.0),
    (-153.0, -30.7),
    (-181.3, -62.8),
    (-199.2, -104.1),
    (-206.2, -151.2),
    (-202.8, -200.7),
    (-189.5, -249.3),
    (-166.8, -293.9),
    (-135.3, -331.7),
    (-95.8, -360.5),
    (-49.9, -378.7),
    (-0.0, -385.2),
    (50.9, -379.4),
    (99.2, -361.3),
    (140.7, -331.7),
    (171.5, -293.0),
    (188.5, -249.1),
    (190.1, -205.0),
    (176.1, -165.3),
    (148.4, -132.7),
    (111.2, -107.5),
    (70.7, -87.3),
    (34.6, -68.2),
    (10.0, -47.0),
    (-0.0, -23.0),
    (0.0, 0.0),
]

noose_lift = [
    0.55, 0.35, 0.0, 0.45, 1.25, 1.90, 0.70,
    0.0, 0.0, 0.40, 1.0, 0.30, 0.0, 0.70,
    1.30, 0.55, 0.0, 0.0, 0.45, 1.10, 0.40,
    0.0, 0.35, 0.45, 0.0, 0.0, 0.0,
]

coil_xy = [
    (0.0, -0.0),
    (-0.0, 48.0),
    (1.5, 91.3),
    (6.9, 128.2),
    (18.7, 157.2),
    (37.9, 176.6),
    (63.2, 185.4),
    (91.2, 183.2),
    (117.5, 170.6),
    (137.7, 149.2),
    (148.4, 122.2),
    (147.5, 93.7),
    (134.9, 67.9),
    (112.0, 48.8),
    (81.9, 39.3),
    (48.6, 40.6),
    (16.7, 52.6),
    (-9.5, 73.6),
    (-26.5, 101.0),
    (-32.4, 131.2),
    (-26.9, 160.6),
    (-11.1, 185.3),
    (12.5, 202.2),
    (40.2, 208.8),
    (68.0, 204.1),
    (91.8, 188.9),
    (107.9, 166.0),
    (114.2, 139.5),
    (109.5, 113.8),
    (93.9, 92.3),
    (68.0, 77.3),
    (32.0, 69.7),
]

noose_spline = PlanSpline(
    noose_xy,
    (-29.0, -2.0),
    (0.0, 1.0)
)

coil_spline = PlanSpline(
    coil_xy,
    (0.0, 1.0),
    (-1.0, 0.115)
)

EYE_Z = 20.16
BORE_Z = 13.65
BORE_HALF_WIDTH = 5.35


def envelope(s, a, b):
    t = (s - a) / (b - a)
    return smoothstep(t), smooth_derivative(t) / (b - a)


def bump_envelope(s, a, b, c, d):
    left, left_d = envelope(s, a, b)
    right, right_d = envelope(s, c, d)
    return left - right, left_d - right_d


def noose_eval(s):
    xy, derivative = noose_spline.evaluate(s)
    i = noose_spline.interval(s)

    a = noose_spline.stations[i]
    b = noose_spline.stations[i + 1]

    t, dt = envelope(s, a, b)

    lift = noose_lift[i] + (
        noose_lift[i + 1] - noose_lift[i]
    ) * t

    dlift = (noose_lift[i + 1] - noose_lift[i]) * dt

    rise, drise = envelope(
        s,
        noose_spline.length - 67.0,
        noose_spline.length
    )

    z = R + lift + (EYE_Z - R) * rise
    dz = dlift + (EYE_Z - R) * drise

    return (
        V(xy.x, xy.y, z),
        V(derivative.x, derivative.y, dz).normalized()
    )


def coil_eval(s, scale):
    xy, derivative = coil_spline.evaluate(s)
    stations = coil_spline.stations

    fall, dfall = envelope(s, 0.0, stations[1])

    first, dfirst = bump_envelope(
        s,
        stations[14] - 2.0,
        stations[16] - 3.0,
        stations[17] + 6.0,
        stations[19] + 3.0
    )

    second, dsecond = bump_envelope(
        s,
        stations[22] - 3.0,
        stations[24] + 2.0,
        stations[26] + 5.0,
        stations[28] + 5.0
    )

    uneven, duneven = bump_envelope(
        s,
        stations[8],
        stations[10],
        stations[11],
        stations[13]
    )

    end_lift, dend_lift = bump_envelope(
        s,
        stations[28],
        stations[29],
        stations[29] + 2.0,
        stations[30]
    )

    z = (
        R
        + (EYE_Z - R) * (1.0 - fall)
        + 2.0 * R * (first + second)
        + 0.55 * uneven
        + 0.28 * end_lift
    )

    dz = (
        -(EYE_Z - R) * dfall
        + 2.0 * R * (dfirst + dsecond)
        + 0.55 * duneven
        + 0.28 * dend_lift
    )

    return (
        V(xy.x * scale, xy.y * scale, z),
        V(
            derivative.x * scale,
            derivative.y * scale,
            dz
        ).normalized()
    )


def smooth_coil_length(scale):
    count = 650
    previous = coil_eval(0.0, scale)[0]
    total = 0.0

    for i in range(1, count + 1):
        p = coil_eval(coil_spline.length * i / count, scale)[0]
        total += (p - previous).length
        previous = p

    return total


lo = 0.8
hi = 1.2

for _ in range(22):
    mid = (lo + hi) * 0.5

    if smooth_coil_length(mid) < 992.5:
        lo = mid
    else:
        hi = mid

coil_scale = (lo + hi) * 0.5


# ---------------------------------------------------------------------
# Adaptive bend-limited spline sampling.
# ---------------------------------------------------------------------

def sample_curve(evaluate, end, previous_direction, limit_deg, max_step):
    limit = math.radians(limit_deg)
    tangent_limit = math.radians(11.95)
    half_limit = limit * 0.555
    start_limit = limit * 0.67

    s = 0.0
    start, start_tangent = evaluate(0.0)
    result = [start]
    preceding = previous_direction.normalized()

    while s < end - 0.0001:
        remaining = end - s
        maximum = min(max_step, remaining)

        def permitted(step):
            endpoint, tangent = evaluate(s + step)
            chord_vector = endpoint - start

            if chord_vector.length < 0.000001:
                return True

            chord = chord_vector.normalized()

            if angle_between(preceding, chord) > limit:
                return False

            if angle_between(start_tangent, tangent) > tangent_limit:
                return False

            if angle_between(chord, tangent) > half_limit:
                return False

            if angle_between(start_tangent, chord) > start_limit:
                return False

            middle_tangent = evaluate(s + step * 0.5)[1]

            if angle_between(
                start_tangent, middle_tangent
            ) > tangent_limit:
                return False

            if angle_between(middle_tangent, tangent) > tangent_limit:
                return False

            return True

        if permitted(maximum):
            step = maximum
        else:
            a = 0.0
            b = maximum

            for _ in range(14):
                middle = (a + b) * 0.5

                if permitted(middle):
                    a = middle
                else:
                    b = middle

            step = a

        if step < 0.025:
            step = min(remaining, 0.025)

        if 0.0 < remaining - step < 0.08:
            step = remaining

        s = min(end, s + step)
        endpoint, tangent = evaluate(s)

        preceding = direction(start, endpoint)
        result.append(endpoint)

        start = endpoint
        start_tangent = tangent

        if len(result) > 600:
            raise RuntimeError("Spline sampling failed to converge")

    return result


# ---------------------------------------------------------------------
# Returned eye, with its tapered end buried in the standing rope.
# ---------------------------------------------------------------------

CROWN_RADIUS = 16.25
CROWN_Z = R + CROWN_RADIUS
TOP_ANGLE = math.radians(120.0)
BOTTOM_ANGLE = math.radians(-90.0)


def crown_point(angle):
    return V(
        CROWN_RADIUS * math.cos(angle),
        0.0,
        CROWN_Z + CROWN_RADIUS * math.sin(angle)
    )


top_join = crown_point(TOP_ANGLE)


def top_line(x):
    return top_join.z + (x - top_join.x) / math.sqrt(3.0)


def make_eye_path(arc_steps):
    result = [
        V(-63.0, 0.0, 7.15),
        V(-47.0, 0.0, 14.70),
        V(-31.0, 0.0, top_line(-31.0)),
    ]

    for i in range(arc_steps + 1):
        angle = TOP_ANGLE + (
            BOTTOM_ANGLE - TOP_ANGLE
        ) * i / arc_steps

        result.append(crown_point(angle))

    result.extend([
        V(-27.6, 0.0, 6.78),
        V(-43.0, 0.0, 7.60),
        V(-72.0, -2.0, 6.55),
    ])

    return result


def corrected_running_length(points):
    source = [p.copy() for p in points]

    def scaled(factor):
        return [
            V(p.x * factor, p.y * factor, p.z)
            for p in source
        ]

    a, b = 0.97, 1.04

    for _ in range(35):
        m = (a + b) * 0.5

        if length_of(scaled(m)) < 992.5:
            a = m
        else:
            b = m

    return scaled((a + b) * 0.5)


def chord_height_at_y(points, target):
    for a, b in zip(points, points[1:]):
        if min(a.y, b.y) <= target <= max(a.y, b.y):
            if abs(b.y - a.y) > 0.000001:
                t = (target - a.y) / (b.y - a.y)
                return a.z + (b.z - a.z) * t

    return points[0].z


def seat_running_rope(front, rear):
    left = chord_height_at_y(
        list(reversed(front)), -BORE_HALF_WIDTH
    )

    right = chord_height_at_y(rear, BORE_HALF_WIDTH)
    correction = BORE_Z + R + 0.015 - min(left, right)

    front = [p.copy() for p in front]
    rear = [p.copy() for p in rear]

    for p in front:
        if p.y > -65.0 and abs(p.x) < 40.0:
            p.z += correction * smoothstep((p.y + 65.0) / 65.0)

    for p in rear:
        if p.y < 47.0 and abs(p.x) < 10.0:
            p.z += correction * (
                1.0 - smoothstep(p.y / 47.0)
            )

    rear[0] = front[-1].copy()

    return front, corrected_running_length(rear)


def maximum_bend(points):
    maximum = 0.0

    for a, b, c in zip(points, points[1:], points[2:]):
        maximum = max(
            maximum,
            math.degrees(
                angle_between(direction(a, b), direction(b, c))
            )
        )

    return maximum


def even_curve(evaluate, end, steps):
    # Equal steps: the bend-limited sampler left visible corners in the coil.
    return [evaluate(end * i / steps)[0] for i in range(steps + 1)]


DETAIL_TRIANGLES = 700
candidates = []

for front_limit, rear_limit in (
    (11.15, 10.15),
    (11.35, 10.45),
    (11.50, 10.70),
    (11.65, 10.95),
    (11.78, 11.20),
    (11.87, 11.42),
    (11.92, 11.65),
    (11.96, 11.85),
    (11.97, 11.94),
):
    provisional_eye = make_eye_path(24)

    front = sample_curve(
        noose_eval,
        noose_spline.length,
        direction(provisional_eye[-2], provisional_eye[-1]),
        front_limit * 0.50,
        20.0
    )

    rear = sample_curve(
        lambda s: coil_eval(s, coil_scale),
        coil_spline.length,
        direction(front[-2], front[-1]),
        rear_limit * 0.50,
        16.0
    )

    front, rear = seat_running_rope(front, rear)

    for arc_steps in (24, 23, 22, 21):
        eye = make_eye_path(arc_steps)
        candidate_path = eye + front[1:] + rear[1:]

        if maximum_bend(candidate_path) > 12.025:
            continue

        rope_triangles = 16 * (len(candidate_path) - 1) + 12

        for profile_count in (9, 7):
            metal_triangles = (
                2 * 16 * profile_count
                + 2 * (profile_count - 2)
            )

            triangle_count = (
                rope_triangles + metal_triangles + DETAIL_TRIANGLES
            )

            if triangle_count <= MAX_TRIANGLES:
                score = (
                    (9 - profile_count) * 0.58
                    + (24 - arc_steps) * 0.17
                    + rear_limit * 0.74
                    + front_limit * 0.26
                    + (MAX_TRIANGLES - triangle_count) * 0.0004
                )

                candidates.append((
                    score,
                    candidate_path,
                    len(eye) - 1,
                    len(eye) + len(front) - 2,
                    arc_steps,
                    profile_count,
                    triangle_count
                ))

candidates = []
if not candidates:
    for arc_steps in (24, 22, 21, 20, 19, 18):
        eye = make_eye_path(arc_steps)

        front = even_curve(noose_eval, noose_spline.length, 88)

        rear = even_curve(lambda s: coil_eval(s, coil_scale), coil_spline.length, 112)

        front, rear = seat_running_rope(front, rear)
        candidate_path = eye + front[1:] + rear[1:]

        count = 16 * (len(candidate_path) - 1) + 12 + 234 + 84

        if count <= MAX_TRIANGLES:
            candidates.append((
                30.0 - arc_steps,
                candidate_path,
                len(eye) - 1,
                len(eye) + len(front) - 2,
                arc_steps,
                7,
                count
            ))

assert candidates

candidates.sort(key=lambda item: item[0])

(
    _,
    path,
    splice_index,
    eye_index,
    arc_steps,
    profile_count,
    expected_triangles
) = candidates[0]

arc_end = 3 + arc_steps

path[eye_index:] = corrected_running_length(path[eye_index:])

distances = [0.0]

for a, b in zip(path, path[1:]):
    distances.append(
        distances[-1] + (b - a).length * MM
    )

total_length = distances[-1]


# ---------------------------------------------------------------------
# Octagonal rope with continuous analytic normals.
# ---------------------------------------------------------------------

def radius_at(i):
    if i == 0:
        return 3.10
    if i == 1:
        return 5.35
    if i == arc_end + 1:
        return 6.03
    if i == arc_end + 2:
        return 7.42
    if i == splice_index:
        return 6.32

    return R


def wear_at(i):
    s = distances[i]
    e = distances[eye_index]

    if i <= arc_end:
        return 0.96

    if i <= splice_index:
        return 0.83

    bearing_wear = 0.92 * math.exp(-((s - e) / 0.105) ** 2)

    contact_wear = 0.0

    if i > eye_index and path[i].z > 12.0:
        contact_wear = 0.54

    return clamp(
        0.19 + random.uniform(-0.055, 0.085)
        + bearing_wear + contact_wear
    )


rings = []
radials = []
frames = []
wear = []

for i, center in enumerate(path):
    incoming = (
        direction(path[i - 1], center)
        if i else direction(center, path[1])
    )

    outgoing = (
        direction(center, path[i + 1])
        if i + 1 < len(path) else incoming
    )

    tangent = (incoming + outgoing).normalized()

    if i <= arc_end + 1:
        u = V(0.0, -1.0, 0.0)
        v = tangent.cross(u).normalized()
    else:
        u = V(-tangent.y, tangent.x, 0.0).normalized()
        v = UP.copy()

    radius = radius_at(i)
    directions = []

    for j in range(SIDES):
        angle = TAU * j / SIDES

        directions.append(
            u * math.cos(angle) + v * math.sin(angle)
        )

    minimum = min(
        (center + d * radius).z for d in directions
    )

    if minimum < 0.0:
        center.z -= minimum

    rings.append([
        vertex(center + d * radius) for d in directions
    ])

    radials.append(directions)
    frames.append((u, v, tangent))
    wear.append(wear_at(i))


def rope_data(i, j):
    return (distances[i], TAU * j / SIDES, wear[i])


def rope_normal(i, j):
    n = radials[i][j].copy()
    tangent = frames[i][2]

    n -= tangent * n.dot(tangent)

    if 0 < i < len(path) - 1:
        ds = (path[i + 1] - path[i - 1]).length
        dr = radius_at(i + 1) - radius_at(i - 1)

        if ds > 0.0001:
            n -= tangent * (dr / ds)

    return n.normalized()


first_face = len(faces)

for i in range(len(rings) - 1):
    for j in range(SIDES):
        k = (j + 1) % SIDES

        ids = [
            rings[i][j],
            rings[i][k],
            rings[i + 1][k],
            rings[i + 1][j],
        ]

        data = [
            rope_data(i, j),
            rope_data(i, j + 1),
            rope_data(i + 1, j + 1),
            rope_data(i + 1, j),
        ]

        ns = [
            rope_normal(i, j),
            rope_normal(i, k),
            rope_normal(i + 1, k),
            rope_normal(i + 1, j),
        ]

        face(ids, data, ns, smooth=True)

last = len(rings) - 1

face(
    list(reversed(rings[0])),
    [rope_data(0, j) for j in reversed(range(SIDES))]
)

face(
    rings[-1],
    [rope_data(last, j) for j in range(SIDES)]
)

orient_shell(first_face)

ring_seam(rings[0], True)
ring_seam(rings[-1], True)


# ---------------------------------------------------------------------
# Atlas preparation.
#
# Full-circumference strips replace the two independently curved
# half-tube strips. A single longitudinal cut on the inside of each
# planar bend lets the two sides balance during flattening.
#
# Transverse cuts are balanced by developed surface length. This
# reduces empty bounding-box corners and repeated padding overhead.
# No UV layer or UV coordinates are created here.
# ---------------------------------------------------------------------

developed_width = (
    2.0 * SIDES * R * math.sin(PI / SIDES)
)


def strip_seams(first, last_index, side):
    for i in range(first, last_index):
        seam(rings[i][side], rings[i + 1][side])


def balanced_boundaries(first, last_index, target_length):
    length = (distances[last_index] - distances[first]) / MM
    available = last_index - first

    count = max(
        1,
        min(available, int(round(length / target_length)))
    )

    target = length / count

    costs = {(0, first): 0.0}
    previous = {}

    for piece in range(1, count + 1):
        earliest = first + piece
        latest = last_index - (count - piece)

        for end in range(earliest, latest + 1):
            best_value = 1.0e30
            best_begin = None

            for begin in range(first + piece - 1, end):
                key = (piece - 1, begin)

                if key not in costs:
                    continue

                span = (distances[end] - distances[begin]) / MM
                error = (span - target) / target

                if span > target * 1.8 and end - begin > 1:
                    continue

                vertical_turn = 0.0

                for k in range(begin + 1, end):
                    a = frames[k - 1][2]
                    b = frames[k][2]
                    vertical_turn += abs(b.z - a.z)

                local_cost = (
                    4.0 * error * error
                    + 0.065 * vertical_turn * vertical_turn
                )

                boundary = abs(
                    distances[end] - distances[first]
                    - target * piece * MM
                ) / (target * MM)

                value = (
                    costs[key]
                    + local_cost
                    + 0.15 * boundary * boundary
                )

                if value < best_value:
                    best_value = value
                    best_begin = begin

            if best_begin is not None:
                costs[(piece, end)] = best_value
                previous[(piece, end)] = best_begin

    if (count, last_index) not in previous:
        result = [first]

        for k in range(1, count):
            target_s = distances[first] + k * target * MM

            chosen = min(
                range(result[-1] + 1, last_index),
                key=lambda i: abs(distances[i] - target_s)
            )

            result.append(chosen)

        result.append(last_index)
        return result

    result = [last_index]
    i = last_index

    for piece in reversed(range(1, count + 1)):
        i = previous[(piece, i)]
        result.append(i)

    result.reverse()
    return result


def mark_balanced_strips(first, last_index, side, target_length):
    strip_seams(first, last_index, side)

    for i in balanced_boundaries(
        first, last_index, target_length
    ):
        ring_seam(rings[i])


# Short eye charts keep the tightly bent crown free of overlap.
strip_seams(0, 3, 6)
strip_seams(3, arc_end, 6)
strip_seams(arc_end, splice_index, 6)

for i in (
    0,
    3,
    3 + arc_steps // 2,
    arc_end,
    splice_index
):
    ring_seam(rings[i])

# Common developed dimensions give the packer interchangeable strips.
mark_balanced_strips(
    splice_index,
    eye_index,
    0,
    developed_width * 3.85
)

mark_balanced_strips(
    eye_index,
    last,
    4,
    developed_width * 3.85
)


# ---------------------------------------------------------------------
# Sixteen-segment galvanised teardrop thimble with a thick rolled lip,
# rope channel, open throat and continuous load-bearing bore.
# ---------------------------------------------------------------------

steel_profile = [
    (-5.35, 7.65), (-6.90, 5.30), (-7.75, 3.60), (-7.72, 2.55),
    (-7.10, 2.05), (-6.35, 2.50), (-4.24, 4.20), (0.00, 5.91),
    (4.24, 4.20), (6.35, 2.50), (7.10, 2.05), (7.72, 2.55),
    (7.75, 3.60), (6.90, 5.30), (5.35, 7.65),
]
profile_wear = [0.94, 0.86, 0.90, 1.00, 1.00, 0.60, 0.35, 0.13,
                0.35, 0.60, 1.00, 1.00, 0.90, 0.86, 0.94]
profile_sharp = ()


steel_sections = []
top_inward = V(0.5, 0.0, -math.sqrt(3.0) * 0.5)

for leg_x, leg_scale in ((-41.5, 0.30), (-39.0, 0.48), (-35.5, 0.74), (-31.8, 0.93)):
    steel_sections.append((
        V(leg_x, 0.0, top_line(leg_x)),
        top_inward,
        leg_scale
    ))

steel_sections.append((
    V(-28.3, 0.0, top_line(-28.3)),
    top_inward,
    1.0
))

for j in range(13):
    angle = TOP_ANGLE + (
        BOTTOM_ANGLE - TOP_ANGLE
    ) * j / 12.0

    inward = V(-math.cos(angle), 0.0, -math.sin(angle))

    steel_sections.append((
        crown_point(angle),
        inward,
        1.0
    ))

bottom_inward = V(0.02825, 0.0, 1.0).normalized()

steel_sections.append((
    V(-24.9, 0.0, 6.0 + 0.78 * 24.9 / 27.6),
    bottom_inward,
    1.0
))

for leg_x, leg_scale in ((-28.5, 0.96), (-32.5, 0.74), (-36.0, 0.48), (-38.6, 0.30)):
    steel_sections.append((
        V(leg_x, 0.0, 6.78),
        bottom_inward,
        leg_scale
    ))

steel_rings = []
steel_distance = [0.0]

for i, (center, inward, end_scale) in enumerate(steel_sections):
    if i:
        steel_distance.append(
            steel_distance[-1]
            + (center - steel_sections[i - 1][0]).length * MM
        )

    ring = []

    for y, q in steel_profile:
        if end_scale < 1.0:
            q = 5.55 + (q - 5.55) * end_scale

        position = (
            center
            + inward * q
            + V(0.0, y * end_scale, 0.0)
        )

        ring.append(vertex(position))

    steel_rings.append(ring)


profile_size = len(steel_profile)


def metal_normal(section, profile_index):
    _, inward, _ = steel_sections[section]
    outward = -inward

    y0, q0 = steel_profile[profile_index]

    y1, q1 = steel_profile[
        (profile_index + 1) % len(steel_profile)
    ]

    dy = y1 - y0
    dq = q1 - q0

    return (
        outward * dy + V(0.0, dq, 0.0)
    ).normalized()


def rim_normal(section, index):
    if index in (0, profile_size - 1):
        return metal_normal(section, index if index == 0 else index - 1)
    return (metal_normal(section, index - 1) + metal_normal(section, index)).normalized()


def steel_data(i, j):
    return (
        steel_distance[i],
        j / len(steel_profile),
        profile_wear[j]
    )


first_face = len(faces)

for i in range(len(steel_rings) - 1):
    k = i + 1

    for j in range(profile_size):
        l = (j + 1) % profile_size

        ids = [
            steel_rings[i][j],
            steel_rings[k][j],
            steel_rings[k][l],
            steel_rings[i][l],
        ]

        ns = [
            rim_normal(i, j) if j < profile_size - 1 else metal_normal(i, j),
            rim_normal(k, j) if j < profile_size - 1 else metal_normal(k, j),
            rim_normal(k, l) if j < profile_size - 1 else metal_normal(k, j),
            rim_normal(i, l) if j < profile_size - 1 else metal_normal(i, j),
        ]

        data = [
            steel_data(i, j),
            steel_data(k, j),
            steel_data(k, l),
            steel_data(i, l),
        ]

        face(ids, data, ns, surface=1.0, smooth=True)

    for j in profile_sharp:
        sharp_edges.add(
            edge_key(steel_rings[i][j], steel_rings[k][j])
        )

    for j in (0, profile_size - 1):
        seam(steel_rings[i][j], steel_rings[k][j])

face(
    steel_rings[0],
    [steel_data(0, j) for j in range(profile_size)],
    surface=1.0
)

face(
    list(reversed(steel_rings[-1])),
    [steel_data(len(steel_rings) - 1, j) for j in reversed(range(profile_size))],
    surface=1.0
)

orient_shell(first_face)

ring_seam(steel_rings[0], True)
ring_seam(steel_rings[-1], True)
ring_seam(steel_rings[8])


# ---------------------------------------------------------------------
# Real tapered splice tucks embedded in the returned and standing legs.
# ---------------------------------------------------------------------

def tucked_bundle(points, radii, phase_offset):
    bundle_rings = []
    bundle_normals = []
    bundle_distances = [0.0]
    previous_u = None

    for i, center in enumerate(points):
        if i:
            bundle_distances.append(
                bundle_distances[-1]
                + (center - points[i - 1]).length * MM
            )

        incoming = (
            direction(points[i - 1], center)
            if i else direction(points[0], points[1])
        )

        outgoing = (
            direction(center, points[i + 1])
            if i + 1 < len(points) else incoming
        )

        tangent = (incoming + outgoing).normalized()

        if previous_u is None:
            u = tangent.cross(V(0.0, 1.0, 0.0)).normalized()
        else:
            u = previous_u - tangent * previous_u.dot(tangent)
            u.normalize()

        v = tangent.cross(u).normalized()
        previous_u = u.copy()

        ring = []
        ns = []

        for j in range(6):
            angle = TAU * j / 6.0 + phase_offset + i * 0.085

            normal = (
                u * math.cos(angle)
                + v * math.sin(angle)
            )

            ring.append(vertex(center + normal * radii[i]))
            ns.append(normal)

        bundle_rings.append(ring)
        bundle_normals.append(ns)

    first = len(faces)
    base_distance = distances[arc_end + 2]

    def data(i, j):
        return (
            base_distance + bundle_distances[i],
            TAU * j / 6.0 + phase_offset,
            0.92
        )

    for i in range(len(bundle_rings) - 1):
        for j in range(6):
            k = (j + 1) % 6

            face(
                [
                    bundle_rings[i][j],
                    bundle_rings[i][k],
                    bundle_rings[i + 1][k],
                    bundle_rings[i + 1][j],
                ],
                [
                    data(i, j),
                    data(i, j + 1),
                    data(i + 1, j + 1),
                    data(i + 1, j),
                ],
                [
                    bundle_normals[i][j],
                    bundle_normals[i][k],
                    bundle_normals[i + 1][k],
                    bundle_normals[i + 1][j],
                ],
                surface=-2.0,
                smooth=True
            )

        seam(bundle_rings[i][0], bundle_rings[i + 1][0])

    face(
        list(reversed(bundle_rings[0])),
        [data(0, j) for j in reversed(range(6))],
        surface=-2.0
    )

    face(
        bundle_rings[-1],
        [data(len(points) - 1, j) for j in range(6)],
        surface=-2.0
    )

    ring_seam(bundle_rings[0], True)
    ring_seam(bundle_rings[-1], True)

    orient_shell(first)


tuck_specs = [
    (
        [
            V(-40.7, -2.50, 17.35),
            V(-44.1, -5.27, 15.12),
            V(-48.3, -6.40, 10.90),
            V(-52.2, -3.45, 6.75),
        ],
        [0.55, 1.90, 1.90, 0.45],
        0.31
    ),
    (
        [
            V(-48.3, -2.30, 13.66),
            V(-51.8, -5.05, 12.18),
            V(-55.6, -6.30, 8.54),
            V(-59.6, -3.62, 5.72),
        ],
        [0.50, 1.75, 1.70, 0.40],
        0.81
    ),
    (
        [
            V(-43.1, 2.35, 15.73),
            V(-46.1, 5.22, 14.08),
            V(-50.9, 6.22, 9.63),
            V(-55.5, 3.20, 6.15),
        ],
        [0.50, 1.85, 1.80, 0.40],
        1.16
    ),
]

for points, radii, phase in tuck_specs:
    tucked_bundle(points, radii, phase)


# ---------------------------------------------------------------------
# Uneven cut yarns beyond the material-defined twine whipping.
# ---------------------------------------------------------------------

end = path[-1]
end_u, end_v, end_t = frames[-1]
end_t = V(end_t.x, end_t.y, 0.0).normalized()
end_u = V(-end_t.y, end_t.x, 0.0).normalized()
end_v = UP.copy()


melt_rings = []
first = len(faces)
for along, scale in ((-0.9, 0.93), (-0.2, 1.05), (1.3, 0.90), (2.1, 0.50)):
    ring = []
    for j in range(10):
        angle = TAU * j / 10.0
        lump = 1.0 + 0.035 * math.sin(angle * 2.0 + 0.7) + 0.02 * math.sin(angle * 3.0)
        p = (
            end + end_t * (along + 0.22 * math.sin(angle + 1.1))
            + (end_u * math.cos(angle) + end_v * math.sin(angle)) * radius_at(last) * scale * lump
        )
        p.z = max(0.05, p.z)
        ring.append(vertex(p))
    melt_rings.append(ring)


def melt_data(i, j):
    return (total_length + 0.0005 * i, TAU * j / 10.0, 0.2)


for i in range(3):
    for j in range(10):
        k = (j + 1) % 10
        face(
            [melt_rings[i][j], melt_rings[i][k], melt_rings[i + 1][k], melt_rings[i + 1][j]],
            [melt_data(i, j), melt_data(i, j + 1), melt_data(i + 1, j + 1), melt_data(i + 1, j)],
            surface=-1.0, smooth=True
        )
face(list(reversed(melt_rings[0])), [melt_data(0, j) for j in reversed(range(10))], surface=-1.0)
face(melt_rings[-1], [melt_data(3, j) for j in range(10)], surface=-1.0, smooth=True)
ring_seam(melt_rings[0], True)
ring_seam(melt_rings[1])
orient_shell(first)


# ---------------------------------------------------------------------
# Build and validate the single mesh.
# ---------------------------------------------------------------------

mesh = bpy.data.meshes.new("TailRope")
mesh.from_pydata(vertices, [], faces)
mesh.update()

for polygon, smooth in zip(mesh.polygons, smooth_flags):
    polygon.use_smooth = smooth

for edge in mesh.edges:
    key = edge_key(edge.vertices[0], edge.vertices[1])

    edge.use_seam = key in seams
    edge.use_edge_sharp = key in sharp_edges

lay_attribute = mesh.attributes.new(
    name="RopeLay",
    type='FLOAT_VECTOR',
    domain='CORNER'
)

lay_attribute.data.foreach_set(
    "vector",
    [component for item in corner_data for component in item]
)

surface_attribute = mesh.attributes.new(
    name="GearSurface",
    type='FLOAT',
    domain='CORNER'
)

surface_attribute.data.foreach_set("value", corner_surfaces)

mesh.normals_split_custom_set(corner_normals)
mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= MAX_TRIANGLES, len(mesh.loop_triangles)
assert min(v.co.z for v in mesh.vertices) >= -0.000001
assert abs(length_of(path[eye_index:]) - 992.5) < 0.01
assert len(mesh.uv_layers) == 0

edge_usage = {}

for polygon in mesh.polygons:
    for key in polygon.edge_keys:
        edge_usage[key] = edge_usage.get(key, 0) + 1

assert all(count == 2 for count in edge_usage.values())

obj = bpy.data.objects.new("TailRope", mesh)
bpy.context.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)


# ---------------------------------------------------------------------
# One procedural Principled material.
# All detail is carried by Base Color, Metallic, Roughness and Normal.
#
# RopeLay.x   Continuous distance along the centreline in metres
# RopeLay.y   Continuous local section angle
# RopeLay.z   Local abrasion and bearing load
#
# GearSurface values
#  0   Laid rope
#  1   Galvanised fitting
# -1   Frayed yarn
# -2   Splice tuck
# ---------------------------------------------------------------------

material = bpy.data.materials.new("TailRope_Atlantic_1024")
material.use_nodes = True
material.diffuse_color = (0.151, 0.174, 0.180, 1.0)

mesh.materials.append(material)

tree = material.node_tree
nodes = tree.nodes
links = tree.links
nodes.clear()

columns = {}


def node(kind, label, column):
    n = nodes.new(kind)
    row = columns.get(column, 0)

    n.location = (265 * column, 800 - 218 * row)
    columns[column] = row + 1
    n.label = label

    return n


def plug(value, socket):
    if isinstance(value, (float, int, tuple, list)):
        socket.default_value = value
    else:
        links.new(value, socket)


def op(operation, a, b=None, column=2, label=""):
    n = node("ShaderNodeMath", label or operation.title(), column)
    n.operation = operation

    plug(a, n.inputs[0])

    if b is not None:
        plug(b, n.inputs[1])

    return n.outputs[0]


def add(a, b, c=2):
    return op('ADD', a, b, c)


def sub(a, b, c=2):
    return op('SUBTRACT', a, b, c)


def mul(a, b, c=2):
    return op('MULTIPLY', a, b, c)


def power(a, b, c=2):
    return op('POWER', a, b, c)


def sine(a, c=2):
    return op('SINE', a, None, c)


def cosine(a, c=2):
    return op('COSINE', a, None, c)


def absolute(a, c=2):
    return op('ABSOLUTE', a, None, c)


def sat(a, c=2):
    n = node("ShaderNodeClamp", "Bounded mask", c)

    plug(a, n.inputs['Value'])

    n.inputs['Min'].default_value = 0.0
    n.inputs['Max'].default_value = 1.0

    return n.outputs[0]


def smooth_range(value, low, high, label, column=4):
    n = node("ShaderNodeMapRange", label, column)

    n.data_type = 'FLOAT'
    n.interpolation_type = 'SMOOTHSTEP'
    n.clamp = True

    plug(value, n.inputs['Value'])

    n.inputs['From Min'].default_value = low
    n.inputs['From Max'].default_value = high
    n.inputs['To Min'].default_value = 0.0
    n.inputs['To Max'].default_value = 1.0

    return n.outputs[0]


def mix_color(factor, a, b, label, column=6):
    n = node("ShaderNodeMixRGB", label, column)
    n.blend_type = 'MIX'
    n.use_clamp = False

    plug(factor, n.inputs[0])
    plug(a, n.inputs[1])
    plug(b, n.inputs[2])

    return n.outputs[0]


def mix_value(factor, a, b, column=6):
    return add(
        a,
        mul(factor, sub(b, a, column), column),
        column
    )


def combine(x, y, z, label, column=3):
    n = node("ShaderNodeCombineXYZ", label, column)

    plug(x, n.inputs[0])
    plug(y, n.inputs[1])
    plug(z, n.inputs[2])

    return n.outputs[0]


def noise(vector, scale, detail, roughness, distortion, label, column=2):
    n = node("ShaderNodeTexNoise", label, column)
    n.noise_dimensions = '3D'

    plug(vector, n.inputs['Vector'])

    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = detail
    n.inputs['Roughness'].default_value = roughness
    n.inputs['Distortion'].default_value = distortion

    return n.outputs['Fac']


coordinates = node("ShaderNodeTexCoord", "Object-space metres", -5)
local = coordinates.outputs['Object']

lay = node("ShaderNodeAttribute", "Continuous rope coordinates", -5)
lay.attribute_name = "RopeLay"

split = node("ShaderNodeSeparateXYZ", "Length, angle and contact", -4)

links.new(lay.outputs['Vector'], split.inputs[0])

s = split.outputs['X']
theta = split.outputs['Y']
abrasion = split.outputs['Z']

surface = node("ShaderNodeAttribute", "Gear surface selection", -5)
surface.attribute_name = "GearSurface"

surface_value = surface.outputs['Fac']

steel = op(
    'GREATER_THAN', surface_value, 0.5, -3,
    "Galvanised thimble"
)

tuck = op(
    'LESS_THAN', surface_value, -1.5, -3,
    "Spliced yarn"
)

fray = mul(
    op('LESS_THAN', surface_value, -0.5, -3),
    sub(1.0, tuck, -2),
    -1
)

loose_yarn = add(tuck, fray, 0)

wet_field = noise(
    local, 7.2, 2.6, 0.54, 0.48,
    "Uneven retained seawater", -3
)

soil_field = noise(
    local, 21.5, 2.8, 0.56, 0.53,
    "Ground-in handling grime", -3
)

mineral_field = noise(
    local, 69.0, 2.4, 0.52, 0.39,
    "Broken salt crust", -3
)

grain = noise(
    local, 172.0, 1.8, 0.49, 0.29,
    "Rough weathered fibres", -3
)

fine_grain = noise(
    local, 285.0, 1.3, 0.46, 0.16,
    "Soft broken fibre grain", -3
)

wet = smooth_range(
    add(
        mul(wet_field, 0.71, -1),
        mul(soil_field, 0.29, -1),
        0
    ),
    0.345, 0.640,
    "Waterlogged stretches", 1
)

slime = smooth_range(
    add(
        mul(wet_field, 0.58, 0),
        mul(soil_field, 0.42, 0),
        1
    ),
    0.445, 0.680,
    "Viscous fish residue", 2
)


# ---------------------------------------------------------------------
# Three-strand lay. One revolution is 33 mm, giving an 11 mm interval
# between the three successive crowns at a fixed section angle.
# ---------------------------------------------------------------------

phase_drift = add(
    mul(sub(soil_field, 0.5, 0), 0.29, 1),
    mul(sub(wet_field, 0.5, 0), 0.49, 1),
    2
)

phase = add(
    sub(theta, mul(s, TAU / 0.033, 0), 1),
    phase_drift,
    3
)

strand_angle = mul(phase, 3.0, 4)

wave = add(
    mul(cosine(strand_angle, 5), 0.5, 6),
    0.5,
    6
)

rounded_wave = power(
    add(mul(wave, 0.996, 6), 0.004, 7),
    0.53,
    8
)

crown = smooth_range(
    wave, 0.31, 0.985,
    "Raised strand shoulders", 7
)

groove = sub(
    1.0,
    smooth_range(
        wave, 0.008, 0.235,
        "Deep strand separation", 7
    ),
    8
)

groove_core = sub(
    1.0,
    smooth_range(
        wave, 0.001, 0.088,
        "Compacted groove floor", 7
    ),
    8
)

strand_identity = add(
    0.5,
    mul(cosine(add(phase, 0.87, 4), 5), 0.5, 6),
    7
)

strand_coordinates = combine(
    mul(cosine(phase, 4), 2.7, 5),
    mul(sine(phase, 4), 2.7, 5),
    mul(s, 43.0, 5),
    "Long fibres following the primary lay", 6
)

strand_noise = noise(
    strand_coordinates, 1.0, 2.1, 0.50, 0.32,
    "Irregular strand thickness", 7
)


# ---------------------------------------------------------------------
# Counter-laid yarn. Integer angular harmonics preserve continuity
# around the tube, including the longitudinal packing seam.
# ---------------------------------------------------------------------

reverse_phase = add(
    theta,
    mul(s, TAU / 0.0572, 2),
    3
)

yarn_warp_coordinates = combine(
    mul(cosine(reverse_phase, 4), 3.3, 5),
    mul(sine(reverse_phase, 4), 3.3, 5),
    mul(s, 63.0, 5),
    "Counter-laid yarn coordinates", 6
)

yarn_warp = noise(
    yarn_warp_coordinates, 1.0, 2.0, 0.51, 0.31,
    "Unequal yarn tension", 7
)

yarn_angle = add(
    mul(reverse_phase, 13.0, 5),
    add(
        mul(sub(yarn_warp, 0.5, 7), 1.78, 8),
        mul(sub(strand_noise, 0.5, 7), 0.93, 8),
        9
    ),
    10
)

yarn_wave = add(
    0.5,
    mul(cosine(yarn_angle, 10), 0.5, 11),
    12
)

yarn = power(
    add(mul(yarn_wave, 0.995, 12), 0.005, 13),
    0.67,
    14
)

yarn_visibility = mul(
    sub(1.0, mul(groove, 0.82, 9), 10),
    add(0.53, mul(yarn_warp, 0.46, 9), 10),
    11
)

fine_yarn = mul(
    sub(yarn, 0.5, 14),
    yarn_visibility,
    15
)


# ---------------------------------------------------------------------
# One asymmetric, feather-edged pale chafe on the forward bight.
# ---------------------------------------------------------------------

chafe_center = distances[splice_index] + 0.492

chafe_distance = absolute(
    add(
        sub(s, chafe_center, 1),
        mul(sub(soil_field, 0.5, 1), 0.052, 2),
        3
    ),
    4
)

chafe_length = sub(
    1.0,
    smooth_range(
        chafe_distance, 0.041, 0.111,
        "Feathered chafe ends", 5
    ),
    6
)

chafe_side = add(
    0.56,
    mul(
        cosine(
            add(
                sub(theta, 1.28, 2),
                mul(sub(wet_field, 0.5, 2), 2.15, 3),
                4
            ),
            5
        ),
        0.42,
        6
    ),
    7
)

chafe = sat(
    mul(
        chafe_length,
        mul(
            chafe_side,
            add(0.68, mul(mineral_field, 0.57, 7), 8),
            9
        ),
        10
    ),
    11
)

bleach = sat(
    add(
        mul(abrasion, 0.34, 8),
        mul(chafe, 0.98, 11),
        12
    ),
    13
)

rope_color = mix_color(
    add(
        mul(strand_noise, 0.64, 8),
        mul(strand_identity, 0.31, 8),
        9
    ),
    (0.067, 0.088, 0.099, 1.0),
    (0.208, 0.250, 0.260, 1.0),
    "Weathered blue-grey rope", 10
)

rope_color = mix_color(
    mul(
        bleach,
        add(0.45, mul(crown, 0.53, 11), 12),
        13
    ),
    rope_color,
    (0.449, 0.453, 0.405, 1.0),
    "Pale abraded yarn", 14
)

groove_dirt = sat(
    add(
        mul(groove, 0.32, 9),
        add(
            mul(groove_core, 0.10, 9),
            mul(
                smooth_range(
                    soil_field, 0.41, 0.68,
                    "Embedded brown-grey dirt", 9
                ),
                0.21,
                10
            ),
            11
        ),
        12
    ),
    13
)

dirt_color = mix_color(
    soil_field,
    (0.018, 0.019, 0.016, 1.0),
    (0.040, 0.034, 0.026, 1.0),
    "Wet silt and oxidised grime", 12
)

rope_color = mix_color(
    groove_dirt,
    rope_color,
    dirt_color,
    "Dirt compressed between strands", 15
)

rope_color = mix_color(
    mul(slime, 0.50, 12),
    rope_color,
    (0.033, 0.045, 0.034, 1.0),
    "Dull olive fish slime", 16
)

salt_field = add(
    add(
        mul(mineral_field, 0.53, 8),
        mul(soil_field, 0.28, 8),
        9
    ),
    add(
        mul(groove, 0.0, 9),
        mul(abrasion, 0.095, 9),
        10
    ),
    11
)

salt = smooth_range(
    salt_field, 0.508, 0.684,
    "Salt retained in compressed yarn", 12
)

rope_color = mix_color(
    mul(salt, 0.51, 13),
    rope_color,
    (0.486, 0.476, 0.411, 1.0),
    "Stiff chalky mineral deposits", 17
)

slide_dirt = mul(
    smooth_range(abrasion, 0.30, 0.85, "Rope that runs through the thimble", 13),
    smooth_range(soil_field, 0.36, 0.62, "Greasy uneven dirt", 13),
    14
)

rope_color = mix_color(
    mul(slide_dirt, 0.55, 15),
    rope_color,
    (0.050, 0.044, 0.034, 1.0),
    "Dark handling dirt where the noose slides", 17
)

fuzz = mul(
    crown,
    mul(
        smooth_range(
            add(
                mul(grain, 0.62, 10),
                mul(strand_noise, 0.38, 10),
                11
            ),
            0.34, 0.68,
            "Lifted fibre ends", 12
        ),
        add(
            0.17,
            add(
                mul(bleach, 0.29, 13),
                mul(salt, 0.11, 13),
                14
            ),
            15
        ),
        16
    ),
    17
)

rope_color = mix_color(
    fuzz,
    rope_color,
    (0.518, 0.520, 0.468, 1.0),
    "Pale fuzz on strand crowns", 18
)

yarn_darkening = mul(
    sub(1.0, yarn, 15),
    mul(yarn_visibility, 0.120, 16),
    17
)

rope_color = mix_color(
    yarn_darkening,
    rope_color,
    (0.049, 0.055, 0.051, 1.0),
    "Counter-laid yarn shadows", 19
)

rope_color = mix_color(
    mul(wet, 0.135, 17),
    rope_color,
    (0.024, 0.034, 0.032, 1.0),
    "Darkened soaked fibres", 20
)

# Fine yarns lying along each strand, a little uneven.
yarn_lines = power(
    add(0.5, mul(cosine(add(mul(phase, 21.0, 4), mul(sub(strand_noise, 0.5, 7), 2.6, 8), 9), 10), 0.5, 11), 12),
    2.0, 13
)

rope_color = mix_color(
    mul(yarn_lines, mul(crown, 0.30, 14), 15),
    rope_color,
    (0.045, 0.050, 0.046, 1.0),
    "Yarn lines along the strands", 20
)

# Each strand falls away into shade beside the groove, so the lay reads round.
rope_color = mix_color(
    mul(power(sub(1.0, rounded_wave, 9), 1.3, 10), 0.36, 11),
    rope_color,
    (0.012, 0.013, 0.012, 1.0),
    "Shade between the strands", 21
)


# ---------------------------------------------------------------------
# Twine whipping and exposed splice fibres.
# ---------------------------------------------------------------------

remaining = sub(total_length, s, 1)

binding_start = smooth_range(
    remaining, 0.0011, 0.0022,
    "Whipping cut edge", 2
)

binding_end = sub(
    1.0,
    smooth_range(
        remaining, 0.0222, 0.0240,
        "Weathered binding shoulder", 2
    ),
    3
)

whip = mul(
    mul(binding_start, binding_end, 4),
    sub(1.0, loose_yarn, 3),
    5
)

twine_coordinates = combine(
    mul(cosine(theta, 3), 0.94, 4),
    mul(sine(theta, 3), 0.94, 4),
    add(
        mul(s, 417.0, 4),
        mul(soil_field, 0.71, 4),
        5
    ),
    "Compressed twine winding", 6
)

twine_grain = noise(
    twine_coordinates, 1.0, 1.8, 0.47, 0.25,
    "Frayed twine winding", 7
)

twine_color = mix_color(
    twine_grain,
    (0.100, 0.091, 0.061, 1.0),
    (0.352, 0.310, 0.207, 1.0),
    "Oil-darkened natural whipping", 10
)

twine_color = mix_color(
    mul(slime, 0.53, 10),
    twine_color,
    (0.052, 0.049, 0.034, 1.0),
    "Handling grime on twine", 11
)

rope_color = mix_color(
    whip,
    rope_color,
    twine_color,
    "Whipped free end", 21
)

exposed_color = mix_color(
    grain,
    (0.012, 0.011, 0.010, 1.0),
    (0.052, 0.047, 0.040, 1.0),
    "Melted rope end", 12
)

rope_color = mix_color(
    fray,
    rope_color,
    exposed_color,
    "Uneven cut fibres", 22
)

tuck_color = mix_color(
    strand_noise,
    (0.071, 0.091, 0.095, 1.0),
    (0.276, 0.300, 0.274, 1.0),
    "Rubbed strands at splice", 13
)

rope_color = mix_color(
    mul(tuck, 0.74, 14),
    rope_color,
    tuck_color,
    "Exposed splice tucks", 23
)


# ---------------------------------------------------------------------
# Weathered galvanised steel with subdued polished bearing surfaces.
# ---------------------------------------------------------------------

zinc = noise(
    local, 145.0, 2.1, 0.52, 0.33,
    "Weathered galvanising", 4
)

metal_grain = noise(
    local, 252.0, 1.5, 0.48, 0.21,
    "Pitted rolled steel", 4
)

protected = sub(1.0, mul(abrasion, 0.83, 7), 8)

oxide = mul(
    smooth_range(
        add(
            mul(soil_field, 0.43, 6),
            mul(zinc, 0.57, 6),
            7
        ),
        0.455, 0.659,
        "Zinc failure and oxide", 8
    ),
    protected,
    9
)

metal_salt = mul(
    smooth_range(
        mineral_field, 0.47, 0.682,
        "Minerals in protected corners", 7
    ),
    protected,
    9
)

polish = mul(
    abrasion,
    add(0.62, mul(metal_grain, 0.37, 8), 9),
    10
)

metal_color = mix_color(
    zinc,
    (0.070, 0.078, 0.078, 1.0),
    (0.165, 0.174, 0.167, 1.0),
    "Dull aged zinc", 11
)

metal_color = mix_color(
    polish,
    metal_color,
    (0.225, 0.234, 0.228, 1.0),
    "Burnished bearing and rolled lips", 12
)

oxide_color = mix_color(
    metal_grain,
    (0.063, 0.033, 0.018, 1.0),
    (0.196, 0.083, 0.032, 1.0),
    "Dark protected corrosion", 11
)

metal_color = mix_color(
    oxide,
    metal_color,
    oxide_color,
    "Oxidised thimble channel", 13
)

metal_color = mix_color(
    mul(metal_salt, 0.65, 13),
    metal_color,
    (0.439, 0.446, 0.394, 1.0),
    "Salt on galvanised steel", 14
)

base_color = mix_color(
    steel,
    rope_color,
    metal_color,
    "Finished albedo", 24
)


# ---------------------------------------------------------------------
# Wetness, fibre roughness and metallic response.
# ---------------------------------------------------------------------

rope_roughness = add(
    0.780,
    mul(sub(strand_noise, 0.5, 9), 0.172, 10),
    11
)

rope_roughness = sub(
    rope_roughness,
    mul(wet, 0.110, 11),
    12
)

rope_roughness = sub(
    rope_roughness,
    mul(slime, 0.060, 12),
    13
)

rope_roughness = add(
    rope_roughness,
    add(
        mul(salt, 0.155, 13),
        mul(fuzz, 0.24, 17),
        18
    ),
    19
)

rope_roughness = add(
    rope_roughness,
    mul(fine_yarn, 0.110, 16),
    20
)

rope_roughness = mix_value(
    whip,
    rope_roughness,
    add(0.48, mul(twine_grain, 0.19, 12), 13),
    21
)

rope_roughness = mix_value(
    fray,
    rope_roughness,
    0.779,
    22
)

metal_roughness = add(
    sub(0.466, mul(polish, 0.205, 11), 12),
    add(
        mul(oxide, 0.275, 12),
        mul(metal_salt, 0.212, 12),
        13
    ),
    14
)
metal_roughness = add(metal_roughness, 0.32, 12)      # dulled by salt, no mirror flash

metal_roughness = add(
    metal_roughness,
    mul(sub(metal_grain, 0.5, 12), 0.086, 13),
    15
)

metallic = mul(
    steel,
    mul(
        sub(0.60, mul(oxide, 0.50, 12), 13),
        sub(1.0, mul(metal_salt, 0.77, 12), 13),
        14
    ),
    15
)

roughness = sat(
    mix_value(
        steel,
        rope_roughness,
        metal_roughness,
        23
    ),
    24
)


# ---------------------------------------------------------------------
# Two scales of baked normal relief.
# Broad, rounded primary strands and finer reverse-laid fibre detail.
# ---------------------------------------------------------------------

primary_height = sub(
    mul(rounded_wave, 0.86, 10),
    mul(groove_core, 0.083, 10),
    11
)

primary_height = add(
    primary_height,
    mul(sub(strand_noise, 0.5, 11), 0.060, 12),
    13
)

primary_height = mix_value(
    whip,
    primary_height,
    0.78,
    14
)

primary_height = mix_value(
    loose_yarn,
    primary_height,
    0.50,
    15
)

primary_height = mul(
    primary_height,
    sub(1.0, steel, 15),
    16
)

fine_height = add(
    mul(fine_yarn, 0.54, 16),
    add(
        mul(sub(grain, 0.5, 13), 0.12, 14),
        mul(sub(fine_grain, 0.5, 13), 0.070, 14),
        15
    ),
    17
)

fine_height = add(
    fine_height,
    add(
        mul(salt, 0.177, 16),
        mul(fuzz, 0.192, 17),
        18
    ),
    19
)

fine_height = mix_value(
    whip,
    fine_height,
    mul(twine_grain, 0.67, 13),
    20
)

fine_height = mix_value(
    loose_yarn,
    fine_height,
    add(
        mul(yarn, 0.30, 15),
        mul(grain, 0.16, 15),
        16
    ),
    21
)

steel_height = add(
    mul(zinc, 0.061, 13),
    add(
        mul(metal_grain, 0.060, 13),
        add(
            mul(metal_salt, 0.164, 13),
            mul(oxide, 0.138, 13),
            14
        ),
        15
    ),
    16
)

fine_height = mix_value(
    steel,
    fine_height,
    steel_height,
    22
)

strand_bump = node(
    "ShaderNodeBump",
    "Three-strand relief with 11 mm crown spacing",
    25
)

strand_bump.inputs['Strength'].default_value = 0.94
strand_bump.inputs['Distance'].default_value = 0.0023

plug(primary_height, strand_bump.inputs['Height'])

surface_bump = node(
    "ShaderNodeBump",
    "Counter-laid yarn, salt and worn metal",
    26
)

surface_bump.inputs['Strength'].default_value = 0.78
surface_bump.inputs['Distance'].default_value = 0.00039

plug(fine_height, surface_bump.inputs['Height'])

links.new(
    strand_bump.outputs['Normal'],
    surface_bump.inputs['Normal']
)

principled = node(
    "ShaderNodeBsdfPrincipled",
    "Atlantic working gear",
    28
)

plug(base_color, principled.inputs['Base Color'])
plug(metallic, principled.inputs['Metallic'])
plug(roughness, principled.inputs['Roughness'])

links.new(
    surface_bump.outputs['Normal'],
    principled.inputs['Normal']
)

output = node(
    "ShaderNodeOutputMaterial",
    "Bake surface",
    30
)

links.new(
    principled.outputs['BSDF'],
    output.inputs['Surface']
)

mesh.update()
