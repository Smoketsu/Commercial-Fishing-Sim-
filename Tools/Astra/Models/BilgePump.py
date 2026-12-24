import bpy
import math
import random
from mathutils import Vector

# BilgePump
# Dimensions are constructed in millimetres and stored in metres.
# All components are closed solids in a single mesh.
# The material uses object-space coordinates and mesh attributes.
# No UV coordinates are generated.

random.seed(731904)

PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos
sqrt = math.sqrt

X = Vector((1.0, 0.0, 0.0))
Y = Vector((0.0, 1.0, 0.0))
Z = Vector((0.0, 0.0, 1.0))

vertices = []
faces = []
loop_normals = []
loop_colors = []
loop_finish = []
loop_edges = []
loop_contours = []
loop_features = []
face_detail = []

# Surface definitions
# Linear base colour, metallic, roughness, susceptibility to corrosion,
# and procedural surface feature identifier.

surfaces = {
    "cast": (
        (0.064, 0.139, 0.186), 0.08, 0.48, 0.94, 1.0
    ),
    "motor": (
        (0.071, 0.153, 0.203), 0.06, 0.45, 0.85, 1.0
    ),
    "fin": (
        (0.069, 0.148, 0.194), 0.07, 0.46, 0.98, 1.0
    ),
    "cover": (
        (0.081, 0.162, 0.209), 0.06, 0.45, 0.90, 1.0
    ),
    "base": (
        (0.054, 0.090, 0.106), 0.16, 0.60, 1.25, 2.0
    ),
    "foot": (
        (0.046, 0.107, 0.145), 0.12, 0.53, 1.05, 1.0
    ),
    "gasket": (
        (0.013, 0.019, 0.020), 0.03, 0.72, 0.00, 0.0
    ),
    "steel": (
        (0.259, 0.277, 0.277), 0.88, 0.37, 0.53, 3.0
    ),
    "bolt": (
        (0.209, 0.217, 0.208), 0.85, 0.43, 0.88, 3.0
    ),
    "washer": (
        (0.154, 0.164, 0.154), 0.86, 0.46, 0.92, 3.0
    ),
    "shaft": (
        (0.308, 0.325, 0.318), 0.94, 0.27, 0.24, 3.0
    ),
    "coupling": (
        (0.146, 0.177, 0.178), 0.81, 0.38, 0.68, 3.0
    ),
    "stainless": (
        (0.414, 0.453, 0.461), 0.95, 0.29, 0.055, 4.0
    ),
    "band": (
        (0.373, 0.415, 0.424), 0.94, 0.31, 0.045, 5.0
    ),
    "hose": (
        (0.015, 0.021, 0.023), 0.00, 0.59, 0.00, 6.0
    ),
    "hose_end": (
        (0.025, 0.032, 0.032), 0.00, 0.67, 0.00, 7.0
    ),
    "bore": (
        (0.0045, 0.0065, 0.0060), 0.00, 0.78, 0.00, 8.0
    ),
    "cable": (
        (0.011, 0.016, 0.018), 0.00, 0.47, 0.00, 9.0
    ),
    "gland": (
        (0.107, 0.122, 0.120), 0.73, 0.42, 0.35, 3.0
    ),
    "brass": (
        (0.316, 0.196, 0.078), 0.82, 0.42, 0.15, 10.0
    ),
    "plate": (
        (0.319, 0.357, 0.358), 0.81, 0.39, 0.025, 11.0
    ),
    "fan_grille": (
        (0.060, 0.128, 0.163), 0.10, 0.51, 0.78, 12.0
    ),
}

def unit(v):
    v = Vector(v)
    if v.length_squared < 1.0e-16:
        return Z.copy()
    return v.normalized()


def vertex(p):
    p = Vector(p)
    vertices.append(tuple(p * 0.001))
    return len(vertices) - 1


def face(indices, surface, normals, edges=None, contours=None,
         features=None, detail=0.8):
    count = len(indices)
    faces.append(tuple(indices))
    face_detail.append(float(detail))

    color, metallic, roughness, corrosion, feature_id = surfaces[surface]

    if isinstance(normals, Vector):
        normals = [normals] * count

    for k in range(count):
        loop_normals.append(tuple(unit(normals[k])))
        loop_colors.append(color)
        loop_finish.append((metallic, roughness, corrosion))
        loop_edges.append(
            tuple(edges[k]) if edges is not None else (100.0, 100.0, 0.0)
        )
        loop_contours.append(
            tuple(contours[k]) if contours is not None else (0.0, 0.0, 0.0)
        )
        if features is None:
            loop_features.append((feature_id, 0.0, 0.0))
        else:
            loop_features.append(
                (feature_id, float(features[k][0]), float(features[k][1]))
            )


def polygon_area_2d(points):
    return sum(
        points[i][0] * points[(i + 1) % len(points)][1]
        - points[(i + 1) % len(points)][0] * points[i][1]
        for i in range(len(points))
    ) * 0.5


def chamfer_rectangle(width, height, chamfer):
    a = width * 0.5
    b = height * 0.5
    c = min(chamfer, a * 0.8, b * 0.8)
    return [
        (-a + c, -b),
        (a - c, -b),
        (a, -b + c),
        (a, b - c),
        (a - c, b),
        (-a + c, b),
        (-a, b - c),
        (-a, -b + c),
    ]


def prism(origin, u, v, points, start, end, surface,
          cap_surface=None, detail=0.8, smooth_bevels=True):
    origin = Vector(origin)
    u = unit(u)
    v = unit(v)
    axis = unit(u.cross(v))
    points = list(points)

    if polygon_area_2d(points) < 0.0:
        points.reverse()

    n = len(points)
    cap_surface = cap_surface or surface

    bottom = [
        vertex(origin + u * a + v * b + axis * start)
        for a, b in points
    ]
    top = [
        vertex(origin + u * a + v * b + axis * end)
        for a, b in points
    ]

    xmin = min(p[0] for p in points)
    xmax = max(p[0] for p in points)
    ymin = min(p[1] for p in points)
    ymax = max(p[1] for p in points)
    hy = max((ymax - ymin) * 0.5, 0.001)
    cy = (ymin + ymax) * 0.5

    cap_edges = [
        (a - xmin, xmax - a, (b - cy) / hy)
        for a, b in points
    ]

    face(
        list(reversed(bottom)), surface, -axis,
        edges=list(reversed(cap_edges)),
        detail=detail * 0.63
    )
    face(
        top, cap_surface, axis,
        edges=cap_edges,
        detail=detail
    )

    side_normals = []
    lengths = []

    for i in range(n):
        j = (i + 1) % n
        delta = (
            u * (points[j][0] - points[i][0])
            + v * (points[j][1] - points[i][1])
        )
        lengths.append(delta.length)
        side_normals.append(unit(delta.cross(axis)))

    thickness = end - start

    for i in range(n):
        j = (i + 1) % n
        normal = side_normals[i]
        na = normal.copy()
        nb = normal.copy()

        if smooth_bevels:
            prev = (i - 1) % n
            nxt = (i + 1) % n

            if normal.dot(side_normals[prev]) > 0.54:
                na = unit(
                    normal * lengths[i] + side_normals[prev] * lengths[prev]
                )

            if normal.dot(side_normals[nxt]) > 0.54:
                nb = unit(
                    normal * lengths[i] + side_normals[nxt] * lengths[nxt]
                )

        face(
            [bottom[i], bottom[j], top[j], top[i]],
            surface,
            [na, nb, nb, na],
            edges=[
                (0.0, thickness, -1.0),
                (0.0, thickness, 1.0),
                (thickness, 0.0, 1.0),
                (thickness, 0.0, -1.0),
            ],
            detail=detail
        )


