import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(481040)
rng = random.Random(481040)

LENGTH = 48.0 * 0.0254
DEPTH = 40.0 * 0.0254
DOCK = 0.650
PITCH = 0.1475
RAIL_OFFSET = 0.502

LAYERS = [
    (-0.0160, -0.0110,  0.0430),
    ( 0.0250,  0.0170, -0.0230),
    (-0.0220, -0.0150,  0.0300),
    ( 0.0100,  0.0060,  0.0570),
]

vertices = []
faces = []
details = []
damage_values = []
end_values = []
local_values = []
size_values = []
stock_values = []
frame_values = []
fix_values = []
layout_values = []
knot_values = []
normal_values = []

board_count = 0
rail_count = 0
nail_count = 0


def face(indices, detail, damage=0.0, end=0.0):
    indices = list(dict.fromkeys(indices))
    if len(indices) >= 3:
        faces.append(indices)
        details.append(float(detail))
        damage_values.append(float(damage))
        end_values.append(float(end))


class Timber:
    def __init__(self, layer, x, y, z, angle, length, width, height,
                 kind, tone, fixing=None, layout=None, knot=None):
        ox, oy, yaw = LAYERS[layer]
        c = math.cos(yaw)
        s = math.sin(yaw)

        self.x = ox + c * x - s * y
        self.y = oy + s * x + c * y
        self.z = z
        self.angle = angle + yaw
        self.c = math.cos(self.angle)
        self.s = math.sin(self.angle)
        self.length = length
        self.width = width
        self.height = height
        self.layer = layer
        self.kind = kind
        self.tone = tone
        self.seed = rng.uniform(0.025, 0.975)
        self.fixing = fixing or (0.0, 4.0, 4.0)
        self.layout = layout or (0.0, 0.0, 0.0)
        self.knot = knot or (0.0, 0.0, 0.0)

    def vertex(self, u, v, h, normal=None):
        index = len(vertices)

        vertices.append((
            self.x + self.c * u - self.s * v,
            self.y + self.s * u + self.c * v,
            self.z + h
        ))

        local_values.append((u, v, h))
        size_values.append((
            self.length * 0.5, self.width * 0.5, self.height
        ))
        stock_values.append((self.tone, self.seed, float(self.kind)))
        frame_values.append((
            -self.angle, float(self.layer),
            1.0 if self.layer == 1 else 0.0
        ))

        shift, row_a, row_b = self.fixing

        if self.kind == 2:
            fix_values.append((v - shift, u - row_a, u - row_b))
        else:
            fix_values.append((u - shift, v - row_a, v - row_b))

        layout_values.append(self.layout)
        knot_values.append(self.knot)

        if normal is None:
            normal_values.append((0.0, 0.0, 0.0))
        else:
            nx, ny, nz = normal
            normal_values.append((
                self.c * nx - self.s * ny,
                self.s * nx + self.c * ny,
                nz
            ))

        return index


TOP_TONES = [
    [0.29, 0.65, 0.17, 0.77, 0.46, 0.86, 0.36],
    [0.12, 0.47, 0.22, 0.63, 0.30],
    [0.66, 0.31, 0.85, 0.20, 0.55, 0.73, 0.33],
    [0.40, 0.78, 0.21, 0.94, 0.56, 0.36, 0.15],
]

CUPS = {
    (2, 0): 0.0022,
    (3, 1): 0.0027,
    (3, 3): 0.0031,
    (3, 6): 0.0023,
}

TOP_KNOTS = {
    0: (0.254, -0.019, 0.0130),
    1: (-0.361, 0.016, 0.0058),
    2: (0.000, 0.000, 0.0000),
    3: (0.420, 0.029, 0.0092),
    4: (-0.235, -0.013, 0.0145),
    6: (0.000, 0.000, 0.0000),
}

DAMAGED_ENDS = {
    'upper_break': (
        1,
        [0.0, 0.082, 0.157, 0.229, 0.294,
         0.349, 0.417, 0.484, 0.606, 1.0],
        [0.194, 0.154, 0.181, 0.123, 0.156,
         0.078, 0.116, 0.045, 0.003, 0.0]
    ),
    'lower_break': (
        -1,
        [0.0, 0.094, 0.180, 0.269, 0.373,
         0.443, 0.519, 0.652, 1.0],
        [0.278, 0.222, 0.255, 0.160, 0.209,
         0.106, 0.144, 0.008, 0.0]
    ),
    'split': (
        -1,
        [0.0, 0.343, 0.406, 0.464, 0.533, 1.0],
        [0.0, 0.001, 0.087, 0.248, 0.002, 0.0]
    ),
    'bent': (
        1,
        [0.0, 0.286, 0.389, 0.449, 0.517, 1.0],
        [0.007, 0.001, 0.000, 0.062, 0.002, 0.0]
    ),
}


