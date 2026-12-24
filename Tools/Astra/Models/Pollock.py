import bpy
import bmesh
import math
import mathutils
import random

random.seed(730219)
rng = random.Random(730219)

pi = math.pi
tau = 2.0 * pi
sin = math.sin
cos = math.cos
sqrt = math.sqrt
Vector = mathutils.Vector

# All dimensions are in metres.
# The nose is the origin. The longitudinal axis is positive Y.

verts = []
fields = []
faces = []
regions = []
details = []
sharp_edges = set()

SKIN = 0
EYE = 1
NOSTRIL = 2
MOUTH = 3
TONGUE = 4
TOOTH = 5
FIN = 6
PELVIC = 7

def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))

def lerp(a, b, t):
    return a + (b - a) * t

def smoothstep(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)

def vertex(x, y, z, a=0.0, b=0.0, c=0.0):
    i = len(verts)
    verts.append((float(x), float(y), float(z)))
    fields.append((float(a), float(b), float(c)))
    return i

def face(ids, region=SKIN, detail=1.0):
    ids = tuple(ids)
    if len(set(ids)) < 3:
        return
    faces.append(ids)
    regions.append(float(region))
    details.append(float(detail))

def sharp(a, b):
    sharp_edges.add(tuple(sorted((a, b))))

def bridge(a, b, region=SKIN, detail=1.0, closed=True):
    n = len(a)
    assert n == len(b)
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        face((a[i], a[j], b[j], b[i]), region, detail)

def fan(ring, center, region=SKIN, detail=1.0):
    for i in range(len(ring)):
        face((center, ring[i], ring[(i + 1) % len(ring)]),
             region, detail)

def hermite(values, x):
    if x <= 0.0:
        return values[0]
    if x >= len(values) - 1:
        return values[-1]
    i = int(math.floor(x))
    t = x - i
    p0 = values[max(0, i - 1)]
    p1 = values[i]
    p2 = values[i + 1]
    p3 = values[min(len(values) - 1, i + 2)]
    m1 = 0.5 * (p2 - p0)
    m2 = 0.5 * (p3 - p1)
    return ((2*t*t*t - 3*t*t + 1)*p1 +
            (t*t*t - 2*t*t + t)*m1 +
            (-2*t*t*t + 3*t*t)*p2 +
            (t*t*t - t*t)*m2)

def profile_value(table, y, column):
    if y <= table[0][0]:
        return table[0][column]
    if y >= table[-1][0]:
        return table[-1][column]
    i = 0
    while i + 1 < len(table) and table[i + 1][0] < y:
        i += 1
    a = table[i]
    b = table[i + 1]
    p = table[max(0, i - 1)]
    q = table[min(len(table) - 1, i + 2)]
    h = b[0] - a[0]
    t = (y - a[0]) / h
    m0 = (b[column] - p[column]) / (b[0] - p[0]) * h
    m1 = (q[column] - a[column]) / (q[0] - a[0]) * h
    if abs(b[column] - a[column]) < 1e-10:
        m0 = m1 = 0.0
    return ((2*t*t*t - 3*t*t + 1)*a[column] +
            (t*t*t - 2*t*t + t)*m0 +
            (-2*t*t*t + 3*t*t)*b[column] +
            (t*t*t - t*t)*m1)

# --------------------------------------------------------------------
# Axial body. The trunk has 32 transverse stations at 12 mm spacing.
# --------------------------------------------------------------------

N = 20
Y0 = 0.145
DY = 0.012

def station(i):
    return Y0 + DY * i

# Y, lateral radius, vertical radius.
body_profile = [
    (0.064, 0.0264, 0.0360),
    (0.074, 0.0285, 0.0395),
    (0.085, 0.0308, 0.0431),
    (0.100, 0.0337, 0.0480),
    (0.116, 0.0360, 0.0525),
    (0.131, 0.0375, 0.0566),
    (0.145, 0.0387, 0.0593),
    (0.169, 0.0400, 0.0632),
    (0.193, 0.0408, 0.0653),
    (0.217, 0.0410, 0.0660),
    (0.241, 0.0406, 0.0655),
    (0.277, 0.0390, 0.0625),
    (0.313, 0.0360, 0.0578),
    (0.349, 0.0325, 0.0510),
    (0.385, 0.0280, 0.0438),
    (0.421, 0.0228, 0.0353),
    (0.457, 0.0169, 0.0262),
    (0.481, 0.0133, 0.0203),
    (0.505, 0.0107, 0.0179),
    (0.517, 0.0083, 0.0171),
]

def body_width(y):
    return min(0.041, profile_value(body_profile, y, 1))

def body_height(y):
    return min(0.066, profile_value(body_profile, y, 2))

def make_body_ring(y, shift=0.0):
    w = body_width(y)
    h = body_height(y)
    ring = []
    for k in range(N):
        t = tau * k / N
        t += shift * sin(t)
        s = sin(t)
        c = cos(t)
        # Slightly fuller dorsal shoulders and a softer ventral section.
        shape = 1.0 + 0.045*c*c + 0.032*c
        x = w * s * shape
        if abs(s) < 1e-10:
            x = 0.0
        if abs(c) < 1e-10:
            x = math.copysign(w, s)
        ring.append(vertex(x, y, h*c, c, 0.0, 0.0))
    return ring

head_stations = [
    (0.064, 0.425),
    (0.074, 0.335),
    (0.085, 0.238),
    (0.100, 0.145),
    (0.116, 0.077),
    (0.131, 0.030),
    (0.145, 0.000),
]

head_rings = [make_body_ring(y, shift) for y, shift in head_stations]

for a, b in zip(head_rings, head_rings[1:]):
    bridge(a, b, SKIN, 3.4)

trunk = [head_rings[-1]]
for i in range(1, 32):
    r = make_body_ring(station(i))
    bridge(trunk[-1], r, SKIN, 1.0)
    trunk.append(r)

stem_cap = vertex(0.0, station(31), 0.0, 0.0)
fan(trunk[-1], stem_cap, SKIN, 1.0)

# --------------------------------------------------------------------
# Separate upper and lower jaw surfaces joined at the mouth corners.
# --------------------------------------------------------------------

