import bpy
import math
import random
from mathutils import Vector, Quaternion

# BrailScoop
# Dimensions in metres. Z up, front towards -Y.
# One static mesh and one opaque, bakeable Principled material.
# Strand coordinates are shading attributes. No UV layers are generated.

random.seed(472891)
rng = random.Random(472891)

PI = math.pi
TAU = math.tau
sin = math.sin
cos = math.cos
V = Vector
Z = V((0.0, 0.0, 1.0))

HOOP_R = 0.292
HOOP_Z = 0.420
PIPE_R = 0.018
RING_R = 0.0305
RING_WIRE = 0.0052
RING_Z = 0.750
TRI_LIMIT = 12000

PAINT = 0.0
STEEL = 1.0
NET = 2.0
ROPE = 3.0
WHIP = 4.0
KNOT = 5.0

# Linear RGB.
YELLOW = (0.530, 0.307, 0.022)
IRON = (0.220, 0.238, 0.227)
GREEN = (0.019, 0.094, 0.051)
KNOT_GREEN = (0.028, 0.115, 0.063)
LACING = (0.055, 0.146, 0.083)
REPAIR = (0.195, 0.283, 0.177)
HAWSER = (0.272, 0.235, 0.150)
TUCK = (0.219, 0.180, 0.103)
BINDING = (0.125, 0.077, 0.038)
PURSE = (0.078, 0.124, 0.067)
PURSE_END = (0.114, 0.151, 0.079)

vertices = []
faces = []
smooth_flags = []
grade_data = []
stock_data = []
strand_data = []
triangle_count = 0


def radial(a):
    return V((cos(a), sin(a), 0.0))


def circum(a):
    return V((-sin(a), cos(a), 0.0))


def polar(r, a, z):
    return V((r * cos(a), r * sin(a), z))


def unit(v):
    if v.length_squared < 1.0e-20:
        raise ValueError("Degenerate construction vector")
    return v.normalized()


def reject(v, axis):
    return v - axis * v.dot(axis)


def tint(c, f):
    return tuple(x * f for x in c)


def vertex(p):
    vertices.append((float(p.x), float(p.y), float(p.z)))
    return len(vertices) - 1


def polygon(ids, grade, dye, params=None, smooth=True):
    global triangle_count
    faces.append(tuple(ids))
    triangle_count += len(ids) - 2
    smooth_flags.append(smooth)
    grade_data.append(float(grade))
    stock_data.extend(dye)

    if params is None:
        for unused in ids:
            strand_data.extend((0.0, 0.0, 0.0))
    else:
        for p in params:
            strand_data.extend(p)


def tube(path, radius, sides, grade, dye, closed=False, caps=False,
         reference=None, phase=0.0, seed=None):
    """Sweep a circular section using parallel-transported frames."""

    pts = [V(p) for p in path]
    count = len(pts)

    if count < 2:
        raise ValueError("Tube centreline is too short")

    if isinstance(radius, (int, float)):
        rr = [float(radius)] * count
    else:
        rr = list(radius)

    if len(rr) != count:
        raise ValueError("Tube radius count mismatch")

    if seed is None:
        seed = rng.random()

    tangents = []
    for i in range(count):
        if closed:
            incoming = unit(pts[i] - pts[(i - 1) % count])
            outgoing = unit(pts[(i + 1) % count] - pts[i])
            tangent = unit(incoming + outgoing)
        elif i == 0:
            tangent = unit(pts[1] - pts[0])
        elif i == count - 1:
            tangent = unit(pts[-1] - pts[-2])
        else:
            tangent = unit(
                unit(pts[i] - pts[i - 1]) +
                unit(pts[i + 1] - pts[i])
            )
        tangents.append(tangent)

    if reference is None:
        reference = min(
            (V((1.0, 0.0, 0.0)),
             V((0.0, 1.0, 0.0)),
             V((0.0, 0.0, 1.0))),
            key=lambda x: abs(x.dot(tangents[0]))
        )

    e = reject(V(reference), tangents[0])

    if e.length_squared < 1.0e-12:
        e = reject(V((0.0, 1.0, 0.0)), tangents[0])
    if e.length_squared < 1.0e-12:
        e = reject(V((1.0, 0.0, 0.0)), tangents[0])

    frames = [unit(e)]

    for i in range(1, count):
        q = tangents[i - 1].rotation_difference(tangents[i])
        frames.append(unit(reject(q @ frames[-1], tangents[i])))

    lengths = [0.0]

    for i in range(1, count):
        lengths.append(lengths[-1] + (pts[i] - pts[i - 1]).length)

    total = lengths[-1]
    correction = 0.0

    if closed:
        total += (pts[0] - pts[-1]).length
        q = tangents[-1].rotation_difference(tangents[0])
        end_frame = unit(reject(q @ frames[-1], tangents[0]))
        correction = math.atan2(
            tangents[0].dot(end_frame.cross(frames[0])),
            end_frame.dot(frames[0])
        )

    loops = []

    for i, p in enumerate(pts):
        turn = correction * lengths[i] / total
        a = Quaternion(tangents[i], turn) @ frames[i]
        b = tangents[i].cross(a)
        loop = []

        for j in range(sides):
            angle = TAU * j / sides + phase
            point = p + rr[i] * (cos(angle) * a + sin(angle) * b)
            loop.append(vertex(point))

        loops.append(loop)

    spans = count if closed else count - 1

    for i in range(spans):
        k = (i + 1) % count
        v0 = lengths[i]
        v1 = total if k == 0 else lengths[k]

        for j in range(sides):
            h = (j + 1) % sides
            u0 = j / sides
            u1 = (j + 1) / sides

            polygon(
                (loops[i][j], loops[i][h], loops[k][h], loops[k][j]),
                grade, dye,
                (
                    (u0, v0, seed),
                    (u1, v0, seed),
                    (u1, v1, seed),
                    (u0, v1, seed),
                )
            )

    if caps and not closed:
        polygon(
            tuple(reversed(loops[0])),
            grade, dye,
            [(j / sides, 0.0, seed) for j in reversed(range(sides))],
            False
        )
        polygon(
            loops[-1],
            grade, dye,
            [(j / sides, total, seed) for j in range(sides)],
            False
        )

    return loops


def tied_crossing(point, tangent, meridian, normal, size, dye, seed):
    """Asymmetric, compressed double-twine knot with four buried ends."""

    p = V(point)
    along = unit(tangent)
    up = unit(meridian)
    n = unit(normal)

    if along.cross(up).dot(n) < 0.0:
        up = -up

    skew = rng.uniform(-0.63, 0.63)
    a = along * cos(skew) + up * sin(skew)
    b = -along * sin(skew) + up * cos(skew)

    equator = []

    widths = (
        rng.uniform(1.02, 1.18),
        rng.uniform(0.81, 0.97),
        rng.uniform(0.94, 1.17),
        rng.uniform(0.86, 1.04),
    )

    for j in range(4):
        angle = PI * 0.5 * j
        offset = (
            a * cos(angle) * size * widths[j] +
            b * sin(angle) * size * widths[j] +
            n * size * rng.uniform(-0.14, 0.14)
        )
        equator.append(vertex(p + offset))

    front = vertex(
        p + n * size * rng.uniform(0.76, 0.94) +
        a * size * 0.22 - b * size * 0.13
    )
    back = vertex(
        p - n * size * rng.uniform(0.68, 0.84) -
        a * size * 0.19 + b * size * 0.13
    )

    for j in range(4):
        k = (j + 1) % 4
        u0 = j / 4.0
        u1 = (j + 1) / 4.0

        polygon(
            (front, equator[j], equator[k]), KNOT, dye,
            (
                ((u0 + u1) * 0.5, 0.0090, seed),
                (u0, 0.0030, seed),
                (u1, 0.0030, seed),
            )
        )

        polygon(
            (back, equator[k], equator[j]), KNOT, dye,
            (
                ((u0 + u1) * 0.5, -0.0030, seed),
                (u1, 0.0030, seed),
                (u0, 0.0030, seed),
            )
        )


