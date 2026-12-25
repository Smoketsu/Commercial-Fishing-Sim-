import bpy
import bmesh
import mathutils
import math
import random

from mathutils import Vector

random.seed(38784)

PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos
TRI_LIMIT = 8000

FRAME_Y = (-1.58, -0.86, -0.285, 0.305, 0.86, 1.485)
SEATS = (-0.86, 0.86)


def clamp(x, lo=0.0, hi=1.0):
    return min(hi, max(lo, x))


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


# ------------------------------------------------------------------------
# Original full-size dory moulds and datum
# ------------------------------------------------------------------------

def chine_y(t):
    return -2.194 + 3.860 * t


def sheer_y(t):
    return -2.673 + 4.628 * t


def chine_z(t):
    return (
        -0.155
        + 0.096 * max(0.0, 1.0 - t / 0.405) ** 2.35
        + 0.047 * max(0.0, (t - 0.610) / 0.390) ** 2.30
    )


def sheer_z(t):
    return (
        0.519
        + 0.216 * max(0.0, 1.0 - t / 0.555) ** 2.20
        + 0.148 * max(0.0, (t - 0.540) / 0.460) ** 2.15
        + 0.0024 * sin(12.1 * t) * sin(PI * t)
    )


def chine_width(t):
    return (
        0.004
        + 0.324 * sin(2.976 * t)
        * (1.0 - 0.165 * (1.0 - t) ** 3)
    )


def sheer_width(t):
    return (
        0.013
        + 0.703 * sin(2.822 * t)
        * (1.0 - 0.078 * (1.0 - t) ** 5)
    )


def hull_y(t, h):
    return lerp(chine_y(t), sheer_y(t), h)


def hull_z(t, h):
    return lerp(chine_z(t), sheer_z(t), h)


def hull_width(t, h):
    return lerp(chine_width(t), sheer_width(t), h)


def station_at_y(y, h):
    return clamp(
        (y - lerp(-2.194, -2.673, h))
        / lerp(3.860, 4.628, h)
    )


def station_height(y, z):
    h = 0.6
    for unused in range(8):
        t = station_at_y(y, h)
        h = (z - chine_z(t)) / (sheer_z(t) - chine_z(t))
    return station_at_y(y, h), h


def inside_x(y, z):
    t, h = station_height(y, z)
    return hull_width(t, h)


def sprung(t, h, side):
    return sin(PI * t) * (
        0.0028 * sin(17.2 * t + 2.7 * h + side * 1.1)
        + 0.0019 * sin(31.0 * t - 4.5 * h + side)
    )


def hull_point(side, t, h, d=0.0):
    return Vector((
        side * (hull_width(t, h) + d + sprung(t, h, side)),
        hull_y(t, h),
        hull_z(t, h)
    ))


def rail_point(side, t, d, dz):
    if d < 0.0:
        d *= lerp(0.16, 1.0, smoothstep(0.0, 0.048, t))
    else:
        d *= lerp(0.68, 1.0, smoothstep(0.0, 0.032, t))

    return Vector((
        side * (sheer_width(t) + d + sprung(t, 1.0, side)),
        sheer_y(t),
        sheer_z(t) + dz
    ))


# ------------------------------------------------------------------------
# Closed solid construction
# ------------------------------------------------------------------------

verts = []
faces = []
face_material = []
face_detail = []
face_smooth = []
components = []
nail_positions = []
nail_records = []


def vertex(p):
    verts.append(tuple(p))
    return len(verts) - 1


def face(indices, material, detail=1.0, smooth=False):
    ids = tuple(indices)

    if len(ids) < 3 or len(set(ids)) != len(ids):
        raise ValueError("Invalid polygon in " + material)

    faces.append(ids)
    face_material.append(material)
    face_detail.append(float(detail))
    face_smooth.append(bool(smooth))


def ring(points):
    return [vertex(p) for p in points]


def begin_part():
    return len(faces)


def end_part(first):
    if len(faces) > first:
        components.append((first, len(faces)))


def pick(value, index):
    if isinstance(value, (list, tuple)):
        return value[index % len(value)]
    return value


def bridge(a, b, mats, details=1.0, smooth=False):
    if len(a) != len(b):
        raise ValueError("Section mismatch")

    for i in range(len(a)):
        j = (i + 1) % len(a)
        face(
            (a[i], a[j], b[j], b[i]),
            pick(mats, i),
            pick(details, i),
            pick(smooth, i)
        )


def loft(sections, mats, details=1.0, endmat=None,
         enddetail=0.7, smooth=False):
    first = begin_part()
    rr = [ring(section) for section in sections]

    for a, b in zip(rr, rr[1:]):
        bridge(a, b, mats, details, smooth)

    cap = endmat if endmat is not None else pick(mats, 0)
    face(tuple(reversed(rr[0])), cap, enddetail)
    face(rr[-1], cap, enddetail)

    end_part(first)
    return rr


def solid_outline(a, b, mat, sidemat=None, detail=1.0, side_detail=0.8):
    first = begin_part()
    ra = ring(a)
    rb = ring(b)

    bridge(ra, rb, sidemat or mat, side_detail)
    face(tuple(reversed(ra)), mat, detail)
    face(rb, mat, detail)

    end_part(first)


def tri_count():
    return sum(len(f) - 2 for f in faces)


def reset_geometry():
    verts.clear()
    faces.clear()
    face_material.clear()
    face_detail.clear()
    face_smooth.clear()
    components.clear()
    nail_positions.clear()
    nail_records.clear()


def make_stations(n):
    return [
        0.780 * i / n for i in range(n + 1)
    ] + [0.823, 0.866, 0.910, 0.955, 1.0]


# ------------------------------------------------------------------------
# Four overlapping strakes on each side
# ------------------------------------------------------------------------

def plank_low(plank):
    return 0.25 * plank - (0.010 if plank == 0 else 0.032)


def plank_high(plank):
    return 0.25 * (plank + 1) + (0.003 if plank == 3 else 0.0)


def strake_profile(side, plank, t):
    lo = plank_low(plank)
    hi = plank_high(plank)
    hood = 0.60 + 0.40 * smoothstep(0.0, 0.062, t)

    wav = sin(PI * t) * (
        0.0031 * sin(19.0 * t + plank * 2.73 + side)
        + 0.0017 * sin(39.0 * t + 0.71 * plank)
    )

    if plank == 2 and side == 1:
        wav += 0.0070 * math.exp(-((t - 0.793) / 0.078) ** 2)

    if plank == 1 and side == -1:
        wav += 0.0054 * math.exp(-((t - 0.344) / 0.092) ** 2)

    lip = (0.0540 + wav) * hood
    inner = 0.0135 * hood
    upper = 0.0220 * hood

    if plank == 0:
        lo += (
            0.0020 * sin(t * 73.0 + side * 2.2)
            + 0.0018 * sin(t * 113.0 - side)
        ) * sin(PI * t)

    return [
        (lo, inner),
        (lo, lip - 0.0070),
        (lo + 0.0090, lip),
        (hi, upper),
        (hi, 0.0035),
        (hi - 0.0060, -0.0015)
    ]


def strake_section(side, plank, t):
    return [
        hull_point(side, t, h, d)
        for h, d in strake_profile(side, plank, t)
    ]


def strake_mats(plank):
    return [
        "RottenEdge" if plank == 0 else "LapShadow",
        "GarboardWear" if plank == 0 else "WornLap",
        "HarbourTeal" + str(plank),
        "LapShadow",
        "InsideEdge",
        "InsideCedar" + str(plank)
    ]


STRAKE_DETAILS = [0.65, 1.0, 1.0, 0.30, 0.8, 0.95]
STRAKE_SMOOTH = [False, True, True, False, True, True]


def regular_strake(side, plank, stations):
    loft(
        [strake_section(side, plank, t) for t in stations],
        strake_mats(plank),
        STRAKE_DETAILS,
        "EndGrain",
        0.8,
        STRAKE_SMOOTH
    )


# ------------------------------------------------------------------------
# Long grain fracture with intact upper and lower portions
# ------------------------------------------------------------------------

BREAK_A = 0.832
BREAK_B = 0.930


def split_dimensions(t):
    f = clamp((t - BREAK_A) / (BREAK_B - BREAK_A))

    high = (
        0.6720
        + 0.0011 * sin(5.5 * f)
        + 0.0005 * sin(13.0 * f)
    )

    if f < 0.68:
        low = lerp(0.649, 0.6055, f / 0.68)
    else:
        low = lerp(0.6055, 0.627, (f - 0.68) / 0.32)

    low += 0.0013 * sin(8.2 * f + 0.5)

    return low, high


def fracture_point(t, h, inside=False, lift=0.0):
    prof = strake_profile(1, 2, t)
    f = clamp((h - prof[2][0]) / (prof[3][0] - prof[2][0]))
    d = lerp(prof[2][1], prof[3][1], f)

    if inside:
        d -= 0.0134

    return hull_point(1, t, h, d + lift)


def broken_strake(stations):
    first = begin_part()

    mats = strake_mats(2)
    outer_mat = mats[2]
    inner_mat = mats[5]

    before = [t for t in stations if t < 0.805]
    after = [t for t in stations if t > 0.950]

    left = [ring(strake_section(1, 2, t)) for t in before]
    right = [ring(strake_section(1, 2, t)) for t in after]

    for chain in (left, right):
        for a, b in zip(chain, chain[1:]):
            bridge(a, b, mats, STRAKE_DETAILS, STRAKE_SMOOTH)

    face(tuple(reversed(left[0])), "EndGrain", 0.75)
    face(right[-1], "EndGrain", 0.75)

    def cut_section(t, fractions=None):
        low, high = split_dimensions(t)
        standard = ring(strake_section(1, 2, t))

        if fractions is None:
            fractions = (0.0, 1.0)

        outer = [
            vertex(fracture_point(t, lerp(low, high, f)))
            for f in fractions
        ]

        inner = [
            vertex(fracture_point(t, lerp(low, high, f), True))
            for f in fractions
        ]

        return {
            "standard": standard,
            "lower": [
                standard[0], standard[1], standard[2],
                outer[0], inner[0]
            ],
            "upper": [
                inner[-1], outer[-1], standard[3],
                standard[4], standard[5]
            ],
            "outer": outer,
            "inner": inner
        }

    def transition(regular, cut):
        b = cut["standard"]

        for i in (0, 1, 3, 4):
            j = (i + 1) % 6
            face(
                (regular[i], regular[j], b[j], b[i]),
                mats[i], STRAKE_DETAILS[i], STRAKE_SMOOTH[i]
            )

        for key, low, high, material, detail in (
            ("outer", 2, 3, outer_mat, 1.0),
            ("inner", 0, 5, inner_mat, 0.95)
        ):
            chain = [b[low]] + cut[key] + [b[high]]
            middle = len(chain) // 2

            for i in range(middle):
                face(
                    (regular[low], chain[i], chain[i + 1]),
                    material, detail, True
                )

            face(
                (regular[low], chain[middle], regular[high]),
                material, detail, True
            )

            for i in range(middle, len(chain) - 1):
                face(
                    (regular[high], chain[i], chain[i + 1]),
                    material, detail, True
                )

    lower_mats = [
        "LapShadow", "WornLap", outer_mat,
        "Fracture", inner_mat
    ]

    upper_mats = [
        "Fracture", outer_mat, "LapShadow",
        "InsideEdge", inner_mat
    ]

    def cut_bridge(a, b, exposed):
        for key, materials, smoothing in (
            ("lower", lower_mats, [False, True, True, False, True]),
            ("upper", upper_mats, [False, True, False, True, True])
        ):
            ar = a[key]
            br = b[key]

            for i in range(5):
                if not exposed and (
                    (key == "lower" and i == 3)
                    or (key == "upper" and i == 0)
                ):
                    continue

                j = (i + 1) % 5

                face(
                    (ar[i], ar[j], br[j], br[i]),
                    materials[i],
                    1.0 if i != 2 or key == "lower" else 0.3,
                    smoothing[i]
                )

    left_teeth = [
        (0.000, 0.0000),
        (0.135, 0.0044),
        (0.215, 0.0228),
        (0.305, 0.0063),
        (0.535, 0.0037),
        (0.623, 0.0148),
        (0.688, 0.0046),
        (0.925, 0.0018),
        (1.000, 0.0000)
    ]

    right_teeth = [
        (0.000, 0.0000),
        (0.210, 0.0028),
        (0.265, 0.0157),
        (0.342, 0.0041),
        (0.694, 0.0067),
        (0.789, 0.0251),
        (0.845, 0.0035),
        (1.000, 0.0000)
    ]

    left_root = cut_section(0.806, [a for a, b in left_teeth])
    right_root = cut_section(0.949, [a for a, b in right_teeth])

    transition(left[-1], left_root)
    transition(right[0], right_root)

    openings = [
        cut_section(t) for t in (
            BREAK_A, 0.851, 0.874,
            0.899, 0.917, BREAK_B
        )
    ]

    cut_bridge(left_root, openings[0], False)
    cut_bridge(openings[-1], right_root, False)

    for a, b in zip(openings, openings[1:]):
        cut_bridge(a, b, True)

    def fracture_end(root, opening, t_end, direction, teeth):
        outer = [opening["outer"][0]]
        inner = [opening["inner"][0]]

        lo, hi = split_dimensions(t_end)

        for i, (f, extent) in enumerate(teeth[1:-1], 1):
            t = t_end + direction * extent
            h = lerp(lo, hi, f)

            lift = (
                0.00085 * sin(i * 4.2 + direction)
                + extent * 0.073
            )

            outer.append(vertex(
                fracture_point(t, h, False, lift)
            ))

            inner.append(vertex(
                fracture_point(
                    t + direction * 0.00045 * sin(i * 1.9),
                    h, True, lift
                )
            ))

        outer.append(opening["outer"][-1])
        inner.append(opening["inner"][-1])

        for key, chain, material in (
            ("outer", outer, outer_mat),
            ("inner", inner, inner_mat)
        ):
            roots = root[key]

            for i in range(len(chain) - 1):
                j = i + 1
                face(
                    (roots[i], roots[j], chain[j], chain[i]),
                    material, 1.0, True
                )

        for i in range(len(outer) - 1):
            j = i + 1
            face(
                (outer[i], outer[j], inner[j], inner[i]),
                "Fracture", 1.0
            )

    fracture_end(left_root, openings[0], BREAK_A, 1, left_teeth)
    fracture_end(right_root, openings[-1], BREAK_B, -1, right_teeth)

    end_part(first)

    sections = []

    for t, h, height, lift, thickness in (
        (0.823, 0.6410, 0.0160, -0.0050, 0.0090),
        (0.838, 0.6425, 0.0150, 0.0000, 0.0090),
        (0.851, 0.6410, 0.0130, 0.0060, 0.0080),
        (0.863, 0.6390, 0.0090, 0.0150, 0.0060),
        (0.876, 0.6365, 0.0045, 0.0230, 0.0035),
        (0.882, 0.6360, 0.0014, 0.0250, 0.0016)
    ):
        sections.append([
            fracture_point(t, h, False, lift - thickness),
            fracture_point(t, h, False, lift),
            fracture_point(t, h + height, False, lift),
            fracture_point(t, h + height, False, lift - thickness)
        ])

    loft(
        sections,
        ["Fracture", "SplinterSkin", "Fracture", "Fracture"],
        1.0, "Fracture", 1.0,
        [False, True, False, True]
    )