# Foremost Y, lateral Y, half-width, pole Z, corner Z.
upper_profile = [
    (0.0048, 0.0237, 0.0134,  0.0062, -0.0057),
    (0.0063, 0.0260, 0.0147,  0.0092, -0.0062),
    (0.0130, 0.0320, 0.0163,  0.0133, -0.0078),
    (0.0230, 0.0390, 0.0188,  0.0197, -0.0097),
    (0.0360, 0.0470, 0.0214,  0.0265, -0.0115),
    (0.0500, 0.0550, 0.0236,  0.0315, -0.0131),
]
lower_profile = [
    (0.0000, 0.0229, 0.0138,  0.0000, -0.0098),
    (0.0018, 0.0252, 0.0150, -0.0039, -0.0105),
    (0.0095, 0.0314, 0.0169, -0.0124, -0.0119),
    (0.0210, 0.0386, 0.0194, -0.0218, -0.0131),
    (0.0350, 0.0466, 0.0216, -0.0287, -0.0141),
    (0.0490, 0.0548, 0.0237, -0.0328, -0.0147),
]

upper = []
lower = []

for f in range(6):
    urow = []
    lrow = []
    for j in range(-5, 6):
        t = j * pi / 10.0
        s = sin(t)
        c = cos(t)
        ss = s * s
        for is_upper, table, row in (
            (True, upper_profile, urow),
            (False, lower_profile, lrow)
        ):
            yc, ye, w, zc, ze = table[f]
            y = lerp(yc, ye, ss)
            blend = smoothstep(0.0, 5.0, f)
            shape = lerp(1.0-ss, c, blend)
            z = lerp(ze, zc, shape)
            x = w*s*(1.0 + 0.07*blend*c)
            if j == 0:
                x = 0.0
            if not is_upper and f == 0 and j == 0:
                y, z = 0.0, 0.0
            a = z / max(0.015, 0.017 + y * 0.31)
            lip = [1.0, 0.77, 0.16, 0.0, 0.0, 0.0][f]
            row.append(vertex(x, y, z, clamp(a, -1.0, 1.0), lip, 0.0))
    upper.append(urow)
    lower.append(lrow)

upper.append([head_rings[0][j % N] for j in range(-5, 6)])
lower.append([head_rings[0][(10-j) % N] for j in range(-5, 6)])

for f in range(6):
    bridge(upper[f], upper[f+1], SKIN, 3.8, False)
    bridge(lower[f], lower[f+1], SKIN, 3.8, False)

# Save the external surface for exact placement of cheek anatomy.
external_faces = list(faces)
surface_triangles = []

for poly in external_faces:
    for i in range(1, len(poly)-1):
        points = [verts[k] for k in (poly[0], poly[i], poly[i+1])]
        if min(p[0] for p in points) < -1e-7:
            continue
        if min(p[1] for p in points) > 0.260:
            continue
        a, b, c = points
        d = ((b[2]-c[2])*(a[1]-c[1]) +
             (c[1]-b[1])*(a[2]-c[2]))
        if abs(d) > 1e-13:
            surface_triangles.append((a, b, c, d))

def surface_x(y, z):
    best = -1.0
    for a, b, c, d in surface_triangles:
        u = ((b[2]-c[2])*(y-c[1]) +
             (c[1]-b[1])*(z-c[2])) / d
        if u < -1e-6 or u > 1.000001:
            continue
        v = ((c[2]-a[2])*(y-c[1]) +
             (a[1]-c[1])*(z-c[2])) / d
        w = 1.0-u-v
        if v >= -1e-6 and w >= -1e-6:
            best = max(best, u*a[0]+v*b[0]+w*c[0])
    if best >= 0.0:
        return best
    h = body_height(max(0.064, y))
    return body_width(max(0.064, y))*sqrt(max(0.0, 1.0-(z/h)**2))

# The oral cavity is a continuous return of the lip boundary.
lip_boundary = (
    upper[0][:]
    + [upper[i][-1] for i in range(1, 7)]
    + [lower[i][-1] for i in range(5, 0, -1)]
    + list(reversed(lower[0]))
    + [lower[i][0] for i in range(1, 7)]
    + [upper[i][0] for i in range(5, 0, -1)]
)
assert len(lip_boundary) == 44

oral_a = []
oral_b = []
oral_c = []

for k, vi in enumerate(lip_boundary):
    x, y, z = verts[vi]
    angle = tau * (k-5) / 44.0
    sa, ca = sin(angle), cos(angle)
    front = 1.0-smoothstep(0.018, 0.061, y)
    ax = x * (0.905 + 0.035*(1.0-front))
    ay = y + 0.0010 + 0.0018*front
    az = z - 0.00086*ca
    oral_a.append(vertex(ax, ay, az, 0.13, 0.0, 0.0))

    cx = 0.0142 * sa
    cy = 0.0730 + 0.0018*ca
    cz = -0.0088 + 0.0096*ca

    bx = lerp(ax, cx, 0.37)
    by = lerp(ay, cy, 0.37)
    bz = lerp(az, cz, 0.37) + 0.0045*ca*front
    oral_b.append(vertex(bx, by, bz, 0.57, 0.0, 0.0))
    oral_c.append(vertex(cx, cy, cz, 0.96, 0.0, 0.0))

bridge(lip_boundary, oral_a, MOUTH, 4.0)
bridge(oral_a, oral_b, MOUTH, 3.8)
bridge(oral_b, oral_c, MOUTH, 3.0)
throat = vertex(0.0, 0.077, -0.009, 1.0)
fan(oral_c, throat, MOUTH, 2.8)

# Small, low tongue seated in the oral floor.
tongue_rows = []
for y, w, z, h in [
    (0.0120, 0.0045, -0.0054, 0.0022),
    (0.0230, 0.0085, -0.0088, 0.0045),
    (0.0370, 0.0070, -0.0130, 0.0042),
]:
    row = []
    for j in range(7):
        t = tau*j/7.0
        row.append(vertex(w*sin(t), y, z+h*cos(t),
                          0.5+0.5*cos(t), 0.0, 0.0))
    tongue_rows.append(row)

bridge(tongue_rows[0], tongue_rows[1], TONGUE, 3.5)
bridge(tongue_rows[1], tongue_rows[2], TONGUE, 3.5)
fan(tongue_rows[0], vertex(0, 0.0092, -0.0049, 0.7),
    TONGUE, 3.5)
fan(tongue_rows[-1], vertex(0, 0.0470, -0.0160, 0.3),
    TONGUE, 3.5)

# Minute, irregular conical teeth, entirely behind the upper lip.
for k in (1, 2, 3, 4, 6, 7, 8, 9):
    a = Vector(verts[oral_a[k]])
    b = Vector(verts[oral_b[k]])
    p = a.lerp(b, rng.uniform(0.13, 0.22))
    radius = rng.uniform(0.00032, 0.00046)
    root = []
    for j in range(4):
        t = tau*j/4
        root.append(vertex(p.x+radius*cos(t),
                           p.y+radius*sin(t),
                           p.z+0.00035, 0.0))
    face(root, TOOTH, 3.0)
    tip = vertex(p.x*0.985, p.y+0.00046,
                 p.z-rng.uniform(0.00095, 0.00145), 1.0)
    fan(root, tip, TOOTH, 3.0)