def polygon_cylinder(center, u, v, start, end, radius, sides,
                     surface, phase=0.0, detail=0.9):
    points = [
        (
            radius * cos(phase + TAU * i / sides),
            radius * sin(phase + TAU * i / sides)
        )
        for i in range(sides)
    ]
    prism(
        center, u, v, points, start, end, surface,
        detail=detail, smooth_bevels=False
    )


def loft(origin, u, v, sections, sides=20, phase=0.0,
         first_cap=None, last_cap=None, detail=0.9,
         feature_origin=0.0, hard_rings=()):
    """
    Closed axial sweep.
    Each section contains axial distance, radius or radius function,
    material of the following strip, and edge exposure.
    """
    origin = Vector(origin)
    u = unit(u)
    v = unit(v)
    axis = unit(u.cross(v))
    count = len(sections)

    rings = []
    positions = []
    ring_radii = []

    for section in sections:
        distance, radius, surface, exposure = section
        ring = []
        coords = []
        radii = []

        for i in range(sides):
            angle = phase + TAU * i / sides
            r = radius(i, angle) if callable(radius) else radius
            radial = u * cos(angle) + v * sin(angle)
            p = origin + axis * distance + radial * r
            ring.append(vertex(p))
            coords.append(p)
            radii.append(r)

        rings.append(ring)
        positions.append(coords)
        ring_radii.append(radii)

    strip_normals = []

    for k in range(count - 1):
        row = []
        for i in range(sides):
            prev = (i - 1) % sides
            nxt = (i + 1) % sides

            around = unit(
                unit(positions[k][nxt] - positions[k][i])
                + unit(positions[k][i] - positions[k][prev])
                + unit(positions[k + 1][nxt] - positions[k + 1][i])
                + unit(positions[k + 1][i] - positions[k + 1][prev])
            )
            along = unit(positions[k + 1][i] - positions[k][i])
            row.append(unit(around.cross(along)))

        strip_normals.append(row)

    def corner_normal(strip, ring, i):
        normal = strip_normals[strip][i]
        if ring in hard_rings:
            return normal

        if ring == 0:
            other = -axis
        elif ring == count - 1:
            other = axis
        elif ring == strip:
            other = strip_normals[strip - 1][i]
        else:
            other = strip_normals[strip + 1][i]

        if normal.dot(other) > 0.595:
            return unit(normal + other)
        return normal

    for k in range(count - 1):
        distance_a, radius_a, surface, exposure_a = sections[k]
        distance_b, radius_b, _, exposure_b = sections[k + 1]

        for i in range(sides):
            j = (i + 1) % sides
            length_a = (positions[k + 1][i] - positions[k][i]).length
            length_b = (positions[k + 1][j] - positions[k][j]).length

            ea = 0.0 if exposure_a else 100.0
            eb = 0.0 if exposure_b else 100.0

            edges = [
                (ea, length_a + eb, 0.0),
                (ea, length_b + eb, 0.0),
                (length_b + ea, eb, 0.0),
                (length_a + ea, eb, 0.0),
            ]

            features = [
                (distance_a - feature_origin, i / sides),
                (distance_a - feature_origin, (i + 1) / sides),
                (distance_b - feature_origin, (i + 1) / sides),
                (distance_b - feature_origin, i / sides),
            ]

            surface_detail = detail
            if surface == "bore":
                surface_detail = 0.34
            elif surface in {"hose", "band", "stainless"}:
                surface_detail = 1.0

            face(
                [
                    rings[k][i],
                    rings[k][j],
                    rings[k + 1][j],
                    rings[k + 1][i]
                ],
                surface,
                [
                    corner_normal(k, k, i),
                    corner_normal(k, k, j),
                    corner_normal(k, k + 1, j),
                    corner_normal(k, k + 1, i)
                ],
                edges=edges,
                features=features,
                detail=surface_detail
            )

    for k, sign, cap_surface in [
        (0, -1, first_cap or sections[0][2]),
        (count - 1, 1, last_cap or sections[-1][2])
    ]:
        order = list(range(sides))
        if sign < 0:
            order.reverse()

        contour = [
            (
                cos(phase + TAU * i / sides),
                sin(phase + TAU * i / sides),
                0.0
            )
            for i in order
        ]

        face(
            [rings[k][i] for i in order],
            cap_surface,
            axis * sign,
            contours=contour,
            detail=0.32 if sign < 0 or cap_surface == "bore" else detail
        )


def cable_sweep(points, radii, sides=8):
    points = [Vector(p) for p in points]
    rings = []
    radial_normals = []
    previous_u = Y.copy()

    for k, center in enumerate(points):
        if k == 0:
            tangent = unit(points[1] - points[0])
        elif k == len(points) - 1:
            tangent = unit(points[-1] - points[-2])
        else:
            tangent = unit(
                unit(points[k] - points[k - 1])
                + unit(points[k + 1] - points[k])
            )

        u = unit(previous_u - tangent * previous_u.dot(tangent))
        v = unit(tangent.cross(u))
        previous_u = u

        normals = [
            unit(u * cos(TAU * i / sides) + v * sin(TAU * i / sides))
            for i in range(sides)
        ]
        rings.append([
            vertex(center + normals[i] * radii[k]) for i in range(sides)
        ])
        radial_normals.append(normals)

    for k in range(len(points) - 1):
        for i in range(sides):
            j = (i + 1) % sides
            face(
                [rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]],
                "cable",
                [
                    radial_normals[k][i], radial_normals[k][j],
                    radial_normals[k + 1][j], radial_normals[k + 1][i]
                ],
                detail=0.78
            )

    face(
        list(reversed(rings[0])),
        "cable",
        -unit(points[1] - points[0]),
        detail=0.3
    )
    face(
        rings[-1], "cable",
        unit(points[-1] - points[-2]), detail=0.3
    )


# ---------------------------------------------------------------------
# Folded steel mounting tray
# ---------------------------------------------------------------------

base_section = [
    (-120.0, 0.0),
    (-115.0, 0.0),
    (-115.0, 12.0),
    (-113.5355, 15.5355),
    (-110.0, 17.0),
    (110.0, 17.0),
    (113.5355, 15.5355),
    (115.0, 12.0),
    (115.0, 0.0),
    (120.0, 0.0),
    (120.0, 12.0),
    (117.0711, 19.0711),
    (110.0, 22.0),
    (-110.0, 22.0),
    (-117.0711, 19.0711),
    (-120.0, 12.0),
]

prism(
    (0.0, 0.0, 0.0), X, Z, base_section,
    -174.0, 174.0, "base", detail=0.73
)