def make_planking(stations):
    for side in (-1, 1):
        for plank in range(4):
            if side == 1 and plank == 2:
                broken_strake(stations)
            else:
                regular_strake(side, plank, stations)


# ------------------------------------------------------------------------
# Continuous watertight bottom with three individual board surfaces
# ------------------------------------------------------------------------

def make_bottom(stations):
    first = begin_part()
    sections = []

    for t in stations:
        w = chine_width(t) + 0.045
        inner = min(w * 0.425, 0.119)
        z = chine_z(t)
        y = chine_y(t)
        bottom = z - 0.035

        top_l = z + 0.0001 + 0.0006 * sin(14.2 * t) * sin(PI * t)
        top_c = z + 0.0016 + 0.0006 * sin(14.2 * t + 2.4) * sin(PI * t)
        top_r = z + 0.0005 + 0.0006 * sin(14.2 * t + 4.8) * sin(PI * t)

        def edge_decay(side):
            phase = 0.0 if side < 0 else 2.0

            loss = (
                0.0020
                + 0.0024 * (0.5 + 0.5 * sin(83.1 * t + phase))
                + 0.0022 * (0.5 + 0.5 * sin(147.2 * t - phase))
            )

            for center, width, amount in (
                (0.217, 0.034, 0.006),
                (0.386, 0.048, 0.009),
                (0.638, 0.029, 0.006),
                (0.782, 0.036, 0.008)
            ):
                loss += amount * math.exp(
                    -((t - center - 0.012 * phase) / width) ** 2
                )

            return loss * (0.45 + 0.55 * sin(PI * t))

        left_loss = edge_decay(-1)
        right_loss = edge_decay(1)

        seam_width = min(0.0031, inner * 0.13)
        seam_depth = 0.0038

        sections.append(ring([
            (-w + left_loss, y, bottom + 0.36 * left_loss),
            (w - right_loss, y, bottom + 0.36 * right_loss),
            (w - right_loss * 0.32, y, bottom + 0.009 + right_loss),
            (w, y, top_r - 0.005),
            (w - 0.004, y, top_r),
            (inner + seam_width, y, top_r),
            (inner, y, min(top_r, top_c) - seam_depth),
            (inner - seam_width, y, top_c),
            (-inner + seam_width, y, top_c),
            (-inner, y, min(top_l, top_c) - seam_depth),
            (-inner - seam_width, y, top_l),
            (-w + 0.004, y, top_l),
            (-w, y, top_l - 0.005),
            (-w + left_loss * 0.32, y, bottom + 0.009 + left_loss)
        ]))

    mats = [
        "Underbody",
        "RottenEdge", "RottenEdge", "RottenEdge",
        "Bilge", "Seam", "Seam",
        "Bilge", "Seam", "Seam",
        "Bilge", "RottenEdge", "RottenEdge", "RottenEdge"
    ]

    details = [
        0.15, 0.90, 1.0, 0.80,
        0.50, 0.55, 0.55, 0.50, 0.55, 0.55,
        0.50, 0.80, 1.0, 0.90
    ]

    smoothing = [
        True, True, True, False,
        True, False, False, True, False, False,
        True, False, True, True
    ]

    for a, b in zip(sections, sections[1:]):
        bridge(a, b, mats, details, smoothing)

    face(tuple(reversed(sections[0])), "RottenEnd", 0.55)
    face(sections[-1], "RottenEnd", 0.55)

    end_part(first)


# ------------------------------------------------------------------------
# Gunwale, inwale and rubbing rail with separate stem joints
# ------------------------------------------------------------------------

def make_rails(stations):
    cap_profile = [
        (-0.057, -0.051),
        (-0.052, -0.059),
        (-0.011, -0.059),
        (-0.009, -0.012),
        (0.039, -0.012),
        (0.047, -0.004),
        (0.047, 0.022),
        (0.037, 0.034),
        (-0.046, 0.034),
        (-0.057, 0.024)
    ]

    rub_profile = [
        (0.010, -0.065),
        (0.038, -0.065),
        (0.054, -0.056),
        (0.059, -0.040),
        (0.055, -0.023),
        (0.043, -0.009),
        (0.010, -0.008)
    ]

    for side in (-1, 1):
        caps = []
        rubs = []

        start = 0.0190 + 0.00035 * side

        ts = [start, start + 0.0025] + [
            t for t in stations if t > start + 0.004
        ]

        for index, t in enumerate(ts):
            wav = sin(PI * t) * (
                0.0015 * sin(18.08 * t + side)
                + 0.0008 * sin(39.72 * t + side * 0.7)
            )

            center = 0.718 if side == 1 else 0.303
            opening = 0.0060 * math.exp(
                -((t - center) / 0.031) ** 2
            )

            cap = []
            rub = []

            for d, dz in cap_profile:
                p = rail_point(side, t, d, dz + wav)

                if index == 0:
                    p.x = side * (0.0425 + d * 0.615)
                    p.y = -2.5850 + 0.0012 * side - 0.10 * dz
                    p.z -= 0.0020 if dz > 0.0 else 0.0

                cap.append(p)

            for i, (d, dz) in enumerate(rub_profile):
                p = rail_point(
                    side, t, d,
                    dz + wav - opening * (1.0 if i >= 5 else 0.28)
                )

                if index == 0:
                    p.x = side * (0.0430 + d * 0.615)
                    p.y = -2.5835 + 0.0012 * side - 0.10 * dz
                    p.z -= 0.0010

                rub.append(p)

            caps.append(cap)
            rubs.append(rub)

        loft(
            caps,
            [
                "Rail", "RailShadow", "RailShadow", "RailShadow",
                "Rail", "Rail", "RailWorn", "Rail", "RailWorn", "Rail"
            ],
            [0.95, 0.3, 0.35, 0.25, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0],
            "RailEnd", 1.0,
            [True, False, False, False, True, True, True, True, True, True]
        )

        loft(
            rubs,
            [
                "RailShadow", "RailWorn", "RailWorn",
                "RailWorn", "Rail", "RailJoint", "RailShadow"
            ],
            [0.40, 0.95, 1.0, 1.0, 1.0, 0.75, 0.20],
            "RailEnd", 1.0,
            [False, True, True, True, True, False, False]
        )

        sections = []

        for y, width, top in (
            (-2.611, 0.043, 0.748),
            (-2.579, 0.047, 0.746),
            (-2.551, 0.051, 0.742)
        ):
            x = 0.037 + (y + 2.611) * 0.26

            sections.append([
                (side * (x - width * 0.5), y, top - 0.067),
                (side * (x + width * 0.5), y, top - 0.067),
                (side * (x + width * 0.5), y, top),
                (side * (x - width * 0.5), y, top)
            ])

        loft(
            sections, "ButtShadow", 0.75,
            "ButtShadow", 0.6
        )


# ------------------------------------------------------------------------
# Sawn frames, floor timbers, risers and thwarts
# ------------------------------------------------------------------------

def make_frames():
    for fi, yc in enumerate(FRAME_Y):
        width = 0.055 + 0.004 * sin(fi * 2.3)

        for side in (-1, 1):
            sections = []

            for h in (-0.009, 0.215, 0.477, 0.730, 0.961):
                depth = 0.060 - 0.008 * h

                profile = [
                    (-width * 0.50, 0.009),
                    (width * 0.50, 0.009),
                    (width * 0.50, -depth + 0.007),
                    (width * 0.35, -depth),
                    (-width * 0.35, -depth),
                    (-width * 0.50, -depth + 0.007)
                ]

                section = []

                for dy, d in profile:
                    t = station_at_y(yc + dy, h)
                    section.append(hull_point(side, t, h, d))

                sections.append(section)

            loft(
                sections,
                ["FrameDark", "Frame", "Frame", "Frame", "Frame", "Frame"],
                [0.20, 0.85, 0.95, 1.0, 0.95, 0.85],
                "FrameEnd", 0.85,
                [False, False, True, True, True, False]
            )

        t0 = station_at_y(yc, 0.0)
        z0 = chine_z(t0)
        w = chine_width(t0) + 0.029
        sections = []

        for f in (-1.0, 0.0, 1.0):
            x = w * f
            top = z0 + 0.058 + 0.017 * abs(f)
            bottom = z0 - 0.004
            half = width * 0.53

            sections.append([
                (x, yc - half, bottom),
                (x, yc + half, bottom),
                (x, yc + half, top - 0.008),
                (x, yc + half - 0.008, top),
                (x, yc - half + 0.008, top),
                (x, yc - half, top - 0.008)
            ])

        loft(
            sections,
            "FloorTimber",
            [0.18, 0.55, 0.75, 0.80, 0.75, 0.55],
            "EndGrain", 0.35
        )


def make_risers():
    ys = [
        -1.615, -1.415, -1.165, -0.86, -0.58,
        -0.285, 0.0, 0.305, 0.58, 0.86, 1.11, 1.33, 1.516
    ]

    profile = [
        (-0.042, 0.340),
        (-0.040, 0.399),
        (-0.086, 0.399),
        (-0.094, 0.391),
        (-0.094, 0.348),
        (-0.086, 0.340)
    ]

    for side in (-1, 1):
        sections = []

        for y in ys:
            section = []

            for d, z in profile:
                t, h = station_height(y, z)
                x = inside_x(y, z) + sprung(t, h, side) + d
                section.append((side * x, y, z))

            sections.append(section)

        loft(
            sections,
            "Riser",
            [0.25, 0.85, 0.95, 0.95, 0.8, 0.25],
            "EndGrain", 0.7,
            [False, True, True, True, True, False]
        )


def seat_top(y, yc):
    return 0.457 + 0.0014 * cos((y - yc) * PI / 0.309)


def make_thwarts():
    for index, yc in enumerate(SEATS):
        half = 0.154 if index == 0 else 0.158

        ys = [
            -half, -half + 0.010, -0.049, -0.034,
            -0.029, 0.029, 0.034, 0.049,
            half - 0.010, half
        ]

        sections = []

        for dy in ys:
            y = yc + dy
            bevel = 0.008 if abs(dy) > half - 0.004 else 0.0
            inset = 0.053 if abs(dy) <= 0.0305 else 0.002
            top = seat_top(y, yc) - bevel
            low = 0.394 + bevel

            section = []

            for side, z in ((-1, low), (1, low), (1, top), (-1, top)):
                t, h = station_height(y, z)
                width = inside_x(y, z) + sprung(t, h, side) - inset
                section.append((side * width, y, z))

            sections.append(section)

        loft(
            sections,
            ["SeatUnder", "EndGrain", "Thwart", "EndGrain"],
            [0.20, 0.95, 1.0, 0.95],
            "ThwartEdge", 1.0,
            [False, False, True, False]
        )


# ------------------------------------------------------------------------
# Raked stem and breasthook
# ------------------------------------------------------------------------

def make_stem():
    sections = []

    for h in (
        -0.045, 0.015, 0.265, 0.545, 0.805,
        0.950, 1.0, 1.045, 1.054
    ):
        y = hull_y(0.0, h)
        z = hull_z(0.0, h)

        w = 0.044 + 0.009 * clamp(h)
        aft = 0.116 - 0.023 * clamp(h)

        if h >= 0.950:
            f = smoothstep(0.90, 1.0, h)
            w += 0.011 * f
            aft = lerp(aft, -2.5915 - y, f)

        if h > 1.0:
            aft = -2.5915 - y

        if h > 1.05:
            w -= 0.004
            aft -= 0.004
            y += 0.003

        sections.append([
            (-w * 0.60, y - 0.033, z),
            (w * 0.60, y - 0.033, z),
            (w, y - 0.015, z),
            (w + 0.008, y + 0.025, z),
            (w * 0.97, y + aft, z),
            (-w * 0.97, y + aft, z),
            (-w - 0.008, y + 0.025, z),
            (-w, y - 0.015, z)
        ])

    first = begin_part()
    rr = [ring(section) for section in sections]

    for a, b in zip(rr, rr[1:]):
        bridge(
            a, b,
            [
                "StemWear", "StemWear", "Stem", "Stem",
                "ButtShadow", "Stem", "Stem", "StemWear"
            ],
            [1.0, 1.0, 0.95, 0.95, 0.85, 0.95, 0.95, 1.0],
            [True, True, True, False, False, False, True, True]
        )

    face(tuple(reversed(rr[0])), "RottenEnd", 0.35)
    face(rr[-1], "StemHead", 1.0)

    end_part(first)


def make_breasthook():
    outline = [
        (-0.040, -2.614),
        (-0.080, -2.495),
        (-0.143, -2.354),
        (-0.192, -2.232),
        (-0.136, -2.259),
        (-0.067, -2.299),
        (0.000, -2.314),
        (0.069, -2.298),
        (0.137, -2.259),
        (0.192, -2.232),
        (0.143, -2.354),
        (0.080, -2.495),
        (0.040, -2.614)
    ]

    def surface(x, y, dz):
        t = clamp((y + 2.673) / 4.628)
        return (x, y, sheer_z(t) - 0.007 + dz)

    solid_outline(
        [surface(x, y, -0.055) for x, y in outline],
        [surface(x, y, 0.0) for x, y in outline],
        "Hook", "BowEnd", 1.0, 0.95
    )


# ------------------------------------------------------------------------
# Raked tombstone transom with bored rope hole
# ------------------------------------------------------------------------

def transom_point(x, h, depth):
    return Vector((x, hull_y(1.0, h) + depth, hull_z(1.0, h)))


def make_transom():
    zspan = sheer_z(1.0) - chine_z(1.0)
    hc = 0.865

    outline = [
        (0.000, 1.073),
        (0.088, 1.067),
        (0.174, 1.051),
        (0.239, 1.027),
        (0.248, 0.993),
        (0.219, 0.835),
        (0.177, 0.605),
        (0.125, 0.320),
        (0.080, 0.055),
        (0.065, -0.044),
        (0.000, -0.044),
        (-0.065, -0.044),
        (-0.080, 0.055),
        (-0.125, 0.320),
        (-0.177, 0.605),
        (-0.219, 0.835),
        (-0.248, 0.993),
        (-0.239, 1.027),
        (-0.174, 1.051),
        (-0.088, 1.067)
    ]

    angles = [
        math.radians(a) for a in (
            90, 69, 48, 30, 13, -5, -26, -46, -64, -78,
            -90, -102, -116, -134, -154, -175, -193, -210, -228, -249
        )
    ]

    first = begin_part()

    front = ring([
        transom_point(x, h, -0.058) for x, h in outline
    ])

    back = ring([
        transom_point(x, h, 0.010) for x, h in outline
    ])

    def bore(radius, depth):
        return ring([
            transom_point(
                radius * cos(a),
                hc + radius * sin(a) / zspan,
                depth
            )
            for a in angles
        ])

    front_lip = bore(0.037, -0.058)
    front_bore = bore(0.030, -0.050)
    back_bore = bore(0.030, 0.002)
    back_lip = bore(0.037, 0.010)

    for i in range(len(outline)):
        j = (i + 1) % len(outline)

        face(
            (front[i], front[j], front_lip[j], front_lip[i]),
            "TransomInside", 1.0
        )

        face(
            (back[i], back_lip[i], back_lip[j], back[j]),
            "TransomPaint", 1.0
        )

        face(
            (front[i], back[i], back[j], front[j]),
            "BowEnd" if i in (0, 1, 2, 3, 16, 17, 18, 19)
            else "StemWear",
            0.85
        )

    bridge(front_lip, front_bore, "RopeLip", 1.0, True)
    bridge(front_bore, back_bore, "RopeWear", 1.0, True)
    bridge(back_bore, back_lip, "RopeLip", 1.0, True)

    end_part(first)