# Vestigial chin barbel.
barbel = []
for y, z, radius in [
    (0.0150, -0.0161, 0.00083),
    (0.0158, -0.0183, 0.00049),
]:
    row = []
    for j in range(4):
        t = tau*j/4
        row.append(vertex(radius*cos(t), y+radius*sin(t), z,
                          -0.95, 0.2, 0.0))
    barbel.append(row)
bridge(barbel[0], barbel[1], SKIN, 2.5)
fan(barbel[0], vertex(0, 0.015, -0.0156, -0.95), SKIN, 2.5)
fan(barbel[-1], vertex(0, 0.0166, -0.0193, -0.98), SKIN, 2.5)

# --------------------------------------------------------------------
# Eyes, orbital rims, nostrils, cheeks and free opercular margins.
# --------------------------------------------------------------------

for side in (-1, 1):
    ey = 0.0684
    ez = 0.0162
    eye_rows = []
    segments = 22

    # Radius, projection from the skin, radial material coordinate.
    for radius, lift, mat_radius in [
        (0.01330, -0.00135, 1.270),
        (0.01205,  0.00086, 1.155),
        (0.01112,  0.00124, 1.065),
        (0.01045,  0.00069, 1.000),
        (0.00935,  0.00158, 0.895),
        (0.00585,  0.00289, 0.560),
    ]:
        row = []
        for j in range(segments):
            t = tau*j/segments
            dy = radius*cos(t)*0.972
            dz = radius*sin(t)*0.958
            y = ey + dy
            z = ez + dz
            x = surface_x(y, z) + lift
            row.append(vertex(side*x, y, z,
                              mat_radius*cos(t),
                              mat_radius*sin(t), float(side)))
        eye_rows.append(row)

    for a, b in zip(eye_rows, eye_rows[1:]):
        bridge(a, b, EYE, 5.0)
    fan(eye_rows[-1],
        vertex(side*(surface_x(ey, ez)+0.00348),
               ey, ez, 0.0, 0.0, float(side)),
        EYE, 5.0)
    fan(eye_rows[0],
        vertex(side*(surface_x(ey, ez)-0.0037),
               ey, ez, 1.35, 0.0, float(side)),
        EYE, 3.0)

    # Paired incurrent and excurrent openings.
    for ny, nz, ry, rz, angle in [
        (0.0427, 0.0110, 0.00213, 0.00148, 0.33),
        (0.0495, 0.0137, 0.00253, 0.00136, -0.50),
    ]:
        rows = []
        for scale, lift, dark in [
            (1.20, -0.00065, 0.0),
            (1.00,  0.00069, 0.12),
            (0.64,  0.00030, 0.95),
        ]:
            row = []
            for j in range(8):
                t = tau*j/8
                yy = ry*cos(t)*scale
                zz = rz*sin(t)*scale
                y = ny + yy*cos(angle) - zz*sin(angle)
                z = nz + yy*sin(angle) + zz*cos(angle)
                x = surface_x(y, z) + lift
                if scale == 1.0:
                    x += 0.00025*(0.5+0.5*sin(t))
                row.append(vertex(side*x, y, z, dark, z/0.032, 0.0))
            rows.append(row)
        bridge(rows[0], rows[1], NOSTRIL, 4.1)
        bridge(rows[1], rows[2], NOSTRIL, 4.1)
        fan(rows[-1],
            vertex(side*(surface_x(ny, nz)-0.00013),
                   ny, nz, 1.0, nz/0.032, 0.0),
            NOSTRIL, 4.1)
        fan(rows[0],
            vertex(side*(surface_x(ny, nz)-0.0012),
                   ny, nz, 0.0, nz/0.032, 0.0),
            NOSTRIL, 3.0)

    # Broad operculum. Its underside turns inward before the gill bed,
    # creating a real free posterior lip and a narrow recessed aperture.
    oy = 0.1128
    oz = -0.0034
    operculum = []
    seg = 18
    for layer in range(5):
        row = []
        for j in range(seg):
            t = tau*j/seg
            ct, st = cos(t), sin(t)
            yy = (0.0353*ct + 0.0044*st
                  - 0.0053*max(0.0, -st)**2)
            zz = 0.0420*st + 0.0026*ct
            lift_mask = smoothstep(-0.24, 0.85, ct-0.16*st)
            radius = [0.615, 1.0, 0.975, 1.025, 1.044][layer]
            y = oy + radius*yy
            z = oz + radius*zz
            if layer == 0:
                lift = 0.00168 + 0.00046*lift_mask
                shadow = 0.0
            elif layer == 1:
                lift = 0.00042 + 0.00286*lift_mask
                shadow = 0.045
            elif layer == 2:
                lift = 0.00016 + 0.00150*lift_mask
                shadow = 0.38 + 0.56*lift_mask
            elif layer == 3:
                lift = 0.00016
                shadow = 0.18 + 0.75*lift_mask
            else:
                lift = -0.00115
                shadow = 0.0
            row.append(vertex(side*(surface_x(y, z)+lift), y, z,
                              z/body_height(y), 0.0, shadow))
        operculum.append(row)

    for a, b in zip(operculum, operculum[1:]):
        bridge(a, b, SKIN, 3.65)
    fan(operculum[0],
        vertex(side*(surface_x(oy, oz)+0.00195),
               oy, oz, oz/body_height(oy), 0.0, 0.0),
        SKIN, 3.65)
    fan(operculum[-1],
        vertex(side*(surface_x(oy, oz)-0.0045),
               oy, oz, oz/body_height(oy), 0.0, 0.0),
        SKIN, 2.5)

    # Smooth anterior cheek plate.
    cy = 0.0825
    cz = -0.0096
    cheek = []
    for radius, lift in [
        (0.59, 0.00148),
        (1.00, 0.00066),
        (1.045, -0.00095),
    ]:
        row = []
        for j in range(14):
            t = tau*j/14
            ct, st = cos(t), sin(t)
            y = cy + radius*(0.0230*ct + 0.0049*st)
            z = cz + radius*(0.0217*st + 0.0043*ct)
            h = body_height(max(0.064, y))
            row.append(vertex(side*(surface_x(y, z)+lift), y, z,
                              z/h, 0.0, 0.0))
        cheek.append(row)

    bridge(cheek[0], cheek[1], SKIN, 3.6)
    bridge(cheek[1], cheek[2], SKIN, 3.6)
    fan(cheek[0],
        vertex(side*(surface_x(cy, cz)+0.00157),
               cy, cz, cz/body_height(cy), 0.0, 0.0),
        SKIN, 3.6)
    fan(cheek[-1],
        vertex(side*(surface_x(cy, cz)-0.0030),
               cy, cz, 0.0, 0.0, 0.0),
        SKIN, 2.5)