# Four mounting bolts with separate load-spreading washers.
for bx, by in [
    (-99.0, -151.0),
    (99.0, -151.0),
    (-99.0, 151.0),
    (99.0, 151.0)
]:
    polygon_cylinder(
        (bx, by, 0.0), X, Y,
        21.5, 24.7, 9.95, 8, "washer",
        phase=random.uniform(0.0, 0.6)
    )
    polygon_cylinder(
        (bx, by, 0.0), X, Y,
        24.2, 33.0, 8.45, 6, "bolt",
        phase=random.uniform(0.0, PI / 3.0)
    )


# ---------------------------------------------------------------------
# Main shaft line
# ---------------------------------------------------------------------

shaft_height = 132.0
shaft_center = Vector((0.0, 0.0, shaft_height))

# The flared pump bearing boss, steel shaft, coupling halves,
# elastomer insert, motor bearing bracket and fan cover share a sweep.
# X cross -Z gives the positive Y shaft direction.

motor_profile = [
    (-58.0, 45.0, "cast", False),
    (-51.0, 44.0, "cast", True),
    (-35.0, 27.0, "cast", True),
    (-35.0, 10.0, "shaft", True),
    (-29.0, 10.0, "coupling", False),
    (-28.0, 24.0, "coupling", True),
    (-15.0, 24.0, "gasket", True),
    (-9.0, 22.0, "coupling", True),
    (3.0, 24.0, "coupling", True),
    (4.0, 10.0, "shaft", True),
    (10.0, 10.0, "cast", True),
    (10.0, 32.0, "cast", True),
    (15.0, 52.0, "motor", False),
    (25.0, 73.0, "motor", True),
    (30.0, 76.0, "motor", False),
    (144.0, 76.0, "cover", True),
    (146.0, 84.0, "cover", True),
    (192.0, 84.0, "cover", False),
    (203.0, 81.0, "cover", False),
    (209.0, 74.0, "cover", False),
    (210.0, 67.0, "fan_grille", True),
]

loft(
    shaft_center, X, -Z, motor_profile,
    sides=20, phase=PI / 20.0,
    first_cap="cast", last_cap="fan_grille",
    hard_rings={2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 15, 16},
    detail=0.91
)


# ---------------------------------------------------------------------
# Cast motor cooling fins
# ---------------------------------------------------------------------

fin_profile = [
    (28.0, 73.0),
    (35.0, 85.7),
    (139.5, 85.7),
    (146.0, 80.0),
    (146.0, 73.0),
]

# Leave room for the terminal box, identification pad and mounting feet.
omitted_fins = {1, 5, 13, 14, 15, 16, 17}

for i in range(20):
    if i in omitted_fins:
        continue

    angle = TAU * i / 20.0
    radial = X * cos(angle) + Z * sin(angle)

    prism(
        shaft_center, Y, radial,
        fin_profile, -2.05, 2.05,
        "fin", detail=0.98
    )


# ---------------------------------------------------------------------
# Integral motor mounting feet
# ---------------------------------------------------------------------

foot_section = [
    (25.5, 76.0),
    (46.0, 85.0),
    (56.0, 43.0),
    (60.0, 36.0),
    (74.0, 34.0),
    (77.0, 30.5),
    (77.0, 21.3),
    (32.0, 21.3),
]

for sign in (-1.0, 1.0):
    prism(
        (0.0, 0.0, 0.0), X, Z,
        [(sign * x, z) for x, z in foot_section],
        -134.0, -38.0, "foot", detail=0.76
    )


# Blank, flat metal identification plate.
# Its broad outward face is reserved for the game's decal.

plate_angle = math.radians(18.0)
plate_radial = X * cos(plate_angle) + Z * sin(plate_angle)
plate_tangent = -X * sin(plate_angle) + Z * cos(plate_angle)

prism(
    shaft_center + Y * 87.0,
    Y, plate_tangent,
    chamfer_rectangle(77.0, 33.0, 2.8),
    72.5, 80.5,
    "plate", cap_surface="plate", detail=1.0
)


# ---------------------------------------------------------------------
# Terminal enclosure, lid and fasteners
# ---------------------------------------------------------------------

terminal_center = Vector((0.0, 83.0, 0.0))

prism(
    terminal_center, X, Y,
    chamfer_rectangle(86.0, 76.0, 7.0),
    198.0, 262.5, "motor", detail=0.90
)

prism(
    terminal_center, X, Y,
    chamfer_rectangle(91.0, 81.0, 6.0),
    261.5, 271.0, "cover", detail=0.96
)

for x, y in [(-33.0, 55.0), (33.0, 111.0)]:
    polygon_cylinder(
        (x, y, 0.0), X, Y,
        270.5, 274.7, 4.35, 6, "steel",
        phase=random.uniform(0.0, PI / 3.0)
    )

# Cable gland with two hexagonal compression fittings.
# Y cross -Z gives the outward direction -X.

gland_center = Vector((0.0, 76.0, 235.0))

polygon_cylinder(
    gland_center, Y, -Z,
    41.5, 54.0, 13.2, 6,
    "gland", phase=PI / 6.0, detail=0.97
)

polygon_cylinder(
    gland_center, Y, -Z,
    53.3, 66.0, 11.3, 6,
    "steel", phase=0.13, detail=0.97
)

# Short flexible power lead routed around the left side of the motor.

cable_sweep(
    [
        (-63.5, 76.0, 235.0),
        (-78.0, 75.2, 234.3),
        (-94.0, 68.0, 221.0),
        (-103.0, 55.0, 193.0),
        (-105.0, 41.0, 134.0),
        (-98.5, 28.0, 66.0),
        (-94.0, 25.0, 19.0),
    ],
    [6.2, 6.2, 6.1, 6.0, 6.0, 6.0, 6.0],
    sides=8
)

polygon_cylinder(
    (-94.0, 25.0, 0.0), X, Y,
    21.4, 29.0, 9.5, 8, "gasket",
    phase=PI / 8.0, detail=0.85
)


# ---------------------------------------------------------------------
# Pump saddle and spiral centrifugal volute
# ---------------------------------------------------------------------

pump_saddle = [
    (-46.0, 21.2),
    (46.0, 21.2),
    (46.0, 31.0),
    (29.0, 65.0),
    (-29.0, 65.0),
    (-46.0, 31.0),
]

prism(
    (0.0, 0.0, 0.0), X, Z,
    pump_saddle, 66.0, 103.0,
    "foot", detail=0.73
)

# Increasing passage radius around the impeller, with the tongue
# disappearing into the upward discharge neck at the right-hand side.

def spiral_radius(offset):
    def radius(i, angle):
        fraction = 1.0 if i == 0 else i / 20.0
        return 80.0 + 31.0 * fraction + offset
    return radius


volute_profile = [
    (53.0, spiral_radius(-16.0), "cast", False),
    (62.0, spiral_radius(-4.0), "cast", False),
    (77.0, spiral_radius(0.0), "cast", False),
    (97.0, spiral_radius(0.0), "cast", False),
    (111.0, spiral_radius(-6.0), "cast", True),
    (119.0, 73.0, "cast", True),
    (119.0, 85.0, "cover", True),
    (130.0, 85.0, "cover", True),
    (133.0, 81.0, "cover", True),
]

loft(
    shaft_center, X, Z, volute_profile,
    sides=20, first_cap="cast", last_cap="cover",
    hard_rings={5, 6}, detail=1.0
)