# -------------------------------------------------------------------------
# Steelwork
# -------------------------------------------------------------------------

hoop_path = [
    polar(HOOP_R, TAU * i / 72, HOOP_Z)
    for i in range(72)
]

tube(
    hoop_path, PIPE_R, 10, PAINT, YELLOW,
    closed=True,
    reference=V((1.0, 0.0, 0.0)),
    seed=0.271
)

# Slightly uneven weld bead around a single pipe joint.
weld_angle = math.radians(-80.0)
weld_centre = polar(HOOP_R, weld_angle, HOOP_Z)
weld_radial = radial(weld_angle)
weld_tangent = circum(weld_angle)

weld_path = []
weld_sizes = []

for i in range(10):
    a = TAU * i / 10
    weld_path.append(
        weld_centre +
        (weld_radial * cos(a) - Z * sin(a)) * 0.01772 +
        weld_tangent * rng.uniform(-0.00047, 0.00047)
    )
    weld_sizes.append(rng.uniform(0.00144, 0.00198))

tube(
    weld_path, weld_sizes, 4, STEEL, (0.180, 0.165, 0.125),
    closed=True, reference=weld_tangent,
    phase=PI * 0.25, seed=0.617
)

ring_path = [
    V((
        RING_R * cos(TAU * i / 24),
        0.0,
        RING_Z + RING_R * sin(TAU * i / 24)
    ))
    for i in range(24)
]

tube(
    ring_path, RING_WIRE, 7, STEEL, IRON,
    closed=True, reference=V((1.0, 0.0, 0.0)),
    seed=0.814
)


# -------------------------------------------------------------------------
# A continuous top-edge lacing cord wound around the pipe.
# -------------------------------------------------------------------------

NET_ROTATION = math.radians(7.5)
lace_path = []
lace_radii = []
lace_steps = 24 * 8

for i in range(lace_steps):
    t = TAU * i / lace_steps
    turn = TAU * i / 8.0

    # Small differences in the hand-set turns, while retaining exact
    # registration at every top-edge knot.
    slip = (
        0.0020 * sin(5.0 * t + 0.73) +
        0.0012 * sin(11.0 * t)
    ) * sin(turn)

    a = NET_ROTATION + t + slip / HOOP_R
    turn += 0.036 * sin(3.0 * t + 0.23) * sin(turn)

    wrap_radius = 0.0206 + 0.00026 * sin(11.0 * t) * sin(turn)
    rr = HOOP_R + wrap_radius * sin(turn)
    zz = HOOP_Z - wrap_radius * cos(turn)

    lace_path.append(polar(rr, a, zz))
    lace_radii.append(0.00241 + 0.00010 * sin(7.0 * t + 0.4))

tube(
    lace_path, lace_radii, 3, ROPE, LACING,
    closed=True, reference=Z,
    phase=0.18, seed=0.392
)


# -------------------------------------------------------------------------
# Three taut suspension legs and six load-bearing eye splices.
# -------------------------------------------------------------------------

def eye_splice(anchor, direction, bearing_tangent, upper, dye, number):
    d = unit(direction)
    q = unit(V(bearing_tangent).cross(d))
    axis = unit(d.cross(q))

    if upper:
        bend_r = 0.0119
        throat = 0.044
        shoulder = 0.028
        tangent_length = 0.036
        cord_r = 0.00625
        bind_start = 0.0270
        bind_end = 0.0570
        spread = 0.0054
    else:
        bend_r = 0.02455
        throat = 0.078
        shoulder = 0.047
        tangent_length = 0.062
        cord_r = 0.00655
        bind_start = 0.0440
        bind_end = 0.0910
        spread = 0.0062

    alpha = math.acos(bend_r / tangent_length)

    pts = [
        anchor + d * throat + q * 0.0014,
        anchor + d * shoulder + q * spread,
    ]

    for j in range(9):
        a = alpha + (TAU - 2.0 * alpha) * j / 8.0
        pts.append(anchor + bend_r * (d * cos(a) + q * sin(a)))

    pts.extend((
        anchor + d * shoulder - q * spread,
        anchor + d * throat - q * 0.0014,
    ))

    rr = [
        cord_r * (1.0 + 0.025 * sin(0.89 * j + number))
        for j in range(len(pts))
    ]

    tube(
        pts, rr, 6, ROPE, dye,
        caps=True, reference=axis,
        phase=0.12 + number * 0.16,
        seed=0.133 * number + (0.13 if upper else 0.48)
    )

    span = bind_end - bind_start

    sleeve_p = [
        anchor + d * (bind_start + span * f)
        for f in (0.0, 0.085, 0.54, 0.91, 1.0)
    ]

    sleeve_r = (
        (0.0106, 0.0118, 0.0104, 0.0081, 0.0074)
        if upper else
        (0.0115, 0.0127, 0.0112, 0.0085, 0.0074)
    )

    tube(
        sleeve_p, sleeve_r, 6, WHIP,
        tint(BINDING, 0.87 + 0.085 * number),
        caps=True, reference=q,
        phase=0.16, seed=0.21 + 0.107 * number
    )

    side = -1.0 if (number + int(upper)) % 2 else 1.0

    tucked = [
        anchor + d * (bind_start + 0.39 * span) +
        q * (side * 0.0066),

        anchor + d * (bind_start + 0.77 * span) +
        q * (side * 0.0098) + axis * 0.0013,

        anchor + d * (bind_end + 0.0080) +
        q * (side * 0.0046) + axis * 0.0018,
    ]

    tube(
        tucked, (0.0038, 0.0039, 0.0027),
        5, ROPE, TUCK,
        caps=True, reference=axis,
        seed=0.72 + 0.04 * number
    )

    return anchor + d * (bind_end - 0.013)


for leg_index, degrees in enumerate((90.0, 210.0, 330.0)):
    azimuth = math.radians(degrees)
    foot = polar(HOOP_R, azimuth, HOOP_Z)

    bearing_angle = math.atan2(foot.x, RING_Z - HOOP_Z)

    crown = V((
        RING_R * sin(bearing_angle),
        0.0,
        RING_Z - RING_R * cos(bearing_angle),
    ))

    ring_tangent = V((
        cos(bearing_angle), 0.0, sin(bearing_angle)
    ))

    direction = unit(crown - foot)
    rope_colour = tint(HAWSER, (0.98, 1.055, 0.925)[leg_index])

    start = eye_splice(
        foot, direction, circum(azimuth),
        False, rope_colour, leg_index
    )

    end = eye_splice(
        crown, -direction, ring_tangent,
        True, rope_colour, leg_index
    )

    tube(
        (start, end), (0.00658, 0.00640),
        6, ROPE, rope_colour,
        caps=True, reference=circum(azimuth),
        phase=0.13, seed=0.18 + leg_index * 0.25
    )