# --------------------------------------------------------------------
# Solid, tapered fin construction.
# Each side is a series of cross-cut strips. The final strip has extra
# vertices at individual ray tips and the intervening membrane dips.
# --------------------------------------------------------------------

def connect_strips(row_a, row_b, region, detail):
    # Rows contain (longitudinal parameter, vertex index).
    i = 0
    j = 0
    while i < len(row_a)-1 or j < len(row_b)-1:
        a = row_a[i][1]
        b = row_b[j][1]
        if i == len(row_a)-1:
            face((a, b, row_b[j+1][1]), region, detail)
            j += 1
        elif j == len(row_b)-1:
            face((a, b, row_a[i+1][1]), region, detail)
            i += 1
        else:
            ua = row_a[i+1][0]
            ub = row_b[j+1][0]
            if abs(ua-ub) < 1e-8:
                face((a, b, row_b[j+1][1], row_a[i+1][1]),
                     region, detail)
                i += 1
                j += 1
            elif ua < ub:
                face((a, b, row_a[i+1][1]), region, detail)
                i += 1
            else:
                face((a, b, row_b[j+1][1]), region, detail)
                j += 1

def solid_sheet(front, back, region, detail=1.3):
    assert len(front) == len(back)
    for rows in (front, back):
        for a, b in zip(rows, rows[1:]):
            connect_strips(a, b, region, detail)

    def rim(a, b, hard=True):
        assert len(a) == len(b)
        for i in range(len(a)-1):
            face((a[i], a[i+1], b[i+1], b[i]), region, detail)
            if hard:
                sharp(a[i], a[i+1])
                sharp(b[i], b[i+1])

    rim([v for u, v in front[0]], [v for u, v in back[0]])
    rim([v for u, v in front[-1]], [v for u, v in back[-1]])
    rim([r[0][1] for r in front], [r[0][1] for r in back])
    rim([r[-1][1] for r in front], [r[-1][1] for r in back])

def scalloped_parameters(n, leading, rays_per_interval):
    points = []
    for i in range(leading):
        points.append((float(i), 0.0, 0.0))
    phase = 0.0
    points.append((float(leading), phase, 0.0))
    for i in range(leading, n):
        count = rays_per_interval
        fractions = [0.0]
        for k in range(1, count):
            fractions.append((k+rng.uniform(-0.105, 0.105))/count)
        fractions.append(1.0)
        for k in range(count):
            a = fractions[k]
            b = fractions[k+1]
            mid = lerp(a, b, rng.uniform(0.43, 0.57))
            points.append((i+mid, phase+0.5, rng.uniform(0.72, 1.22)))
            phase += 1.0
            points.append((i+b, phase, 0.0))
    return points

def median_fin(start, heights, sign, leading, ray_count, seed_phase):
    n = len(heights)-1
    heights = [v*0.001 for v in heights]
    edge = scalloped_parameters(n, leading, ray_count)
    total_rays = (n-leading)*ray_count
    front, back = [], []

    # Edge perturbations remain smaller than the web between rays.
    edge_variation = {}
    for u, phase, dip in edge:
        edge_variation[u] = (
            rng.uniform(-0.00027, 0.00027)
            if u > leading and u < n else 0.0
        )

    def make_point(u, t, side, phase, dip, is_edge):
        y = station(start) + DY*u
        h = body_height(y)
        f = u/n
        height = hermite(heights, u)
        rear = smoothstep(n-2.15, n, u)
        base = h - 0.0036 + rear*(height*0.62+0.0029)
        tip = h + height
        if is_edge:
            tip += edge_variation[u] - dip*0.00105
        length = max(0.00125, tip-base)
        z = sign*(base + length*t)
        camber = (
            0.00132*sin(2.6*f + seed_phase)*t*t
            + 0.00088*sin(4.4*f + 0.7*seed_phase)*sin(pi*t)
        )
        # The broad immersed root narrows into a flexible membrane.
        thickness = (
            0.000255
            + 0.00295*(1.0-t)**2.35
            + 0.00056*(1.0-t)*sin(pi*f)
        )
        thickness *= 1.0-0.29*rear
        thickness *= 0.82+0.18*smoothstep(0.0, 1.0, u)
        if is_edge:
            thickness = 0.000205 + 0.000115*(1.0-clamp(dip))
        return vertex(camber+side*thickness, y, z,
                      phase, t, 0.0)

    for side, rows in ((1, front), (-1, back)):
        for t in (0.0, 0.235, 0.715):
            row = []
            for i in range(n+1):
                f = i/n
                edge_phase = max(0.0, (i-leading)*ray_count)
                root_phase = f*total_rays
                phase = lerp(root_phase, edge_phase, t**1.18)
                phase += 0.11*sin(pi*f)*sin(3.1*f+seed_phase)*(1.0-t)
                row.append((float(i),
                            make_point(float(i), t, side,
                                       phase, 0.0, False)))
            rows.append(row)
        row = []
        for u, phase, dip in edge:
            row.append((u, make_point(u, 1.0, side, phase, dip, True)))
        rows.append(row)

    solid_sheet(front, back, FIN, 1.35)

# Three separate spineless dorsal fins.
median_fin(
    2, [1.8, 18.7, 33.9, 38.8, 33.2, 24.7, 16.9, 10.9],
    1, 3, 3, 0.45
)
median_fin(
    10, [1.6, 15.5, 24.6, 25.8, 24.8, 23.4,
         21.5, 19.6, 17.5, 15.3, 12.8, 9.2],
    1, 2, 2, 2.14
)
median_fin(
    22, [1.5, 13.3, 21.1, 22.4, 20.0, 16.9, 12.8, 8.3],
    1, 2, 3, 3.72
)

# The long first anal begins under the interdorsal gap.
median_fin(
    9, [1.7, 16.5, 27.8, 30.0, 28.5, 26.1, 23.8,
        21.4, 19.0, 16.9, 14.5, 11.8, 8.1],
    -1, 2, 2, 1.73
)
median_fin(
    22, [1.5, 12.7, 20.5, 21.3, 19.0, 15.4, 11.6, 7.7],
    -1, 2, 3, 4.29
)

# --------------------------------------------------------------------
# Paired, rear-swept pectoral and pelvic fins.
# --------------------------------------------------------------------