def make_board(layer, index, y, width, z, thickness, upper,
               cup=0.0, damage=None):
    global board_count
    board_count += 1

    length = LENGTH - rng.uniform(0.0004, 0.0045)
    half = length * 0.5
    hw = width * 0.5
    x = rng.uniform(-0.0028, 0.0028)

    bevel = rng.uniform(0.0020, 0.0034)
    end_bevel = rng.uniform(0.0021, 0.0035)

    tone = TOP_TONES[layer][index] if upper else rng.uniform(0.10, 0.86)
    tone += rng.uniform(-0.022, 0.022)

    row_a = -width * rng.uniform(0.192, 0.303)
    row_b = width * rng.uniform(0.196, 0.300)

    if rng.random() < 0.40:
        row_a, row_b = row_b, row_a

    shift = rng.uniform(-0.0102, -0.0038) - x
    dx = rng.uniform(0.0092, 0.0170)
    skew_a = rng.uniform(-0.0085, 0.0085)
    skew_b = rng.uniform(-0.0085, 0.0085)

    if layer == 3 and upper:
        knot = TOP_KNOTS.get(index, (0.0, 0.0, 0.0))
    else:
        kr = random.Random(11387 + layer * 913 + index * 37 + int(upper))
        knot = (
            kr.uniform(-0.453, 0.446),
            kr.uniform(-0.53, 0.53) * hw,
            kr.uniform(0.006, 0.016) if kr.random() < 0.43 else 0.0
        )

    board = Timber(
        layer, x, y, z, 0.0, length, width, thickness,
        1 if upper else 0, tone,
        (shift, row_a, row_b), (dx, skew_a, skew_b), knot
    )

    left_skew = rng.uniform(-0.0024, 0.0024)
    right_skew = rng.uniform(-0.0024, 0.0024)
    taper = rng.uniform(-0.00125, 0.00125)

    warp = rng.uniform(-0.00035, 0.00035)
    if layer == 0 and not upper:
        warp = 0.0

    damage_side = 0
    damaged_fractions = None
    cuts = None

    if damage:
        damage_side, damaged_fractions, cuts = DAMAGED_ENDS[damage]

    cup_middle = rng.uniform(0.444, 0.556)
    regular_fractions = [0.0, cup_middle, 1.0] if cup else [0.0, 1.0]

    exposed = layer == 3 and upper
    outer = index == 0 or index == (
        (4 if layer == 1 else 6) if upper else 4
    )

    top_detail = 1.0 if exposed else (0.37 if upper else 0.19)
    side_detail = 1.0 if exposed or outer else 0.49
    underside_detail = 0.15

    if layer == 2 and upper:
        top_detail = 0.49

    if layer == 3 and not upper:
        top_detail = 0.31

    def bottom(v):
        return (
            0.49 * cup * (v / hw) ** 2
            + 0.45 * abs(warp) + 0.45 * warp * v / hw
        )

    def top(v):
        return thickness + cup * (v / hw) ** 2 + warp * v / hw

    def skin_normal(v, is_top, slope=0.0):
        if is_top:
            dv = 2.0 * cup * v / (hw * hw) + warp / hw
            return tuple(Vector((-slope, -dv, 1.0)).normalized())
        dv = 0.98 * cup * v / (hw * hw) + 0.45 * warp / hw
        return tuple(Vector((slope, dv, -1.0)).normalized())

    def bent_displacement(u, fraction):
        if damage != 'bent' or fraction > 0.449:
            return 0.0
        return -0.374 * max(0.0, u - 0.536)

    def make_section(side, cap=False, hinge=False):
        damaged_here = damage_side == side and not hinge

        if damaged_here or hinge:
            fractions = damaged_fractions
        else:
            fractions = regular_fractions

        eb = 0.00072 if damaged_here else end_bevel

        lower = []
        upper_row = []
        side_data = []

        for i, f in enumerate(fractions):
            v = -hw + bevel + f * (width - 2.0 * bevel)

            if hinge:
                u = 0.536
            else:
                skew = left_skew if side < 0 else right_skew
                cut = cuts[i] if damaged_here else 0.0
                u = side * (half - cut) + skew * v / hw

                if not cap:
                    u -= side * eb

            v += taper * (u / half) * (2.0 * f - 1.0)

            drop = bent_displacement(u, f)
            slope = -0.374 if (
                damage == 'bent' and u > 0.536 and f <= 0.449
            ) else 0.0

            if cap:
                normal = None if damaged_here else (side, 0.0, 0.0)
                lo = board.vertex(u, v, bottom(v) + eb + drop, normal)
                hi = board.vertex(u, v, top(v) - eb + drop, normal)
            else:
                lo = board.vertex(
                    u, v, bottom(v) + drop,
                    skin_normal(v, False, slope)
                )
                hi = board.vertex(
                    u, v, top(v) + drop,
                    skin_normal(v, True, slope)
                )

            lower.append(lo)
            upper_row.append(hi)

            if i == 0 or i == len(fractions) - 1:
                side_data.append((u, v, f, drop, lo, hi))

        sides = []

        for sign, data in zip((-1.0, 1.0), side_data):
            u, v, f, drop, lo, hi = data

            if cap:
                sides.append([lo, lo, hi, hi])
            else:
                v += sign * bevel
                ns = (0.0, sign, 0.0)
                sl = board.vertex(
                    u, v, bottom(v) + bevel + drop, ns
                )
                sh = board.vertex(
                    u, v, top(v) - bevel + drop, ns
                )
                sides.append([lo, sl, sh, hi])

        return {
            "lower": lower,
            "upper": upper_row,
            "sides": sides,
            "damaged": damaged_here,
            "cap": cap,
        }

    sections = [
        make_section(-1, cap=True),
        make_section(-1),
    ]

    if damage == 'bent':
        sections.append(make_section(1, hinge=True))

    sections.extend([
        make_section(1),
        make_section(1, cap=True),
    ])

    def connect_surface(a, b, detail, damaged_band):
        if len(a) == len(b):
            for i in range(len(a) - 1):
                scar = 0.0

                if damaged_band:
                    if damage == 'split' and 1 <= i <= 3:
                        scar = -1.0
                    elif damage == 'bent' and 2 <= i <= 3:
                        scar = -1.0
                    elif damage in ('upper_break', 'lower_break'):
                        if i < len(a) - 2:
                            scar = 1.0

                face(
                    (a[i], a[i + 1], b[i + 1], b[i]),
                    detail, scar, 0.26 if damaged_band else 0.0
                )
        else:
            face(a + list(reversed(b)), detail)

    for j in range(len(sections) - 1):
        a = sections[j]
        b = sections[j + 1]
        end_band = a["cap"] or b["cap"]
        damaged_band = end_band and (a["damaged"] or b["damaged"])

        td = 1.0 if end_band else top_detail
        bd = 0.63 if end_band else underside_detail

        connect_surface(a["lower"], b["lower"], bd, damaged_band)
        connect_surface(a["upper"], b["upper"], td, damaged_band)

        for side in (0, 1):
            sa = a["sides"][side]
            sb = b["sides"][side]

            for k in range(3):
                d = 1.0 if end_band else side_detail
                if k == 0 and not end_band:
                    d = min(d, 0.36)
                face((sa[k], sa[k + 1], sb[k + 1], sb[k]), d)

    for section in (sections[0], sections[-1]):
        lo = section["lower"]
        hi = section["upper"]

        for i in range(len(lo) - 1):
            scar = 0.0

            if section["damaged"]:
                if damage == 'split' and 1 <= i <= 3:
                    scar = -1.0
                elif damage == 'bent':
                    scar = -1.0 if 2 <= i <= 3 else 0.45
                elif damage in ('upper_break', 'lower_break'):
                    if i < len(lo) - 2:
                        scar = 1.0

            face((lo[i], lo[i + 1], hi[i + 1], hi[i]),
                 1.0, scar, 1.0)


def protruding_nail(rail, u, v, height, lean_u, lean_v):
    global nail_count
    nail_count += 1

    iron = Timber.__new__(Timber)
    iron.__dict__ = rail.__dict__.copy()
    iron.kind = 3
    iron.seed = rng.uniform(0.025, 0.975)
    iron.tone = rng.uniform(0.08, 0.70)

    phase = rng.uniform(0.0, math.tau)
    shaft = rng.uniform(0.00165, 0.00205)
    head = rng.uniform(0.0036, 0.0045)

    rings = []

    for lift, radius, bend in (
        (-0.0040, shaft, 0.0),
        (height - 0.0017, shaft * 0.96, 0.95),
        (height, head, 1.0),
    ):
        ring = []

        for i in range(5):
            a = phase + math.tau * i / 5.0
            du = radius * math.cos(a)
            dv = radius * math.sin(a)

            ring.append(iron.vertex(
                u + lean_u * bend + du,
                v + lean_v * bend + dv,
                rail.height + lift
                - du * lean_u / height
                - dv * lean_v / height
            ))

        rings.append(ring)

    face(rings[0], 0.15)

    for a, b in zip(rings, rings[1:]):
        for i in range(5):
            j = (i + 1) % 5
            face((a[i], a[j], b[j], b[i]), 1.0)

    face(rings[-1], 1.0)