# -------------------------------------------------------------------------
# Compact purse ring and a curled, knotted rope end against its underside.
# -------------------------------------------------------------------------

purse_path = []

for i in range(18):
    a = TAU * i / 18
    rr = 0.0192 + 0.00065 * sin(3.0 * a + 0.30)
    purse_path.append(polar(rr, a, 0.0075))

purse_loops = tube(
    purse_path, 0.0075, 6, ROPE, PURSE,
    closed=True, reference=Z,
    phase=0.0, seed=0.666
)

for loop in purse_loops:
    index = loop[3]
    x, y, z = vertices[index]
    vertices[index] = (x, y, 0.0)

# The stopper follows an open trefoil path. Its three crossings alternate
# over and under, with a short returned end lying along the bag exterior.
tail_path = [
    V((0.0010, -0.0160, 0.0100)),
    V((0.0060, -0.0215, 0.0127)),
]

for i in range(21):
    t = 0.30 + (TAU - 0.60) * i / 20.0
    r = 0.00645 * (2.0 + cos(3.0 * t))

    tail_path.append(V((
        r * sin(2.0 * t),
        -0.0410 + r * cos(2.0 * t),
        0.01065 + 0.00515 * sin(3.0 * t)
    )))

tail_path.extend((
    V((-0.0040, -0.0235, 0.0066)),
    V(( 0.0060, -0.0225, 0.0072)),
    V(( 0.0160, -0.0240, 0.0082)),
    V(( 0.0260, -0.0285, 0.0090)),
    V(( 0.0350, -0.0350, 0.0104)),
    V(( 0.0435, -0.0370, 0.0118)),
    V(( 0.0500, -0.0330, 0.0127)),
))

tube(
    tail_path,
    [0.00456 + 0.00015 * sin(i * 0.78)
     for i in range(len(tail_path))],
    5, ROPE, PURSE_END,
    caps=True, reference=Z,
    phase=0.19, seed=0.467
)

tip_a = tail_path[-3]
tip_b = tail_path[-1]

tube(
    [
        tip_a.lerp(tip_b, 0.09),
        tip_a.lerp(tip_b, 0.17),
        tip_a.lerp(tip_b, 0.80),
        tip_a.lerp(tip_b, 0.95),
    ],
    (0.0046, 0.00525, 0.00515, 0.0046),
    5, WHIP, (0.076, 0.086, 0.045),
    caps=True, reference=Z,
    seed=0.734
)


# -------------------------------------------------------------------------
# Hand-set diamond net.
#
# The top courses carry the hanging load. Lower courses widen, soften and
# progressively gather towards the purse. There are no horizontal support
# wires, internal cords or concealed surfaces.
# -------------------------------------------------------------------------

profiles = [
    # Height, radius, number of knots, angular offset in degrees.
    (0.3994, 0.2920, 24,  0.0),
    (0.3435, 0.2840, 24,  7.5),
    (0.2885, 0.2760, 24,  0.0),
    (0.2365, 0.2650, 24,  7.5),
    (0.1930, 0.2510, 18, 10.0),
    (0.1555, 0.2380, 18,  0.0),
    (0.1190, 0.2210, 18, 10.0),
    (0.0855, 0.1960, 12,  5.0),
    (0.0550, 0.1610, 12, 20.0),
    (0.0310, 0.1180, 12,  5.0),
    (0.0165, 0.0680,  6, 20.8),
    (0.0120, 0.0225,  6, 50.8),
]

courses = []

for row, (height, radius, count, offset) in enumerate(profiles):
    course = []

    for j in range(count):
        ideal = NET_ROTATION + math.radians(offset) + TAU * j / count
        a = ideal

        if row == 0:
            p = polar(radius, a, height)

        elif row == len(profiles) - 1:
            a += rng.uniform(-0.021, 0.021)
            p = polar(
                radius + rng.uniform(-0.00075, 0.00075),
                a,
                height + rng.uniform(-0.0005, 0.0005)
            )

        else:
            slack = min(1.0, row / 5.0)

            turn = (
                rng.uniform(-0.0023, 0.0023) +
                0.0027 * sin(3.0 * ideal + row * 0.61) +
                slack * 0.0020 * sin(5.0 * ideal - row * 0.37)
            )

            if (row, j) in (
                (2, 5), (3, 19), (4, 3),
                (5, 14), (6, 2), (7, 8)
            ):
                turn += rng.choice((-1.0, 1.0)) * 0.0080

            a += turn / radius

            dr = (
                0.0031 * sin(3.0 * ideal + row * 0.30) +
                0.0022 * cos(5.0 * ideal - row * 0.22) +
                rng.uniform(-0.0017, 0.0017)
            )

            dz = (
                0.0028 * sin(4.0 * ideal + row * 0.49) +
                rng.uniform(-0.0024, 0.0024)
            )

            if row >= 9:
                dz *= 0.48
                dr *= 0.65

            p = polar(radius + dr, a, height + dz)

        course.append({
            "p": p,
            "angle": a,
            "ideal": ideal,
            "key": (row, j),
        })

    courses.append(course)


def closest_ideal_index(course, angle):
    first = course[0]["ideal"]
    n = len(course)
    return int(math.floor(
        (angle - first) * n / TAU + 0.5 + 1.0e-8
    )) % n


def course_connections(top, bottom):
    # Alternate offset courses produce diamonds. The unequal courses
    # introduce true reduction meshes without horizontal joining strands.
    edges = set()
    na = len(top)
    nb = len(bottom)

    for i in range(na):
        a = top[i]["ideal"] + PI / na
        j = closest_ideal_index(bottom, a)
        edges.add((i, j))
        edges.add(((i + 1) % na, j))

    for j in range(nb):
        a = bottom[j]["ideal"] + PI / nb
        i = closest_ideal_index(top, a)
        edges.add((i, j))
        edges.add((i, (j + 1) % nb))

    return sorted(edges)


def local_frame(row, angle):
    p0 = profiles[max(0, row - 1)]
    p1 = profiles[min(len(profiles) - 1, row + 1)]

    dr = p0[1] - p1[1]
    dz = p0[0] - p1[0]

    up = unit(radial(angle) * dr + Z * dz)
    along = circum(angle)
    normal = unit(along.cross(up))

    return along, up, normal


# One complete paler replacement diamond on the front-left quarter.
repair_edges = {
    ((1, 16), (2, 16)),
    ((1, 16), (2, 17)),
    ((2, 16), (3, 16)),
    ((2, 17), (3, 16)),
}

repair_knots = {
    (1, 16), (2, 16), (2, 17), (3, 16)
}

net_edges = []

for row in range(len(courses) - 1):
    top = courses[row]
    bottom = courses[row + 1]

    for i, j in course_connections(top, bottom):
        net_edges.append((row, top[i], bottom[j]))