def make_transom_knees():
    outline = [
        (1.595, 0.565),
        (1.615, 0.591),
        (1.767, 0.614),
        (1.904, 0.632),
        (1.886, 0.531),
        (1.851, 0.416),
        (1.814, 0.365),
        (1.794, 0.398),
        (1.785, 0.462),
        (1.755, 0.515),
        (1.690, 0.549)
    ]

    for side in (-1, 1):
        def point(y, z, offset):
            return (side * (inside_x(y, z) + offset), y, z)

        solid_outline(
            [point(y, z, -0.076) for y, z in outline],
            [point(y, z, 0.007) for y, z in outline],
            "Knee", "EndGrain", 0.95, 0.8
        )


# ------------------------------------------------------------------------
# Oarlock pads with recessed iron bushings
# ------------------------------------------------------------------------

def make_oarlock_pad(side, yc):
    t = clamp((yc + 2.673) / 4.628)

    a = rail_point(side, t - 0.0005, -0.009, 0.034)
    b = rail_point(side, t + 0.0005, -0.009, 0.034)

    u = (b - a).normalized()
    v = Vector((u.y, -u.x, 0.0)).normalized()
    up = v.cross(u).normalized()

    if up.z < 0.0:
        up = -up

    center = rail_point(side, t, -0.009, 0.030)

    def local(x, y, z):
        return center + v * x + u * y + up * z

    outline = [
        (-0.047, -0.118),
        (0.038, -0.118),
        (0.054, -0.103),
        (0.056, 0.090),
        (0.043, 0.116),
        (-0.042, 0.116),
        (-0.056, 0.100),
        (-0.057, -0.097)
    ]

    first = begin_part()

    lo = ring([local(x, y, -0.007) for x, y in outline])
    mid = ring([local(x, y, 0.023) for x, y in outline])
    top = ring([
        local(x * 0.89, y * 0.945, 0.031)
        for x, y in outline
    ])

    bridge(lo, mid, "Pad", 0.95)
    bridge(mid, top, "PadWear", 1.0, True)
    face(tuple(reversed(lo)), "Pad", 0.20)

    angles = [
        math.radians(-112.5 + 45.0 * i)
        for i in range(8)
    ]

    def circle(radius, z):
        return ring([
            local(radius * cos(a), radius * sin(a), z)
            for a in angles
        ])

    foot = circle(0.026, 0.031)
    outer = circle(0.024, 0.038)
    inner = circle(0.015, 0.038)
    well = circle(0.015, 0.004)

    bridge(top, foot, "Pad", 1.0)
    bridge(foot, outer, "Iron", 1.0, True)
    bridge(outer, inner, "Iron", 1.0)
    bridge(inner, well, "IronDark", 0.9, True)

    face(well, "IronDark", 0.45)
    end_part(first)

    for y in (-0.077, 0.078):
        nail_positions.append((
            local(0.0, y, 0.030), up,
            0.0084, 0.0038, "NailDark"
        ))


def make_oarlocks():
    for side in (-1, 1):
        make_oarlock_pad(side, -0.535 + side * 0.009)
        make_oarlock_pad(side, 1.170 - side * 0.008)


# ------------------------------------------------------------------------
# Broken oar and worn leather collar
# ------------------------------------------------------------------------

OAR_A = Vector((-0.418, 0.980, 0.0))
OAR_B = Vector((0.249, -1.282, 0.0))
OAR_AXIS = (OAR_B - OAR_A).normalized()
OAR_CROSS = Vector((-OAR_AXIS.y, OAR_AXIS.x, 0.0)).normalized()
OAR_LENGTH = (OAR_B - OAR_A).length
OAR_ROLL = math.radians(35.0)
OAR_SLOPE = -0.015
OAR_INTERCEPT = 0.515


def oar_center(s):
    p = OAR_A + OAR_AXIS * s
    p.z = OAR_INTERCEPT + OAR_SLOPE * s
    return p


def make_leather_collar():
    first = begin_part()
    sections = []
    count = 13
    start_angle = 1.38
    sweep = TAU - 0.34

    for i in range(count + 1):
        f = i / count
        a = start_angle + f * sweep
        radial = OAR_CROSS * cos(a) + Vector((0.0, 0.0, sin(a)))

        low = 1.325 + 0.006 * sin(3.2 * a) + 0.003 * sin(7.1 * a)
        high = 1.472 + 0.008 * sin(2.7 * a) + 0.004 * sin(8.3 * a)

        if i == 0:
            low += 0.012
            high -= 0.022

        if i == 1:
            high -= 0.041

        if i == 3:
            low += 0.018

        if i == count:
            high -= 0.010
            low += 0.026

        lift = 0.0037 if i == 0 else (0.0016 if i == 1 else 0.0)
        outer = 0.0370 + 0.0008 * sin(5.1 * a)

        sections.append(ring([
            oar_center(low) + radial * 0.0305,
            oar_center(low + 0.003) + radial * (outer - 0.0010),
            oar_center(low + 0.011) + radial * outer,
            oar_center(high - 0.009) + radial * (outer + lift),
            oar_center(high) + radial * (outer - 0.0008 + lift),
            oar_center(high - 0.002) + radial * 0.0305
        ]))

    for a, b in zip(sections, sections[1:]):
        bridge(
            a, b,
            [
                "LeatherEdge", "LeatherEdge", "Leather",
                "LeatherEdge", "LeatherEdge", "LeatherDark"
            ],
            [0.8, 1.0, 1.0, 1.0, 0.8, 0.2],
            [False, True, True, True, False, False]
        )

    face(tuple(reversed(sections[0])), "LeatherEdge", 1.0)
    face(sections[-1], "LeatherEdge", 1.0)

    end_part(first)


def make_oar():
    global OAR_SLOPE, OAR_INTERCEPT

    sections = [
        (0.000, 0.074, 0.009, 1.00),
        (0.019, 0.090, 0.012, 1.00),
        (0.105, 0.101, 0.017, 1.00),
        (0.265, 0.099, 0.020, 1.00),
        (0.456, 0.087, 0.023, 1.00),
        (0.634, 0.070, 0.026, 0.85),
        (0.752, 0.051, 0.029, 0.52),
        (0.853, 0.036, 0.031, 0.15),
        (0.970, 0.032, 0.032, 0.00),
        (1.172, 0.0325, 0.0325, 0.00),
        (1.470, 0.033, 0.033, 0.00),
        (1.775, 0.0325, 0.0325, 0.00),
        (2.042, 0.0315, 0.0315, 0.00),
        (2.190, 0.030, 0.030, 0.00),
        (OAR_LENGTH - 0.142, 0.029, 0.029, 0.00)
    ]

    sections.sort(key=lambda item: item[0])
    count = 12

    def unplaced(s, width, thickness, blade, i):
        a = TAU * i / count
        c, q = cos(a), sin(a)

        ridge = 0.33 + 0.67 * (1.0 - abs(c)) ** 1.45
        lateral = width * c
        vertical = thickness * q * lerp(1.0, ridge, blade)

        angle = OAR_ROLL + 0.017 * sin(s * 3.7)
        dx = lateral * cos(angle) - vertical * sin(angle)
        dz = lateral * sin(angle) + vertical * cos(angle)

        p = OAR_A + OAR_AXIS * s + OAR_CROSS * dx
        p.z = dz

        return p

    raw = [
        [
            (s, unplaced(s, w, thick, blade, i))
            for i in range(count)
        ]
        for s, w, thick, blade in sections
    ]

    samples = []

    for j in range(len(raw) - 1):
        for i in range(count):
            s0, p0 = raw[j][i]
            s1, p1 = raw[j + 1][i]

            for k in range(13):
                f = k / 12.0
                samples.append((
                    lerp(s0, s1, f),
                    p0.lerp(p1, f)
                ))

    supports = []

    for yc, half in ((0.86, 0.148), (-0.86, 0.144)):
        supports.append([
            (s, p, seat_top(p.y, yc))
            for s, p in samples
            if abs(p.y - yc) <= half
        ])

    slope = -0.015
    intercept = 0.515

    for unused in range(8):
        constraints = []

        for support in supports:
            s, p, z = max(
                support,
                key=lambda item: item[2] - item[1].z - slope * item[0]
            )
            constraints.append((s, z - p.z))

        slope = (
            (constraints[1][1] - constraints[0][1])
            / (constraints[1][0] - constraints[0][0])
        )

        intercept = (
            constraints[0][1] - slope * constraints[0][0] - 0.0014
        )

    OAR_SLOPE = slope
    OAR_INTERCEPT = intercept

    def placed(s, w, thick, blade, i):
        p = unplaced(s, w, thick, blade, i)
        p.z += intercept + slope * s
        return p

    first = begin_part()
    rr = []

    for section_index, (s, width, thick, blade) in enumerate(sections):
        pts = []

        for i in range(count):
            p = placed(s, width, thick, blade, i)

            if section_index == 0:
                p += OAR_AXIS * (
                    0.003 + 0.012 * abs(sin(TAU * i / count))
                    + (0.020 if i == 5 else 0.0)
                )

            pts.append(p)

        rr.append(ring(pts))

    for j in range(len(rr) - 1):
        mat = "OarBlade" if sections[j][0] < 0.79 else "OarLoom"

        mats = [
            "OarEdge"
            if mat == "OarBlade" and i in (0, 5, 6, 11)
            else mat
            for i in range(count)
        ]

        bridge(rr[j], rr[j + 1], mats, 1.0, True)

    blade_center = vertex(oar_center(0.009))

    for i in range(count):
        face(
            (rr[0][(i + 1) % count], rr[0][i], blade_center),
            "OarBreak", 1.0
        )

    lengths = [
        0.044, 0.115, 0.071, 0.137, 0.059, 0.093,
        0.035, 0.129, 0.063, 0.101, 0.050, 0.086
    ]

    broken = []
    inside = []
    start_s = sections[-1][0]

    for i in range(count):
        s = start_s + lengths[i]
        p = placed(s, 0.0285, 0.0285, 0.0, i)

        p += OAR_CROSS * (0.0042 * sin(3.48 * i))
        p.z += 0.0032 * sin(2.77 * i)

        broken.append(vertex(p))

        s2 = start_s + 0.028 + lengths[i] * 0.42
        inside.append(vertex(placed(s2, 0.010, 0.010, 0.0, i)))

    bridge(rr[-1], broken, "OarLoom", 1.0, True)

    for i in range(count):
        j = (i + 1) % count

        face(
            (broken[i], broken[j], inside[j]),
            "OarBreak", 1.0
        )

        face(
            (broken[i], inside[j], inside[i]),
            "OarBreak", 1.0
        )

    core = vertex(oar_center(start_s + 0.028))

    for i in range(count):
        face(
            (inside[i], inside[(i + 1) % count], core),
            "OarBreak", 1.0
        )

    end_part(first)
    make_leather_collar()


# ------------------------------------------------------------------------
# Individually registered iron fasteners
# ------------------------------------------------------------------------

def sample_strake_surface(side, plank, y, fraction, stations):
    for t0, t1 in zip(stations, stations[1:]):
        a = strake_section(side, plank, t0)
        b = strake_section(side, plank, t1)

        pa = a[2].lerp(a[3], fraction)
        pb = b[2].lerp(b[3], fraction)

        if pa.y - 0.00001 <= y <= pb.y + 0.00001:
            u = clamp((y - pa.y) / (pb.y - pa.y))
            p = pa.lerp(pb, u)

            longitudinal = pb - pa
            across = (a[3] - a[2]).lerp(b[3] - b[2], u)
            normal = longitudinal.cross(across).normalized()

            if normal.x * side < 0.0:
                normal = -normal

            return p, normal

    return None


def register_fastener(side, plank, p, normal, rng, state=None):
    if state is None:
        r = rng.random()

        if r < 0.135:
            state = "missing"
        elif r < 0.47:
            state = "dark"
        elif r < 0.78:
            state = "short"
        else:
            state = "run"

    radius = rng.uniform(0.0070, 0.0098)

    if state == "missing":
        radius *= rng.uniform(0.58, 0.79)

    record = {
        "side": side,
        "plank": plank,
        "p": tuple(p),
        "state": state,
        "radius": radius,
        "strength": rng.uniform(0.57, 0.98),
        "width": rng.uniform(0.0020, 0.0050),
        "length": rng.uniform(0.030, 0.115),
        "drift": rng.uniform(-0.010, 0.010),
        "phase": rng.uniform(0.0, TAU),
        "split": rng.random() < (0.88 if state == "missing" else 0.42),
        "split_length": rng.uniform(0.065, 0.482),
        "split_width": rng.uniform(0.0009, 0.0021),
        "split_sign": rng.choice((-1.0, 1.0))
    }

    nail_records.append(record)

    if state != "missing":
        material = "NailDark" if state == "dark" else "Nail"
        height = rng.uniform(0.0023, 0.0044)

        if state == "dark":
            height *= 0.77

        nail_positions.append((
            p - normal * 0.0012,
            normal,
            radius,
            height,
            material
        ))


def collect_fasteners(stations):
    rng = random.Random(1947)

    for side in (-1, 1):
        for fi, y in enumerate(FRAME_Y):
            for plank in range(4):
                yy = y + rng.uniform(-0.0040, 0.0040)
                f = 0.183 + rng.uniform(-0.026, 0.026)

                sample = sample_strake_surface(
                    side, plank, yy, f, stations
                )

                if sample:
                    p, normal = sample
                    state = None

                    if (side, fi, plank) in (
                        (-1, 2, 2), (1, 1, 3), (1, 4, 1),
                        (-1, 5, 0), (-1, 0, 3)
                    ):
                        state = "missing"

                    elif (side, fi, plank) in (
                        (-1, 3, 3), (1, 2, 2),
                        (-1, 1, 1), (1, 5, 3)
                    ):
                        state = "run"

                    register_fastener(
                        side, plank, p, normal, rng, state
                    )

    for yc in SEATS:
        for side in (-1, 1):
            for dy in (-0.098, 0.095):
                y = yc + dy
                z = seat_top(y, yc)
                x = inside_x(y, 0.397) - 0.067

                nail_positions.append((
                    Vector((side * x, y, z - 0.0009)),
                    Vector((0.0, 0.0, 1.0)),
                    rng.uniform(0.0076, 0.0090),
                    rng.uniform(0.0027, 0.0039),
                    "NailDark" if rng.random() < 0.6 else "Nail"
                ))


def make_nail(p, normal, radius, height, material, segments=6):
    n = Vector(normal).normalized()
    ref = Vector((0.0, 0.0, 1.0))

    if abs(n.dot(ref)) > 0.92:
        ref = Vector((0.0, 1.0, 0.0))

    u = n.cross(ref).normalized()
    v = n.cross(u).normalized()
    phase = random.random() * TAU

    first = begin_part()
    edge = []

    for i in range(segments):
        a = phase + TAU * i / segments
        r = radius * random.uniform(0.935, 1.055)

        edge.append(vertex(
            p + u * (cos(a) * r)
            + v * (sin(a) * r)
            + n * 0.0010
        ))

    crown = vertex(p + n * height)
    foot = vertex(p - n * 0.0060)

    for i in range(segments):
        j = (i + 1) % segments

        face((edge[i], edge[j], crown), material, 1.0, True)
        face((edge[j], edge[i], foot), "IronDark", 0.20)

    end_part(first)