# Bolted pump cover flange.

for i in range(8):
    angle = TAU * (i + 0.5) / 8.0
    bolt_center = shaft_center + 70.0 * (
        X * cos(angle) + Z * sin(angle)
    )

    polygon_cylinder(
        bolt_center, X, Z,
        132.2, 141.0, 7.7, 6,
        "bolt", phase=random.uniform(0.0, PI / 3.0),
        detail=1.0
    )

# Low bronze drain plug.

polygon_cylinder(
    (0.0, 0.0, 72.0), X, Z,
    132.0, 145.0, 9.4, 6, "brass",
    phase=PI / 6.0 + 0.09, detail=1.0
)


# ---------------------------------------------------------------------
# Hose assemblies
# ---------------------------------------------------------------------

def worm_drive(center, u, v, station, radius, angle, direction):
    center = Vector(center)
    u = unit(u)
    v = unit(v)
    axis = unit(u.cross(v))
    radial = unit(u * cos(angle) + v * sin(angle))
    tangent = unit(axis.cross(radial)) * direction

    # The six-point cross section forms a folded, crowned screw housing.
    # Its lower edge penetrates the stainless band.
    housing_center = center + axis * station + radial * radius
    housing_v = radial * direction

    if direction > 0.0:
        profile = [
            (-6.0, -1.7),
            (6.0, -1.7),
            (6.0, 4.5),
            (3.4, 8.0),
            (-3.4, 8.0),
            (-6.0, 4.5),
        ]
    else:
        profile = [
            (-6.0, 1.7),
            (6.0, 1.7),
            (6.0, -4.5),
            (3.4, -8.0),
            (-3.4, -8.0),
            (-6.0, -4.5),
        ]

    prism(
        housing_center, axis, housing_v,
        profile, -10.5, 10.5,
        "stainless", detail=1.0
    )

    screw_center = housing_center + radial * 3.4

    polygon_cylinder(
        screw_center, axis, housing_v,
        9.7, 16.8, 4.8, 6,
        "stainless", phase=0.27, detail=1.0
    )


# Axial suction spigot and reinforced intake hose.
# The returning profile forms a genuine dark recessed bore with
# a substantial rubber wall at its cut end.

inlet_profile = [
    (131.0, 42.0, "cast", False),
    (146.0, 30.0, "cast", True),
    (153.0, 30.0, "hose_end", True),
    (154.0, 36.0, "hose", True),
    (162.0, 37.3, "band", True),
    (175.0, 37.3, "hose", True),
    (208.5, 36.0, "hose_end", True),
    (210.0, 28.5, "bore", True),
    (170.0, 28.5, "bore", False),
]

loft(
    shaft_center, X, Z, inlet_profile,
    sides=20, phase=PI / 20.0,
    first_cap="cast", last_cap="bore",
    feature_origin=168.5,
    hard_rings={1, 2, 3, 4, 5, 6, 7, 8},
    detail=1.0
)

worm_drive(
    shaft_center, X, Z,
    168.5, 37.3, math.radians(52.0), 1.0
)


# Tangential discharge neck, upright hose and second worm-drive clamp.

outlet_center = Vector((77.5, -86.0, 0.0))

outlet_profile = [
    (130.0, 32.0, "cast", False),
    (212.0, 28.0, "cast", True),
    (235.0, 28.0, "hose_end", True),
    (236.0, 34.0, "hose", True),
    (244.0, 35.3, "band", True),
    (256.0, 35.3, "hose", True),
    (298.5, 34.0, "hose_end", True),
    (300.0, 26.0, "bore", True),
    (244.0, 26.0, "bore", False),
]

loft(
    outlet_center, X, Y, outlet_profile,
    sides=20, phase=PI / 20.0,
    first_cap="cast", last_cap="bore",
    feature_origin=250.0,
    hard_rings={1, 2, 3, 4, 5, 6, 7, 8},
    detail=1.0
)

worm_drive(
    outlet_center, X, Y,
    250.0, 35.3, math.radians(-67.0), -1.0
)


# ---------------------------------------------------------------------
# Single mesh and interpolated material-control attributes
# ---------------------------------------------------------------------

mesh = bpy.data.meshes.new("BilgePump")
mesh.from_pydata(vertices, [], faces)
mesh.update()

for polygon in mesh.polygons:
    polygon.use_smooth = True

mesh.normals_split_custom_set(loop_normals)

def vector_attribute(name, values):
    attribute = mesh.attributes.new(
        name=name, type='FLOAT_VECTOR', domain='CORNER'
    )
    flattened = [component for value in values for component in value]
    attribute.data.foreach_set("vector", flattened)


vector_attribute("iron_color", loop_colors)
vector_attribute("iron_finish", loop_finish)
vector_attribute("iron_edges", loop_edges)
vector_attribute("iron_contour", loop_contours)
vector_attribute("iron_features", loop_features)

detail_attribute = mesh.attributes.new(
    name="detail", type='FLOAT', domain='FACE'
)
detail_attribute.data.foreach_set("value", face_detail)

mesh.update()
mesh.calc_loop_triangles()

triangle_count = len(mesh.loop_triangles)
assert triangle_count <= 3000, "BilgePump triangle budget exceeded"

pump = bpy.data.objects.new("BilgePump", mesh)
bpy.context.collection.objects.link(pump)
pump.location = (0.0, 0.0, 0.0)
pump.rotation_euler = (0.0, 0.0, 0.0)
pump.scale = (1.0, 1.0, 1.0)


# ---------------------------------------------------------------------
# One bakeable, opaque Principled material
# ---------------------------------------------------------------------

material = bpy.data.materials.new("BilgePump | Atlantic machinery")
material.use_nodes = True
material.diffuse_color = (0.071, 0.153, 0.203, 1.0)

tree = material.node_tree
nodes = tree.nodes
links = tree.links
nodes.clear()

node_columns = {}


def node(kind, label, column=0):
    n = nodes.new(kind)
    n.label = label
    n.name = label
    row = node_columns.get(column, 0)
    n.location = (column * 245.0, -row * 195.0)
    node_columns[column] = row + 1
    return n


def put(socket, value):
    if isinstance(value, (int, float)):
        socket.default_value = float(value)
    elif isinstance(value, (list, tuple, Vector)):
        socket.default_value = tuple(value)
    else:
        links.new(value, socket)


def math_node(operation, a, b=None, label=None, column=4, clamp=False):
    n = node(
        'ShaderNodeMath',
        label or operation.replace("_", " ").title(),
        column
    )
    n.operation = operation
    n.use_clamp = clamp
    put(n.inputs[0], a)
    if b is not None:
        put(n.inputs[1], b)
    return n.outputs[0]


def add(a, b, label="Add", column=5):
    return math_node('ADD', a, b, label, column)


def sub(a, b, label="Subtract", column=5):
    return math_node('SUBTRACT', a, b, label, column)


def mul(a, b, label="Multiply", column=5):
    return math_node('MULTIPLY', a, b, label, column)


def minimum(a, b, label="Minimum", column=5):
    return math_node('MINIMUM', a, b, label, column)


def maximum(a, b, label="Maximum", column=5):
    return math_node('MAXIMUM', a, b, label, column)