def make_stringer(layer, column, x, z, height, missing_y):
    global rail_count
    rail_count += 1

    outside = column != 1
    other_make = layer == 1

    length = DEPTH - rng.uniform(0.0023, 0.0057)

    if other_make:
        width = rng.uniform(0.073, 0.079) if outside else rng.uniform(
            0.063, 0.069
        )
    else:
        width = rng.uniform(0.053, 0.060) if outside else rng.uniform(
            0.046, 0.052
        )

    y = rng.uniform(-0.0011, 0.0011)

    fixing = (0.0, 5.0, 5.0)

    if missing_y is not None:
        fixing = (
            rng.uniform(-0.009, -0.004),
            missing_y - y - rng.uniform(0.0190, 0.0240),
            missing_y - y + rng.uniform(0.0180, 0.0250)
        )

    tone = rng.uniform(0.08, 0.30) if other_make else rng.uniform(
        0.21, 0.76
    )

    rail = Timber(
        layer, x, y, z, math.pi * 0.5, length, width, height,
        2, tone, fixing, (0.012, 0.0, 0.0)
    )

    L = length * 0.5
    T = width * 0.5
    H = height

    end_round = rng.uniform(0.0040, 0.0056)
    notch_height = rng.uniform(0.0380, 0.0420)

    profile = [
        (-L, end_round),
        (-L + end_round, 0.0),
    ]
    tags = ['end', 'foot']

    for centre in (-0.257, 0.257):
        centre += rng.uniform(-0.0025, 0.0025)
        span = rng.uniform(0.098, 0.103)
        crown = rng.uniform(0.058, 0.064)
        h = notch_height + rng.uniform(-0.0014, 0.0014)

        if outside:
            left_chip = rng.uniform(0.0, 0.0044)
            right_chip = rng.uniform(0.0, 0.0039)

            notch = [
                (centre - span, 0.0),
                (centre - span + 0.009, 0.0036 + left_chip),
                (centre - crown - 0.015, h - 0.0100),
                (centre - crown - 0.008, h - 0.0027),
                (centre - crown, h),
                (centre + crown, h),
                (centre + crown + 0.008, h - 0.0027),
                (centre + crown + 0.015, h - 0.0100),
                (centre + span - 0.009, 0.0036 + right_chip),
                (centre + span, 0.0),
            ]
            notch_tags = [
                'lip', 'chip', 'slope', 'curve', 'crown',
                'crown', 'curve', 'slope', 'chip', 'lip'
            ]
        else:
            notch = [
                (centre - span, 0.0),
                (centre - span + 0.010, 0.0045),
                (centre - crown - 0.012, h - 0.0065),
                (centre - crown, h),
                (centre + crown, h),
                (centre + crown + 0.012, h - 0.0065),
                (centre + span - 0.010, 0.0045),
                (centre + span, 0.0),
            ]
            notch_tags = [
                'lip', 'chip', 'curve', 'crown',
                'crown', 'curve', 'chip', 'lip'
            ]

        profile.extend(notch)
        tags.extend(notch_tags)

    profile.extend([
        (L - end_round, 0.0),
        (L, end_round),
        (L, H - end_round),
        (L - end_round, H),
        (-L + end_round, H),
        (-L, H - end_round),
    ])
    tags.extend(['foot', 'end', 'end', 'top', 'top', 'end'])

    n = len(profile)
    points = [Vector(p) for p in profile]
    outward = []
    insets = []

    for i, p in enumerate(points):
        prev = points[(i - 1) % n]
        nxt = points[(i + 1) % n]

        a = (p - prev).normalized()
        b = (nxt - p).normalized()

        na = Vector((a.y, -a.x))
        nb = Vector((b.y, -b.x))
        normal = (na + nb).normalized()

        outward.append((normal.x, 0.0, normal.y))

        inset = rng.uniform(0.0020, 0.0028)

        if tags[i] == 'chip':
            inset = rng.uniform(0.0032, 0.0054)
        elif tags[i] == 'lip':
            inset = rng.uniform(0.0024, 0.0039)
        elif tags[i] == 'end':
            inset = 0.0024

        denom = max(0.42, normal.dot(na))
        q = p - normal * (inset / denom)
        insets.append((q.x, q.y))

    if outside:
        sign = 1.0 if column == 0 else -1.0
        inner = []
        shoulder = []
        outer = []

        for i, (u, h) in enumerate(profile):
            inner.append(rail.vertex(u, -sign * T, h))

            rolled = rng.uniform(0.0021, 0.0031)
            if tags[i] == 'chip':
                rolled = rng.uniform(0.0042, 0.0090)

            shoulder.append(rail.vertex(
                u, sign * (T - rolled), h, outward[i]
            ))

            su, sh = insets[i]
            outer.append(rail.vertex(
                su, sign * T, sh, (0.0, sign, 0.0)
            ))

        face(inner, 0.23)
        face(outer, 1.0)

        for i in range(n):
            j = (i + 1) % n
            u0, h0 = profile[i]
            u1, h1 = profile[j]

            is_end = abs((u0 + u1) * 0.5) > L - 0.006
            is_notch = (
                tags[i] in ('lip', 'chip', 'slope', 'curve', 'crown')
                and tags[j] in ('lip', 'chip', 'slope', 'curve', 'crown')
                and abs(u1 - u0) < 0.17
            )

            if is_end:
                d = 1.0
            elif is_notch:
                d = 0.93
            elif min(h0, h1) > H * 0.85:
                d = 0.24
            else:
                d = 0.19

            scar = 0.0
            if is_notch and 'chip' in (tags[i], tags[j]):
                scar = rng.uniform(0.27, 0.76)

            face(
                (inner[i], inner[j], shoulder[j], shoulder[i]),
                d, scar * 0.40, 1.0 if is_end else 0.0
            )
            face(
                (shoulder[i], shoulder[j], outer[j], outer[i]),
                1.0, scar, 0.55 if is_end else 0.0
            )

    else:
        sides = []

        for sign in (-1.0, 1.0):
            sides.append([
                rail.vertex(u, sign * T, h) for u, h in profile
            ])

        face(sides[0], 0.22)
        face(sides[1], 0.22)

        for i in range(n):
            j = (i + 1) % n
            midpoint = (profile[i][0] + profile[j][0]) * 0.5
            is_end = abs(midpoint) > L - 0.006

            face(
                (sides[0][i], sides[0][j],
                 sides[1][j], sides[1][i]),
                1.0 if is_end else 0.23,
                0.0, 1.0 if is_end else 0.0
            )

    if layer == 2:
        shift, row_a, row_b = fixing

        if column == 0:
            protruding_nail(
                rail, row_b, shift + 0.012, 0.033,
                0.0045, -0.0040
            )
        elif column == 1:
            protruding_nail(
                rail, row_a, shift, 0.027,
                0.0035, 0.0025
            )
            protruding_nail(
                rail, row_b, shift + 0.012, 0.036,
                -0.0060, 0.0065
            )
        else:
            protruding_nail(
                rail, row_b, shift + 0.012, 0.031,
                0.0065, -0.0035
            )


# Assemble four independently displaced stringer pallets.
for layer in range(4):
    base = DOCK + PITCH * layer
    bottom_z = base if layer == 0 else base - 0.00085

    if layer == 1:
        bottom_widths = [0.153, 0.096, 0.100, 0.097, 0.151]
    else:
        bottom_widths = [
            rng.uniform(0.137, 0.148),
            rng.uniform(0.083, 0.092),
            rng.uniform(0.085, 0.096),
            rng.uniform(0.083, 0.092),
            rng.uniform(0.136, 0.147),
        ]

    bottom_centres = [
        -DEPTH * 0.5 + bottom_widths[0] * 0.5,
        -0.109 + rng.uniform(-0.0021, 0.0021),
        rng.uniform(-0.0018, 0.0018),
        0.109 + rng.uniform(-0.0021, 0.0021),
        DEPTH * 0.5 - bottom_widths[4] * 0.5,
    ]

    for i, (y, width) in enumerate(zip(bottom_centres, bottom_widths)):
        thickness = (
            0.02265 + base - bottom_z
            + rng.uniform(-0.00018, 0.00022)
        )
        make_board(layer, i, y, width, bottom_z, thickness, False)

    if layer == 1:
        widths = [
            rng.uniform(0.157, 0.165),
            rng.uniform(0.137, 0.151),
            rng.uniform(0.145, 0.158),
            rng.uniform(0.132, 0.146),
            rng.uniform(0.154, 0.166),
        ]
    else:
        widths = [
            rng.uniform(0.137, 0.149),
            rng.uniform(0.086, 0.101),
            rng.uniform(0.091, 0.105),
            rng.uniform(0.092, 0.108),
            rng.uniform(0.086, 0.101),
            rng.uniform(0.087, 0.103),
            rng.uniform(0.134, 0.148),
        ]

    weights = [rng.uniform(0.79, 1.23) for _ in range(len(widths) - 1)]
    free_width = DEPTH - sum(widths)
    gaps = [free_width * w / sum(weights) for w in weights]

    centres = []
    edge = -DEPTH * 0.5

    for i, width in enumerate(widths):
        centres.append(edge + width * 0.5)
        edge += width
        if i < len(gaps):
            edge += gaps[i]

    missing_index = 1 if layer == 2 else (5 if layer == 3 else None)
    missing_y = centres[missing_index] if missing_index is not None else None

    for column, x in enumerate((-RAIL_OFFSET, 0.0, RAIL_OFFSET)):
        rail_z = base + 0.02135 + rng.uniform(-0.00012, 0.00012)
        rail_top = base + 0.12485 + rng.uniform(-0.00012, 0.00012)

        make_stringer(
            layer, column, x, rail_z,
            rail_top - rail_z, missing_y
        )

    for i, (y, width) in enumerate(zip(centres, widths)):
        if i == missing_index:
            continue

        damage = None

        if layer == 1 and i == 0:
            damage = 'lower_break'
        elif layer == 3 and i == 0:
            damage = 'upper_break'
        elif layer == 3 and i == 2:
            damage = 'split'
        elif layer == 3 and i == 4:
            damage = 'bent'

        board_z = base + 0.12355 + rng.uniform(-0.00012, 0.00012)
        thickness = (
            base + PITCH - board_z
            + rng.uniform(-0.00018, 0.00016)
        )

        make_board(
            layer, i, y, width, board_z, thickness, True,
            CUPS.get((layer, i), 0.0), damage
        )