def paired_fin(side, pelvic=False):
    if not pelvic:
        start = 0
        top = [1.5, 2.8, 2.9, 2.4, 1.3, -0.2, -2.1, -4.4, -6.5]
        bottom = [-13.0, -21.1, -25.4, -26.4, -25.1,
                  -22.2, -18.1, -12.6, -7.4]
        layers = (0.0, 0.21, 0.54, 0.815)
        leading = 1
        per_interval = 2
        region = FIN
    else:
        start = -2
        top = [-43.5, -49.4, -54.7, -59.4, -63.8, -67.9]
        bottom = [-48.5, -59.4, -67.6, -71.5, -71.9, -68.8]
        layers = (0.0, 0.33, 0.73)
        leading = 0
        per_interval = 1
        region = PELVIC

    top = [v*0.001 for v in top]
    bottom = [v*0.001 for v in bottom]
    n = len(top)-1
    edge = scalloped_parameters(n, leading, per_interval)
    total_rays = (n-leading)*per_interval
    front, back = [], []

    edge_noise = {
        u: rng.uniform(-0.00027, 0.00027)
        for u, phase, dip in edge
    }
    asym = 1.0 if side > 0 else -1.0

    def point(u, t, layer_side, phase, dip, is_edge):
        y = station(start) + DY*u
        f = u/n
        ztop = hermite(top, u)
        zbottom = hermite(bottom, u)
        if is_edge and u > 0 and u < n:
            zbottom += dip*(0.00081 if pelvic else 0.00098)
            zbottom += edge_noise[u]
        z = lerp(ztop, zbottom, t)
        if pelvic:
            x = (0.0107 + 0.0167*f + 0.0034*sin(pi*f)
                 + 0.0033*t*sin(pi*f))
            x += 0.00041*asym*sin(pi*f)
            z += 0.0007*asym*f*sin(pi*t)
            thickness = 0.00025+0.00145*(1.0-f)**2
        else:
            # The first cut is immersed beneath the operculum.
            x = (0.0358 + 0.0227*(1.0-math.exp(-3.6*f))
                 + 0.0032*f + 0.0037*t*sin(pi*f))
            x += 0.00165*sin(pi*f)*sin(pi*t)
            x += 0.00053*asym*sin(pi*f)
            z += 0.00062*asym*sin(pi*f)*t
            thickness = 0.00029+0.00265*(1.0-f)**2.4
        thickness *= 1.0-0.42*t
        if is_edge:
            thickness = 0.00020+0.00009*(1.0-clamp(dip))
        return vertex(side*x+layer_side*thickness, y, z,
                      phase, 0.25*t+0.75*f, 1.0)

    for layer_side, rows in ((1, front), (-1, back)):
        for t in layers:
            row = []
            for i in range(n+1):
                f = i/n
                phase = total_rays*(t**0.94)*(0.73+0.27*f)
                phase = lerp(phase, max(0.0, (i-leading)*per_interval),
                             t**2.8)
                row.append((float(i), point(float(i), t, layer_side,
                                             phase, 0.0, False)))
            rows.append(row)
        rows.append([(u, point(u, 1.0, layer_side, phase, dip, True))
                     for u, phase, dip in edge])

    solid_sheet(front, back, region, 1.5)

for side in (-1, 1):
    paired_fin(side, False)
    paired_fin(side, True)

# --------------------------------------------------------------------
# Broad, shallow-forked homocercal caudal fin.
# The last body cuts continue through its fleshy root.
# --------------------------------------------------------------------

tail_heights = [0.0127, 0.0158, 0.0225, 0.0325,
                0.0432, 0.0521, 0.0587]
tail_half_width = [0.0079, 0.0075, 0.0057, 0.0034,
                   0.00195, 0.00103, 0.00057]

tail_front = []
tail_back = []

edge_points = []
for i in range(41):
    q = -1.0 + i/20.0
    if i % 2:
        q += rng.uniform(-0.008, 0.008)
    a = abs(q)
    y = 0.5725 + 0.0275*(a**1.68)
    z = 0.0675*q
    if i % 2:
        y -= rng.uniform(0.00087, 0.00153)
    elif i not in (0, 40):
        y += rng.uniform(-0.00029, 0.00026)
    if i in (0, 40):
        y = 0.600
        z = -0.0675 if i == 0 else 0.0675
    edge_points.append((q, y, z, 0.5*i))

for side, rows in ((1, tail_front), (-1, tail_back)):
    for i in range(7):
        y = station(29+i)
        f = i/6.0
        row = []
        for j in range(11):
            q = -1.0 + j/5.0
            z = q*tail_heights[i]
            thickness = tail_half_width[i]*(1.0-0.54*abs(q)**2)
            thickness += 0.00015
            x = side*thickness + 0.0013*sin(q*2.7+0.3)*f*f
            phase = (q+1.0)*10.0
            row.append((q, vertex(x, y, z, phase, 0.86*f, 2.0)))
        rows.append(row)

    edge_row = []
    for q, y, z, phase in edge_points:
        x = 0.00148*sin(q*2.7+0.3)
        x += side*(0.00023+0.000065*cos(tau*phase))
        edge_row.append((q, vertex(x, y, z, phase, 1.0, 2.0)))
    rows.append(edge_row)

solid_sheet(tail_front, tail_back, FIN, 1.6)

# --------------------------------------------------------------------
# Build a single mesh. Closed components retain their real thickness.
# --------------------------------------------------------------------

triangle_count = sum(len(f)-2 for f in faces)
assert triangle_count <= 6000, "Triangle budget exceeded: %d" % triangle_count

mesh = bpy.data.meshes.new("Pollock")
mesh.from_pydata(verts, [], faces)
mesh.update()

field_attr = mesh.attributes.new("anatomy", 'FLOAT_VECTOR', 'POINT')
for i, data in enumerate(fields):
    field_attr.data[i].vector = data

region_attr = mesh.attributes.new("tissue", 'FLOAT', 'FACE')
detail_attr = mesh.attributes.new("detail", 'FLOAT', 'FACE')
for i in range(len(faces)):
    region_attr.data[i].value = regions[i]
    detail_attr.data[i].value = details[i]

bm = bmesh.new()
bm.from_mesh(mesh)
bm.verts.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.faces.ensure_lookup_table()

for e in bm.edges:
    assert len(e.link_faces) == 2, "Open surface in Pollock mesh"

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))