def absolute(a, label="Absolute", column=4):
    return math_node('ABSOLUTE', a, None, label, column)


def saturate(a, label="Saturate", column=6):
    return math_node('MULTIPLY', a, 1.0, label, column, True)


def inverse(a, label="Invert", column=6):
    return sub(1.0, a, label, column)


def remap(value, low, high, label, column=6):
    n = node('ShaderNodeMapRange', label, column)
    n.data_type = 'FLOAT'
    n.interpolation_type = 'SMOOTHSTEP'
    n.clamp = True
    put(n.inputs['Value'], value)
    put(n.inputs['From Min'], low)
    put(n.inputs['From Max'], high)
    put(n.inputs['To Min'], 0.0)
    put(n.inputs['To Max'], 1.0)
    return n.outputs[0]


def mix(factor, first, second, label, column=10):
    n = node('ShaderNodeMixRGB', label, column)
    n.blend_type = 'MIX'
    n.use_clamp = False
    put(n.inputs[0], factor)
    put(n.inputs[1], first)
    put(n.inputs[2], second)
    return n.outputs[0]


def color_multiply(first, second, label, column=10):
    n = node('ShaderNodeMixRGB', label, column)
    n.blend_type = 'MULTIPLY'
    put(n.inputs[0], 1.0)
    put(n.inputs[1], first)
    put(n.inputs[2], second)
    return n.outputs[0]


def vector_math(operation, a, b=None, label="Vector", column=2):
    n = node('ShaderNodeVectorMath', label, column)
    n.operation = operation
    put(n.inputs[0], a)
    if b is not None:
        if operation == 'SCALE':
            put(n.inputs['Scale'], b)
        else:
            put(n.inputs[1], b)
    if operation in {'LENGTH', 'DISTANCE', 'DOT_PRODUCT'}:
        return n.outputs['Value']
    return n.outputs['Vector']


def split_vector(value, label, column=2):
    n = node('ShaderNodeSeparateXYZ', label, column)
    put(n.inputs[0], value)
    return n.outputs[0], n.outputs[1], n.outputs[2]


def combine_vector(a, b, c, label, column=3):
    n = node('ShaderNodeCombineXYZ', label, column)
    put(n.inputs[0], a)
    put(n.inputs[1], b)
    put(n.inputs[2], c)
    return n.outputs[0]


def attribute(name, label):
    n = node('ShaderNodeAttribute', label, 0)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name
    return n.outputs['Vector']


def noise(coords, scale, detail, roughness, distortion, label, column=3):
    n = node('ShaderNodeTexNoise', label, column)
    n.noise_dimensions = '3D'
    put(n.inputs['Vector'], coords)
    put(n.inputs['Scale'], scale)
    put(n.inputs['Detail'], detail)
    put(n.inputs['Roughness'], roughness)
    put(n.inputs['Distortion'], distortion)
    return n.outputs['Fac']


def feature_mask(identifier, label):
    return math_node(
        'LESS_THAN',
        absolute(sub(feature, identifier, label + " index", 3), column=4),
        0.25, label, 5
    )


def distance_2d(a, b, label, column=5):
    coord = combine_vector(a, b, 0.0, label + " offset", column - 1)
    return vector_math('LENGTH', coord, label=label, column=column)


def band_around(value, center, inner, outer, label, column=7):
    d = absolute(sub(value, center, label + " centre", column - 2),
                 column=column - 1)
    return inverse(
        remap(d, inner, outer, label + " falloff", column),
        label, column + 1
    )


def bump(height, strength, distance, label, column, normal=None):
    n = node('ShaderNodeBump', label, column)
    put(n.inputs['Strength'], strength)
    put(n.inputs['Distance'], distance)
    put(n.inputs['Height'], height)
    if normal is not None:
        put(n.inputs['Normal'], normal)
    return n.outputs['Normal']


# Mesh attributes allow one shared material to distinguish the various
# metals, paint layers, rubber, hose reinforcement and empty plate.

stock_color = attribute("iron_color", "Original surface colour")
finish_data = attribute("iron_finish", "Material response")
edge_data = attribute("iron_edges", "Distance to exposed edges")
contour_data = attribute("iron_contour", "Circular cap coordinates")
feature_data = attribute("iron_features", "Component surface controls")

stock_metal, stock_rough, ferrous = split_vector(
    finish_data, "Metal | roughness | corrosion"
)
edge_a, edge_b, transverse = split_vector(
    edge_data, "Edge distances in millimetres"
)
feature, axial, circumference = split_vector(
    feature_data, "Surface | axial position | circumference"
)

tex = node('ShaderNodeTexCoord', "Object-space coordinates", 0)

mm_coords = vector_math(
    'SCALE', tex.outputs['Object'], 1000.0,
    "Millimetre texture space", 1
)
px, py, pz = split_vector(mm_coords, "Local position in millimetres", 2)

paint_mask = feature_mask(1.0, "Blue-grey enamel")
base_mask = feature_mask(2.0, "Folded tray")
steel_mask = feature_mask(3.0, "Machined and plated hardware")
stainless_mask = feature_mask(4.0, "Stainless clamp fittings")
band_mask = feature_mask(5.0, "Worm-drive strip")
hose_mask = feature_mask(6.0, "Reinforced hose jacket")
hose_end_mask = feature_mask(7.0, "Cut rubber wall")
bore_mask = feature_mask(8.0, "Inside hose")
cable_mask = feature_mask(9.0, "Power cable")
brass_mask = feature_mask(10.0, "Bronze drain plug")
plate_mask = feature_mask(11.0, "Unmarked data plate")
fan_mask = feature_mask(12.0, "Rear fan guard")

all_paint = maximum(
    maximum(paint_mask, base_mask, "Enamel and primer", 6),
    fan_mask, "All painted castings", 7
)

all_stainless = maximum(
    band_mask, stainless_mask, "All stainless components", 6
)

rubber_mask = maximum(
    maximum(hose_mask, hose_end_mask, "Hose exterior", 6),
    maximum(cable_mask, bore_mask, "Cable and bore", 6),
    "Elastomer surfaces", 7
)

# Multiscale material breakup. Different spatial scales prevent the
# corrosion, faded paint and cast texture from sharing one pattern.

broad = noise(
    mm_coords, 0.019, 4.2, 0.67, 0.38,
    "Long-term paint fading"
)
islands = noise(
    mm_coords, 0.071, 4.8, 0.72, 0.56,
    "Irregular rust islands"
)
grain = noise(
    mm_coords, 0.38, 3.5, 0.68, 0.13,
    "Paint chips and casting grain"
)
fine = noise(
    mm_coords, 1.75, 2.5, 0.65, 0.08,
    "Pitted iron and salt crystals"
)
micro = noise(
    mm_coords, 5.1, 2.0, 0.58, 0.02,
    "Fine abrasive tooth"
)

streak_coords = vector_math(
    'MULTIPLY', mm_coords, (0.29, 0.25, 0.045),
    "Gravity-aligned corrosion coordinates", 2
)
streaks = noise(
    streak_coords, 0.48, 3.7, 0.71, 0.42,
    "Vertical oil and rust drainage"
)