# Knots have a visibly thicker and uneven tied profile.
for row, course in enumerate(courses):
    for entry in course:
        key = entry["key"]
        t, m, n = local_frame(row, entry["angle"])

        if row == 0:
            size = rng.uniform(0.00535, 0.00595)
        elif row == len(courses) - 1:
            size = rng.uniform(0.00575, 0.00635)
        else:
            size = rng.uniform(0.00500, 0.00575)

        if key in repair_knots:
            colour = REPAIR
            size *= 1.075
        else:
            colour = KNOT_GREEN

        tied_crossing(
            entry["p"], t, m, n, size,
            tint(colour, rng.uniform(0.89, 1.12)),
            rng.random()
        )


# Short doubled-back repair ends.
for key, direction in (((2, 16), -1.0), ((3, 16), 1.0)):
    entry = courses[key[0]][key[1]]
    p = entry["p"]
    t, m, n = local_frame(key[0], entry["angle"])

    tube(
        (
            p - t * (0.0010 * direction),
            p + n * 0.0034 + t * (0.0047 * direction) - m * 0.0020,
            p + n * 0.0038 + t * (0.0092 * direction) - m * 0.0050,
            p + n * 0.0018 + t * (0.0112 * direction) - m * 0.0086,
        ),
        (0.00215, 0.00207, 0.00190, 0.00160),
        3, NET, REPAIR,
        caps=True, reference=n,
        phase=0.29, seed=0.85
    )


# Allocate the remaining triangles to centreline curvature, with the
# greatest subdivision on slack, outward-facing and mended strands.
edge_specs = []

for row, a, b in net_edges:
    p = a["p"]
    q = b["p"]

    delta = q - p
    length = delta.length
    direction = unit(delta)

    av = unit(V((p.x + q.x, p.y + q.y, 0.0)))
    angle = math.atan2(av.y, av.x)

    ta, ma, na = local_frame(row, angle)
    tb, mb, nb = local_frame(row + 1, angle)

    normal = unit(na + nb)
    outward = reject(normal, direction)

    if outward.length_squared < 1.0e-12:
        outward = reject(av, direction)

    outward = unit(outward)
    down = reject(-Z, direction)

    if down.length_squared < 1.0e-12:
        down = -ma

    down = unit(down)
    lateral = unit(direction.cross(outward))

    slack = min(1.0, (row + 0.35) / 5.3)

    sag = length * rng.uniform(0.027, 0.043) * (0.82 + 1.10 * slack)
    bulge = length * rng.uniform(0.014, 0.032) * (0.90 + 0.42 * slack)
    lean = length * rng.uniform(-0.014, 0.014)

    if row >= 9:
        sag *= 0.43
        bulge *= 0.52

    bend = down * sag + outward * bulge + lateral * lean

    if bend.length < 0.0010:
        bend += outward * 0.00105

    repaired = (a["key"], b["key"]) in repair_edges

    if repaired:
        bend += outward * 0.0014

    visibility = 0.5 - 0.5 * av.y

    priority = (
        bend.length * (1.0 + 0.31 * visibility) +
        slack * 0.00115 +
        rng.random() * 0.00048 +
        (0.008 if repaired else 0.0)
    )

    # An equilateral three-sided section with this circumradius has a
    # projected width of approximately 3.2 to 3.9 mm.
    radius = rng.uniform(0.002135, 0.002235)

    edge_specs.append({
        "p": p,
        "q": q,
        "bend": bend,
        "normal": outward,
        "priority": priority,
        "radius": radius,
        "seed": rng.random(),
        "phase": rng.uniform(-0.42, 0.42),
        "dye": tint(
            REPAIR if repaired else GREEN,
            rng.uniform(0.88, 1.115)
        ),
    })

base_cost = 12 * len(edge_specs)
remaining = TRI_LIMIT - triangle_count - base_cost

if remaining < 0:
    raise RuntimeError("Fixed geometry exceeds the triangle budget")