# Check orientation independently for each closed shell.
remaining = set(bm.faces)
while remaining:
    first = remaining.pop()
    component = [first]
    stack = [first]
    while stack:
        f = stack.pop()
        for e in f.edges:
            for adjacent in e.link_faces:
                if adjacent in remaining:
                    remaining.remove(adjacent)
                    component.append(adjacent)
                    stack.append(adjacent)
    volume6 = 0.0
    for f in component:
        p = f.verts[0].co
        for i in range(1, len(f.verts)-1):
            q = f.verts[i].co
            r = f.verts[i+1].co
            volume6 += p.dot(q.cross(r))
    if volume6 < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)

for f in bm.faces:
    f.smooth = True

for e in bm.edges:
    key = tuple(sorted((e.verts[0].index, e.verts[1].index)))
    if key in sharp_edges:
        e.smooth = False

bm.to_mesh(mesh)
bm.free()
mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= 6000
assert abs(min(v.co.y for v in mesh.vertices)) < 1e-7
assert abs(max(v.co.y for v in mesh.vertices)-0.600) < 1e-6

obj = bpy.data.objects.new("Pollock", mesh)
bpy.context.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)
obj["triangle_count"] = len(mesh.loop_triangles)
obj["texture_resolution"] = 1024
obj["atlas_minimum_coverage"] = 0.60
obj["atlas_weight_attribute"] = "detail"
obj["length_m"] = 0.600
obj["body_depth_m"] = 0.132
obj["body_thickness_m"] = 0.082

# --------------------------------------------------------------------
# A single bakeable Principled material.
# Point attributes supply anatomical coordinates. Object-space noise
# gives the two flanks independent natural variation without UVs.
# --------------------------------------------------------------------

mat = bpy.data.materials.new("Pollock_Wet_Atlantic")
mat.use_nodes = True
mat.diffuse_color = (0.20, 0.235, 0.188, 1.0)
mat.metallic = 0.025
mat.roughness = 0.185
mesh.materials.append(mat)

nt = mat.node_tree
nt.nodes.clear()
nodes = nt.nodes
links = nt.links

layout_x = -3000
layout_y = 1300
node_count = 0