# Closed individual solids in one mesh.
mesh = bpy.data.meshes.new("PalletStack")
mesh.from_pydata(vertices, [], faces)
mesh.update()


def float_attribute(name, values):
    attribute = mesh.attributes.new(
        name=name, type='FLOAT', domain='FACE'
    )
    attribute.data.foreach_set("value", values)


def vector_attribute(name, values):
    attribute = mesh.attributes.new(
        name=name, type='FLOAT_VECTOR', domain='POINT'
    )
    attribute.data.foreach_set(
        "vector", [component for value in values for component in value]
    )


float_attribute("detail", details)
float_attribute("wood_damage", damage_values)
float_attribute("wood_end", end_values)

vector_attribute("timber_local", local_values)
vector_attribute("timber_size", size_values)
vector_attribute("timber_stock", stock_values)
vector_attribute("timber_frame", frame_values)
vector_attribute("timber_fix", fix_values)
vector_attribute("timber_layout", layout_values)
vector_attribute("timber_knot", knot_values)
vector_attribute("_edge_normal", normal_values)

bm = bmesh.new()
bm.from_mesh(mesh)
bm.faces.ensure_lookup_table()

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))

ngons = [f for f in bm.faces if len(f.verts) > 4]
if ngons:
    bmesh.ops.triangulate(
        bm, faces=ngons, quad_method='BEAUTY', ngon_method='EAR_CLIP'
    )

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

if any(not e.is_manifold for e in bm.edges):
    bm.free()
    raise RuntimeError("An individual pallet component is not closed.")

remaining = set(bm.faces)

while remaining:
    first = remaining.pop()
    island = [first]
    pending = [first]

    while pending:
        f = pending.pop()
        for edge in f.edges:
            for neighbour in edge.link_faces:
                if neighbour in remaining:
                    remaining.remove(neighbour)
                    island.append(neighbour)
                    pending.append(neighbour)

    reference = island[0].verts[0].co.copy()
    volume6 = 0.0

    for f in island:
        coords = [v.co - reference for v in f.verts]
        for i in range(1, len(coords) - 1):
            volume6 += coords[0].dot(coords[i].cross(coords[i + 1]))

    if volume6 < 0.0:
        bmesh.ops.reverse_faces(bm, faces=island)

bm.normal_update()
bm.to_mesh(mesh)
bm.free()
mesh.update()

normal_attribute = mesh.attributes["_edge_normal"]
custom_normals = [(0.0, 0.0, 1.0)] * len(mesh.loops)

for poly in mesh.polygons:
    poly.use_smooth = True
    geometric = poly.normal.copy()

    for li in poly.loop_indices:
        vi = mesh.loops[li].vertex_index
        intended = Vector(normal_attribute.data[vi].vector)

        if intended.length_squared > 0.5 and intended.dot(geometric) > 0.24:
            custom_normals[li] = tuple(intended.normalized())
        else:
            custom_normals[li] = tuple(geometric)

mesh.normals_split_custom_set(custom_normals)
mesh.attributes.remove(mesh.attributes["_edge_normal"])
mesh.update()
mesh.calc_loop_triangles()

triangle_count = len(mesh.loop_triangles)

if triangle_count > 4000:
    raise RuntimeError("Triangle budget exceeded: %d" % triangle_count)

obj = bpy.data.objects.new("PalletStack", mesh)
bpy.context.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)


# ---------------------------------------------------------------------------
# Material. Broad readable growth bands retain their structure in the 1024
# bake. Fine fibres, deposits and scratches supply the close surface relief.
# ---------------------------------------------------------------------------

mat = bpy.data.materials.new("PalletStack_AtlanticSoftwood")
mat.use_nodes = True
mat.diffuse_color = (0.192, 0.182, 0.158, 1.0)
mesh.materials.append(mat)

tree = mat.node_tree
nodes = tree.nodes
links = tree.links
nodes.clear()

depths = {}
sequence = []


def node(kind, label=""):
    n = nodes.new(kind)
    if label:
        n.label = label
    depths[n] = 0
    sequence.append(n)
    return n


def connect(value, socket):
    if hasattr(value, "node"):
        links.new(value, socket)
        depths[socket.node] = max(
            depths.get(socket.node, 0), depths.get(value.node, 0) + 1
        )
    else:
        socket.default_value = value


def op(operation, a, b=None, label=""):
    n = node("ShaderNodeMath", label)
    n.operation = operation
    connect(a, n.inputs[0])
    if b is not None:
        connect(b, n.inputs[1])
    return n.outputs[0]


def add(a, b):
    return op('ADD', a, b)


def sub(a, b):
    return op('SUBTRACT', a, b)


def mul(a, b):
    return op('MULTIPLY', a, b)


def div(a, b):
    return op('DIVIDE', a, b)


def minimum(a, b):
    return op('MINIMUM', a, b)


def maximum(a, b):
    return op('MAXIMUM', a, b)


def absolute(a):
    return op('ABSOLUTE', a)


def square(a):
    return mul(a, a)


def sqrt(a):
    return op('SQRT', a)


def sin(a):
    return op('SINE', a)


def clamp(a):
    return minimum(maximum(a, 0.0), 1.0)


def inverse(a):
    return sub(1.0, a)


def smooth(a, low, high, label=""):
    n = node("ShaderNodeMapRange", label)
    n.data_type = 'FLOAT'
    n.interpolation_type = 'SMOOTHSTEP'
    n.clamp = True
    connect(a, n.inputs["Value"])
    n.inputs["From Min"].default_value = low
    n.inputs["From Max"].default_value = high
    n.inputs["To Min"].default_value = 0.0
    n.inputs["To Max"].default_value = 1.0
    return n.outputs[0]


def vec_op(operation, a, b):
    n = node("ShaderNodeVectorMath")
    n.operation = operation
    connect(a, n.inputs[0])
    connect(b, n.inputs[1])
    return n.outputs[0]


def vmul(a, b):
    return vec_op('MULTIPLY', a, b)


def vadd(a, b):
    return vec_op('ADD', a, b)


def separate(vector):
    n = node("ShaderNodeSeparateXYZ")
    connect(vector, n.inputs[0])
    return n.outputs[0], n.outputs[1], n.outputs[2]


def combine(x, y, z):
    n = node("ShaderNodeCombineXYZ")
    connect(x, n.inputs[0])
    connect(y, n.inputs[1])
    connect(z, n.inputs[2])
    return n.outputs[0]


def attr(name, scalar=False):
    n = node("ShaderNodeAttribute", name)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name
    return n.outputs["Fac"] if scalar else n.outputs["Vector"]


def rotate_z(vector, angle):
    n = node("ShaderNodeVectorRotate", "Local timber orientation")
    n.rotation_type = 'Z_AXIS'
    connect(vector, n.inputs["Vector"])
    connect(angle, n.inputs["Angle"])
    return n.outputs["Vector"]


def noise(vector, scale, detail=3.0, roughness=0.55,
          distortion=0.0, label=""):
    n = node("ShaderNodeTexNoise", label)
    n.noise_dimensions = '3D'
    connect(vector, n.inputs["Vector"])
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = roughness
    n.inputs["Distortion"].default_value = distortion
    return n.outputs["Fac"]


def mix(factor, a, b, label=""):
    n = node("ShaderNodeMix", label)
    n.data_type = 'RGBA'
    n.blend_type = 'MIX'
    n.clamp_factor = True
    connect(factor, n.inputs[0])
    connect(a, n.inputs[6])
    connect(b, n.inputs[7])
    return n.outputs[2]


def colour_scale(colour, amount):
    return vmul(colour, combine(amount, amount, amount))


def distance2(a, b):
    return sqrt(add(square(a), square(b)))


def line_mask(distance, inner, outer):
    return inverse(smooth(absolute(distance), inner, outer))