extra_curves = min(len(edge_specs), remaining // 6)

ranked = sorted(
    range(len(edge_specs)),
    key=lambda i: edge_specs[i]["priority"],
    reverse=True
)

extra_ids = set(ranked[:extra_curves])

for index, spec in enumerate(edge_specs):
    segments = 3 if index in extra_ids else 2
    path = []

    # Limit the bow of the least subdivided upper strands to preserve
    # a soft profile through the transition to the tied crossings.
    bend = spec["bend"].copy()

    if segments == 2 and bend.length > 0.00315:
        bend = unit(bend) * 0.00315

    for j in range(segments + 1):
        t = j / segments
        bow = 4.0 * t * (1.0 - t)
        skew = 1.0 + 0.24 * (2.0 * t - 1.0) * (
            2.0 * spec["seed"] - 1.0
        )

        path.append(
            spec["p"].lerp(spec["q"], t) +
            bend * bow * skew
        )

    rr = [
        spec["radius"] * (
            1.0 + 0.022 * sin(2.3 * j + spec["seed"] * TAU)
        )
        for j in range(len(path))
    ]

    tube(
        path, rr, 3, NET, spec["dye"],
        caps=False, reference=spec["normal"],
        phase=spec["phase"], seed=spec["seed"]
    )


# -------------------------------------------------------------------------
# Mesh assembly
# -------------------------------------------------------------------------

if triangle_count > TRI_LIMIT:
    raise RuntimeError("Triangle budget exceeded")

if min(p[2] for p in vertices) < -0.0000001:
    raise RuntimeError("Geometry extends below the support plane")

if max(p[2] for p in vertices) > 0.7900001:
    raise RuntimeError("Lifting assembly exceeds its height limit")

mesh = bpy.data.meshes.new("BrailScoop")
mesh.from_pydata(vertices, [], faces)
mesh.update(calc_edges=True)

if len(mesh.polygons) != len(faces):
    raise RuntimeError("Unexpected polygon count")

for poly, smooth in zip(mesh.polygons, smooth_flags):
    poly.use_smooth = smooth

grade_attr = mesh.attributes.new(
    name="Grade", type='FLOAT', domain='FACE'
)
grade_attr.data.foreach_set("value", grade_data)

stock_attr = mesh.attributes.new(
    name="Stock", type='FLOAT_VECTOR', domain='FACE'
)
stock_attr.data.foreach_set("vector", stock_data)

strand_attr = mesh.attributes.new(
    name="Strand", type='FLOAT_VECTOR', domain='CORNER'
)
strand_attr.data.foreach_set("vector", strand_data)

mesh.update()
mesh.calc_loop_triangles()

if len(mesh.loop_triangles) > TRI_LIMIT:
    raise RuntimeError("Final triangulation exceeds 12000 triangles")

obj = bpy.data.objects.new("BrailScoop", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)


# -------------------------------------------------------------------------
# Single texture set and single opaque Principled surface.
# All texture coordinates use local metres or physical cord parameters.
# -------------------------------------------------------------------------

mat = bpy.data.materials.new("BrailScoop_WeatheredGear")
mat.use_nodes = True
mat.diffuse_color = (0.13, 0.16, 0.07, 1.0)

tree = mat.node_tree
nodes = tree.nodes
links = tree.links
nodes.clear()

column_counts = {}


def node(kind, label, column):
    n = nodes.new(kind)
    n.name = label
    n.label = label
    count = column_counts.get(column, 0)
    n.location = (column * 260.0, -count * 245.0)
    column_counts[column] = count + 1
    return n


def assign(socket, value):
    if isinstance(value, (int, float)):
        socket.default_value = float(value)
    elif isinstance(value, (tuple, list)):
        if socket.type == 'RGBA':
            socket.default_value = (
                value[0], value[1], value[2],
                value[3] if len(value) > 3 else 1.0
            )
        elif socket.type == 'VECTOR':
            socket.default_value = tuple(value[:3])
        else:
            socket.default_value = value
    else:
        links.new(value, socket)


def math_node(operation, a, b=None, label="Math", col=3):
    n = node("ShaderNodeMath", label, col)
    n.operation = operation
    assign(n.inputs[0], a)

    if b is not None:
        assign(n.inputs[1], b)

    return n.outputs[0]


def add(a, b, label="Add", col=3):
    return math_node('ADD', a, b, label, col)


def sub(a, b, label="Subtract", col=3):
    return math_node('SUBTRACT', a, b, label, col)


def mul(a, b, label="Multiply", col=3):
    return math_node('MULTIPLY', a, b, label, col)


def maximum(a, b, label="Maximum", col=3):
    return math_node('MAXIMUM', a, b, label, col)


def minimum(a, b, label="Minimum", col=3):
    return math_node('MINIMUM', a, b, label, col)


def inv(a, label="Invert", col=4):
    return sub(1.0, a, label, col)


def sine(a, label="Sine", col=4):
    return math_node('SINE', a, None, label, col)


def cosine(a, label="Cosine", col=4):
    return math_node('COSINE', a, None, label, col)


def smooth_range(x, low, high, label, col=4):
    n = node("ShaderNodeMapRange", label, col)
    n.data_type = 'FLOAT'
    n.interpolation_type = 'SMOOTHERSTEP'
    n.clamp = True
    assign(n.inputs[0], x)
    assign(n.inputs[1], low)
    assign(n.inputs[2], high)
    assign(n.inputs[3], 0.0)
    assign(n.inputs[4], 1.0)
    return n.outputs[0]


def mix_colour(fac, a, b, label, col=7):
    n = node("ShaderNodeMixRGB", label, col)
    n.blend_type = 'MIX'
    n.use_clamp = False
    assign(n.inputs[0], fac)
    assign(n.inputs[1], a)
    assign(n.inputs[2], b)
    return n.outputs[0]


def multiply_colour(colour, factor, label, col=7):
    n = node("ShaderNodeMixRGB", label, col)
    n.blend_type = 'MULTIPLY'
    n.inputs[0].default_value = 1.0
    assign(n.inputs[1], colour)
    assign(n.inputs[2], factor)
    return n.outputs[0]


def mix_float(fac, a, b, label, col=7):
    difference = sub(b, a, label + " difference", col - 1)
    influence = mul(fac, difference, label + " influence", col)
    return add(a, influence, label, col + 1)


def vector_math(operation, a, b, label, col=1):
    n = node("ShaderNodeVectorMath", label, col)
    n.operation = operation
    assign(n.inputs[0], a)
    assign(n.inputs[1], b)
    return n.outputs[0]


def split_vector(v, label, col=1):
    n = node("ShaderNodeSeparateXYZ", label, col)
    assign(n.inputs[0], v)
    return n.outputs[0], n.outputs[1], n.outputs[2]


def noise(v, scale, detail, roughness, distortion, label, col=2):
    n = node("ShaderNodeTexNoise", label, col)
    n.noise_dimensions = '3D'
    assign(n.inputs["Vector"], v)
    assign(n.inputs["Scale"], scale)
    assign(n.inputs["Detail"], detail)
    assign(n.inputs["Roughness"], roughness)

    if n.inputs.get("Distortion") is not None:
        assign(n.inputs["Distortion"], distortion)

    return n.outputs["Fac"]


def attribute(name):
    n = node("ShaderNodeAttribute", name, 0)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name
    return n


def grade_mask(grade, value, label):
    n = node("ShaderNodeMath", label, 2)
    n.operation = 'COMPARE'
    assign(n.inputs[0], grade)
    assign(n.inputs[1], value)
    assign(n.inputs[2], 0.10)
    return n.outputs[0]


def weighted(items, label, col=5):
    result = None

    for i, (socket, weight) in enumerate(items):
        term = mul(socket, weight, label + " weight " + str(i), col)

        if result is None:
            result = term
        else:
            result = add(result, term, label + " sum " + str(i), col + 1)

    return result


coord = node("ShaderNodeTexCoord", "Object-space metres", 0)
position = coord.outputs["Object"]

x, y, z = split_vector(position, "Object coordinates")

grade = attribute("Grade").outputs["Fac"]
stock = attribute("Stock").outputs["Vector"]
strand = attribute("Strand").outputs["Vector"]

u, distance, strand_seed = split_vector(
    strand, "Cord circumference, length and registration"
)

paint_mask = grade_mask(grade, PAINT, "Painted hoop")
steel_mask = grade_mask(grade, STEEL, "Bare lifting steel")
net_mask = grade_mask(grade, NET, "Braided nylon")
rope_mask = grade_mask(grade, ROPE, "Laid rope")
whip_mask = grade_mask(grade, WHIP, "Whipped splices")
knot_mask = grade_mask(grade, KNOT, "Tied crossings")

metal_parts = add(paint_mask, steel_mask, "All metal surfaces", 3)

# Large variations establish unique weather histories around the object.
broad = noise(position, 5.1, 3.6, 0.66, 0.37, "Unequal exposure")
mid = noise(position, 20.5, 4.0, 0.69, 0.42, "Slime and salt patches")
coarse = noise(position, 57.0, 3.8, 0.68, 0.31, "Coating islands")
chips = noise(position, 149.0, 3.1, 0.65, 0.28, "Broken chip edges")
pits = noise(position, 355.0, 2.2, 0.67, 0.19, "Pitting and grit")
fuzz = noise(position, 735.0, 2.1, 0.62, 0.14, "Raised nylon fibres")

run_coords = vector_math(
    'MULTIPLY', position, (1.0, 1.0, 0.125),
    "Vertical oxide coordinates", 1
)
run_noise = noise(
    run_coords, 102.0, 3.4, 0.70, 0.60,
    "Gravity-driven oxide streaks"
)

long_run_coords = vector_math(
    'MULTIPLY', position, (1.0, 1.0, 0.075),
    "Long wash coordinates", 1
)
long_runs = noise(
    long_run_coords, 43.0, 3.5, 0.70, 0.42,
    "Old salt wash trails"
)


# -------------------------------------------------------------------------
# Industrial yellow paint, wear-through, corrosion and wet steel.
# -------------------------------------------------------------------------

radius_sq = add(
    mul(x, x, "X squared", 2),
    mul(y, y, "Y squared", 2),
    "Distance squared from hoop axis", 3
)

world_radius = math_node(
    'SQRT', radius_sq, None, "Radial distance", 4
)

outside = smooth_range(
    world_radius, 0.2920, 0.3075,
    "Rail contact along the outside edge", 5
)

under_pipe = inv(
    smooth_range(z, 0.404, 0.427, "Upper pipe exposure", 4),
    "Lower pipe surface", 5
)

hoop_length = 72.0 * 2.0 * HOOP_R * sin(PI / 72.0)

wrap_turns = mul(
    distance, 24.0 / hoop_length,
    "Twenty-four lacing turns", 3
)

wrap_phase = add(
    add(u, wrap_turns, "Lacing contact phase", 4),
    -0.75, "Lacing registration", 4
)

wrap_cos = cosine(
    mul(wrap_phase, TAU, "Lacing contact radians", 5),
    "Lacing wear path", 5
)

wrap_contact = smooth_range(
    wrap_cos, 0.78, 0.992,
    "Contact beneath the lacing", 6
)

azimuth = math_node(
    'ARCTAN2', y, x, "Hoop azimuth", 3
)

eye_phase = mul(
    sub(azimuth, PI * 0.5, "Suspension registration", 4),
    3.0, "Three load-bearing areas", 4
)

eye_contact = smooth_range(
    cosine(eye_phase, "Suspension spacing", 5),
    0.971, 0.9992, "Splice abrasion", 6
)

contact = maximum(
    mul(wrap_contact, 0.88, "Cord abrasion", 6),
    eye_contact, "Mechanical bearing wear", 7
)

weather_field = weighted(
    (
        (broad, 0.20),
        (mid, 0.21),
        (coarse, 0.27),
        (chips, 0.21),
        (pits, 0.11),
    ),
    "Multiscale paint failure", 5
)

wear_field = add(
    weather_field,
    add(
        mul(outside, 0.087, "Rail impacts", 7),
        add(
            mul(contact, 0.119, "Worn rope tracks", 8),
            mul(under_pipe, 0.021, "Lower edge corrosion", 7),
            "Bearing and lower wear", 9
        ),
        "Mechanical damage", 9
    ),
    "Uneven coating loss", 10
)

exposed = smooth_range(
    wear_field, 0.585, 0.628,
    "Paint broken through to iron", 11
)

paint_edge = smooth_range(
    wear_field, 0.549, 0.604,
    "Chalked paint margins", 11
)

deep_wear = smooth_range(
    wear_field, 0.643, 0.717,
    "Older impact damage", 11
)

# Broad, irregular abrasion with soft, naturally disappearing ends.
scuff_coords_a = vector_math(
    'MULTIPLY', position, (0.24, 1.0, 0.68),
    "Dragged abrasion coordinates A", 1
)

scuff_coords_b = vector_math(
    'MULTIPLY', position, (1.0, 0.31, 0.82),
    "Dragged abrasion coordinates B", 1
)

scuff_a = noise(
    scuff_coords_a, 76.0, 2.6, 0.62, 0.67,
    "Soft dragged paint damage A"
)

scuff_b = noise(
    scuff_coords_b, 68.0, 3.0, 0.65, 0.55,
    "Soft dragged paint damage B"
)

scuff_field = maximum(
    mul(
        smooth_range(scuff_a, 0.585, 0.744, "Scuff taper A", 4),
        smooth_range(mid, 0.43, 0.65, "Scuff placement A", 4),
        "Localized abrasion A", 5
    ),
    mul(
        smooth_range(scuff_b, 0.601, 0.765, "Scuff taper B", 4),
        smooth_range(broad, 0.40, 0.68, "Scuff placement B", 4),
        "Localized abrasion B", 5
    ),
    "Dragged paint damage", 6
)

scuffed = mul(
    scuff_field,
    add(0.25, mul(outside, 0.75, "Exterior abrasion", 6),
        "Abrasion placement", 7),
    "Worn paint scratches", 8
)

paint_loss = maximum(
    exposed, mul(scuffed, 0.87, "Abrasion depth", 9),
    "Exposed metal mask", 12
)

rust_field = weighted(
    (
        (mid, 0.37),
        (coarse, 0.33),
        (pits, 0.16),
        (long_runs, 0.14),
    ),
    "Corrosion history", 6
)

rust_bias = add(
    rust_field,
    add(
        mul(deep_wear, 0.075, "Corrosion in old chips", 11),
        mul(contact, -0.127, "Rope-polished steel", 8),
        "Oxidation and polished bearing tracks", 12
    ),
    "Active corrosion", 13
)

rust_mask = smooth_range(
    rust_bias, 0.463, 0.590,
    "Brown rust against rubbed grey iron", 14
)

run_seed = weighted(
    ((run_noise, 0.74), (long_runs, 0.26)),
    "Broken vertical wash", 6
)

drips = mul(
    smooth_range(
        run_seed, 0.505, 0.683,
        "Soft gravity streaks", 8
    ),
    mul(
        smooth_range(
            rust_field, 0.425, 0.575,
            "Rust streak sources", 8
        ),
        under_pipe, "Downward transport", 9
    ),
    "Vertical oxide stains", 10
)

fading = smooth_range(
    weighted(
        ((broad, 0.61), (mid, 0.39)),
        "Unequal sun exposure", 6
    ),
    0.322, 0.700,
    "Faded safety paint", 8
)

yellow_fade = mix_colour(
    fading,
    (0.343, 0.176, 0.011),
    (0.667, 0.436, 0.063),
    "Weathered industrial yellow", 9
)

yellow_paint = mix_colour(
    mul(paint_edge, 0.43, "Exposed primer strength", 12),
    yellow_fade,
    (0.374, 0.258, 0.069),
    "Old primer at chip margins", 13
)

oxide_colour = mix_colour(
    smooth_range(
        coarse, 0.31, 0.68,
        "Oxide colour variation", 7
    ),
    (0.037, 0.014, 0.006),
    (0.235, 0.067, 0.016),
    "Brown iron oxide", 9
)

steel_colour = mix_colour(
    smooth_range(
        mid, 0.30, 0.70,
        "Polished steel brightness", 7
    ),
    (0.104, 0.119, 0.120),
    (0.336, 0.354, 0.336),
    "Rubbed grey steel", 9
)

chipped_steel = mix_colour(
    rust_mask, steel_colour, oxide_colour,
    "Corroded exposed iron", 15
)

pipe_colour = mix_colour(
    paint_loss, yellow_paint, chipped_steel,
    "Worn paint and steel", 16
)

pipe_colour = mix_colour(
    mul(drips, 0.68, "Rust wash opacity", 12),
    pipe_colour, (0.168, 0.049, 0.012),
    "Oxide running down surviving paint", 17
)

bare_oxidation = smooth_range(
    add(
        rust_field,
        mul(broad, 0.115, "Long-term steel exposure", 8),
        "Ring oxidation history", 9
    ),
    0.561, 0.698,
    "Lifting ring corrosion", 10
)

bare_colour = multiply_colour(
    stock,
    add(0.56, mul(mid, 0.79, "Steel mottling", 7),
        "Exposed steel variation", 8),
    "Worn galvanised surface", 10
)

bare_colour = mix_colour(
    bare_oxidation, bare_colour, oxide_colour,
    "Weld and lifting ring corrosion", 11
)

metal_colour = mix_colour(
    steel_mask, pipe_colour, bare_colour,
    "Metal stock colour", 18
)

slime = mul(
    smooth_range(
        weighted(
            ((mid, 0.57), (broad, 0.43)),
            "Sheltered wet patches", 6
        ),
        0.365, 0.675, "Wet marine residue", 8
    ),
    add(
        0.57, mul(under_pipe, 0.43, "Lower slime retention", 7),
        "Residue placement", 8
    ),
    "Wet coating", 9
)

metal_colour = mix_colour(
    mul(slime, 0.19, "Thin slime colour", 10),
    metal_colour, (0.084, 0.096, 0.043),
    "Fish residue on metal", 19
)

salt_field = weighted(
    (
        (long_runs, 0.32),
        (coarse, 0.34),
        (pits, 0.20),
        (mid, 0.14),
    ),
    "Washed salt deposits", 6
)

salt = smooth_range(
    salt_field, 0.562, 0.675,
    "Broken salt crust", 8
)

metal_colour = mix_colour(
    mul(salt, 0.32, "Paint salt strength", 10),
    metal_colour, (0.489, 0.505, 0.426),
    "Dried wash marks", 20
)

pipe_metallic = mul(
    paint_loss,
    mix_float(
        rust_mask, 0.91, 0.075,
        "Exposed iron metallic", 14
    ),
    "Painted steel metallic", 16
)

bare_metallic = mix_float(
    bare_oxidation, 0.87, 0.092,
    "Ring metallic", 12
)

metallic = mul(
    metal_parts,
    mix_float(
        steel_mask, pipe_metallic, bare_metallic,
        "Metal stock metallic", 17
    ),
    "Metallic output", 19
)

paint_roughness = sub(
    add(
        0.437, mul(coarse, 0.197, "Coating tooth", 7),
        "Dulled paint roughness", 8
    ),
    mul(slime, 0.243, "Wet coating gloss", 10),
    "Marine paint roughness", 11
)

iron_roughness = add(
    0.247,
    add(
        mul(rust_mask, 0.389, "Rust roughness", 15),
        mul(pits, 0.094, "Pitted iron roughness", 8),
        "Broken iron surface", 16
    ),
    "Exposed steel roughness", 17
)

pipe_roughness = mix_float(
    paint_loss, paint_roughness, iron_roughness,
    "Coating and steel roughness", 18
)

bare_roughness = add(
    0.271,
    add(
        mul(bare_oxidation, 0.319, "Oxidized steel roughness", 11),
        mul(pits, 0.117, "Ring pitting roughness", 8),
        "Ring surface tooth", 12
    ),
    "Lifting ring roughness", 13
)

metal_roughness = add(
    mix_float(
        steel_mask, pipe_roughness, bare_roughness,
        "Metal component roughness", 19
    ),
    mul(salt, 0.115, "Dry salt roughness", 10),
    "Salted metal roughness", 21
)


# -------------------------------------------------------------------------
# Fibre materials. Crossed nylon carriers, laid rope plies, hand whipping,
# uneven bleaching, saturated lower twine and clustered fish scales.
# -------------------------------------------------------------------------

phase_variation = add(
    mul(strand_seed, TAU, "Individual cord registration", 3),
    mul(
        sub(fuzz, 0.5, "Fibre irregularity", 3),
        0.81, "Raised fibre variation", 4
    ),
    "Twist irregularity", 5
)

braid_angle = mul(u, TAU * 3.0, "Three braided carriers", 3)
braid_length = mul(distance, TAU / 0.0106, "Braided nylon pitch", 3)

left_braid = sine(
    add(
        add(braid_angle, braid_length, "Left-hand braid", 4),
        phase_variation, "Left-hand carrier variation", 5
    ),
    "Left braided carriers", 6
)

right_braid = sine(
    add(
        sub(braid_angle, braid_length, "Right-hand braid", 4),
        mul(phase_variation, 0.83, "Returning carriers", 5),
        "Right-hand carrier variation", 6
    ),
    "Right braided carriers", 7
)

braid = add(
    0.5,
    mul(
        maximum(
            left_braid, right_braid,
            "Crossed nylon relief", 8
        ),
        0.5, "Braid normalization", 8
    ),
    "Braided twine relief", 9
)

rope_phase = add(
    mul(u, TAU * 3.0, "Three rope strands", 3),
    mul(distance, TAU / 0.0315, "Rope lay length", 3),
    "Helical rope lay", 4
)

rope_phase = add(
    rope_phase,
    mul(phase_variation, 0.65, "Rope twist variation", 5),
    "Weathered rope phase", 6
)

rope_wave = add(
    0.5,
    mul(
        cosine(rope_phase, "Rounded rope plies", 7),
        0.5, "Ply relief scale", 8
    ),
    "Rope ply relief", 9
)

rope_relief = smooth_range(
    rope_wave, 0.025, 0.815,
    "Deep grooves between rope plies", 10
)

small_ply = add(
    0.5,
    mul(
        sine(
            add(
                mul(rope_phase, 3.0, "Fibre bundle count", 7),
                mul(distance, TAU / 0.0114, "Countertwist length", 4),
                "Fibre bundle helix", 8
            ),
            "Counterlaid yarn", 9
        ),
        0.5, "Yarn relief range", 10
    ),
    "Fine laid fibre relief", 11
)

whipping_phase = add(
    mul(distance, TAU / 0.00325, "Hand whipping pitch", 3),
    mul(u, TAU, "Continuous binding helix", 3),
    "Whipping turns", 4
)

whipping_relief = add(
    0.5,
    mul(
        cosine(
            add(
                whipping_phase,
                mul(phase_variation, 0.25, "Whipping irregularity", 5),
                "Tight binding lay", 6
            ),
            "Whipping cord relief", 7
        ),
        0.5, "Whipping relief scale", 8
    ),
    "Whipped splice relief", 9
)

knot_phase = add(
    mul(u, TAU * 2.0, "Knot wraps", 3),
    mul(distance, TAU / 0.0065, "Knot return pitch", 4),
    "Tied nylon wrap", 5
)

knot_relief = add(
    0.5,
    mul(
        cosine(
            add(knot_phase, phase_variation, "Unequal tied wraps", 6),
            "Tied crossing grooves", 7
        ),
        0.5, "Knot relief scale", 8
    ),
    "Crossing knot relief", 9
)

cord_relief = mix_float(
    rope_mask, braid, rope_relief,
    "Net or rope relief", 11
)

cord_relief = mix_float(
    whip_mask, cord_relief, whipping_relief,
    "Whipped cord relief", 13
)

cord_relief = mix_float(
    knot_mask, cord_relief, knot_relief,
    "Tied fibre relief", 15
)

height_dry = smooth_range(
    z, 0.025, 0.490,
    "Drying above the purse", 4
)

wet_bottom = inv(height_dry, "Wet lower bag", 5)

wetness = add(
    mul(wet_bottom, 0.70, "Depth-dependent saturation", 6),
    mul(
        inv(
            smooth_range(mid, 0.25, 0.74, "Dry fibre patches", 5),
            "Wet fibre patches", 6
        ),
        0.30, "Uneven rope moisture", 7
    ),
    "Cordage moisture", 8
)

bleaching = smooth_range(
    weighted(
        ((broad, 0.54), (mid, 0.46)),
        "Sun and salt fading", 6
    ),
    0.29, 0.715,
    "Unequal fibre bleaching", 8
)

cord_brightness = add(
    add(
        0.60,
        mul(bleaching, 0.49, "Salt-bleached plies", 9),
        "Faded fibre brightness", 10
    ),
    add(
        mul(cord_relief, 0.298, "Raised plies catch light", 17),
        mul(
            sub(fuzz, 0.5, "Fibre grain", 7),
            0.235, "Fuzzy fibre variation", 8
        ),
        "Ply colour modulation", 18
    ),
    "Cordage colour variation", 19
)

cord_colour = multiply_colour(
    stock, cord_brightness,
    "Dyed working cordage", 20
)

cord_colour = multiply_colour(
    cord_colour,
    sub(
        1.0, mul(wetness, 0.435, "Saturation darkening", 9),
        "Wet fibre multiplier", 10
    ),
    "Wet nylon and rope", 21
)

# Dark, irregular residues embedded between the plies.
fibre_grime = mul(
    smooth_range(
        weighted(
            ((mid, 0.57), (coarse, 0.43)),
            "Fibre grime islands", 7
        ),
        0.475, 0.681, "Embedded staining", 9
    ),
    inv(cord_relief, "Sheltered ply valleys", 17),
    "Grime in the rope lay", 18
)

cord_colour = multiply_colour(
    cord_colour,
    sub(
        1.0, mul(fibre_grime, 0.38, "Grime darkness", 19),
        "Dirty fibre colour", 20
    ),
    "Used rope and net", 22
)

salt_on_cord = mul(
    salt,
    add(
        0.23, mul(height_dry, 0.77, "Dry rope salt", 6),
        "Salt retention", 7
    ),
    "Salt in the fibre lay", 9
)

cord_colour = mix_colour(
    mul(salt_on_cord, 0.31, "Fibre salt strength", 10),
    cord_colour, (0.410, 0.438, 0.347),
    "Salt-stiffened fibres", 23
)

# Pale scales adhere in small, asymmetric clusters on the lower net.
scale_coords = vector_math(
    'MULTIPLY', position, (1.0, 1.37, 0.65),
    "Flattened scale coordinates", 1
)

scale_shapes = noise(
    scale_coords, 123.0, 2.0, 0.55, 0.46,
    "Broken fish-scale shapes", 2
)

scale_clusters = smooth_range(
    weighted(
        ((coarse, 0.61), (mid, 0.39)),
        "Fish-scale cluster placement", 6
    ),
    0.535, 0.665, "Sparse stuck scales", 8
)

scales = mul(
    mul(
        smooth_range(
            scale_shapes, 0.577, 0.706,
            "Rounded scale outlines", 7
        ),
        scale_clusters, "Scale clusters", 9
    ),
    mul(
        wet_bottom,
        inv(metal_parts, "Fibre surfaces only", 6),
        "Lower bag scale placement", 9
    ),
    "Fish scale residue", 10
)

scale_colour = mix_colour(
    smooth_range(
        pits, 0.31, 0.69,
        "Scale reflectance variation", 6
    ),
    (0.211, 0.279, 0.256),
    (0.533, 0.567, 0.488),
    "Silvery fish scales", 9
)

cord_colour = mix_colour(
    mul(scales, 0.84, "Scale colour strength", 11),
    cord_colour, scale_colour,
    "Working net colour", 24
)

cord_roughness = sub(
    add(
        0.635,
        add(
            mul(fuzz, 0.112, "Fibre roughness variation", 7),
            mul(salt_on_cord, 0.089, "Salt-crusted cordage", 10),
            "Dry fibre roughness", 11
        ),
        "Base cordage roughness", 12
    ),
    add(
        mul(wetness, 0.335, "Wet fibre gloss", 10),
        mul(scales, 0.254, "Reflective fish scales", 11),
        "Water and scale gloss", 12
    ),
    "Weathered cordage roughness", 13
)

base_colour = mix_colour(
    metal_parts, cord_colour, metal_colour,
    "BrailScoop base colour", 25
)

roughness = mix_float(
    metal_parts, cord_roughness, metal_roughness,
    "Combined roughness", 23
)

roughness = maximum(
    0.15,
    minimum(roughness, 0.92, "Upper roughness limit", 25),
    "Lower roughness limit", 26
)


# -------------------------------------------------------------------------
# Bakeable normal detail. No displacement or additional shader closures.
# -------------------------------------------------------------------------

coating_height = add(
    mul(
        inv(paint_loss, "Surviving enamel", 13),
        0.61, "Thick coating relief", 14
    ),
    add(
        mul(pits, 0.135, "Pitted steel grain", 8),
        mul(coarse, 0.087, "Rolled coating texture", 8),
        "Paint surface texture", 9
    ),
    "Broken paint height", 15
)

bare_height = add(
    mul(pits, 0.36, "Exposed steel grain", 8),
    mul(coarse, 0.145, "Old corrosion texture", 8),
    "Bare steel microrelief", 9
)

metal_height = mix_float(
    steel_mask, coating_height, bare_height,
    "Metal relief", 17
)

metal_height = add(
    metal_height,
    mul(salt, 0.105, "Raised salt crust", 10),
    "Salted metal relief", 19
)

fibre_height = add(
    add(
        mul(cord_relief, 0.645, "Primary yarn relief", 17),
        mul(small_ply, 0.122, "Secondary fibre relief", 12),
        "Rope and nylon strands", 18
    ),
    add(
        mul(fuzz, 0.19, "Raised fibre ends", 8),
        add(
            mul(salt_on_cord, 0.135, "Salt in the lay", 10),
            mul(scales, 0.267, "Scale edges", 11),
            "Surface deposits", 12
        ),
        "Fibre surface texture", 13
    ),
    "Cordage bump height", 19
)

surface_height = mix_float(
    metal_parts, fibre_height, metal_height,
    "Unified surface relief", 21
)

bump = node(
    "ShaderNodeBump",
    "Worn coating and twisted fibre normals", 26
)

bump.inputs["Strength"].default_value = 0.72
bump.inputs["Distance"].default_value = 0.00079
assign(bump.inputs["Height"], surface_height)

bsdf = node(
    "ShaderNodeBsdfPrincipled",
    "BrailScoop opaque surface", 28
)

assign(bsdf.inputs["Base Color"], base_colour)
assign(bsdf.inputs["Metallic"], metallic)
assign(bsdf.inputs["Roughness"], roughness)
assign(bsdf.inputs["Normal"], bump.outputs["Normal"])

output = node("ShaderNodeOutputMaterial", "Material Output", 30)
links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])

mesh.materials.append(mat)

# Final asset checks.
obj["triangle_count"] = len(mesh.loop_triangles)
obj["hoop_outside_diameter_m"] = 0.620
obj["pipe_diameter_m"] = 0.036
obj["hoop_centre_height_m"] = 0.420
obj["lifting_ring_centre_height_m"] = 0.750
obj["net_crossings"] = sum(len(course) for course in courses)
obj["net_strands"] = len(net_edges)

assert obj.name == "BrailScoop"
assert len(mesh.materials) == 1
assert len(mesh.uv_layers) == 0
assert len(mesh.loop_triangles) <= 12000
assert abs(min(v.co.z for v in mesh.vertices)) < 1.0e-7
assert max(v.co.z for v in mesh.vertices) <= 0.7900001