def build_geometry(n):
    reset_geometry()
    random.seed(38784)

    stations = make_stations(n)

    make_planking(stations)
    make_bottom(stations)
    make_rails(stations)
    make_frames()
    make_risers()
    make_thwarts()
    make_stem()
    make_breasthook()
    make_transom()
    make_transom_knees()
    make_oarlocks()
    make_oar()
    collect_fasteners(stations)

    for p, normal, radius, height, mat in nail_positions:
        make_nail(p, normal, radius, height, mat, 6)


chosen_intervals = None

for intervals in range(28, 7, -1):
    build_geometry(intervals)

    if tri_count() <= TRI_LIMIT:
        chosen_intervals = intervals
        break

if chosen_intervals is None:
    raise RuntimeError("Triangle budget exceeded")

stations = make_stations(chosen_intervals)
extra_rng = random.Random(98254)

for yy in (1.604, -1.307, 0.583, -0.595, 0.015, 1.218, -1.995):
    for side in (-1, 1):
        for plank in (3, 1, 0, 2):
            if tri_count() + 12 > TRI_LIMIT:
                break

            if side == 1 and plank == 2 and 0.95 < yy < 1.56:
                continue

            if plank == 3 and -2.34 < yy < -1.69:
                continue

            sample = sample_strake_surface(
                side, plank,
                yy + extra_rng.uniform(-0.003, 0.003),
                0.175, stations
            )

            if sample:
                p, normal = sample
                before = len(nail_positions)

                register_fastener(
                    side, plank, p, normal, extra_rng
                )

                if len(nail_positions) > before:
                    make_nail(*nail_positions[-1], segments=6)

assert tri_count() <= TRI_LIMIT


def validate_component_edges():
    for component_index, (first, stop) in enumerate(components):
        edge_counts = {}

        for polygon in faces[first:stop]:
            for i, a in enumerate(polygon):
                b = polygon[(i + 1) % len(polygon)]
                key = (a, b) if a < b else (b, a)
                edge_counts[key] = edge_counts.get(key, 0) + 1

        for key, count in edge_counts.items():
            if count != 2:
                raise RuntimeError(
                    "Component %d has an invalid edge %s used %d times"
                    % (component_index, str(key), count)
                )


validate_component_edges()


# ------------------------------------------------------------------------
# Procedural material utilities
# ------------------------------------------------------------------------

def linear_channel(c):
    c /= 255.0
    return c / 12.92 if c <= 0.04045 else (
        (c + 0.055) / 1.055
    ) ** 2.4


def colour(hex_string):
    h = hex_string.lstrip("#")

    return tuple(
        linear_channel(int(h[i:i + 2], 16))
        for i in (0, 2, 4)
    ) + (1.0,)


class Value:
    def __init__(self, surface, socket):
        self.s = surface
        self.socket = socket

    def __add__(self, other):
        return self.s.math("ADD", self, other)

    def __radd__(self, other):
        return self.s.math("ADD", other, self)

    def __sub__(self, other):
        return self.s.math("SUBTRACT", self, other)

    def __rsub__(self, other):
        return self.s.math("SUBTRACT", other, self)

    def __mul__(self, other):
        return self.s.math("MULTIPLY", self, other)

    def __rmul__(self, other):
        return self.s.math("MULTIPLY", other, self)

    def __truediv__(self, other):
        return self.s.math("DIVIDE", self, other)

    def __rtruediv__(self, other):
        return self.s.math("DIVIDE", other, self)

    def __neg__(self):
        return self.s.math("MULTIPLY", self, -1.0)

    def __abs__(self):
        return self.s.math("ABSOLUTE", self)

    def __pow__(self, other):
        return self.s.math("POWER", self, other)