tex = node("ShaderNodeTexCoord", "Object coordinates in metres")
position = tex.outputs["Object"]

geo = node("ShaderNodeNewGeometry")
normal = geo.outputs["True Normal"]

px, py, pz = separate(position)
nx, ny, nz = separate(normal)

local = attr("timber_local")
u, v, h = separate(local)
half_l, half_w, stock_h = separate(attr("timber_size"))
tone, seed, kind = separate(attr("timber_stock"))
inverse_angle, layer, other_make = separate(attr("timber_frame"))
fix_u, fix_a, fix_b = separate(attr("timber_fix"))
nail_dx, skew_a, skew_b = separate(attr("timber_layout"))
knot_u, knot_v, knot_radius = separate(attr("timber_knot"))

damage = attr("wood_damage", True)
end_tag = attr("wood_end", True)

board = op('LESS_THAN', kind, 1.5)
upper_board = mul(
    op('GREATER_THAN', kind, 0.5),
    op('LESS_THAN', kind, 1.5)
)
lower_board = op('LESS_THAN', kind, 0.5)
rail = mul(
    op('GREATER_THAN', kind, 1.5),
    op('LESS_THAN', kind, 2.5)
)
iron = op('GREATER_THAN', kind, 2.5)

lowest = op('LESS_THAN', layer, 0.5)
highest = op('GREATER_THAN', layer, 2.5)

up = smooth(nz, 0.45, 0.95)
down = smooth(mul(nz, -1.0), 0.42, 0.94)
horizontal = smooth(absolute(nz), 0.56, 0.95)
vertical = inverse(horizontal)

top_surface = mul(mul(highest, upper_board), up)
fracture = smooth(mul(damage, -1.0), 0.2, 0.85)
torn = smooth(damage, 0.1, 0.95)

local_normal = rotate_z(normal, inverse_angle)
nu, nv, nh = separate(local_normal)

end_grain = maximum(
    end_tag, smooth(absolute(nu), 0.64, 0.96)
)
long_face = inverse(end_grain)

end_distance = maximum(0.0, sub(half_l, absolute(u)))
edge_distance = maximum(0.0, sub(half_w, absolute(v)))
end_zone = inverse(smooth(end_distance, 0.012, 0.115))
edge_zone = inverse(smooth(edge_distance, 0.0015, 0.018))

near_bottom = inverse(smooth(h, 0.001, 0.015))
near_top = inverse(smooth(sub(stock_h, h), 0.001, 0.016))

offset = combine(
    mul(seed, 13.13), mul(seed, 27.71), mul(seed, 9.39)
)
wood_space = vadd(local, offset)

weather = noise(
    position, 2.65, 3.5, 0.59, 0.18, "Uneven outdoor exposure"
)
water = noise(
    vadd(position, (3.8, -1.7, 2.4)),
    6.1, 3.8, 0.64, 0.34, "Absorbed rainwater"
)
grit = noise(
    position, 48.0, 2.6, 0.57, 0.09, "Surface abrasion"
)
pores = noise(
    vmul(wood_space, (18.0, 175.0, 190.0)),
    1.0, 2.0, 0.53, 0.05, "Open softwood pores"
)

wander = noise(
    vmul(wood_space, (2.2, 8.5, 9.0)),
    1.0, 2.2, 0.51, 0.08, "Slow grain wander"
)
grain_warp = noise(
    vmul(wood_space, (6.3, 23.0, 27.0)),
    1.0, 2.1, 0.52, 0.06, "Irregular grain spacing"
)

# Individual knot placement and different eccentricities avoid repeated
# marks across neighbouring pieces of lumber.
knot_du = sub(u, knot_u)
knot_dv = sub(v, knot_v)
safe_knot_radius = maximum(knot_radius, 0.001)

knot_aspect = add(0.39, mul(seed, 0.38))
knot_dist = distance2(
    mul(knot_du, knot_aspect),
    add(knot_dv, mul(knot_du, mul(sub(seed, 0.5), 0.16)))
)

knot_enable = mul(
    op('GREATER_THAN', knot_radius, 0.002),
    mul(horizontal, board)
)

knot_ratio = div(knot_dist, safe_knot_radius)
knot_zone = mul(
    knot_enable, inverse(smooth(knot_ratio, 0.72, 3.0))
)

deflection = mul(
    mul(knot_zone, sin(mul(knot_dv, 85.0))),
    mul(safe_knot_radius, 0.85)
)

drift = add(
    mul(sub(wander, 0.5), 0.0070),
    mul(sub(grain_warp, 0.5), 0.0015)
)

grain_v = add(add(v, drift), deflection)
grain_h = add(h, mul(sub(wander, 0.5), 0.0035))

fibre_space = vadd(combine(u, grain_v, grain_h), offset)

broad_fibres = noise(
    vmul(fibre_space, (2.1, 30.0, 37.0)),
    1.0, 2.5, 0.53, 0.08, "Long weathered sapwood bands"
)
fibres = noise(
    vmul(fibre_space, (4.0, 87.0, 99.0)),
    1.0, 2.3, 0.54, 0.05, "Distinct longitudinal fibres"
)
fine_fibres = noise(
    vmul(fibre_space, (8.0, 179.0, 201.0)),
    1.0, 1.8, 0.48, 0.03, "Raised loose fibres"
)

dark_fibre = smooth(fibres, 0.553, 0.645)
light_fibre = inverse(smooth(fine_fibres, 0.334, 0.438))

# Readable face-grain bands with smaller secondary winter-growth seams.
# Their spacing varies slowly along and across each separate timber.
face_coordinate = add(
    mul(grain_v, horizontal), mul(grain_h, vertical)
)
face_rate = add(354.0, mul(seed, 224.0))
face_phase = add(
    mul(face_coordinate, face_rate),
    add(
        mul(seed, 18.5),
        add(mul(sub(broad_fibres, 0.5), 2.0),
            mul(sin(mul(u, 5.2)), 0.61))
    )
)

winter_wave = add(0.5, mul(0.5, sin(face_phase)))
winter = smooth(winter_wave, 0.725, 0.954, "Raised winter grain")

secondary_wave = add(
    0.5, mul(0.5, sin(add(mul(face_phase, 1.93), 0.86)))
)
secondary = smooth(secondary_wave, 0.853, 0.986)
secondary = mul(secondary, smooth(grain_warp, 0.36, 0.62))

grain_value = add(
    mul(sub(broad_fibres, 0.5), 0.42),
    mul(sub(fibres, 0.5), 0.46)
)
grain_value = add(grain_value, mul(sub(fine_fibres, 0.5), 0.16))
grain_value = sub(grain_value, mul(dark_fibre, 0.182))
grain_value = add(grain_value, mul(light_fibre, 0.070))
grain_value = sub(grain_value, mul(winter, 0.222))
grain_value = sub(grain_value, mul(secondary, 0.082))

bleach = clamp(
    add(
        add(mul(tone, 0.98), mul(sub(weather, 0.5), 0.22)),
        mul(sub(broad_fibres, 0.5), 0.19)
    )
)

wood = mix(
    bleach,
    (0.163, 0.097, 0.048, 1.0),
    (0.401, 0.413, 0.403, 1.0),
    "Weathered heartwood and silver-grey sapwood"
)

other_wood = mix(
    tone,
    (0.139, 0.075, 0.037, 1.0),
    (0.282, 0.199, 0.125, 1.0),
    "Heavier replacement pallet timber"
)
wood = mix(mul(other_make, 0.74), wood, other_wood)

board_value = add(1.005, mul(sub(seed, 0.5), 0.27))
wood = colour_scale(
    wood, maximum(0.25, add(board_value, grain_value))
)

knot_shape = add(knot_ratio, mul(sub(grain_warp, 0.5), 0.41))
knot_core = mul(knot_enable, inverse(smooth(knot_shape, 0.55, 1.10)))

knot_rim = mul(
    knot_enable,
    line_mask(sub(knot_shape, 1.065), 0.035, 0.174)
)
knot_rim = mul(knot_rim, smooth(grain_warp, 0.34, 0.54))