scratch_coords = vector_math(
    'MULTIPLY', mm_coords, (0.080, 0.91, 0.53),
    "Directional abrasion coordinates", 2
)
scratch_noise = noise(
    scratch_coords, 1.25, 2.3, 0.61, 0.25,
    "Fine directional scuffs"
)

# Exposed flange rims, fin tips, box corners and axial shoulders.

nearest_edge = minimum(
    edge_a, edge_b, "Nearest shoulder", 4
)
edge_strip = inverse(
    remap(nearest_edge, 0.18, 3.7, "Rolled edge falloff", 5),
    "Exposed shoulder", 6
)
transverse_edge = remap(
    absolute(transverse, "Cross-section boundary", 4),
    0.85, 0.995, "Exposed longitudinal edges", 5
)
contour_radius = vector_math(
    'LENGTH', contour_data, label="Cap radial distance", column=3
)
cap_edge = remap(
    contour_radius, 0.917, 0.999, "Cast flange rim", 5
)

edge_mask = maximum(
    maximum(edge_strip, transverse_edge, "Prismatic edge wear", 6),
    cap_edge, "All exposed edges", 7
)

# Low bilge-water line, with an uneven, broken mineral deposit and
# sustained corrosion underneath it.

tide_height = add(
    44.0,
    add(
        mul(sub(broad, 0.5), 23.0, "Uneven water level", 5),
        mul(sub(islands, 0.5), 7.0, "Salt-line breakup", 5),
        "Waterline displacement", 6
    ),
    "Historic bilge-water level", 7
)

relative_height = sub(pz, tide_height, "Height above tide mark", 8)

low_zone = inverse(
    remap(relative_height, -12.0, 9.0, "Persistent dampness", 9),
    "Submerged lower surfaces", 10
)

tide_line = inverse(
    remap(
        absolute(relative_height, "Tide mark distance", 9),
        0.5, 4.4, "Dried waterline width", 10
    ),
    "Dried mineral boundary", 11
)

# Bolt-seat corrosion on the mounting tray.

base_bolt_distance = distance_2d(
    sub(absolute(px), 99.0, "Base bolt X", 4),
    sub(absolute(py), 151.0, "Base bolt Y", 4),
    "Tray fastener proximity", 5
)

base_bolt_halo = mul(
    inverse(
        remap(base_bolt_distance, 5.0, 24.0, "Tray bolt stain radius", 6)
    ),
    base_mask, "Rust around mounting hardware", 7
)

# Circular seat and individual bolted cover stains.

front_z = sub(pz, 132.0, "Impeller centre height", 3)
front_radius = distance_2d(px, front_z, "Pump face radius", 4)

front_angle = math_node(
    'ARCTAN2', front_z, px, "Pump cover angle", 4
)
cover_wave = math_node(
    'COSINE',
    mul(front_angle, 8.0, "Eight fastener sectors", 5),
    label="Cover fastener alignment", column=6
)

cover_angular_distance = math_node(
    'SQRT',
    maximum(
        mul(
            add(1.0, cover_wave, "Angular offset", 7),
            153.125, "Angular distance squared", 8
        ),
        0.0
    ),
    label="Distance across bolt circle", column=9
)

cover_bolt_dist = distance_2d(
    sub(front_radius, 70.0, "Bolt circle radial offset", 6),
    cover_angular_distance,
    "Cover bolt-seat distance", 10
)

front_plane = band_around(
    py, -133.0, 0.8, 3.9, "Cover face isolation", 7
)

cover_bolt_halo = mul(
    inverse(
        remap(cover_bolt_dist, 4.0, 15.0, "Cover bolt halos", 11)
    ),
    front_plane, "Rust bleed at cover bolts", 12
)

flange_joint = mul(
    band_around(
        front_radius, 59.0, 0.35, 1.25,
        "Circular cover joint", 7
    ),
    front_plane, "Impeller cover seam", 9
)

inlet_seat = mul(
    band_around(
        front_radius, 40.9, 0.15, 1.8,
        "Suction casting root", 7
    ),
    front_plane, "Suction root grime", 9
)

# Contact grit and old lubricant concentrated in genuine recesses.

ao = node('ShaderNodeAmbientOcclusion', "Contact dirt in joints", 4)
ao.samples = 8
put(ao.inputs['Distance'], 0.013)

cavity = inverse(ao.outputs['AO'], "Local recess mask", 6)

shaft_distance = distance_2d(
    px, front_z, "Distance from motor shaft", 5
)

shaft_oil = mul(
    inverse(
        remap(shaft_distance, 17.0, 49.0, "Bearing oil spread", 6)
    ),
    band_around(py, -12.0, 22.0, 46.0, "Coupling lubricant", 7),
    "Greased coupling region", 8
)

tray_oil_distance = distance_2d(
    mul(add(px, 12.0), 0.72),
    mul(add(py, 25.0), 0.52),
    "Old oil pool position", 6
)

tray_oil = mul(
    mul(
        inverse(
            remap(tray_oil_distance, 15.0, 79.0, "Oil pool spread", 7)
        ),
        remap(broad, 0.32, 0.63, "Patchy oil absorption", 7)
    ),
    base_mask, "Oil collecting on tray", 9
)

oil_mask = saturate(
    add(
        mul(shaft_oil, 0.86),
        add(
            mul(tray_oil, 0.80),
            mul(
                mul(cavity, streaks),
                0.58, "Lubricant retained in joints", 8
            )
        )
    ),
    "Total grease and oil", 10
)

# Paint fracture develops preferentially along raised edges.
# The larger fields control old chips, the fine fields break their outline.

chip_field = add(
    add(
        mul(islands, 0.48),
        mul(grain, 0.34)
    ),
    mul(fine, 0.18),
    "Multiscale fracture field", 7
)

wear_pressure = add(
    add(
        mul(edge_mask, 0.236, "Edge exposure strength", 8),
        mul(base_mask, 0.075)
    ),
    add(
        mul(low_zone, 0.048),
        mul(cavity, 0.043)
    ),
    "Mechanical wear pressure", 10
)

chip_mask = mul(
    remap(
        add(chip_field, wear_pressure, "Broken paint threshold", 11),
        0.704, 0.785, "Flaking enamel", 12
    ),
    all_paint, "Exposed cast metal", 13
)

scuff_mask = mul(
    mul(
        remap(scratch_noise, 0.700, 0.786, "Sparse fine scratches", 7),
        remap(islands, 0.47, 0.64, "Interrupted scuff lengths", 7)
    ),
    mul(all_paint, add(0.18, mul(edge_mask, 0.82))),
    "Localized abraded enamel", 10
)

exposed = saturate(
    add(chip_mask, mul(scuff_mask, 0.72)),
    "Paint loss and abrasion", 14
)

rust_source = add(
    add(
        mul(exposed, 0.68),
        mul(base_mask, 0.14)
    ),
    add(
        add(
            mul(base_bolt_halo, 0.73),
            mul(cover_bolt_halo, 0.71)
        ),
        add(
            mul(low_zone, 0.22),
            mul(steel_mask, 0.18)
        )
    ),
    "Sources of iron oxidation", 14
)