def node(kind, label=""):
    global node_count
    n = nodes.new(kind)
    if label:
        n.label = label
    n.location = (-3100+(node_count//18)*265,
                  1800-(node_count % 18)*185)
    node_count += 1
    return n

def is_socket(value):
    return hasattr(value, "is_output")

def put(value, socket):
    if is_socket(value):
        links.new(value, socket)
    else:
        socket.default_value = value

def math_node(operation, a, b=None, c=None, label=""):
    n = node("ShaderNodeMath", label)
    n.operation = operation
    put(a, n.inputs[0])
    if b is not None:
        put(b, n.inputs[1])
    if c is not None:
        put(c, n.inputs[2])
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

def power(a, b):
    return math_node('POWER', a, b)

def saturate(a):
    return minimum(maximum(a, 0.0), 1.0)

def mix_value(f, a, b):
    return add(a, mul(f, sub(b, a)))

def smooth_range(value, a, b):
    n = node("ShaderNodeMapRange")
    n.data_type = 'FLOAT'
    n.interpolation_type = 'SMOOTHSTEP'
    n.clamp = True
    put(value, n.inputs['Value'])
    put(a, n.inputs['From Min'])
    put(b, n.inputs['From Max'])
    n.inputs['To Min'].default_value = 0.0
    n.inputs['To Max'].default_value = 1.0
    return n.outputs['Result']

def rgb(c):
    return (c[0], c[1], c[2], 1.0)

def color_mix(f, a, b, label=""):
    n = node("ShaderNodeMixRGB", label)
    n.blend_type = 'MIX'
    n.use_clamp = False
    put(f, n.inputs[0])
    put(a, n.inputs[1])
    put(b, n.inputs[2])
    return n.outputs[0]

def color_scale(color, value):
    n = node("ShaderNodeMixRGB")
    n.blend_type = 'MULTIPLY'
    n.inputs[0].default_value = 1.0
    put(color, n.inputs[1])
    put(value, n.inputs[2])
    return n.outputs[0]

def vector_op(operation, a, b=None):
    n = node("ShaderNodeVectorMath")
    n.operation = operation
    put(a, n.inputs[0])
    if b is not None:
        put(b, n.inputs[1])
    if operation in ('LENGTH', 'DISTANCE', 'DOT_PRODUCT'):
        return n.outputs['Value']
    return n.outputs['Vector']

def combine(x, y, z):
    n = node("ShaderNodeCombineXYZ")
    put(x, n.inputs[0])
    put(y, n.inputs[1])
    put(z, n.inputs[2])
    return n.outputs[0]

def separate(v):
    n = node("ShaderNodeSeparateXYZ")
    put(v, n.inputs[0])
    return n.outputs[0], n.outputs[1], n.outputs[2]

def ramp(value, stops, label=""):
    n = node("ShaderNodeValToRGB", label)
    cr = n.color_ramp
    cr.interpolation = 'EASE'
    while len(cr.elements) > 2:
        cr.elements.remove(cr.elements[-1])
    cr.elements[0].position = stops[0][0]
    cr.elements[0].color = rgb(stops[0][1])
    cr.elements[1].position = stops[-1][0]
    cr.elements[1].color = rgb(stops[-1][1])
    for pos, col in stops[1:-1]:
        element = cr.elements.new(pos)
        element.color = rgb(col)
    put(value, n.inputs[0])
    return n.outputs['Color']

def noise(vector, scale, detail=3.0, roughness=0.58,
          distortion=0.0, label=""):
    n = node("ShaderNodeTexNoise", label)
    n.noise_dimensions = '3D'
    put(vector, n.inputs['Vector'])
    put(scale, n.inputs['Scale'])
    put(detail, n.inputs['Detail'])
    put(roughness, n.inputs['Roughness'])
    if 'Distortion' in n.inputs:
        put(distortion, n.inputs['Distortion'])
    return n.outputs['Fac']

def attribute(name, output):
    n = node("ShaderNodeAttribute", name)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name
    return n.outputs[output]

def region_mask(i):
    return math_node('COMPARE', tissue, float(i), 0.1)

tex = node("ShaderNodeTexCoord", "Metre coordinates")
position = tex.outputs['Object']
px, py, pz = separate(position)

anatomy = attribute("anatomy", "Vector")
a, b, c = separate(anatomy)
tissue = attribute("tissue", "Fac")

skin_mask = region_mask(SKIN)
eye_mask = region_mask(EYE)
nostril_mask = region_mask(NOSTRIL)
mouth_mask = region_mask(MOUTH)
tongue_mask = region_mask(TONGUE)
tooth_mask = region_mask(TOOTH)
fin_mask = region_mask(FIN)
pelvic_mask = region_mask(PELVIC)
all_fins = add(fin_mask, pelvic_mask)

# Irregular domains for pigment, mucus and scale retention.
long_domain = vector_op('MULTIPLY', position, (1.55, 0.66, 1.28))
small_domain = vector_op('MULTIPLY', position, (1.1, 0.86, 1.38))

broad = noise(long_domain, 17.0, 3.2, 0.57, 0.22,
              "Broad olive and silver variation")
middle = noise(small_domain, 56.0, 3.0, 0.62, 0.19,
               "Natural flank variation")
fine = noise(position, 208.0, 2.3, 0.58, 0.12,
             "Wet epidermis")
slime = noise(long_domain, 82.0, 3.6, 0.61, 0.38,
              "Uneven clear mucus film")
wear = noise(vector_op('ADD', long_domain, (0.41, -0.29, 0.63)),
             37.0, 3.0, 0.62, 0.35,
             "Localized scale loss")

# Countershading follows the actual cross section, including the head.
height = add(0.5, mul(a, 0.5))
height = add(height, mul(sub(broad, 0.5), 0.080))
height = add(height, mul(sub(middle, 0.5), 0.027))
height = saturate(height)

skin_color = ramp(height, [
    (0.000, (0.720, 0.765, 0.744)),
    (0.115, (0.660, 0.707, 0.693)),
    (0.265, (0.490, 0.555, 0.533)),
    (0.390, (0.345, 0.403, 0.381)),
    (0.475, (0.224, 0.274, 0.240)),
    (0.555, (0.136, 0.164, 0.119)),
    (0.655, (0.068, 0.091, 0.052)),
    (0.785, (0.032, 0.047, 0.026)),
    (0.915, (0.015, 0.024, 0.014)),
    (1.000, (0.010, 0.016, 0.010)),
], "Saithe countershading")

# Subdued warm pigment across the upper lateral musculature.
brass_band = mul(
    smooth_range(height, 0.315, 0.505),
    sub(1.0, smooth_range(height, 0.565, 0.755))
)
brass_amount = mul(brass_band, mul(0.29, smooth_range(broad, 0.20, 0.80)))
skin_color = color_mix(brass_amount, skin_color,
                       rgb((0.234, 0.230, 0.143)),
                       "Muted brassy shoulder")
pigment_variation = add(
    1.0,
    add(mul(sub(broad, 0.5), 0.235),
        mul(sub(middle, 0.5), 0.115))
)
skin_color = color_scale(skin_color, pigment_variation)

head_mask = sub(1.0, smooth_range(py, 0.117, 0.158))
cheek_mask = mul(head_mask, sub(1.0, smooth_range(a, 0.03, 0.58)))
cheek_color = ramp(height, [
    (0.00, (0.624, 0.668, 0.636)),
    (0.29, (0.443, 0.492, 0.467)),
    (0.48, (0.277, 0.325, 0.295)),
    (0.66, (0.113, 0.145, 0.098)),
    (1.00, (0.018, 0.028, 0.016)),
], "Silver cheek plate")
skin_color = color_mix(mul(cheek_mask, 0.68), skin_color, cheek_color)

# The pale, nearly straight saithe lateral line is pigment only.
line_t = saturate(div(sub(py, 0.143), 0.375))
line_z = add(
    sub(0.0077, mul(line_t, 0.0056)),
    mul(0.00062, math_node('SINE', mul(line_t, pi)))
)
line_z = add(line_z, mul(sub(broad, 0.5), 0.00049))
line_distance = absolute(sub(pz, line_z))
line_width = add(0.00107, mul(sub(middle, 0.5), 0.00028))
line = sub(1.0, smooth_range(line_distance,
                             mul(line_width, 0.58),
                             mul(line_width, 1.63)))
line = mul(line, smooth_range(py, 0.1370, 0.1500))
line = mul(line, sub(1.0, smooth_range(py, 0.499, 0.518)))
line = mul(line, sub(1.0, smooth_range(absolute(a), 0.51, 0.80)))
line_color = color_mix(broad, rgb((0.423, 0.476, 0.400)),
                       rgb((0.610, 0.647, 0.558)))
skin_color = color_mix(mul(line, 0.91), skin_color, line_color,
                       "Pale straight lateral line")

lip_color = color_mix(middle, rgb((0.178, 0.139, 0.116)),
                      rgb((0.312, 0.279, 0.225)))
skin_color = color_mix(mul(saturate(b), 0.79), skin_color, lip_color)
skin_color = color_mix(saturate(c), skin_color,
                       rgb((0.020, 0.014, 0.011)),
                       "Shadow below gill cover")

# Corneal depth is formed by the domed geometry and a radial iris.
eye_radius = vector_op('LENGTH', combine(a, b, 0.0))
eye_direction = vector_op('NORMALIZE', combine(a, b, mul(c, 0.012)))
iris_noise = noise(eye_direction, 14.0, 2.1, 0.54, 0.12,
                   "Irregular iris fibres")
iris_radius = add(eye_radius, mul(sub(iris_noise, 0.5), 0.032))
eye_color = ramp(iris_radius, [
    (0.000, (0.0012, 0.0017, 0.0015)),
    (0.380, (0.0018, 0.0023, 0.0021)),
    (0.442, (0.0030, 0.0035, 0.0032)),
    (0.470, (0.0360, 0.0290, 0.0120)),
    (0.511, (0.3430, 0.2870, 0.1280)),
    (0.603, (0.5020, 0.4710, 0.2660)),
    (0.730, (0.3540, 0.3680, 0.2510)),
    (0.836, (0.2020, 0.2220, 0.1490)),
    (0.919, (0.0470, 0.0570, 0.0360)),
    (0.976, (0.0090, 0.0140, 0.0090)),
    (1.000, (0.0140, 0.0200, 0.0140)),
], "Black pupil and yellow-silver iris")

iris_area = mul(smooth_range(eye_radius, 0.461, 0.540),
                sub(1.0, smooth_range(eye_radius, 0.83, 0.97)))
eye_color = color_scale(
    eye_color,
    add(1.0, mul(mul(sub(iris_noise, 0.5), 0.58), iris_area))
)
rim_color = color_mix(broad, rgb((0.067, 0.082, 0.049)),
                      rgb((0.151, 0.166, 0.101)))
eye_color = color_mix(smooth_range(eye_radius, 1.008, 1.09),
                      eye_color, rim_color, "Soft orbital rim")

nostril_color = color_mix(
    a,
    color_mix(middle, rgb((0.066, 0.081, 0.048)),
              rgb((0.143, 0.156, 0.095))),
    rgb((0.0055, 0.0068, 0.0049))
)

mouth_color = color_mix(
    saturate(add(mul(a, 0.92), mul(sub(middle, 0.5), 0.14))),
    rgb((0.154, 0.084, 0.075)),
    rgb((0.017, 0.010, 0.011)),
    "Dark pink-grey oral cavity"
)
tongue_color = color_mix(
    mul(a, 0.68),
    rgb((0.087, 0.043, 0.044)),
    rgb((0.224, 0.126, 0.115))
)
tooth_color = color_mix(a, rgb((0.333, 0.289, 0.216)),
                        rgb((0.558, 0.525, 0.424)))

# Flexible fin rays. The phase field follows the fan of actual tips.
ray_phase = add(a, mul(sub(middle, 0.5), 0.058))
ray_wave = add(0.5, mul(0.5, math_node('COSINE', mul(ray_phase, tau))))
ray = power(ray_wave, 3.8)
ray = mul(ray, smooth_range(b, 0.015, 0.19))
ray = mul(ray, add(0.76, mul(fine, 0.34)))

fin_color = ramp(saturate(b), [
    (0.000, (0.075, 0.092, 0.057)),
    (0.190, (0.092, 0.111, 0.073)),
    (0.480, (0.078, 0.098, 0.070)),
    (0.760, (0.058, 0.075, 0.056)),
    (1.000, (0.039, 0.051, 0.039)),
], "Dusky olive fin webs")
fin_color = color_scale(
    fin_color,
    add(0.86, add(mul(broad, 0.19), mul(middle, 0.12)))
)
fin_color = color_mix(mul(ray, 0.42), fin_color,
                      rgb((0.146, 0.164, 0.114)),
                      "Individual soft fin rays")

pelvic_color = color_mix(
    b, rgb((0.319, 0.365, 0.299)), rgb((0.141, 0.175, 0.135))
)
pelvic_color = color_mix(mul(ray, 0.35), pelvic_color,
                         rgb((0.397, 0.428, 0.335)))

base_color = skin_color
for mask, color in [
    (eye_mask, eye_color),
    (nostril_mask, nostril_color),
    (mouth_mask, mouth_color),
    (tongue_mask, tongue_color),
    (tooth_mask, tooth_color),
    (fin_mask, fin_color),
    (pelvic_mask, pelvic_color),
]:
    base_color = color_mix(mask, base_color, color)

# Very little metal response, confined to pale silver pigmentation.
silver = mul(
    sub(1.0, smooth_range(height, 0.40, 0.70)),
    smooth_range(height, 0.015, 0.23)
)
metallic = mul(skin_mask, mul(silver, 0.054))
metallic = add(metallic, mul(mul(eye_mask, iris_area), 0.022))

# The broken gloss comes from roughness and tiny normal variation.
wet_roughness = add(
    0.115,
    add(mul(slime, 0.105),
        add(mul(sub(fine, 0.5), 0.043),
            mul(sub(broad, 0.5), 0.041)))
)
wet_roughness = add(wet_roughness, mul(saturate(c), 0.035))
roughness = wet_roughness
roughness = mix_value(all_fins, roughness,
                      add(0.162, mul(slime, 0.103)))
roughness = mix_value(eye_mask, roughness,
                      mix_value(smooth_range(eye_radius, 0.99, 1.10),
                                0.058, 0.174))
roughness = mix_value(nostril_mask, roughness, 0.188)
roughness = mix_value(mouth_mask, roughness,
                      add(0.147, mul(fine, 0.054)))
roughness = mix_value(tongue_mask, roughness, 0.154)
roughness = mix_value(tooth_mask, roughness, 0.235)
roughness = minimum(maximum(roughness, 0.048), 0.315)

# Staggered, shallow overlapping cycloid-scale impressions.
# These coordinates affect the normal channel exclusively.
scale_y = add(py, mul(sub(broad, 0.5), 0.0027))
scale_y = add(scale_y, mul(sub(middle, 0.5), 0.00054))
scale_z = add(pz, mul(sub(broad, 0.5), 0.0023))
scale_z = add(scale_z, mul(sub(middle, 0.5), 0.00048))

row_coord = div(scale_z, 0.00315)
row_index = math_node('FLOOR', row_coord)
row_local = sub(math_node('FRACT', row_coord), 0.5)
row_offset = mul(math_node('MODULO', absolute(row_index), 2.0), 0.5)
column = add(div(scale_y, 0.00385), row_offset)
column = add(column, mul(sub(fine, 0.5), 0.047))
column_local = sub(math_node('FRACT', column), 0.5)

arc = sub(0.275, mul(1.22, mul(row_local, row_local)))
arc_distance = absolute(sub(column_local, arc))
scale_lip = sub(1.0, smooth_range(arc_distance, 0.022, 0.165))
scale_lip = mul(scale_lip, sub(1.0, smooth_range(absolute(row_local),
                                                0.35, 0.50)))

scale_retention = sub(1.0, smooth_range(wear, 0.645, 0.799))
scale_retention = mul(scale_retention, smooth_range(py, 0.115, 0.172))
scale_retention = mul(scale_retention,
                      sub(1.0, smooth_range(py, 0.483, 0.517)))
scale_retention = mul(scale_retention,
                      sub(1.0, smooth_range(absolute(a), 0.79, 0.985)))
scale_retention = mul(scale_retention, sub(1.0, mul(line, 0.76)))

scale_height = mul(scale_lip, scale_retention)
skin_relief = add(mul(scale_height, 0.53),
                  add(mul(fine, 0.095), mul(slime, 0.18)))
skin_relief = mul(skin_relief, skin_mask)

fin_relief = mul(all_fins, add(mul(ray, 0.93), mul(fine, 0.065)))
soft_relief = mul(add(nostril_mask, add(mouth_mask, tongue_mask)),
                  mul(fine, 0.084))
bump_height = add(skin_relief, add(fin_relief, soft_relief))

bump = node("ShaderNodeBump", "Microscopic wet scales and fin relief")
put(bump_height, bump.inputs['Height'])
bump.inputs['Strength'].default_value = 0.42
bump.inputs['Distance'].default_value = 0.00019

principled = node("ShaderNodeBsdfPrincipled", "Wet Pollachius virens")
put(base_color, principled.inputs['Base Color'])
put(metallic, principled.inputs['Metallic'])
put(roughness, principled.inputs['Roughness'])
put(bump.outputs['Normal'], principled.inputs['Normal'])

output = node("ShaderNodeOutputMaterial", "Pollock")
links.new(principled.outputs['BSDF'], output.inputs['Surface'])

principled.location = (2100, 250)
output.location = (2450, 250)
bump.location = (1800, -250)

# Keep the object ready for external atlas generation and deformation.
# No UV layer is created. FACE detail carries relative atlas weights.
mesh.update()