knot_rings = add(
    0.5, mul(0.5, sin(add(mul(knot_shape, 15.5), mul(fibres, 2.1))))
)

knot_colour = mix(
    knot_rings,
    (0.061, 0.031, 0.014, 1.0),
    (0.174, 0.102, 0.051, 1.0)
)
wood = mix(mul(knot_core, 0.85), wood, knot_colour)
wood = mix(
    mul(knot_rim, 0.92), wood,
    (0.024, 0.017, 0.011, 1.0), "Broken rim around timber knots"
)

# Crosscuts receive a separate continuous log cross-section field.
# The ring spacing and pith offset belong to the individual timber.
heart_v = mul(sub(seed, 0.50), 0.126)
heart_h = add(0.033, mul(tone, 0.091))
radial_v = sub(v, heart_v)
radial_h = add(h, heart_h)
radius = distance2(radial_v, radial_h)

ring_rate = add(464.0, mul(seed, 208.0))
ring_phase = add(
    mul(radius, ring_rate),
    add(mul(seed, 11.8), mul(sin(mul(radius, 98.0)), 0.41))
)

ring_wave = add(0.5, mul(0.5, sin(ring_phase)))
end_rings = smooth(
    ring_wave, 0.555, 0.91, "Continuous curved crosscut growth rings"
)

end_value = sub(1.02, mul(end_rings, 0.25))
end_value = add(end_value, mul(sub(grit, 0.5), 0.085))

end_colour = mix(
    tone,
    (0.099, 0.083, 0.066, 1.0),
    (0.220, 0.220, 0.203, 1.0),
    "Dark grey aged end grain"
)
end_colour = colour_scale(end_colour, end_value)

radial_angle = op('ARCTAN2', radial_h, radial_v)
radial_phase = add(
    mul(radial_angle, 8.0),
    add(mul(seed, 18.3), mul(sub(grit, 0.5), 0.068))
)
radial_dist = mul(absolute(sin(radial_phase)), radius)
radial_checks = line_mask(radial_dist, 0.00085, 0.0036)
radial_checks = mul(
    radial_checks,
    smooth(add(mul(grain_warp, 0.64), mul(seed, 0.36)), 0.35, 0.60)
)
radial_checks = mul(radial_checks, end_grain)

end_colour = mix(
    mul(radial_checks, 0.91), end_colour,
    (0.018, 0.016, 0.012, 1.0), "Radial drying cracks"
)
wood = mix(end_grain, wood, end_colour, "Crosscut arcs and checks")

# Saw chatter is restricted to the sawn side faces of the stringers.
saw_phase = add(
    mul(u, 371.0),
    add(mul(h, 27.0), mul(sub(wander, 0.5), 2.1))
)
saw_wave = smooth(
    add(0.5, mul(0.5, sin(saw_phase))), 0.657, 0.94
)
saw_noise = noise(
    vmul(wood_space, (89.0, 6.0, 7.0)),
    1.0, 2.0, 0.51, 0.04, "Cross-grain saw chatter"
)
saw = mul(
    mul(rail, mul(vertical, long_face)),
    mul(saw_wave, smooth(saw_noise, 0.32, 0.63))
)
wood = colour_scale(wood, inverse(mul(saw, 0.055)))

# Drying checks have a dark centre, a tapered tip and occasional branches.
check_noise = noise(
    vmul(wood_space, (12.0, 6.0, 7.0)),
    1.0, 2.5, 0.54, 0.08, "Drying check deviations"
)
check_wander = add(
    mul(sub(check_noise, 0.5), 0.0062),
    mul(sub(fibres, 0.5), 0.0014)
)

positive_end = op('GREATER_THAN', u, 0.0)
check_seed = add(mul(seed, 25.7), mul(positive_end, 7.71))
check_centre = mul(mul(sin(check_seed), half_w), 0.63)

check_path = sub(
    add(v, check_wander),
    add(check_centre, mul(end_distance, mul(sin(check_seed), 0.028)))
)
check_length = add(0.097, mul(seed, 0.297))
check_taper = inverse(smooth(div(end_distance, check_length), 0.51, 1.0))

end_crack = mul(
    line_mask(check_path, 0.00084, 0.00315),
    check_taper
)
end_crack = mul(end_crack, smooth(seed, 0.075, 0.26))

branch_path = add(
    check_path, mul(maximum(0.0, sub(end_distance, 0.046)), 0.080)
)
branch = mul(
    line_mask(branch_path, 0.00045, 0.0020),
    mul(
        smooth(end_distance, 0.033, 0.057),
        inverse(smooth(end_distance, 0.092, 0.184))
    )
)
branch = mul(branch, smooth(seed, 0.41, 0.64))

knot_check = mul(
    line_mask(
        add(knot_dv, mul(sub(check_noise, 0.5), 0.0040)),
        0.00053, 0.0024
    ),
    mul(knot_enable, inverse(smooth(absolute(knot_du), 0.019, 0.095)))
)

checks = maximum(maximum(end_crack, branch), knot_check)
checks = mul(checks, mul(board, mul(horizontal, long_face)))

rail_crack_path = sub(
    add(h, check_wander),
    add(0.023, mul(seed, 0.053))
)
rail_checks = mul(
    mul(rail, mul(vertical, long_face)),
    mul(
        line_mask(rail_crack_path, 0.00065, 0.0028),
        inverse(smooth(end_distance, 0.052, 0.235))
    )
)
checks = maximum(checks, rail_checks)

# Water collects beneath the decks and beside the stringer contacts.
support_distance = minimum(
    absolute(u), absolute(sub(absolute(u), RAIL_OFFSET))
)
support_contact = inverse(smooth(support_distance, 0.022, 0.055))

board_contact = mul(board, mul(
    support_contact,
    maximum(mul(upper_board, near_bottom), mul(lower_board, near_top))
))
rail_contact = mul(rail, maximum(near_bottom, near_top))
contact = maximum(board_contact, rail_contact)

low = inverse(smooth(sub(pz, DOCK), 0.040, 0.515))

wicking = noise(
    vmul(wood_space, (3.8, 17.0, 23.0)),
    1.0, 3.0, 0.58, 0.18, "Water absorbed along grain"
)
wet_field = add(mul(water, 0.60), mul(wicking, 0.40))
wet_patches = smooth(wet_field, 0.493, 0.632)

damp = add(0.029, mul(low, 0.28))
damp = add(damp, mul(down, 0.55))
damp = add(damp, mul(contact, 0.27))
damp = add(damp, mul(wet_patches, 0.58))
damp = add(damp, mul(mul(end_zone, water), 0.12))
damp = add(damp, mul(lower_board, 0.045))
damp = clamp(damp)

wood = mix(
    damp, wood, vmul(wood, (0.323, 0.382, 0.402)),
    "Wet grey timber and dark undersides"
)
wood = mix(
    mul(contact, add(0.10, mul(grit, 0.35))),
    wood, (0.031, 0.027, 0.019, 1.0), "Dirt compressed in joints"
)

# Scoring from steel forks is strongest on the lower notch lips.
# Crosscut faces retain their growth rings outside these impact areas.
fork_offset = add(0.268, mul(sub(seed, 0.5), 0.071))
fork_distance = absolute(sub(absolute(u), fork_offset))
fork_band = inverse(smooth(fork_distance, 0.035, 0.096))

notch_distance = absolute(sub(absolute(u), 0.257))
notch_zone = mul(
    rail,
    mul(
        inverse(smooth(notch_distance, 0.078, 0.119)),
        inverse(smooth(h, 0.040, 0.071))
    )
)

board_lip = mul(board, mul(edge_zone, fork_band))
board_tip = mul(
    board, mul(end_zone, maximum(edge_zone, mul(vertical, 0.51)))
)
rail_tip = mul(
    rail,
    mul(end_zone, maximum(near_bottom, mul(edge_zone, 0.33)))
)

tip_zone = maximum(
    maximum(board_tip, board_lip),
    maximum(notch_zone, rail_tip)
)