rust_pattern = remap(
    add(
        add(
            mul(islands, 0.51),
            mul(grain, 0.25)
        ),
        add(
            mul(streaks, 0.24),
            mul(rust_source, 0.38)
        ),
        "Corrosion growth field", 15
    ),
    0.554, 0.754, "Rust colony boundaries", 16
)

rust = saturate(
    mul(
        mul(rust_pattern, ferrous),
        add(
            0.14,
            mul(rust_source, 1.04)
        )
    ),
    "Ferrous corrosion coverage", 17
)

# Subtle warm undercoat and cold metallic paint chips.

fading = remap(
    broad, 0.22, 0.78, "Enamel oxidation and fading", 7
)

faded_paint = mix(
    mul(fading, mul(all_paint, 0.33)),
    stock_color,
    (0.130, 0.207, 0.238, 1.0),
    "Sunless faded machinery coating", 11
)

paint_variation = mix(
    islands,
    (0.79, 0.84, 0.86, 1.0),
    (1.12, 1.10, 1.07, 1.0),
    "Uneven film thickness", 10
)

varied_stock = color_multiply(
    faded_paint, paint_variation,
    "Subtle surface mottling", 12
)

undercoat = mix(
    grain,
    (0.073, 0.079, 0.077, 1.0),
    (0.229, 0.239, 0.228, 1.0),
    "Dull rubbed iron", 11
)

chipped_color = mix(
    exposed, varied_stock, undercoat,
    "Exposed metal through old paint", 15
)

rust_color = mix(
    remap(grain, 0.31, 0.68, "Rust colour variation", 13),
    (0.048, 0.019, 0.009, 1.0),
    (0.226, 0.077, 0.024, 1.0),
    "Dark oxide and orange scale", 15
)

rust_color = mix(
    mul(
        remap(fine, 0.59, 0.78, "Fresh oxide particles", 14),
        0.45
    ),
    rust_color,
    (0.339, 0.139, 0.042, 1.0),
    "Fine oxidized grains", 16
)

weathered_color = mix(
    rust, chipped_color, rust_color,
    "Rust over worn coating", 18
)

# Wire-reinforced ribbed flexible hose.
# The helical phase follows the actual circumference and axial station.

hose_phase = add(
    mul(axial, TAU / 5.15, "Hose reinforcement pitch", 6),
    mul(circumference, TAU, "Continuous helical reinforcement", 6),
    "Wire helix phase", 7
)

hose_wave = add(
    0.5,
    mul(
        math_node(
            'COSINE', hose_phase, label="Rubber wire profile", column=8
        ),
        0.5
    )
)

hose_ribs = mul(
    remap(hose_wave, 0.17, 0.97, "Rounded hose ribs", 9),
    hose_mask, "Rubber reinforcement ridges", 10
)

hose_valleys = mul(
    inverse(hose_wave),
    hose_mask, "Dirt trapped between hose ribs", 10
)

hose_color = mix(
    hose_wave,
    (0.009, 0.013, 0.014, 1.0),
    (0.029, 0.037, 0.038, 1.0),
    "Worn dark rubber reinforcement", 12
)

hose_color = color_multiply(
    hose_color,
    mix(
        grain,
        (0.74, 0.79, 0.80, 1.0),
        (1.21, 1.18, 1.15, 1.0),
        "Rubber grain", 13
    ),
    "Aged hose jacket", 14
)

weathered_color = mix(
    hose_mask, weathered_color, hose_color,
    "Reinforced rubber composite", 19
)

# Stainless worm-drive strips with diagonal pressed thread slots.
# The slots and their rolled edges are represented in the baked surface.

slot_phase = add(
    mul(circumference, TAU * 61.0, "Clamp thread spacing", 7),
    mul(axial, 0.59, "Clamp slot inclination", 7),
    "Diagonal worm slots", 8
)

slot_wave = math_node(
    'COSINE', slot_phase, label="Pressed clamp slot profile", column=9
)

slot_width = inverse(
    remap(
        absolute(axial, "Clamp transverse station", 8),
        3.25, 4.63, "Unperforated band margins", 9
    ),
    "Clamp slot width", 10
)

slots = mul(
    mul(
        remap(slot_wave, 0.42, 0.86, "Thread slot recess", 10),
        slot_width
    ),
    band_mask, "Worm gear strip slots", 12
)

band_edge = mul(
    remap(
        absolute(axial),
        4.8, 6.0, "Rolled clamp edges", 10
    ),
    band_mask, "Bright clamp rim", 11
)

weathered_color = mix(
    mul(slots, 0.88),
    weathered_color,
    (0.017, 0.022, 0.023, 1.0),
    "Dark stamped worm slots", 20
)

weathered_color = mix(
    mul(band_edge, 0.38),
    weathered_color,
    (0.544, 0.581, 0.586, 1.0),
    "Polished clamp edges", 21
)

# Rear fan guard. Staggered circular punch impressions and the shadowed
# interior are baked into the opaque metal cover.

fan_u = mul(px, 1.0 / 7.4, "Fan grille pitch X", 4)
fan_v = mul(front_z, 1.0 / 6.4, "Fan grille pitch Z", 4)

fan_row = math_node(
    'FLOOR', fan_v, label="Fan grille row", column=5
)
fan_offset = mul(fan_row, 0.5, "Staggered perforations", 6)

fan_dx = sub(
    math_node(
        'FRACT', add(fan_u, fan_offset),
        label="Perforation X coordinate", column=7
    ),
    0.5
)
fan_dz = sub(
    math_node(
        'FRACT', fan_v,
        label="Perforation Z coordinate", column=7
    ),
    0.5
)

hole_distance = distance_2d(
    mul(fan_dx, 7.4), mul(fan_dz, 6.4),
    "Fan perforation distance", 8
)

fan_annulus = mul(
    remap(front_radius, 12.0, 15.0, "Solid fan hub", 7),
    inverse(
        remap(front_radius, 56.0, 59.0, "Solid fan perimeter", 7)
    ),
    "Perforated fan annulus", 9
)

fan_holes = mul(
    mul(
        inverse(
            remap(hole_distance, 1.84, 2.44, "Punched vent edges", 9)
        ),
        fan_annulus
    ),
    fan_mask, "Rear cooling apertures", 11
)

weathered_color = mix(
    fan_holes,
    weathered_color,
    (0.004, 0.006, 0.007, 1.0),
    "Shadow behind fan guard", 22
)

# Salt bloom and dried bilge residue.

salt_distribution = remap(
    add(
        mul(fine, 0.52),
        mul(grain, 0.48)
    ),
    0.455, 0.669, "Broken salt deposits", 11
)

salt_source = add(
    add(
        mul(tide_line, 0.80),
        mul(low_zone, 0.095)
    ),
    add(
        mul(cavity, 0.22),
        mul(edge_mask, 0.038)
    ),
    "Mineral accumulation sites", 13
)

salt = saturate(
    mul(
        mul(salt_source, salt_distribution),
        inverse(mul(plate_mask, 0.93))
    ),
    "Salt and dried water stains", 15
)

mineral_color = mix(
    islands,
    (0.240, 0.256, 0.226, 1.0),
    (0.465, 0.477, 0.425, 1.0),
    "Off-white marine mineral crust", 16
)

weathered_color = mix(
    mul(salt, 0.65),
    weathered_color,
    mineral_color,
    "Dried mineral bloom", 23
)