class Surface:
    def __init__(self, name):
        self.name = name
        self.mat = bpy.data.materials.new("OldDory_" + name)
        self.mat.use_nodes = True

        self.nodes = self.mat.node_tree.nodes
        self.links = self.mat.node_tree.links
        self.nodes.clear()

        self.serial = 0
        self.mould_cache = {}
        self.frame_distance = None

        self.output = self.new("ShaderNodeOutputMaterial")
        self.bsdf = self.new("ShaderNodeBsdfPrincipled")

        self.output.location = (5200, 160)
        self.bsdf.location = (4850, 160)

        self.links.new(
            self.bsdf.outputs["BSDF"],
            self.output.inputs["Surface"]
        )

        tex = self.new("ShaderNodeTexCoord")
        tex.location = (-4200, 450)

        self.object = tex.outputs["Object"]
        self.x, self.y, self.z = self.split(self.object)

    def new(self, kind):
        node = self.nodes.new(kind)
        i = self.serial
        self.serial += 1

        node.location = (
            -4000 + 205 * (i % 40),
            1900 - 220 * (i // 40)
        )

        return node

    def set(self, socket, value):
        if isinstance(value, Value):
            self.links.new(value.socket, socket)
        elif isinstance(value, (int, float, tuple, list)):
            socket.default_value = value
        else:
            self.links.new(value, socket)

    def math(self, operation, a, b=None, clamp_output=False):
        node = self.new("ShaderNodeMath")
        node.operation = operation

        self.set(node.inputs[0], a)

        if b is not None:
            self.set(node.inputs[1], b)

        node.use_clamp = clamp_output
        return Value(self, node.outputs[0])

    def minimum(self, a, b):
        return self.math("MINIMUM", a, b)

    def maximum(self, a, b):
        return self.math("MAXIMUM", a, b)

    def sat(self, a):
        return self.math("MULTIPLY", a, 1.0, True)

    def sine(self, a):
        return self.math("SINE", a)

    def cosine(self, a):
        return self.math("COSINE", a)

    def sqrt(self, a):
        return self.math("SQRT", a)

    def mask(self, value, low, high, invert=False):
        node = self.new("ShaderNodeMapRange")
        node.data_type = "FLOAT"
        node.interpolation_type = "LINEAR"
        node.clamp = True

        self.set(node.inputs[0], value)
        self.set(node.inputs[1], low)
        self.set(node.inputs[2], high)
        self.set(node.inputs[3], 1.0 if invert else 0.0)
        self.set(node.inputs[4], 0.0 if invert else 1.0)

        return Value(self, node.outputs[0])

    def band(self, value, low, high, feather):
        return (
            self.mask(value, low - feather, low)
            * self.mask(value, high, high + feather, True)
        )

    def vector(self, x, y, z):
        node = self.new("ShaderNodeCombineXYZ")
        self.set(node.inputs[0], x)
        self.set(node.inputs[1], y)
        self.set(node.inputs[2], z)
        return node.outputs[0]

    def split(self, vector):
        node = self.new("ShaderNodeSeparateXYZ")
        self.set(node.inputs[0], vector)
        return tuple(Value(self, node.outputs[i]) for i in range(3))

    def split_color(self, color):
        node = self.new("ShaderNodeSeparateColor")
        node.mode = "RGB"
        self.set(node.inputs[0], color)
        return tuple(Value(self, node.outputs[i]) for i in range(3))

    def vmath(self, operation, a, b):
        node = self.new("ShaderNodeVectorMath")
        node.operation = operation
        self.set(node.inputs[0], a)
        self.set(node.inputs[1], b)
        return node.outputs[0]

    def vmul(self, a, b):
        return self.vmath("MULTIPLY", a, b)

    def vadd(self, a, b):
        return self.vmath("ADD", a, b)

    def noise(self, vector, scale, detail=3.0,
              roughness=0.64, distortion=0.0):
        node = self.new("ShaderNodeTexNoise")
        node.noise_dimensions = "3D"

        self.set(node.inputs["Vector"], vector)
        self.set(node.inputs["Scale"], scale)
        self.set(node.inputs["Detail"], detail)
        self.set(node.inputs["Roughness"], roughness)

        if "Distortion" in node.inputs:
            self.set(node.inputs["Distortion"], distortion)

        return Value(self, node.outputs["Fac"])

    def voronoi(self, vector, scale=1.0, dimensions="3D", edge=False):
        node = self.new("ShaderNodeTexVoronoi")
        node.voronoi_dimensions = dimensions
        node.feature = "DISTANCE_TO_EDGE" if edge else "F1"

        if not edge:
            node.distance = "EUCLIDEAN"

        self.set(node.inputs["Vector"], vector)
        self.set(node.inputs["Scale"], scale)
        self.set(node.inputs["Randomness"], 0.98)

        return node

    def ramp(self, value, stops, interpolation="LINEAR"):
        node = self.new("ShaderNodeValToRGB")
        r = node.color_ramp
        r.interpolation = interpolation

        def as_color(c):
            if isinstance(c, str):
                return colour(c)

            if isinstance(c, (int, float)):
                return (c, c, c, 1.0)

            return c

        r.elements[0].position = stops[0][0]
        r.elements[1].position = stops[-1][0]

        r.elements[0].color = as_color(stops[0][1])
        r.elements[1].color = as_color(stops[-1][1])

        for p, c in stops[1:-1]:
            e = r.elements.new(p)
            e.color = as_color(c)

        self.set(node.inputs[0], value)
        return node.outputs["Color"]

    def mix(self, a, b, factor, mode="MIX"):
        node = self.new("ShaderNodeMix")
        node.data_type = "RGBA"
        node.blend_type = mode
        node.clamp_factor = True

        self.set(node.inputs[0], factor)
        self.set(node.inputs[6], colour(a) if isinstance(a, str) else a)
        self.set(node.inputs[7], colour(b) if isinstance(b, str) else b)

        return node.outputs[2]

    def nearest_frame(self):
        if self.frame_distance is None:
            d = abs(self.y - FRAME_Y[0])

            for yc in FRAME_Y[1:]:
                d = self.minimum(d, abs(self.y - yc))

            self.frame_distance = d

        return self.frame_distance

    def finish(self, base, roughness, height, strength,
               distance, metallic=0.0):
        self.set(self.bsdf.inputs["Base Color"], base)
        self.set(self.bsdf.inputs["Roughness"], roughness)
        self.set(self.bsdf.inputs["Metallic"], metallic)

        bump = self.new("ShaderNodeBump")
        bump.location = (4520, -100)

        self.set(bump.inputs["Height"], height)
        self.set(bump.inputs["Strength"], strength)
        self.set(bump.inputs["Distance"], distance)
        self.set(self.bsdf.inputs["Normal"], bump.outputs["Normal"])

        return self.mat


# ------------------------------------------------------------------------
# Object-space mould functions
# ------------------------------------------------------------------------

def mould_height(s, h):
    key = round(h, 6)

    if key in s.mould_cache:
        return s.mould_cache[key]

    t = s.sat(
        (s.y - lerp(-2.194, -2.673, h))
        / lerp(3.860, 4.628, h)
    )

    def forward(extent, exponent):
        return s.maximum(0.0, 1.0 - t / extent) ** exponent

    def aft(start, exponent):
        return s.maximum(0.0, (t - start) / (1.0 - start)) ** exponent

    cz = (
        -0.155
        + 0.096 * forward(0.405, 2.35)
        + 0.047 * aft(0.610, 2.30)
    )

    sz = (
        0.519
        + 0.216 * forward(0.555, 2.20)
        + 0.148 * aft(0.540, 2.15)
        + 0.0024 * s.sine(12.1 * t) * s.sine(PI * t)
    )

    result = cz * (1.0 - h) + sz * h
    s.mould_cache[key] = result
    return result


def mould_numeric(y, h):
    return hull_z(station_at_y(y, h), h)


def wood_coordinates(s, direction, plank=None):
    x, y, z = s.x, s.y, s.z

    if direction == "long":
        if plank is not None:
            curved_z = z - mould_height(s, 0.25 * plank + 0.11)
            return curved_z, x * 0.085 + plank * 0.271, y

        return z - (y + 0.19) * (y + 0.19) * 0.026, x * 0.16, y

    if direction == "rail":
        t = s.sat((y + 2.673) / 4.628)

        w = (
            0.013
            + 0.703 * s.sine(2.822 * t)
            * (1.0 - 0.078 * (1.0 - t) ** 5.0)
        )

        side = s.mask(x, -0.02, 0.02)

        return (
            abs(x) - w + 0.31 * side,
            z - mould_height(s, 1.0),
            y
        )

    if direction == "cross":
        return y, z, x

    if direction == "transom":
        return z, y - z * 0.375, x

    if direction == "upright":
        return x, y, z

    if direction == "frame":
        return y, abs(x) - z * 0.52, z

    if direction == "stem":
        return x, y + z * 0.58, z

    if direction == "oar":
        dx = x - OAR_A.x
        dy = y - OAR_A.y

        longitudinal = dx * OAR_AXIS.x + dy * OAR_AXIS.y
        lateral = dx * OAR_CROSS.x + dy * OAR_CROSS.y
        vertical = z - OAR_INTERCEPT - longitudinal * OAR_SLOPE

        angle = OAR_ROLL + 0.017 * s.sine(longitudinal * 3.7)

        return (
            lateral * s.cosine(angle) + vertical * s.sine(angle),
            vertical * s.cosine(angle) - lateral * s.sine(angle),
            longitudinal
        )

    if direction == "bottom":
        return x, z, y

    return x, y, z


# ------------------------------------------------------------------------
# Six individual cedar knots
# ------------------------------------------------------------------------

KNOTS = {
    "HarbourTeal0": [
        (-1, -0.625, 0.130, 0.0110, 0.0220, 0.27)
    ],
    "HarbourTeal1": [
        (1, 0.224, 0.394, 0.0125, 0.0260, -0.31)
    ],
    "HarbourTeal2": [
        (-1, 0.671, 0.603, 0.0140, 0.0290, 0.18)
    ],
    "HarbourTeal3": [
        (1, -0.413, 0.852, 0.0095, 0.0190, -0.22)
    ],
    "Thwart": [
        (0, -0.173, -0.805, 0.0095, 0.0180, 0.33),
        (0, 0.248, 0.797, 0.0125, 0.0245, -0.25)
    ]
}


def knot_fields(s, coords, plank, fine):
    u, v, length = coords
    deflection = 0.0
    eye = None
    rim = None
    split = None

    for side, longitudinal, across, width, extent, skew in KNOTS.get(
        s.name, []
    ):
        if side:
            y = longitudinal
            z = mould_numeric(y, across)
            u0 = z - mould_numeric(y, 0.25 * plank + 0.11)
            select = s.mask(s.x * side, 0.015, 0.045)
        else:
            u0 = across
            select = 1.0

        dl = (length - longitudinal) / extent
        du = (u - u0) / width

        warped_u = (
            du + skew * dl
            + 0.12 * s.sine(dl * 3.1 + 0.8)
            + (fine - 0.5) * 0.34
        )

        warped_l = dl + 0.12 * s.sine(du * 2.7 + 0.4)

        radius = s.sqrt(
            warped_u * warped_u
            + warped_l * warped_l * (0.89 + fine * 0.24)
        )

        influence = s.mask(radius, 0.55, 3.85, True) * select

        deflection = (
            deflection
            + (u - u0) * influence * 0.64
            + width * 0.17 * influence * s.sine(dl * 1.6)
        )

        irregular = radius + (fine - 0.5) * 0.31

        local_eye = s.mask(irregular, 0.49, 0.91, True) * select

        local_rim = (
            s.mask(irregular, 0.61, 0.95)
            * s.mask(irregular, 1.04, 1.53, True)
            * select
        )

        local_split = (
            s.mask(abs(warped_u + 0.12 * dl), 0.025, 0.12, True)
            * s.mask(abs(dl), 0.9, 2.8, True)
            * select
        )

        eye = local_eye if eye is None else s.maximum(eye, local_eye)
        rim = local_rim if rim is None else s.maximum(rim, local_rim)

        split = (
            local_split if split is None
            else s.maximum(split, local_split)
        )

    return deflection, eye, rim, split


def grain_fields(s, coords, direction, plank, rich, endgrain, fine):
    u, v, length = coords
    coord = s.vector(u, v, length)

    warp = s.noise(
        s.vmul(coord, (1.1, 1.45, 0.225)),
        4.25, 3.5, 0.64
    )

    drift = (warp - 0.5) * 0.014

    knot_warp, knot, rim, knot_split = knot_fields(
        s, coords, plank, fine
    )

    warped = s.vector(
        u + drift + knot_warp,
        v + drift * 0.52,
        length
    )

    grain = s.noise(
        s.vmul(warped, (1.0, 1.19, 0.043)),
        31.0, 3.3, 0.64, 0.15
    )

    fibers = s.noise(
        s.vmul(warped, (1.0, 1.20, 0.017)),
        158.0 if rich else 83.0,
        2.6, 0.61, 0.075
    )

    fibre_lines = s.mask(fibers, 0.556, 0.639)

    checks_noise = s.noise(
        s.vmul(warped, (1.0, 1.21, 0.009)),
        103.0 if rich else 65.0,
        2.5, 0.65, 0.10
    )

    breaks = s.noise(
        s.vmul(coord, (1.9, 1.5, 0.32)),
        11.5, 2.8, 0.65
    )

    checks = (
        s.mask(checks_noise, 0.650, 0.697)
        * s.mask(breaks, 0.40, 0.56)
    )

    if rich:
        hair = s.noise(
            s.vmul(warped, (1.0, 1.16, 0.010)),
            248.0, 2.0, 0.58
        )

        hairline = s.mask(hair, 0.607, 0.674)
        fibre_lines = s.maximum(fibre_lines, hairline * 0.82)

        long_split = s.noise(
            s.vmul(warped, (1.0, 0.87, 0.006)),
            76.0, 2.0, 0.60
        )

        long_split = (
            s.mask(long_split, 0.696, 0.737)
            * s.mask(warp, 0.37, 0.58)
        )

        checks = s.maximum(checks, long_split * 0.95)

        latewood = s.noise(
            s.vmul(warped, (1.0, 0.88, 0.019)),
            65.0, 2.1, 0.57
        )

        grain = grain * 0.74 + latewood * 0.26

    if knot_split is not None:
        checks = s.maximum(checks, knot_split)

    if endgrain:
        radius = s.sqrt(
            (u + 0.033) * (u + 0.033)
            + (v - 0.023) * (v - 0.023) * 0.71
        )

        growth = 0.5 + 0.5 * s.sine(
            radius * 1290.0 + 8.5 * warp + 2.0 * grain
        )

        grain = grain * 0.76 + growth * 0.24
        fibre_lines = fibre_lines * 0.59 + growth * 0.18
        checks = checks * 0.56

    return warped, grain, fibers, fibre_lines, checks, knot, rim


def longitudinal_split(s, perpendicular, longitudinal,
                       center, start, stop, width, curve, phase, fine):
    span = stop - start
    t = s.sat((longitudinal - start) / span)

    path = (
        center + curve * t
        + 0.00085 * s.sine(longitudinal * 33.0 + phase)
        + 0.00043 * s.sine(longitudinal * 81.0 + phase * 2.1)
        + 0.00115 * (fine - 0.5)
    )

    w = width * (1.0 - 0.78 * t)
    distance = abs(perpendicular - path)

    extent = s.band(
        longitudinal, min(start, stop), max(start, stop), 0.004
    )

    core = s.mask(distance / w, 0.25, 1.18, True) * extent
    edge = s.mask(distance / w, 0.75, 2.15, True) * extent

    return core, edge


def add_end_splits(s, coords, plank, fine, checks):
    u, v, length = coords
    specs = []

    if s.name in ("OarBlade", "OarEdge"):
        specs = [
            (-0.051, 0.006, 0.265, 0.0018, 0.0042, 1.7),
            (-0.017, 0.000, 0.416, 0.0013, -0.0030, 4.2),
            (0.026, 0.014, 0.215, 0.0021, 0.0032, 0.8),
            (0.057, 0.039, 0.333, 0.0014, -0.0045, 2.3),
            (-0.083, 0.078, 0.205, 0.0010, 0.0031, 3.5)
        ]

    elif s.name == "Thwart":
        specs = [
            (-0.952, -0.589, -0.264, 0.0018, 0.0031, 1.7),
            (-0.793, 0.584, 0.354, 0.0015, -0.0020, 2.9),
            (0.774, 0.588, 0.236, 0.0017, -0.0034, 0.3),
            (0.923, -0.588, -0.107, 0.0020, 0.0055, 3.8)
        ]

    elif s.name in ("Rail", "RailWorn"):
        specs = [
            (-0.022, -2.586, -2.187, 0.00145, 0.004, 1.2),
            (0.329, -2.584, -2.353, 0.00165, -0.002, 3.4),
            (0.019, 1.955, 1.667, 0.00135, 0.003, 2.4),
            (0.290, 1.955, 1.519, 0.0015, -0.005, 4.5)
        ]

    elif s.name == "Bilge":
        specs = [
            (-0.072, -1.576, -1.024, 0.0017, 0.005, 1.8),
            (0.151, 0.901, 1.297, 0.0021, -0.004, 3.6),
            (-0.194, -0.331, -0.707, 0.0015, 0.002, 5.1)
        ]

    elif plank is not None and s.name.startswith("HarbourTeal"):
        rng = random.Random(5890 + plank * 103)

        for side in (-1, 1):
            for end in (0, 1):
                h = plank_low(plank) + rng.uniform(0.055, 0.161)
                t = float(end)
                start = hull_y(t, h)

                center = hull_z(t, h) - mould_numeric(
                    start, 0.25 * plank + 0.11
                )

                stop = start + (1.0 if end == 0 else -1.0) * rng.uniform(
                    0.155, 0.548
                )

                split, unused = longitudinal_split(
                    s, u, length, center,
                    start, stop, rng.uniform(0.0011, 0.0020),
                    rng.uniform(-0.004, 0.004),
                    rng.uniform(0.0, TAU), fine
                )

                select = s.mask(s.x * side, 0.003, 0.024)
                checks = s.maximum(checks, split * select)

    for center, start, stop, width, curve, phase in specs:
        split, unused = longitudinal_split(
            s, u, length, center, start, stop,
            width, curve, phase, fine
        )
        checks = s.maximum(checks, split)

    return checks


# ------------------------------------------------------------------------
# Brittle layers of aged harbour teal and old off-white
# ------------------------------------------------------------------------

def add_paint(s, base, height, rough, warped, grain, fine,
              broad, middle, checks, paint, threshold, plank, direction):
    seed = 0.0 if plank is None else 2.893 * (plank + 1)

    paint_coord = s.vadd(
        s.object,
        (seed + 0.93, seed * 0.37, seed * 0.72)
    )

    islands = s.noise(paint_coord, 3.65, 4.2, 0.68, 0.25)

    peeling = s.noise(
        s.vmul(warped, (1.0, 1.18, 0.36)),
        18.4, 3.1, 0.67, 0.21
    )

    flake = s.noise(paint_coord, 111.0, 2.5, 0.63, 0.12)

    scuff = s.noise(
        s.vmul(warped, (1.0, 1.1, 0.10)),
        47.0, 2.8, 0.65
    )

    field = (
        islands * 0.46
        + peeling * 0.265
        + broad * 0.135
        + flake * 0.14
        - checks * 0.13
    )

    if plank is not None:
        low_z = mould_height(s, plank_low(plank))
        low_edge = s.mask(s.z - low_z, 0.005, 0.032, True)
        field = field - low_edge * 0.057

        shaded = s.mask(s.x, -0.38, 0.39)

        if plank == 0:
            field = field + 0.016 + 0.023 * shaded
        elif plank == 1:
            field = field - 0.004 + 0.015 * shaded
        elif plank == 2:
            field = field - 0.014 + 0.008 * shaded
        else:
            rail_distance = mould_height(s, 1.0) - s.z
            shelter = s.mask(rail_distance, 0.061, 0.135, True)
            field = field + 0.060 * shelter + 0.009 * shaded

        if plank < 3:
            land_z = mould_height(s, plank_low(plank + 1))
            shelter = s.mask(land_z - s.z, 0.004, 0.033, True)
            field = field + 0.025 * shelter

        hood = s.mask(s.y, -2.57, -2.34, True)
        field = field - hood * 0.115

    if direction == "rail":
        bow = s.mask(s.y, -2.58, -2.345, True)
        field = field - bow * 0.145

    if direction == "stem":
        head = s.mask(s.z, 0.52, 0.72)
        field = field - head * 0.19

    field = field - s.mask(scuff, 0.65, 0.78) * 0.074
    delta = field - threshold

    cover = s.mask(delta, -0.0028, 0.0034)

    primer_zone = (
        s.mask(delta, -0.0200, -0.0130)
        * s.mask(delta, -0.0065, 0.0005, True)
    )

    primer_survival = s.noise(paint_coord, 12.7, 2.4, 0.62)
    primer = primer_zone * s.mask(primer_survival, 0.39, 0.56)

    outside = (
        s.mask(delta, -0.0140, -0.0085)
        * s.mask(delta, -0.0050, 0.0005, True)
    )

    lip = (
        s.mask(delta, -0.0020, 0.0025)
        * s.mask(delta, 0.0070, 0.0155, True)
    )

    curling = s.noise(paint_coord, 22.0, 3.0, 0.67, 0.28)
    curl = lip * s.mask(curling, 0.555, 0.667)

    offset = s.vadd(paint_coord, (0.0, 0.0, 0.0019))
    shifted_flake = s.noise(offset, 111.0, 2.5, 0.63, 0.12)
    shifted = delta + (shifted_flake - flake) * 0.14

    lower_shadow = (
        s.mask(shifted, 0.0005, 0.009)
        * (1.0 - cover)
        * s.mask(delta, -0.026, -0.009)
    )

    shadow = s.maximum(outside * 0.67, lower_shadow)
    shadow = shadow * (0.72 + curling * 0.38)

    u, v, length = s.split(warped)

    plate_coord = s.vector(
        u * 14.0 + (middle - 0.5) * 0.32,
        length * 31.0 + (fine - 0.5) * 0.09,
        v * 3.0
    )

    plates = s.voronoi(plate_coord, 1.0, "3D", True)
    edge_distance = Value(s, plates.outputs["Distance"])

    plate_break = (
        s.mask(edge_distance, 0.006, 0.032, True)
        * s.mask(curling, 0.35, 0.54)
        * cover
    )

    plate_lip = (
        s.mask(edge_distance, 0.018, 0.033)
        * s.mask(edge_distance, 0.036, 0.061, True)
        * s.mask(middle, 0.39, 0.58)
        * cover
    )

    patch_cell = s.voronoi(
        s.vadd(paint_coord, (2.43, 3.71, 0.49)),
        4.3
    )

    patch_id, unused, unused2 = s.split_color(
        patch_cell.outputs["Color"]
    )

    variation = (
        middle * 0.32
        + broad * 0.35
        + grain * 0.20
        + patch_id * 0.13
    )

    if paint == "teal":
        paint_color = s.ramp(
            variation,
            [
                (0.10, "#304e4d"),
                (0.30, "#345f60"),
                (0.43, "#396f72"),
                (0.54, "#44797a"),
                (0.65, "#598481"),
                (0.78, "#78948d"),
                (0.94, "#9aa79b")
            ]
        )

        old_coat = s.mask(
            s.noise(paint_coord, 4.9, 2.4, 0.61),
            0.58, 0.70
        )

        paint_color = s.mix(
            paint_color, "#387e84", old_coat * 0.37
        )

        chalk = (
            s.mask(broad, 0.43, 0.70)
            * s.mask(fine, 0.31, 0.68)
        )

        if plank is not None:
            chalk = chalk * (0.80 + 0.105 * plank)

        paint_color = s.mix(
            paint_color, "#a3ab9e", chalk * 0.38
        )

        primer_color = "#c2bfaa"
        lip_color = "#a6b1a1"
        crack_color = "#343f37"

    else:
        paint_color = s.ramp(
            variation,
            [
                (0.12, "#807f70"),
                (0.32, "#a4a18e"),
                (0.50, "#c1bfa9"),
                (0.68, "#d1cfb9"),
                (0.87, "#dfdac3")
            ]
        )

        primer_color = "#b5af98"
        lip_color = "#d8d5be"
        crack_color = "#665f4e"

    base = s.mix(base, primer_color, primer * 0.82)
    base = s.mix(base, paint_color, cover)
    base = s.mix(base, "#25271f", shadow * 0.56)
    base = s.mix(base, lip_color, lip * 0.40)
    base = s.mix(base, "#d0cdb6", curl * 0.44)
    base = s.mix(base, crack_color, plate_break * 0.73)
    base = s.mix(base, lip_color, plate_lip * 0.24)

    height = (
        height * (1.0 - cover * 0.34)
        + cover * 0.35
        + primer * 0.095
        + lip * 0.17
        + curl * 0.40
        - shadow * 0.18
        - plate_break * 0.23
        + plate_lip * 0.065
    )

    rough = (
        rough - cover * 0.064
        + curl * 0.055
        + plate_break * 0.047
        + lip * 0.014
    )

    return base, height, rough


# ------------------------------------------------------------------------
# Individual corrosion trails and nail-started checks
# ------------------------------------------------------------------------

def add_fastener_weather(s, base, height, rough, plank, fine, grain):
    stain = None
    dark_dot = None
    hole = None
    hole_rim = None
    splits = None
    split_edges = None

    across_side = s.mask(s.x, -0.015, 0.015)

    drift_noise = s.noise(
        s.vmul(s.object, (6.0, 10.0, 1.4)),
        8.7, 2.8, 0.66
    )

    lower_edge = mould_height(s, plank_low(plank))
    grain_ref = 0.25 * plank + 0.11
    across = s.z - mould_height(s, grain_ref)

    for record in nail_records:
        if record["plank"] != plank:
            continue

        x0, y0, z0 = record["p"]
        side = record["side"]
        side_mask = across_side if side == 1 else 1.0 - across_side
        radius = record["radius"]
        state = record["state"]

        dy = s.y - y0
        down = z0 - s.z

        distance = s.sqrt(dy * dy + down * down * 1.16)
        irregular = distance + (fine - 0.5) * 0.0019

        dot = s.mask(
            irregular, radius * 0.66, radius * 1.42, True
        ) * side_mask

        if state == "missing":
            pit = s.mask(
                irregular, radius * 0.50, radius * 0.99, True
            ) * side_mask

            rim = (
                s.mask(irregular, radius * 0.73, radius * 1.02)
                * s.mask(irregular, radius * 1.05, radius * 1.55, True)
                * side_mask
            )

            hole = pit if hole is None else s.maximum(hole, pit)

            hole_rim = (
                rim if hole_rim is None
                else s.maximum(hole_rim, rim)
            )

            dot = dot * 0.64

        dark_dot = (
            dot if dark_dot is None
            else s.maximum(dark_dot, dot)
        )

        if record["split"]:
            center = z0 - mould_numeric(y0, grain_ref)
            stop = y0 + record["split_sign"] * record["split_length"]

            split, edge = longitudinal_split(
                s, across, s.y, center,
                y0, stop, record["split_width"],
                record["drift"] * 0.41,
                record["phase"], fine
            )

            split = split * side_mask
            edge = edge * side_mask

            splits = split if splits is None else s.maximum(splits, split)

            split_edges = (
                edge if split_edges is None
                else s.maximum(split_edges, edge)
            )

        strength = record["strength"]
        phase = record["phase"]

        if state == "run":
            available = s.maximum(0.012, z0 - lower_edge)
            progress = s.sat(down / available)
            fade = 1.0 - progress * 0.23
        else:
            scale = {
                "missing": 0.31,
                "dark": 0.27,
                "short": 0.64
            }[state]

            run_length = record["length"] * scale
            progress = s.sat(down / run_length)
            fade = s.mask(
                down, run_length * 0.36, run_length, True
            )

            if state == "dark":
                strength *= 0.52
            elif state == "missing":
                strength *= 0.64

        path = (
            record["drift"] * progress
            + (drift_noise - 0.5) * 0.0038
            + s.sine(down * 74.0 + phase) * 0.00085
        )

        width = record["width"] * (1.0 - progress * 0.49)
        run_distance = abs(dy - path)

        thin = s.mask(run_distance / width, 0.16, 1.16, True)
        bleed = s.mask(run_distance / width, 0.36, 2.65, True)

        vertical = (
            s.mask(down, -0.003, 0.006)
            * s.mask(s.z - lower_edge, -0.002, 0.003)
            * fade
        )

        local = (
            s.maximum(thin, bleed * 0.43)
            * vertical * side_mask * strength
        )

        surround = (
            s.mask(irregular, radius * 0.74, radius * 1.88, True)
            * side_mask * strength * 0.43
        )

        local = s.maximum(local, surround)
        stain = local if stain is None else s.maximum(stain, local)

    if splits is not None:
        base = s.mix(base, "#504c40", split_edges * 0.41)
        base = s.mix(base, "#181a16", splits * 0.95)
        height = height - splits * 0.94 - split_edges * 0.14
        rough = rough + splits * 0.07

    if stain is not None:
        tone = s.ramp(
            grain * 0.61 + fine * 0.39,
            [
                (0.18, "#181813"),
                (0.36, "#261f18"),
                (0.51, "#3b2c20"),
                (0.67, "#543923"),
                (0.83, "#694a30")
            ]
        )

        mottled = s.sat(stain * (0.79 + fine * 0.61))

        base = s.mix(base, tone, mottled * 0.95)
        rough = rough + mottled * 0.038
        height = height - mottled * 0.047

    if dark_dot is not None:
        base = s.mix(base, "#22201a", dark_dot * 0.69)
        height = height - dark_dot * 0.085

    if hole is not None:
        base = s.mix(base, "#615747", hole_rim * 0.71)
        base = s.mix(base, "#10120e", hole * 0.99)
        height = height + hole_rim * 0.16 - hole * 1.22
        rough = s.maximum(rough, hole * 0.91)

    return base, height, rough


def add_lap_weather(s, base, height, rough, plank, fine, grain, inner):
    low_z = mould_height(s, plank_low(plank))
    from_low = s.z - low_z

    if inner:
        high_z = mould_height(s, plank_high(plank))
        gap = high_z - s.z

        seam = s.mask(gap, 0.002, 0.019, True)
        base = s.mix(base, "#302c21", seam * 0.62)
        height = height - seam * 0.13

        return base, height, rough

    if plank < 3:
        land_z = mould_height(s, plank_low(plank + 1))
        gap = land_z - s.z + (fine - 0.5) * 0.0055

        core = s.mask(gap, 0.0025, 0.016, True)
        falloff = s.mask(gap, 0.009, 0.040, True)
        stain = s.maximum(core * 0.74, falloff * 0.46)

        shaded = s.mix(base, "#4b493a", 0.77, "MULTIPLY")
        base = s.mix(base, shaded, stain)
        base = s.mix(base, "#303026", core * 0.29)

        height = height - core * 0.10
        rough = rough + falloff * 0.045

    else:
        rail_z = mould_height(s, 1.0)
        gap = rail_z - s.z
        shadow = s.mask(gap, 0.061, 0.089, True)
        base = s.mix(base, "#393d32", shadow * 0.31)

    wear = s.mask(from_low, 0.006, 0.022, True)
    wear = wear * (0.30 + grain * 0.55)
    base = s.mix(base, "#aaa697", wear * 0.30)

    return base, height, rough


# ------------------------------------------------------------------------
# Green-grey algae film, moss cushions and lichen
# ------------------------------------------------------------------------

def add_growth(s, base, height, rough, moss, damp,
               grain, fine, middle, plank=None, inner=False):
    obj = s.object
    name = s.name

    if moss > 0.0:
        shaded = s.mask(s.x, -0.35, 0.44)
        low = s.mask(s.z, -0.08, 0.48, True)
        exposure = 0.20 + shaded * 0.60 + low * 0.39

        growth = s.noise(obj, 6.4, 4.0, 0.71, 0.44)
        islands = growth * 0.65 + middle * 0.35

        corner = 0.0

        if plank is not None:
            if inner:
                gap = mould_height(s, plank_high(plank)) - s.z
                seam = s.mask(gap, 0.003, 0.043, True)
                frame = s.mask(s.nearest_frame(), 0.024, 0.084, True)
                corner = s.maximum(seam, frame * 0.88)
            else:
                if plank < 3:
                    gap = mould_height(s, plank_low(plank + 1)) - s.z
                else:
                    gap = mould_height(s, 1.0) - s.z - 0.058

                corner = s.mask(gap, 0.003, 0.038, True)

        elif name in ("Frame", "FrameDark", "FrameEnd"):
            top = s.mask(s.z, 0.29, 0.49)
            foot = s.mask(s.z, -0.095, 0.075, True)
            corner = s.maximum(top, foot)

        elif name in ("Bilge", "FloorTimber", "RottenEdge", "Seam"):
            frame = s.mask(s.nearest_frame(), 0.029, 0.107, True)
            corner = s.maximum(frame, low * 0.64)

        elif name in ("Thwart", "ThwartEdge"):
            corner = s.mask(abs(s.x), 0.33, 0.56)

        elif name in ("Rail", "RailWorn", "Pad", "PadWear"):
            corner = s.mask(
                s.z - mould_height(s, 1.0),
                -0.031, 0.027, True
            )

        elif name == "Riser":
            corner = s.mask(s.nearest_frame(), 0.023, 0.092, True)

        else:
            corner = low * 0.35

        film = s.mask(
            islands + exposure * 0.105 + corner * 0.056,
            0.517, 0.647
        )

        film = s.sat(film * moss)

        film_color = s.ramp(
            fine * 0.56 + grain * 0.44,
            [
                (0.16, "#303a2b"),
                (0.36, "#46513a"),
                (0.54, "#626e50"),
                (0.72, "#7c8462"),
                (0.88, "#999c7b")
            ]
        )

        base = s.mix(base, film_color, film * 0.53)
        height = height + film * fine * 0.065

        if moss >= 0.38:
            cushions = s.noise(obj, 29.0, 3.2, 0.72, 0.31)
            flecks = s.noise(obj, 142.0, 2.5, 0.68, 0.28)

            cushion_field = (
                cushions * 0.53
                + growth * 0.22
                + flecks * 0.15
                + middle * 0.10
                + corner * 0.081
                + exposure * 0.027
            )

            threshold = 0.646 - min(moss, 1.0) * 0.040

            cushion = (
                s.mask(cushion_field, threshold, threshold + 0.024)
                * s.mask(islands + corner * 0.10, 0.435, 0.558)
                * min(moss, 1.0)
            )

            fringe = (
                s.mask(cushion_field, threshold - 0.017, threshold)
                * s.mask(
                    cushion_field,
                    threshold + 0.004, threshold + 0.025, True
                )
                * s.mask(islands + corner * 0.1, 0.43, 0.56)
                * min(moss, 1.0)
            )

            moss_color = s.ramp(
                grain * 0.23 + flecks * 0.59 + fine * 0.18,
                [
                    (0.14, "#1e2817"),
                    (0.32, "#354221"),
                    (0.52, "#52612f"),
                    (0.70, "#788348"),
                    (0.86, "#999e64")
                ]
            )

            base = s.mix(base, "#344027", fringe * 0.58)
            base = s.mix(base, moss_color, cushion * 0.96)

            height = (
                height
                + cushion * (0.22 + flecks * 0.57)
                + fringe * 0.075
            )

            rough = rough + cushion * 0.082

        if name in (
            "Rail", "RailWorn", "Thwart", "ThwartEdge",
            "Pad", "PadWear", "Hook", "Frame"
        ):
            if name in ("Rail", "RailWorn", "Pad", "PadWear"):
                u, v, length = wood_coordinates(s, "rail")

                lichen_coord = s.vector(
                    u * 19.0 + (fine - 0.5) * 0.052,
                    length * 19.0 + (middle - 0.5) * 0.085,
                    v * 13.0
                )

                dimensions = "3D"

            elif name in ("Thwart", "ThwartEdge", "Hook"):
                lichen_coord = s.vector(
                    s.x * 19.0 + (fine - 0.5) * 0.067,
                    s.y * 19.0 + (middle - 0.5) * 0.074,
                    0.0
                )

                dimensions = "2D"

            else:
                lichen_coord = s.vmul(obj, (19.0, 19.0, 19.0))
                dimensions = "3D"

            colony = s.voronoi(lichen_coord, 1.0, dimensions)
            dist = Value(s, colony.outputs["Distance"])

            red, green, blue = s.split_color(colony.outputs["Color"])

            radius = 0.054 + green * 0.184

            relative = (
                dist / radius
                + (fine - 0.5) * 0.35
                + (middle - 0.5) * 0.18
            )

            presence = (
                s.mask(red, 0.55, 0.64)
                * s.mask(growth + corner * 0.095, 0.395, 0.544)
            )

            lichen = s.mask(relative, 0.83, 1.07, True) * presence

            rim = (
                s.mask(relative, 0.61, 0.82)
                * s.mask(relative, 0.92, 1.09, True)
            )

            lichen_color = s.mix("#858c6c", "#b0b497", blue)
            lichen_color = s.mix(
                lichen_color, "#c0c1a5", rim * 0.71
            )

            base = s.mix(base, lichen_color, lichen * 0.86)
            height = height + lichen * (0.14 + rim * 0.11)
            rough = rough + lichen * 0.046

    if damp > 0.0:
        damp_noise = s.noise(obj, 3.9, 4.1, 0.73, 0.2)
        wet = s.mask(damp_noise, 0.32, 0.66) * damp
        darkened = s.mix(base, "#645b44", 0.53, "MULTIPLY")
        base = s.mix(base, darkened, wet)
        rough = rough - wet * 0.225

    return base, height, rough


# ------------------------------------------------------------------------
# Dark, decayed ground-contact edge
# ------------------------------------------------------------------------

def add_rot(s, base, height, rough, fine, middle, grain, plank=None):
    bottom = mould_height(s, 0.0)
    above = s.z - bottom

    soil_noise = s.noise(s.object, 17.2, 4.0, 0.73, 0.47)
    pits = s.noise(s.object, 118.0, 3.1, 0.69, 0.34)

    fibres = s.noise(
        s.vmul(s.object, (1.0, 0.087, 1.23)),
        143.0, 3.3, 0.68, 0.19
    )

    wet_limit = (
        0.018
        + (soil_noise - 0.5) * 0.044
        + (middle - 0.5) * 0.028
    )

    if plank == 0:
        wet = s.mask(above - wet_limit, -0.013, 0.047, True)
    else:
        wet = s.mask(above - wet_limit, -0.011, 0.032, True)
        wet = s.maximum(wet, 0.47)

    decay = (
        s.mask(
            soil_noise * 0.45 + fibres * 0.36 + pits * 0.19,
            0.506, 0.631
        )
        * wet
    )

    cavities = (
        s.mask(fibres * 0.58 + pits * 0.42, 0.581, 0.665)
        * wet
    )

    wet_wood = s.ramp(
        grain * 0.38 + soil_noise * 0.33 + fine * 0.29,
        [
            (0.12, "#151813"),
            (0.32, "#22271d"),
            (0.49, "#38392a"),
            (0.67, "#51503a"),
            (0.85, "#6c654c")
        ]
    )

    base = s.mix(base, wet_wood, wet * 0.85)
    base = s.mix(base, "#24261a", decay * 0.54)
    base = s.mix(base, "#131710", cavities * 0.81)

    height = (
        height
        - decay * 0.31
        - cavities * 0.58
        + wet * fibres * 0.15
    )

    rough = rough * (1.0 - wet * 0.56) + wet * (
        0.23 + fine * 0.065
    )

    return base, height, rough


# ------------------------------------------------------------------------
# Bilge debris, rotted leaves, sand, silt and pine needles
# ------------------------------------------------------------------------

def bilge_leaf(s, x0, y0, angle, length, width,
               kind, phase, fine, decay):
    dx = s.x - x0
    dy = s.y - y0

    along = (dx * cos(angle) + dy * sin(angle)) / (length * 0.5)
    across = (-dx * sin(angle) + dy * cos(angle)) / (width * 0.5)

    center_line = (
        0.105 * s.sine(along * 2.75 + phase)
        + 0.065 * along * along
    )

    distance = abs(across - center_line)
    extent = s.maximum(0.0, 1.0 - abs(along))

    if kind == 0:
        profile = extent ** 0.57

        profile = profile * (
            0.91
            + 0.15 * s.sine(along * 12.0 + phase)
            + 0.095 * s.sine(along * 23.0)
        )

    elif kind == 1:
        profile = s.maximum(0.0, 1.0 - along * along) ** 0.78

        profile = profile * (
            0.95 - along * 0.18
            + 0.09 * s.sine(along * 18.0 + phase)
        )

    else:
        profile = extent ** 0.83

        profile = profile * (
            0.87 + 0.17 * s.sine(along * 9.2 + phase)
        )

    edge_field = (
        profile - distance
        + (fine - 0.5) * 0.22
        + (decay - 0.5) * 0.37
    )

    body = (
        s.mask(edge_field, -0.075, 0.058)
        * s.mask(abs(along), 0.96, 1.024, True)
    )

    rot = s.mask(decay + 0.11 * fine, 0.315, 0.425)
    body = body * rot

    midrib = (
        s.mask(distance, 0.018, 0.090, True)
        * s.mask(abs(along), 0.70, 1.0, True)
        * body
    )

    edge = s.mask(edge_field, 0.035, 0.21, True) * body

    stem = (
        s.mask(abs(across - 0.035), 0.014, 0.069, True)
        * s.band(along, -1.32, -0.71, 0.035)
    )

    return s.maximum(body, stem), midrib, edge


def add_bilge(s, base, height, rough, broad, middle, fine):
    floor_coord = s.vector(s.x, s.y, 0.0)

    nearest = s.nearest_frame()
    frame_edge = s.mask(nearest, 0.031, 0.125, True)

    t = s.sat((s.y + 2.194) / 3.860)

    w = (
        0.004
        + 0.324 * s.sine(2.976 * t)
        * (1.0 - 0.165 * (1.0 - t) ** 3.0)
    )

    chine_edge = s.mask(w - abs(s.x), 0.014, 0.096, True)
    corner = s.maximum(frame_edge, chine_edge)

    soil = s.noise(floor_coord, 9.0, 4.4, 0.72, 0.35)
    rot_noise = s.noise(floor_coord, 72.0, 3.1, 0.70, 0.28)
    sand_grain = s.noise(floor_coord, 236.0, 2.1, 0.63, 0.12)

    dirt = s.sat(
        s.mask(soil, 0.34, 0.64) * 0.68
        + corner * (0.25 + 0.47 * middle)
    )

    dirt_color = s.ramp(
        fine,
        [
            (0.12, "#1e1d14"),
            (0.37, "#302b1c"),
            (0.55, "#493d29"),
            (0.80, "#665539")
        ]
    )

    base = s.mix(base, dirt_color, dirt * 0.81)
    height = height + dirt * 0.12

    sand = (
        s.mask(sand_grain, 0.557, 0.706)
        * s.mask(soil + corner * 0.26, 0.42, 0.74)
    )

    sand_color = s.ramp(
        rot_noise,
        [
            (0.20, "#594b34"),
            (0.49, "#857254"),
            (0.76, "#ada082")
        ]
    )

    base = s.mix(base, sand_color, sand * 0.71)
    height = height + sand * 0.17

    pool_x = (s.x + 0.038) / 0.218
    pool_y = (s.y + 0.055) / 0.574

    pool_shape = pool_x * pool_x + pool_y * pool_y

    pool_field = (
        pool_shape
        + (broad - 0.5) * 0.79
        + (soil - 0.5) * 0.51
        + (fine - 0.5) * 0.075
    )

    pool = s.mask(pool_field, 0.75, 0.85, True)

    tide_line = (
        s.mask(pool_field, 0.77, 0.83)
        * s.mask(pool_field, 0.87, 0.98, True)
    )

    wet_silt = s.ramp(
        soil,
        [
            (0.20, "#24251c"),
            (0.48, "#363528"),
            (0.75, "#4c4834")
        ]
    )

    base = s.mix(base, wet_silt, pool * 0.59)

    base = s.mix(
        base, "#756348",
        tide_line * (0.33 + fine * 0.42)
    )

    height = (
        height * (1.0 - pool * 0.54)
        + tide_line * 0.072
    )

    rough = s.maximum(0.63, rough)
    rough = rough * (1.0 - pool) + pool * (0.48 + fine * 0.085)

    leaves = [
        (-0.167, -1.498, 0.51, 0.078, 0.037, 0, 1.35, "#57412a"),
        (-0.130, -1.456, 2.13, 0.051, 0.025, 2, 3.10, "#6b5030"),
        (0.221, -0.924, 2.63, 0.092, 0.047, 1, 0.65, "#503520"),
        (0.252, -0.789, 1.92, 0.058, 0.029, 0, 4.63, "#6b5831"),
        (-0.279, -0.368, 0.18, 0.071, 0.038, 0, 2.17, "#584426"),
        (-0.238, -0.350, 2.31, 0.048, 0.021, 2, 5.28, "#44311d"),
        (0.123, -0.221, 0.86, 0.083, 0.042, 1, 3.77, "#66472b"),
        (0.249, 0.235, 2.94, 0.071, 0.034, 0, 1.23, "#514027"),
        (0.204, 0.248, 0.35, 0.047, 0.021, 2, 2.46, "#745736"),
        (-0.222, 0.380, 1.07, 0.087, 0.039, 1, 5.10, "#49351d"),
        (-0.154, 0.786, 2.62, 0.074, 0.030, 2, 3.83, "#68502d"),
        (-0.110, 0.796, 0.72, 0.055, 0.030, 0, 0.54, "#4c3924"),
        (0.131, 1.404, 1.83, 0.061, 0.033, 1, 4.12, "#55472a")
    ]

    for x0, y0, angle, length, width, kind, phase, tint in leaves:
        body, vein, edge = bilge_leaf(
            s, x0, y0, angle, length, width,
            kind, phase, fine, rot_noise
        )

        leaf_color = s.mix(tint, "#30291a", rot_noise * 0.56)
        leaf_color = s.mix(leaf_color, "#241f15", edge * 0.72)
        leaf_color = s.mix(leaf_color, "#89704a", vein * 0.53)

        base = s.mix(base, leaf_color, body * 0.96)

        height = (
            height
            + body * 0.155
            + vein * 0.065
            - edge * 0.055
        )

        rough = s.maximum(rough, body * 0.73)

    for layer in range(2):
        scale = 11.2 + layer * 2.8

        px = s.x * scale + 2.91 * layer
        py = s.y * scale + 5.74 * layer

        cell_coord = s.vector(px, py, 0.0)
        cell = s.voronoi(cell_coord, 1.0, "2D")

        cx, cy, unused = s.split(cell.outputs["Position"])
        cr, cg, cb = s.split_color(cell.outputs["Color"])

        dx = px - cx
        dy = py - cy

        a = cr * PI
        ca = s.cosine(a)
        sa = s.sine(a)

        u = dx * ca + dy * sa
        v = -dx * sa + dy * ca

        v = v - u * u * (cb - 0.5) * 0.39

        needle_length = 0.16 + cg * 0.22
        width = 0.0065 + cb * 0.007

        needle = (
            s.mask(abs(v) / width, 0.28, 1.30, True)
            * s.mask(abs(u) / needle_length, 0.75, 1.0, True)
            * s.mask(cb + corner * 0.29, 0.69, 0.76)
        )

        needle_color = s.ramp(
            cg,
            [
                (0.08, "#322b19"),
                (0.37, "#544525"),
                (0.66, "#72603a"),
                (0.91, "#87754c")
            ]
        )

        base = s.mix(base, needle_color, needle * 0.91)
        height = height + needle * 0.15
        rough = s.maximum(rough, needle * 0.75)

    rough = s.maximum(0.475, s.minimum(rough, 0.92))

    return base, height, rough


# ------------------------------------------------------------------------
# Weathered stem head
# ------------------------------------------------------------------------

def add_stem_head(s, base, height, rough, fine, middle):
    x = s.x + 0.012
    y = s.y + 2.658

    radius = s.sqrt(x * x + y * y * 0.72)

    rings = 0.5 + 0.5 * s.sine(
        radius * 1135.0
        + middle * 5.7
        + fine * 1.4
    )

    base = s.mix(base, "#625f50", rings * 0.19)
    height = height + rings * 0.105

    for angle, start, stop, width, drift in (
        (0.28, 0.008, 0.086, 0.0019, 0.0030),
        (2.19, 0.021, 0.083, 0.0012, -0.0015),
        (-1.43, 0.012, 0.096, 0.0020, 0.0035),
        (-2.66, 0.028, 0.074, 0.00135, -0.0021),
        (1.22, 0.036, 0.082, 0.0010, 0.0014)
    ):
        along = x * cos(angle) + y * sin(angle)
        across = -x * sin(angle) + y * cos(angle)

        t = s.sat((along - start) / (stop - start))

        distance = abs(
            across - drift * t
            - (fine - 0.5) * 0.0013
            - 0.00065 * s.sine(along * 126.0 + angle)
        )

        crack = (
            s.mask(
                distance / (width * (0.25 + 0.75 * t)),
                0.19, 1.21, True
            )
            * s.band(along, start, stop, 0.003)
        )

        base = s.mix(base, "#22231c", crack * 0.92)
        height = height - crack * 0.88

    return base, height, 0.76 + fine * 0.12


# ------------------------------------------------------------------------
# Cedar palettes and material assembly
# ------------------------------------------------------------------------

PALETTES = {
    "silver": [
        (0.15, "#41413b"),
        (0.33, "#66665d"),
        (0.49, "#8e8e82"),
        (0.64, "#aaa99b"),
        (0.80, "#bfbcae"),
        (0.94, "#cdc7b6")
    ],
    "inside": [
        (0.15, "#34352c"),
        (0.34, "#58584d"),
        (0.50, "#7e7e70"),
        (0.67, "#9f9c8c"),
        (0.84, "#b8b3a1")
    ],
    "dark": [
        (0.16, "#211f19"),
        (0.38, "#403d31"),
        (0.54, "#625d4b"),
        (0.73, "#827c64"),
        (0.88, "#9b937c")
    ],
    "seam": [
        (0.15, "#171a14"),
        (0.38, "#26291f"),
        (0.54, "#393a2e"),
        (0.72, "#4a493b"),
        (0.86, "#605b4a")
    ],
    "broken": [
        (0.12, "#504333"),
        (0.30, "#74644e"),
        (0.48, "#97856b"),
        (0.65, "#b0a086"),
        (0.83, "#c3b49b"),
        (0.94, "#cec1aa")
    ],
    "oar": [
        (0.12, "#363832"),
        (0.30, "#55584f"),
        (0.46, "#797b70"),
        (0.59, "#96988b"),
        (0.73, "#acada0"),
        (0.91, "#c1c0b1")
    ],
    "oarbreak": [
        (0.12, "#2c2f2a"),
        (0.29, "#484b42"),
        (0.49, "#717368"),
        (0.68, "#939487"),
        (0.87, "#aaa99a")
    ],
    "end": [
        (0.12, "#44443a"),
        (0.32, "#626256"),
        (0.51, "#858478"),
        (0.70, "#9f9d8e"),
        (0.88, "#b3ae9e")
    ],
    "wet": [
        (0.16, "#221f16"),
        (0.36, "#383529"),
        (0.52, "#56513d"),
        (0.69, "#726b52"),
        (0.84, "#8b8063")
    ]
}


def make_wood_material(name, direction="long", paint=None,
                       wood="silver", moss=0.0, damp=0.0,
                       plank=None, inner=False, debris=False,
                       endgrain=False, paint_threshold=0.535,
                       rich=False):
    s = Surface(name)
    obj = s.object

    coords = wood_coordinates(s, direction, plank)

    broad = s.noise(obj, 1.92, 3.4, 0.67, 0.21)
    middle = s.noise(obj, 9.3, 3.5, 0.66, 0.19)
    fine = s.noise(obj, 93.0, 2.5, 0.63, 0.11)

    warped, grain, fibers, lines, checks, knot, rim = grain_fields(
        s, coords, direction, plank, rich, endgrain, fine
    )

    if rich:
        checks = add_end_splits(s, coords, plank, fine, checks)

    wood_field = grain * 0.48 + fibers * 0.30 + broad * 0.22

    if plank is not None:
        wood_field = wood_field + (
            -0.018, 0.016, -0.011, 0.022
        )[plank]

    if rich:
        wood_field = (wood_field - 0.5) * 1.27 + 0.5

    base = s.ramp(wood_field, PALETTES[wood])

    if wood in ("oar", "oarbreak"):
        line_color = "#393a32"
    elif wood == "broken":
        line_color = "#625340"
    else:
        line_color = "#423f33"

    line_strength = 0.46 if rich else 0.24

    if direction == "oar":
        line_strength = 0.55

    base = s.mix(base, line_color, lines * line_strength)

    check_color = "#20231d" if direction == "oar" else "#191b17"

    if wood == "broken":
        check_color = "#473b2e"

    base = s.mix(base, check_color, checks * 0.94)

    pale = (
        s.mask(fibers, 0.622, 0.771)
        * s.mask(broad, 0.30, 0.67)
    )

    if name not in ("BowEnd", "StemHead", "RailEnd"):
        base = s.mix(base, "#c5c3b3", pale * 0.16)

    height = (
        fibers * 0.34
        + grain * 0.31
        + fine * 0.11
        - lines * (0.29 if rich else 0.13)
        - checks * (0.94 if rich else 0.48)
    )

    rough = 0.69 + middle * 0.18

    if knot is not None:
        knot_color = s.ramp(
            fine,
            [
                (0.15, "#24251e"),
                (0.40, "#37372b"),
                (0.62, "#4e4b3b"),
                (0.83, "#665e4c")
            ]
        )

        base = s.mix(base, "#635d4c", rim * 0.33)
        base = s.mix(base, knot_color, knot * 0.92)
        height = height - knot * 0.25 - rim * 0.08
        rough = rough + knot * 0.035

    if paint:
        base, height, rough = add_paint(
            s, base, height, rough,
            warped, grain, fine, broad, middle,
            checks, paint, paint_threshold, plank, direction
        )

    if name not in (
        "BowEnd", "StemHead", "RailEnd", "OarBreak", "Bilge",
        "Underbody", "Seam", "LapShadow", "ButtShadow",
        "RottenEdge", "RottenEnd", "Fracture"
    ):
        salt_noise = s.noise(obj, 173.0, 2.0, 0.64)

        salt = (
            s.mask(salt_noise, 0.66, 0.77)
            * s.mask(broad * 0.63 + middle * 0.37, 0.48, 0.68)
        )

        base = s.mix(base, "#c5c5b2", salt * 0.22)
        height = height + salt * 0.085

    base, height, rough = add_growth(
        s, base, height, rough,
        moss, damp, grain, fine, middle, plank, inner
    )

    if direction == "oar":
        longitudinal = coords[2]

        contact = s.band(longitudinal, 1.319, 1.478, 0.021)
        base = s.mix(base, "#4a493b", contact * 0.49)
        rough = rough + contact * 0.035

        lower = s.mask(coords[1], -0.013, 0.008, True)
        blade = s.mask(longitudinal, 0.30, 0.79, True)

        weather = lower * blade * s.mask(middle, 0.40, 0.64)

        base = s.mix(base, "#50583e", weather * 0.36)
        height = height + weather * fine * 0.14

    if debris:
        base, height, rough = add_bilge(
            s, base, height, rough,
            broad, middle, fine
        )

    if plank is not None:
        base, height, rough = add_lap_weather(
            s, base, height, rough,
            plank, fine, grain, inner
        )

        if not inner:
            base, height, rough = add_fastener_weather(
                s, base, height, rough,
                plank, fine, grain
            )

    if name in ("RottenEdge", "RottenEnd", "GarboardWear") or (
        plank == 0 and not inner
    ):
        base, height, rough = add_rot(
            s, base, height, rough, fine, middle, grain, plank
        )

    if direction == "transom":
        seam = None

        for z in (0.065, 0.258, 0.453):
            line = s.mask(abs(s.z - z), 0.0008, 0.0038, True)
            seam = line if seam is None else s.maximum(seam, line)

        base = s.mix(base, "#302e24", seam * 0.75)
        height = height - seam * 0.40

    if direction == "rail" and name in ("Rail", "RailWorn"):
        rail_height = s.z - mould_height(s, 1.0)

        joint = s.mask(
            abs(rail_height + 0.011), 0.0007, 0.0023, True
        )

        base = s.mix(base, "#555547", joint * 0.36)
        height = height - joint * 0.15

        butt = s.mask(s.y, -2.582, -2.559, True)
        base = s.mix(base, "#514d40", butt * 0.36)
        height = height - butt * 0.095

    if name in ("BowEnd", "RailEnd"):
        rough = 0.76 + fine * 0.12
        height = height * 0.73

    if name == "StemHead":
        base, height, rough = add_stem_head(
            s, base, height, rough, fine, middle
        )

    if name in ("Fracture", "SplinterSkin"):
        torn = s.noise(
            s.vmul(warped, (1.0, 1.36, 0.012)),
            218.0, 2.9, 0.67, 0.14
        )

        fibre = s.mask(torn, 0.51, 0.645)
        base = s.mix(base, "#c4b295", fibre * 0.41)
        base = s.mix(base, "#554637", checks * 0.49)
        height = height + fibre * 0.34 - checks * 0.23

    if name == "HarbourTeal3":
        distance = mould_height(s, 1.0) - s.z

        plain = (
            s.band(s.y, -2.222, -1.774, 0.075)
            * s.band(distance, 0.082, 0.166, 0.014)
        )

        quiet = s.mix(
            "#60817c", "#8e9589", grain * 0.60 + broad * 0.40
        )

        base = s.mix(base, quiet, plain * 0.48)
        height = height * (1.0 - plain * 0.62)

    if name == "TransomPaint":
        plain = (
            s.mask(abs(s.x), 0.114, 0.147, True)
            * s.band(s.z, 0.298, 0.412, 0.022)
        )

        quiet = s.mix(
            "#587b78", "#8a9286", grain * 0.55 + broad * 0.45
        )

        base = s.mix(base, quiet, plain * 0.48)
        height = height * (1.0 - plain * 0.62)

    rough = s.maximum(
        0.46 if debris else 0.38,
        s.minimum(rough, 0.94)
    )

    if name in ("Underbody", "Seam", "ButtShadow"):
        return s.finish(base, rough, height, 0.22, 0.0018)

    if direction == "oar":
        return s.finish(base, rough, height, 0.43, 0.0027)

    if name in ("Fracture", "SplinterSkin", "RottenEdge"):
        return s.finish(base, rough, height, 0.49, 0.0030)

    if rich:
        return s.finish(base, rough, height, 0.45, 0.0028)

    return s.finish(base, rough, height, 0.34, 0.0023)


# ------------------------------------------------------------------------
# Oxidised iron and decayed leather
# ------------------------------------------------------------------------

def make_metal_material(name):
    s = Surface(name)
    obj = s.object

    broad = s.noise(obj, 27.0, 3.9, 0.69)
    fine = s.noise(obj, 194.0, 2.5, 0.65, 0.13)
    pits = s.noise(obj, 327.0, 2.0, 0.67)

    field = broad * 0.65 + fine * 0.35

    dark = name in ("IronDark", "NailDark")
    nail = name in ("Nail", "NailDark")

    threshold = {
        "Iron": 0.47,
        "IronDark": 0.54,
        "Nail": 0.36,
        "NailDark": 0.49
    }[name]

    oxide = s.mask(
        field, threshold - 0.055, threshold + 0.055
    )

    iron = s.ramp(
        fine,
        [
            (0.15, "#101311" if dark else "#1d2220"),
            (0.48, "#202520" if dark else "#333a36"),
            (0.83, "#3b4038" if dark else "#5d635b")
        ]
    )

    rust = s.ramp(
        field,
        [
            (0.15, "#191a15"),
            (0.35, "#29241b"),
            (0.51, "#422e20"),
            (0.67, "#5b3b25"),
            (0.86, "#785033")
        ]
    )

    if dark:
        rust = s.mix(rust, "#24231c", 0.59)

    base = s.mix(iron, rust, oxide)

    rough = (
        (0.56 if nail else 0.43)
        + oxide * 0.25
        + fine * 0.095
    )

    metallic = (
        (0.82 if nail else 0.91)
        * (1.0 - oxide * 0.91)
    )

    height = (
        fine * 0.37
        + pits * 0.31
        + oxide * 0.17
        - s.mask(pits, 0.67, 0.77) * 0.29
    )

    return s.finish(
        base, s.minimum(rough, 0.94),
        height, 0.34, 0.0013, metallic
    )


def make_leather_material(name):
    s = Surface(name)
    obj = s.object

    u, v, length = wood_coordinates(s, "oar")
    coord = s.vector(u, v, length)

    broad = s.noise(obj, 14.0, 3.5, 0.72, 0.21)
    fine = s.noise(obj, 146.0, 2.7, 0.67, 0.14)

    creases = s.noise(
        s.vmul(coord, (0.42, 0.42, 1.65)),
        74.0, 3.1, 0.66, 0.28
    )

    crack = (
        s.mask(creases, 0.626, 0.687)
        * s.mask(broad, 0.31, 0.64)
    )

    field = broad * 0.56 + fine * 0.44

    base = s.ramp(
        field,
        [
            (0.12, "#201e17"),
            (0.35, "#302a20"),
            (0.53, "#483d2f"),
            (0.71, "#655747"),
            (0.89, "#827565")
        ]
    )

    if name == "LeatherEdge":
        base = s.mix(base, "#80725d", 0.40)

    elif name == "LeatherDark":
        base = s.mix(base, "#211f18", 0.68)

    base = s.mix(base, "#1a1b15", crack * 0.88)

    mildew = (
        s.mask(broad, 0.55, 0.69)
        * s.mask(fine, 0.41, 0.65)
    )

    base = s.mix(base, "#62654d", mildew * 0.48)

    height = (
        fine * 0.41
        + broad * 0.15
        - crack * 0.59
        + mildew * 0.15
    )

    rough = 0.73 + fine * 0.15

    return s.finish(base, rough, height, 0.39, 0.0021)


# ------------------------------------------------------------------------
# Material assignments for the shared texture set
# ------------------------------------------------------------------------

specs = {
    "WornLap": dict(
        direction="long", paint="teal", wood="silver",
        moss=0.36, damp=0.15, paint_threshold=0.588, rich=True
    ),
    "GarboardWear": dict(
        direction="long", paint="teal", wood="inside",
        moss=0.69, damp=0.59, paint_threshold=0.586, rich=True
    ),
    "LapShadow": dict(
        direction="long", wood="seam",
        moss=0.30, damp=0.43
    ),
    "InsideEdge": dict(
        direction="long", wood="dark",
        moss=0.58, damp=0.28
    ),
    "Underbody": dict(
        direction="bottom", wood="dark",
        moss=0.77, damp=0.59
    ),
    "RottenEdge": dict(
        direction="bottom", wood="wet",
        moss=0.91, damp=0.86, rich=True
    ),
    "RottenEnd": dict(
        direction="upright", wood="wet",
        moss=0.68, damp=0.77, endgrain=True
    ),
    "Seam": dict(
        direction="bottom", wood="seam",
        moss=0.53, damp=0.60
    ),
    "Bilge": dict(
        direction="bottom", wood="wet",
        moss=1.12, damp=0.91,
        debris=True, rich=True
    ),
    "Rail": dict(
        direction="rail", paint="white", wood="silver",
        moss=0.36, damp=0.10,
        paint_threshold=0.519, rich=True
    ),
    "RailWorn": dict(
        direction="rail", paint="white", wood="silver",
        moss=0.31, damp=0.12,
        paint_threshold=0.564, rich=True
    ),
    "RailShadow": dict(
        direction="rail", wood="dark",
        moss=0.48, damp=0.30
    ),
    "RailJoint": dict(
        direction="rail", wood="inside",
        moss=0.42, damp=0.29
    ),
    "RailEnd": dict(
        direction="rail", wood="end",
        moss=0.17, damp=0.25, endgrain=True, rich=True
    ),
    "ButtShadow": dict(
        direction="rail", wood="seam",
        moss=0.31, damp=0.43
    ),
    "Frame": dict(
        direction="frame", wood="inside",
        moss=0.78, damp=0.34, rich=True
    ),
    "FrameDark": dict(
        direction="frame", wood="dark",
        moss=0.57, damp=0.39
    ),
    "FrameEnd": dict(
        direction="upright", wood="inside",
        moss=0.93, damp=0.42, endgrain=True
    ),
    "FloorTimber": dict(
        direction="cross", wood="dark",
        moss=1.00, damp=0.67
    ),
    "Riser": dict(
        direction="long", wood="inside",
        moss=0.70, damp=0.33
    ),
    "Thwart": dict(
        direction="cross", wood="silver",
        moss=1.08, damp=0.46, rich=True
    ),
    "ThwartEdge": dict(
        direction="cross", wood="inside",
        moss=0.74, damp=0.32, rich=True
    ),
    "SeatUnder": dict(
        direction="cross", wood="dark",
        moss=0.57, damp=0.35
    ),
    "Stem": dict(
        direction="stem", paint="teal", wood="inside",
        moss=0.40, damp=0.25,
        paint_threshold=0.552, rich=True
    ),
    "StemWear": dict(
        direction="stem", wood="silver",
        moss=0.42, damp=0.27, rich=True
    ),
    "StemHead": dict(
        direction="upright", wood="end",
        moss=0.12, damp=0.16, endgrain=True, rich=True
    ),
    "Hook": dict(
        direction="cross", wood="inside",
        moss=0.54, damp=0.28, rich=True
    ),
    "TransomInside": dict(
        direction="transom", wood="inside",
        moss=0.72, damp=0.32, rich=True
    ),
    "TransomPaint": dict(
        direction="transom", paint="teal", wood="silver",
        moss=0.59, damp=0.26,
        paint_threshold=0.533, rich=True
    ),
    "Knee": dict(
        direction="upright", wood="inside",
        moss=0.68, damp=0.29
    ),
    "RopeWear": dict(
        direction="upright", wood="dark",
        moss=0.18, damp=0.46
    ),
    "RopeLip": dict(
        direction="upright", wood="end",
        moss=0.15, damp=0.27, endgrain=True
    ),
    "EndGrain": dict(
        direction="upright", wood="inside",
        moss=0.35, damp=0.23, endgrain=True
    ),
    "BowEnd": dict(
        direction="stem", wood="end",
        moss=0.20, damp=0.19, endgrain=True
    ),
    "Fracture": dict(
        direction="long", wood="broken",
        moss=0.17, damp=0.19, rich=True
    ),
    "SplinterSkin": dict(
        direction="long", wood="broken",
        moss=0.22, damp=0.24, rich=True
    ),
    "Pad": dict(
        direction="rail", paint="white", wood="inside",
        moss=0.32, damp=0.23,
        paint_threshold=0.563, rich=True
    ),
    "PadWear": dict(
        direction="rail", wood="silver",
        moss=0.29, damp=0.21, rich=True
    ),
    "OarBlade": dict(
        direction="oar", wood="oar",
        moss=0.57, damp=0.39, rich=True
    ),
    "OarEdge": dict(
        direction="oar", wood="oar",
        moss=0.49, damp=0.33, rich=True
    ),
    "OarLoom": dict(
        direction="oar", wood="oar",
        moss=0.43, damp=0.27, rich=True
    ),
    "OarBreak": dict(
        direction="oar", wood="oarbreak",
        moss=0.31, damp=0.32,
        rich=True, endgrain=True
    )
}

for plank in range(4):
    specs["HarbourTeal" + str(plank)] = dict(
        direction="long",
        paint="teal",
        wood="silver",
        moss=(0.78, 0.67, 0.60, 0.47)[plank],
        damp=(0.29, 0.21, 0.15, 0.12)[plank],
        plank=plank,
        paint_threshold=(0.541, 0.535, 0.541, 0.536)[plank],
        rich=True
    )

    specs["InsideCedar" + str(plank)] = dict(
        direction="long",
        wood="inside",
        moss=(0.97, 0.84, 0.74, 0.56)[plank],
        damp=(0.48, 0.35, 0.25, 0.17)[plank],
        plank=plank,
        inner=True,
        rich=True
    )


material_names = list(dict.fromkeys(face_material))
materials = {}

for name in material_names:
    if name in ("Iron", "IronDark", "Nail", "NailDark"):
        materials[name] = make_metal_material(name)

    elif name in ("Leather", "LeatherEdge", "LeatherDark"):
        materials[name] = make_leather_material(name)

    else:
        materials[name] = make_wood_material(name, **specs[name])


# ------------------------------------------------------------------------
# Static mesh, face-domain detail and outward normals
# ------------------------------------------------------------------------

mesh = bpy.data.meshes.new("OldDory")
mesh.from_pydata(verts, [], faces)
mesh.update(calc_edges=True)

obj = bpy.data.objects.new("OldDory", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)

for name in material_names:
    mesh.materials.append(materials[name])

material_index = {
    name: i for i, name in enumerate(material_names)
}

detail_attribute = mesh.attributes.new(
    name="detail",
    type="FLOAT",
    domain="FACE"
)

for i, poly in enumerate(mesh.polygons):
    poly.material_index = material_index[face_material[i]]
    poly.use_smooth = face_smooth[i]
    detail_attribute.data[i].value = face_detail[i]


bm = bmesh.new()

try:
    bm.from_mesh(mesh)

    bm.faces.ensure_lookup_table()
    bm.faces.index_update()
    bm.edges.ensure_lookup_table()

    for edge in bm.edges:
        if len(edge.link_faces) != 2:
            raise RuntimeError(
                "Unclosed timber, collar or fastening"
            )

    parts = [
        [bm.faces[i] for i in range(first, stop)]
        for first, stop in components
    ]

    for part in parts:
        bmesh.ops.recalc_face_normals(bm, faces=part)

    bm.normal_update()

    for part in parts:
        reference = part[0].verts[0].co.copy()
        volume6 = 0.0

        for f in part:
            vs = [v.co - reference for v in f.verts]
            a = vs[0]

            for j in range(1, len(vs) - 1):
                volume6 += a.dot(vs[j].cross(vs[j + 1]))

        if volume6 < 0.0:
            bmesh.ops.reverse_faces(bm, faces=part)

    bm.normal_update()

    for edge in bm.edges:
        if len(edge.link_faces) == 2:
            f0, f1 = edge.link_faces
            angle = edge.calc_face_angle(0.0)

            edge.smooth = (
                f0.smooth
                and f1.smooth
                and angle < math.radians(43.0)
            )
        else:
            edge.smooth = False

    bm.to_mesh(mesh)

finally:
    bm.free()


mesh.update(calc_edges=True)

detail = mesh.attributes.get("detail")

if (
    detail is None
    or detail.domain != "FACE"
    or detail.data_type != "FLOAT"
):
    raise RuntimeError("Missing face detail attribute")

mesh.calc_loop_triangles()
actual_triangles = len(mesh.loop_triangles)

if actual_triangles > TRI_LIMIT:
    raise RuntimeError("OldDory triangle budget exceeded")

obj["triangle_count"] = actual_triangles
obj["texture_resolution"] = 2048
obj["texture_sets"] = 1
obj["bow_direction"] = "-Y"
obj["construction"] = "Cedar lapstrake dory"

bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# From where she is looked at: low corner, high corner, how closely
EYES = [((-6.85, -3.5, 0.6), (-1.25, 3.5, 2.2), 1), ((-0.85, -8.5, 0.6), (0.85, -2.9, 2.2), 1), ((1.25, -3.5, 0.6), (6.85, 3.5, 2.2), 1), ((-0.85, 2.9, 0.6), (0.85, 8.5, 2.2), 1), ((-0.6, -2, 1.3), (0.6, 2, 2.2), 1)]