impact_space = combine(
    add(mul(u, 6.2), mul(seed, 6.7)),
    add(mul(v, 22.0), mul(seed, 12.9)),
    add(mul(h, 98.0), add(mul(v, 8.3), mul(seed, 7.1)))
)
steel_score = noise(
    impact_space, 1.0, 2.6, 0.53, 0.10,
    "Grooves left by fork tines"
)

impact = mul(tip_zone, smooth(steel_score, 0.472, 0.636))
impact = mul(impact, smooth(water, 0.29, 0.53))
impact = mul(impact, add(0.36, mul(vertical, 0.64)))
impact = mul(impact, inverse(mul(end_grain, 0.62)))

worn_edge = mul(
    maximum(edge_zone, mul(end_zone, 0.64)),
    mul(smooth(fibres, 0.54, 0.66), smooth(wander, 0.39, 0.61))
)
worn_edge = mul(worn_edge, long_face)
impact = maximum(impact, mul(worn_edge, 0.57))
impact = maximum(impact, mul(torn, 0.91))

fresh_wood = mix(
    fibres,
    (0.185, 0.098, 0.040, 1.0),
    (0.476, 0.326, 0.172, 1.0),
    "Warm freshly scraped softwood"
)
fresh_wood = colour_scale(
    fresh_wood, add(0.76, mul(fine_fibres, 0.39))
)
wood = mix(mul(impact, 0.90), wood, fresh_wood)

rub = mul(
    mul(tip_zone, vertical),
    mul(inverse(smooth(steel_score, 0.28, 0.422)), wet_patches)
)
wood = mix(
    mul(rub, 0.73), wood,
    (0.025, 0.025, 0.021, 1.0), "Steel transfer inside fork openings"
)

wood = mix(
    fracture, wood,
    (0.021, 0.014, 0.008, 1.0), "Open timber split"
)
wood = mix(
    mul(checks, 0.95), wood,
    (0.017, 0.013, 0.009, 1.0), "Deep longitudinal drying checks"
)

# Sheltered green deposits occupy the lowest pallet only.
shaded_y = smooth(py, -0.35, 0.18)
shaded_x = inverse(smooth(px, -0.48, -0.07))
shade = maximum(
    mul(shaded_y, 0.92),
    mul(shaded_x, 0.82)
)
shade = maximum(shade, mul(contact, 0.74))

colony = noise(
    vadd(position, (2.73, 7.91, -1.42)),
    7.2, 3.3, 0.60, 0.32, "Sheltered algae colonies"
)
colony = smooth(
    add(mul(colony, 0.78), mul(wicking, 0.22)),
    0.447, 0.581
)

pore_growth = maximum(
    smooth(fibres, 0.49, 0.625),
    smooth(pores, 0.52, 0.64)
)
joint_growth = maximum(
    mul(contact, 0.96),
    mul(edge_zone, 0.52)
)
growth = maximum(joint_growth, pore_growth)

slime = mul(
    lowest, mul(shade, mul(colony, growth))
)
slime = mul(slime, clamp(add(0.44, mul(damp, 0.72))))
slime = mul(slime, inverse(mul(up, 0.26)))

algae_colour = mix(
    wicking,
    (0.013, 0.027, 0.009, 1.0),
    (0.076, 0.119, 0.030, 1.0),
    "Olive growth in pores and damp joints"
)
wood = mix(mul(slime, 0.93), wood, algae_colour)

# Sunk nail heads and short, predominantly grey stains.
support_id = op('ROUND', div(fix_u, RAIL_OFFSET))
row_a = sub(fix_a, mul(support_id, skew_a))
row_b = sub(fix_b, mul(support_id, skew_b))


def nearest_support(q):
    return minimum(
        absolute(q), absolute(sub(absolute(q), RAIL_OFFSET))
    )


dx_a = nearest_support(fix_u)
dx_b = nearest_support(sub(fix_u, nail_dx))

dist_a = distance2(dx_a, row_a)
dist_b = distance2(dx_b, row_b)
nail_distance = minimum(dist_a, dist_b)

fastening_face = maximum(mul(upper_board, up), mul(lower_board, down))
hole_face = mul(rail, up)
fix_visibility = maximum(fastening_face, hole_face)

corrosion_noise = noise(
    vadd(position, (5.42, -2.37, 1.65)),
    12.7, 2.1, 0.56, 0.09, "Individual fixing condition"
)
corrosion = smooth(corrosion_noise, 0.482, 0.668)

head_radius = add(0.0038, mul(seed, 0.0011))
head_distance = div(nail_distance, head_radius)

disc = mul(
    fastening_face, inverse(smooth(head_distance, 0.77, 1.11))
)
seat = mul(
    fix_visibility, inverse(smooth(head_distance, 0.95, 1.43))
)
seat_ring = mul(seat, smooth(head_distance, 0.65, 1.04))

stain_a = distance2(mul(dx_a, 0.30), add(
    row_a, mul(sub(fibres, 0.5), 0.0023)
))
stain_b = distance2(mul(dx_b, 0.30), add(
    row_b, mul(sub(fibres, 0.5), 0.0023)
))
stain_distance = minimum(stain_a, stain_b)

stain = mul(
    fix_visibility,
    inverse(smooth(stain_distance, 0.0025, 0.0072))
)
stain = mul(stain, smooth(corrosion_noise, 0.436, 0.625))
stain = mul(stain, add(0.54, mul(fibres, 0.46)))

oxide_colour = mix(
    corrosion,
    (0.039, 0.036, 0.031, 1.0),
    (0.107, 0.046, 0.019, 1.0),
    "Dark iron and occasional brown oxide"
)
wood = mix(mul(stain, 0.63), wood, oxide_colour)

nail_crack_a = mul(
    line_mask(add(row_a, mul(check_wander, 0.52)), 0.00046, 0.0021),
    inverse(smooth(dx_a, 0.012, 0.098))
)
nail_crack_b = mul(
    line_mask(add(row_b, mul(check_wander, 0.55)), 0.00045, 0.0020),
    inverse(smooth(dx_b, 0.010, 0.076))
)

nail_checks = maximum(nail_crack_a, nail_crack_b)
nail_checks = mul(
    nail_checks,
    mul(fix_visibility, smooth(corrosion_noise, 0.399, 0.565))
)

wood = mix(
    mul(nail_checks, 0.90), wood,
    (0.024, 0.018, 0.012, 1.0), "Checks through nail holes"
)
wood = mix(
    mul(seat_ring, 0.89), wood,
    (0.023, 0.018, 0.013, 1.0), "Crushed timber around sunk heads"
)

empty_hole = mul(
    hole_face, inverse(smooth(nail_distance, 0.0018, 0.0042))
)
wood = mix(
    empty_hole, wood, (0.009, 0.007, 0.005, 1.0),
    "Holes beneath missing slats"
)

metal_mask = maximum(disc, iron)

oxide = smooth(
    add(mul(grit, 0.34), mul(corrosion, 0.66)), 0.36, 0.73
)
iron_colour = mix(
    grit,
    (0.036, 0.040, 0.042, 1.0),
    (0.142, 0.148, 0.147, 1.0),
    "Dark galvanised nail steel"
)
iron_colour = mix(mul(oxide, 0.77), iron_colour, oxide_colour)
colour = mix(metal_mask, wood, iron_colour)

# One irregular oil patch, soaked into the upper deck.
oil_dx = add(sub(px, 0.268), mul(sub(water, 0.5), 0.041))
oil_dy = add(add(py, 0.078), mul(sub(wicking, 0.5), 0.026))

oil_radius = distance2(mul(oil_dx, 0.64), oil_dy)
oil_radius = add(oil_radius, mul(sub(grit, 0.5), 0.013))

oil = mul(
    top_surface, inverse(smooth(oil_radius, 0.046, 0.084))
)
oil = mul(oil, add(0.72, mul(wicking, 0.28)))
oil = mul(oil, inverse(metal_mask))

oil_colour = vmul(colour, (0.175, 0.186, 0.140))
colour = mix(mul(oil, 0.93), colour, oil_colour, "Single soaked oil patch")