# The empty plate retains a clean, nearly uniform face for flat decals.

plate_grain = mix(
    scratch_noise,
    (0.277, 0.315, 0.319, 1.0),
    (0.368, 0.399, 0.395, 1.0),
    "Brushed blank identification plate", 14
)

weathered_color = mix(
    plate_mask,
    weathered_color, plate_grain,
    "Clean data-plate face", 24
)

joint_grime = saturate(
    add(
        add(
            mul(cavity, 0.69),
            mul(flange_joint, 0.79)
        ),
        add(
            mul(inlet_seat, 0.65),
            mul(hose_valleys, 0.18)
        )
    ),
    "Accumulated joint dirt", 16
)

dirt_color = color_multiply(
    weathered_color,
    (0.26, 0.235, 0.189, 1.0),
    "Dark brown trapped grime", 25
)

weathered_color = mix(
    joint_grime, weathered_color, dirt_color,
    "Worked-in dirt and recess shadows", 26
)

oiled_color = color_multiply(
    weathered_color,
    (0.39, 0.36, 0.275, 1.0),
    "Spent lubricating oil", 27
)

final_color = mix(
    mul(oil_mask, inverse(plate_mask)),
    weathered_color, oiled_color,
    "Wet steel and grease staining", 28
)


# ---------------------------------------------------------------------
# Metallic response
# ---------------------------------------------------------------------

metallic_response = add(
    stock_metal,
    mul(
        exposed,
        sub(0.87, stock_metal),
        "Bare iron metallic response", 17
    ),
    "Paint and substrate metal", 18
)

metallic_response = mul(
    metallic_response,
    inverse(mul(rust, 0.96)),
    "Oxide loses metallic reflection", 19
)

metallic_response = mul(
    metallic_response,
    inverse(mul(salt, 0.87)),
    "Mineral-covered metal", 20
)

metallic_response = mul(
    metallic_response,
    inverse(
        maximum(
            mul(slots, 0.91),
            mul(fan_holes, 0.98)
        )
    ),
    "Dark recessed holes", 21
)

metallic_response = saturate(
    mul(
        metallic_response,
        inverse(mul(oil_mask, 0.43))
    ),
    "Final metallic", 23
)


# ---------------------------------------------------------------------
# Roughness response
# ---------------------------------------------------------------------

rough_variation = add(
    mul(sub(grain, 0.5), 0.215),
    mul(sub(broad, 0.5), 0.15),
    "Uneven old finish", 11
)

roughness = add(
    stock_rough, rough_variation,
    "Surface-specific roughness", 12
)

roughness = add(
    roughness,
    mul(rust, 0.29),
    "Dry rough scale", 18
)

roughness = add(
    roughness,
    add(
        mul(salt, 0.245),
        mul(joint_grime, 0.10)
    ),
    "Dry salts and ingrained debris", 19
)

roughness = sub(
    roughness,
    mul(
        mul(edge_mask, inverse(rust)),
        mul(add(all_paint, steel_mask), 0.084)
    ),
    "Contact-polished high points", 20
)

roughness = sub(
    roughness,
    mul(oil_mask, 0.285),
    "Oil film gloss", 21
)

roughness = sub(
    roughness,
    mul(
        mul(low_zone, inverse(rust)),
        0.084
    ),
    "Residual bilge dampness", 22
)

roughness = add(
    roughness,
    add(
        mul(slots, 0.31),
        mul(fan_holes, 0.27)
    ),
    "Rough shadowed recesses", 23
)

roughness = minimum(
    maximum(roughness, 0.145, "Minimum working gloss", 24),
    0.925, "Final roughness", 25
)


# ---------------------------------------------------------------------
# Normal detail
# ---------------------------------------------------------------------

# Casting tooth, paint film, fine abrasion and corrosion pitting.
# The blank plate and stainless hardware receive much finer grain.

cast_tooth = mul(
    sub(grain, 0.5),
    add(
        mul(all_paint, 0.72),
        mul(rust, 0.81)
    ),
    "Sand-cast texture", 18
)

fine_tooth = mul(
    sub(micro, 0.5),
    add(
        0.10,
        add(
            mul(all_paint, 0.23),
            mul(rubber_mask, 0.20)
        )
    ),
    "Fine surface tooth", 17
)

pit_field = mul(
    rust,
    remap(fine, 0.54, 0.714, "Individual oxide pits", 15),
    "Iron pitting", 18
)

micro_height = add(
    add(cast_tooth, fine_tooth),
    sub(
        mul(salt, 0.48),
        mul(pit_field, 0.80)
    ),
    "Casting and corrosion height", 20
)

micro_normal = bump(
    micro_height, 0.39, 0.00029,
    "Cast surface and pitted steel", 21
)

paint_height = sub(
    mul(inverse(exposed), all_paint),
    add(
        mul(scuff_mask, 0.26),
        mul(flange_joint, 0.81)
    ),
    "Broken paint thickness and joints", 21
)

paint_normal = bump(
    paint_height, 0.50, 0.00024,
    "Chipped enamel film", 22, micro_normal
)

reinforcement_height = add(
    mul(hose_ribs, 0.94),
    mul(
        mul(hose_mask, grain),
        0.038
    ),
    "Wire-wound rubber relief", 22
)

hose_normal = bump(
    reinforcement_height, 0.82, 0.00148,
    "Reinforced hose profile", 23, paint_normal
)

pressed_height = sub(
    mul(band_edge, 0.22),
    add(
        mul(slots, 0.81),
        mul(fan_holes, 0.95)
    ),
    "Pressed steel recess height", 23
)

pressed_normal = bump(
    pressed_height, 0.76, 0.00086,
    "Clamp slots and fan punches", 24, hose_normal
)

brushed_height = mul(
    sub(scratch_noise, 0.5),
    add(
        mul(all_stainless, 0.70),
        add(
            mul(plate_mask, 0.30),
            mul(steel_mask, 0.31)
        )
    ),
    "Fine metal brushing", 23
)

final_normal = bump(
    brushed_height, 0.23, 0.000081,
    "Machined metal grain", 25, pressed_normal
)


# ---------------------------------------------------------------------
# Single Principled surface
# ---------------------------------------------------------------------

principled = node(
    'ShaderNodeBsdfPrincipled',
    "Atlantic machinery finish",
    30
)

put(principled.inputs['Base Color'], final_color)
put(principled.inputs['Metallic'], metallic_response)
put(principled.inputs['Roughness'], roughness)
put(principled.inputs['Normal'], final_normal)

output = node(
    'ShaderNodeOutputMaterial',
    "BilgePump surface",
    32
)
links.new(principled.outputs['BSDF'], output.inputs['Surface'])

mesh.materials.append(material)

for polygon in mesh.polygons:
    polygon.material_index = 0

mesh.update()

# All visible geometry belongs to BilgePump.
# The object origin remains at the centre of the mounting underside.
# Final evaluated geometry has no modifiers or separate moving parts.

assert len(mesh.loop_triangles) <= 3000
assert min(v.co.z for v in mesh.vertices) >= -0.000001
assert len(mesh.materials) == 1

bpy.context.view_layer.objects.active = pump
pump.select_set(True)