# Broken diagonal tyre scuff with fine dragged streaks.
tyre_axis = add(
    add(px, 0.151),
    add(mul(py, 0.327), mul(square(py), 0.095))
)
tyre_axis = add(tyre_axis, mul(sub(grit, 0.5), 0.0065))

tyre_width = line_mask(tyre_axis, 0.030, 0.085)
tyre_length = mul(
    smooth(py, -0.485, -0.346),
    inverse(smooth(py, 0.224, 0.398))
)

tyre_grain = noise(
    combine(
        mul(tyre_axis, 210.0), mul(py, 3.5), mul(pz, 7.0)
    ),
    1.0, 2.1, 0.51, 0.06, "Dragged rubber streaks"
)
tyre = mul(top_surface, mul(tyre_width, tyre_length))
tyre = mul(tyre, smooth(tyre_grain, 0.365, 0.620))
tyre = mul(tyre, smooth(water, 0.32, 0.52))
tyre = mul(tyre, inverse(metal_mask))

colour = mix(
    mul(tyre, 0.42), colour,
    (0.024, 0.025, 0.022, 1.0), "Scuffed forklift tyre rubber"
)

# Salt and scales occupy one handling corner.
corner_distance = distance2(
    mul(add(px, 0.435), 0.81),
    add(py, 0.380)
)
corner_distance = add(
    corner_distance, mul(sub(water, 0.5), 0.057)
)
corner = mul(
    top_surface, inverse(smooth(corner_distance, 0.065, 0.168))
)
corner = mul(corner, inverse(metal_mask))

salt_field = noise(
    vadd(position, (7.13, -1.7, 3.2)),
    66.0, 2.5, 0.57, 0.10, "Dried brine deposits"
)
salt = mul(
    corner,
    mul(
        smooth(salt_field, 0.565, 0.698),
        smooth(wicking, 0.38, 0.58)
    )
)
colour = mix(
    mul(salt, 0.57), colour,
    (0.547, 0.536, 0.486, 1.0), "Salt in the handling corner"
)

scale_space = vmul(position, (49.0, 73.0, 57.0))

vor = node("ShaderNodeTexVoronoi", "Small scattered fish scales")
vor.voronoi_dimensions = '3D'
vor.feature = 'F1'
vor.distance = 'EUCLIDEAN'
connect(scale_space, vor.inputs["Vector"])
vor.inputs["Scale"].default_value = 1.0
vor.inputs["Randomness"].default_value = 1.0

cell_distance = vor.outputs["Distance"]
cell_r, cell_g, cell_b = separate(vor.outputs["Color"])

scales = mul(
    corner,
    mul(
        smooth(cell_r, 0.673, 0.851),
        inverse(smooth(cell_distance, 0.178, 0.331))
    )
)
scale_rim = mul(scales, smooth(cell_distance, 0.128, 0.284))

scale_colour = mix(
    cell_g,
    (0.204, 0.282, 0.290, 1.0),
    (0.510, 0.564, 0.535, 1.0)
)
scale_colour = mix(
    scale_rim, scale_colour, (0.662, 0.691, 0.654, 1.0)
)
colour = mix(scales, colour, scale_colour, "Silver scales in one corner")

# Roughness and metallic response.
roughness = add(0.798, mul(sub(fibres, 0.5), 0.18))
roughness = sub(roughness, mul(damp, 0.406))
roughness = sub(roughness, mul(slime, 0.139))
roughness = add(roughness, mul(salt, 0.135))
roughness = add(roughness, mul(impact, 0.095))
roughness = add(roughness, mul(torn, 0.084))
roughness = add(roughness, mul(winter, 0.048))
roughness = add(roughness, mul(checks, 0.075))

roughness = add(
    mul(roughness, inverse(oil)), mul(oil, 0.207)
)
roughness = add(
    mul(roughness, inverse(tyre)), mul(tyre, 0.713)
)
roughness = add(
    mul(roughness, inverse(metal_mask)),
    mul(metal_mask, add(0.308, mul(oxide, 0.359)))
)
roughness = add(
    mul(roughness, inverse(scales)), mul(scales, 0.219)
)
roughness = minimum(maximum(roughness, 0.15), 0.95)

metallic = add(
    mul(metal_mask, sub(0.88, mul(oxide, 0.74))),
    mul(scales, 0.32)
)
metallic = clamp(metallic)

# All fine relief is baked through the normal channel.
fibre_relief = add(
    mul(fibres, 0.31), mul(fine_fibres, 0.15)
)
fibre_relief = add(fibre_relief, mul(broad_fibres, 0.11))
fibre_relief = add(fibre_relief, mul(pores, 0.068))
fibre_relief = add(fibre_relief, mul(winter, 0.258))
fibre_relief = add(fibre_relief, mul(secondary, 0.087))
fibre_relief = sub(fibre_relief, mul(dark_fibre, 0.095))

end_relief = add(
    add(0.28, mul(end_rings, 0.19)),
    mul(grit, 0.053)
)

relief = add(
    mul(fibre_relief, inverse(end_grain)),
    mul(end_relief, end_grain)
)
relief = sub(relief, mul(radial_checks, 0.32))
relief = sub(relief, mul(checks, 0.46))
relief = sub(relief, mul(nail_checks, 0.34))
relief = sub(relief, mul(knot_rim, 0.31))
relief = sub(relief, mul(knot_core, 0.074))
relief = sub(relief, mul(saw, 0.09))
relief = sub(relief, mul(impact, 0.21))
relief = sub(relief, mul(seat, 0.28))
relief = sub(relief, mul(empty_hole, 0.38))
relief = add(relief, mul(salt, 0.11))
relief = add(relief, mul(slime, 0.047))
relief = add(relief, mul(scales, 0.20))
relief = add(relief, mul(scale_rim, 0.065))

metal_relief = add(0.333, mul(grit, 0.073))
relief = add(
    mul(relief, inverse(metal_mask)),
    mul(metal_mask, metal_relief)
)

bump = node("ShaderNodeBump", "Raised winter grain and recessed damage")
bump.inputs["Strength"].default_value = 0.68
bump.inputs["Distance"].default_value = 0.00185
connect(relief, bump.inputs["Height"])

principled = node("ShaderNodeBsdfPrincipled", "Weathered Atlantic dock timber")
connect(colour, principled.inputs["Base Color"])
connect(metallic, principled.inputs["Metallic"])
connect(roughness, principled.inputs["Roughness"])
connect(bump.outputs["Normal"], principled.inputs["Normal"])

output = node("ShaderNodeOutputMaterial", "PalletStack")
connect(principled.outputs["BSDF"], output.inputs["Surface"])

columns = {}

for n in sequence:
    columns.setdefault(depths[n], []).append(n)

for depth, column in columns.items():
    heights = []

    for n in column:
        if n.bl_idname == "ShaderNodeBsdfPrincipled":
            height = 560
        elif n.bl_idname in {"ShaderNodeTexNoise", "ShaderNodeTexVoronoi"}:
            height = 370
        elif n.bl_idname in {
            "ShaderNodeMapRange", "ShaderNodeMix", "ShaderNodeVectorRotate"
        }:
            height = 250
        else:
            height = 168
        heights.append(height)

    y = sum(heights) * 0.5

    for n, height in zip(column, heights):
        n.location = (depth * 222.0, y)
        n.width = 178.0
        y -= height

obj["triangle_count"] = triangle_count
obj["texture_resolution"] = 1024
obj["pallet_count"] = 4
obj["deck_board_count"] = board_count
obj["stringer_count"] = rail_count
obj["protruding_nail_count"] = nail_count
obj["dock_elevation"] = DOCK

bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# From where she is looked at: low corner, high corner, how closely
EYES = [((-1.65, -6.55, 1.2), (1.65, -0.95, 2.7), 1), ((-6.65, -0.55, 1.2), (-1.05, 0.55, 2.7), 1), ((-1.65, 0.95, 1.2), (1.65, 6.55, 2.7), 1), ((1.05, -0.55, 1.2), (6.65, 0.55, 2.7), 1), ((-2.65, -2.55, 6.5), (2.65, 2.55, 8), 0.7)]
