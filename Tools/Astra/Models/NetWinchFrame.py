import bpy
import bmesh
import math
import random
from mathutils import Vector

# NetWinchFrame
# Metres, Z up, front -Y. Deck mounting plane at Z = 0.
# The two bearing centres share the Y axis at Z = 0.840.
# No UVs, external assets, scene-dependent shaders or unapplied modifiers.

random.seed(728431)
rng = random.Random(728431)
pi = math.pi
sin = math.sin
cos = math.cos

MATERIALS = []
FAR = 0.080


# ===========================================================================
# Material nodes
# ===========================================================================

class Surface:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()
        self.counter = 0

        self.out = self.node("ShaderNodeOutputMaterial")
        self.bsdf = self.node("ShaderNodeBsdfPrincipled")
        self.links.new(self.bsdf.outputs["BSDF"], self.out.inputs["Surface"])

        tex = self.node("ShaderNodeTexCoord")
        self.p = tex.outputs["Object"]

        xyz = self.node("ShaderNodeSeparateXYZ")
        self.connect(self.p, xyz.inputs[0])
        self.x = xyz.outputs[0]
        self.y = xyz.outputs[1]
        self.z = xyz.outputs[2]

        attr = self.node("ShaderNodeAttribute")
        attr.attribute_name = "Fabrication"
        sep = self.node("ShaderNodeSeparateXYZ")
        self.connect(attr.outputs["Color"], sep.inputs[0])
        self.a = sep.outputs[0]
        self.b = sep.outputs[1]
        self.c = sep.outputs[2]
        self.d = attr.outputs["Alpha"]

        self.index = len(MATERIALS)
        MATERIALS.append(self.mat)

    def node(self, kind):
        n = self.nodes.new(kind)
        i = self.counter
        self.counter += 1
        n.location = ((i % 14) * 205 - 2050, -(i // 14) * 245)
        return n

    def connect(self, value, socket):
        if isinstance(value, (int, float)):
            socket.default_value = float(value)
        elif isinstance(value, (tuple, list)):
            if len(value) == 3 and socket.type == 'RGBA':
                socket.default_value = (*value, 1.0)
            else:
                socket.default_value = value
        else:
            self.links.new(value, socket)

    def op(self, operation, a, b=None):
        n = self.node("ShaderNodeMath")
        n.operation = operation
        self.connect(a, n.inputs[0])
        if b is not None:
            self.connect(b, n.inputs[1])
        return n.outputs[0]

    def add(self, a, b):
        return self.op('ADD', a, b)

    def sub(self, a, b):
        return self.op('SUBTRACT', a, b)

    def mul(self, a, b):
        return self.op('MULTIPLY', a, b)

    def minimum(self, a, b):
        return self.op('MINIMUM', a, b)

    def maximum(self, a, b):
        return self.op('MAXIMUM', a, b)

    def absolute(self, a):
        return self.op('ABSOLUTE', a)

    def invert(self, a):
        return self.sub(1.0, a)

    def ramp(self, value, lo, hi):
        n = self.node("ShaderNodeMapRange")
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        self.connect(value, n.inputs[0])
        self.connect(lo, n.inputs[1])
        self.connect(hi, n.inputs[2])
        self.connect(0.0, n.inputs[3])
        self.connect(1.0, n.inputs[4])
        return n.outputs[0]

    def mix(self, factor, first, second, blend='MIX'):
        n = self.node("ShaderNodeMixRGB")
        n.blend_type = blend
        n.use_clamp = False
        self.connect(factor, n.inputs[0])
        self.connect(first, n.inputs[1])
        self.connect(second, n.inputs[2])
        return n.outputs[0]

    def vector_scale(self, p, scale):
        n = self.node("ShaderNodeVectorMath")
        n.operation = 'MULTIPLY'
        self.connect(p, n.inputs[0])
        self.connect(scale, n.inputs[1])
        return n.outputs[0]

    def noise(self, scale, detail=3.0, roughness=0.63,
              distortion=0.0, vector=None):
        n = self.node("ShaderNodeTexNoise")
        n.noise_dimensions = '3D'
        self.connect(self.p if vector is None else vector, n.inputs["Vector"])
        self.connect(scale, n.inputs["Scale"])
        self.connect(detail, n.inputs["Detail"])
        self.connect(roughness, n.inputs["Roughness"])
        self.connect(distortion, n.inputs["Distortion"])
        return n.outputs["Fac"]

    def edge_distance(self):
        return self.minimum(
            self.minimum(self.a, self.b),
            self.minimum(self.c, self.d)
        )

    def weighted(self, terms):
        result = self.mul(terms[0][0], terms[0][1])
        for value, weight in terms[1:]:
            result = self.add(result, self.mul(value, weight))
        return result

    def finish(self, color, metal, roughness, height=None,
               distance=0.0002, strength=0.25):
        self.connect(color, self.bsdf.inputs["Base Color"])
        self.connect(metal, self.bsdf.inputs["Metallic"])
        self.connect(roughness, self.bsdf.inputs["Roughness"])

        if height is not None:
            bump = self.node("ShaderNodeBump")
            self.connect(height, bump.inputs["Height"])
            self.connect(distance, bump.inputs["Distance"])
            self.connect(strength, bump.inputs["Strength"])
            self.connect(bump.outputs["Normal"], self.bsdf.inputs["Normal"])

        self.out.location = (1450, 420)
        self.bsdf.location = (1100, 420)
        return self.index


def enamel(name, fresh, faded, bias=0.0, yellow=False, cast=False):
    s = Surface(name)

    broad = s.noise(4.27, 3.5, 0.63, 0.19)
    weather = s.noise(11.8, 3.8, 0.69, 0.29)
    patches = s.noise(29.7, 3.8, 0.67, 0.36)
    chips = s.noise(121.0, 3.2, 0.72, 0.18)
    grit = s.noise(488.0, 2.6, 0.67)
    fine = s.noise(1130.0, 2.1, 0.60)

    rainvec = s.vector_scale(s.p, (103.0, 112.0, 4.2))
    rain = s.noise(1.0, 3.6, 0.66, 0.23, rainvec)
    fvec = s.vector_scale(s.p, (328.0, 297.0, 9.5))
    fine_rain = s.noise(1.0, 2.2, 0.61, 0.17, fvec)

    xabs = s.absolute(s.x)
    d = s.edge_distance()
    edge_limit = s.invert(s.ramp(d, 0.0085, 0.021))
    rub_limit = s.invert(s.ramp(d, 0.0010, 0.0085))

    # The enamel remains continuous across the central plate faces.
    fade = s.ramp(
        s.weighted([(broad, 0.61), (weather, 0.29), (patches, 0.10)]),
        0.282, 0.722
    )
    color = s.mix(fade, fresh, faded)

    # Gravity-driven runoff under the annular bearing flanges.
    radius_z = s.op(
        'SQRT',
        s.maximum(0.0, s.sub(0.122 ** 2, s.mul(xabs, xabs)))
    )
    drop = s.sub(s.sub(0.840, radius_z), s.z)
    bearing_runoff = s.mul(
        s.mul(
            s.ramp(drop, 0.001, 0.022),
            s.invert(s.ramp(drop, 0.085, 0.415))
        ),
        s.invert(s.ramp(xabs, 0.116, 0.139))
    )

    lower_lip = s.mul(
        s.ramp(s.z, 0.018, 0.105),
        s.invert(s.ramp(s.z, 0.146, 0.172))
    )
    upright_foot = s.mul(
        s.ramp(s.z, 0.183, 0.216),
        s.invert(s.ramp(s.z, 0.235, 0.445))
    )
    runoff = s.maximum(
        bearing_runoff,
        s.maximum(lower_lip, s.mul(0.42, upright_foot))
    )

    streaks = s.weighted([(rain, 0.79), (fine_rain, 0.21)])
    salt = s.mul(
        s.ramp(streaks, 0.535, 0.690),
        s.add(0.048, s.mul(0.952, runoff))
    )
    salt = s.mul(salt, s.ramp(weather, 0.275, 0.615))

    salt_color = (0.367, 0.396, 0.332)
    color = s.mix(
        s.mul(0.255 if not yellow else 0.125, salt),
        color, salt_color
    )

    # Rust wash is confined to places where runoff can originate.
    bleed = s.mul(
        s.mul(runoff, s.ramp(rain, 0.569, 0.710)),
        s.ramp(weather, 0.440, 0.695)
    )
    color = s.mix(
        s.mul(0.39, bleed), color, (0.127, 0.043, 0.013)
    )

    # Broad exposure zones interrupt abrasion along long edges.
    # Different noise frequencies control the shape of each loss.
    exposure = s.weighted([
        (broad, 0.22),
        (weather, 0.38),
        (patches, 0.24),
        (chips, 0.16)
    ])
    zone = s.ramp(exposure, 0.403, 0.605)

    crown = s.mul(
        s.ramp(s.z, 0.870, 0.988),
        s.ramp(xabs, 0.012, 0.106)
    )
    deck_damage = s.invert(s.ramp(s.z, 0.018, 0.133))

    net_side = s.mul(
        s.ramp(xabs, 0.349, 0.421),
        s.mul(
            s.ramp(s.z, 0.139, 0.171),
            s.invert(s.ramp(s.z, 0.181, 0.211))
        )
    )

    abrasion = s.add(
        s.add(s.mul(crown, 0.037), s.mul(deck_damage, 0.015)),
        s.mul(net_side, 0.037)
    )

    fracture = s.weighted([
        (weather, 0.30),
        (patches, 0.33),
        (chips, 0.25),
        (grit, 0.12)
    ])

    wear = s.add(
        s.add(
            s.sub(fracture, s.mul(d, 9.6)),
            s.mul(s.sub(zone, 0.5), 0.095)
        ),
        s.add(bias, abrasion)
    )

    # Only the outer few millimetres of eligible edges can lose paint.
    # This prevents broad triangular gussets and motor barrels from
    # becoming fields of exposed primer.
    primer = s.mul(edge_limit, s.ramp(wear, 0.515, 0.548))
    oxide = s.mul(edge_limit, s.ramp(wear, 0.556, 0.592))
    steel = s.mul(
        rub_limit,
        s.mul(
            s.ramp(wear, 0.611, 0.658),
            s.ramp(s.add(s.mul(zone, 0.60), s.mul(grit, 0.40)),
                   0.415, 0.710)
        )
    )

    primer_color = s.mix(
        s.ramp(chips, 0.263, 0.730),
        (0.077, 0.091, 0.088),
        (0.235, 0.253, 0.225)
    )
    rust_color = s.mix(
        s.ramp(s.weighted([(patches, 0.64), (chips, 0.36)]),
               0.330, 0.684),
        (0.030, 0.008, 0.003),
        (0.239, 0.066, 0.014)
    )
    steel_color = s.mix(
        s.ramp(grit, 0.300, 0.695),
        (0.115, 0.131, 0.125),
        (0.400, 0.422, 0.394)
    )

    color = s.mix(primer, color, primer_color)
    color = s.mix(oxide, color, rust_color)
    color = s.mix(steel, color, steel_color)

    # Wet deck-level steel, with broken drying boundaries.
    wet_height = s.add(s.z, s.mul(s.sub(weather, 0.5), 0.114))
    wet = s.mul(
        s.invert(s.ramp(wet_height, 0.034, 0.286)),
        s.add(0.41, s.mul(0.59, s.ramp(patches, 0.25, 0.63)))
    )

    color = s.mix(
        s.mul(wet, 0.68), color, (0.53, 0.60, 0.566), 'MULTIPLY'
    )

    rough = s.add(0.349 if not cast else 0.405, s.mul(broad, 0.182))
    rough = s.add(rough, s.mul(oxide, 0.181))
    rough = s.sub(rough, s.mul(steel, 0.205))
    rough = s.sub(rough, s.mul(wet, 0.247))
    rough = s.maximum(0.145, rough)
    metallic = s.add(0.008, s.mul(steel, 0.927))

    height = s.weighted([
        (fine, 0.115 if not cast else 0.215),
        (grit, 0.153 if not cast else 0.295),
        (chips, 0.075)
    ])
    height = s.sub(height, s.mul(primer, 0.315))
    height = s.sub(height, s.mul(oxide, 0.177))
    height = s.add(height, s.mul(oxide, s.mul(grit, 0.275)))

    return s.finish(
        color, metallic, rough, height,
        0.00042 if cast else 0.00029, 0.29
    )


GREEN = enamel(
    "01 | Deep Atlantic green - aged enamel",
    (0.0055, 0.0320, 0.0195),
    (0.0390, 0.1190, 0.0710),
    0.002
)

GREEN_DARK = enamel(
    "02 | Dark green - reinforced steel",
    (0.0045, 0.0205, 0.0140),
    (0.0240, 0.0720, 0.0460),
    -0.009, cast=True
)

YELLOW = enamel(
    "03 | Faded safety yellow - bearing guards",
    (0.615, 0.312, 0.006),
    (0.890, 0.565, 0.054),
    0.012, yellow=True
)

MOTOR = enamel(
    "04 | Graphite green - hydraulic motor casting",
    (0.0060, 0.0115, 0.0100),
    (0.0360, 0.0500, 0.0420),
    -0.020, cast=True
)


def metal_surface(name, dark, light, rough,
                  polished=False, brass=False, bore=False):
    s = Surface(name)
    old = s.noise(17.5, 3.8, 0.63, 0.21)
    pits = s.noise(174.0, 3.1, 0.68)
    grain = s.noise(907.0, 2.0, 0.58)

    if bore:
        direction = s.vector_scale(s.p, (9.0, 790.0, 9.0))
    elif polished:
        direction = s.vector_scale(s.p, (624.0, 15.0, 725.0))
    else:
        direction = s.vector_scale(s.p, (299.0, 337.0, 103.0))

    scuff = s.noise(1.0, 2.8, 0.59, 0.09, direction)
    edge = s.invert(s.ramp(s.edge_distance(), 0.0003, 0.0062))

    tone = s.ramp(
        s.weighted([(old, 0.65), (pits, 0.35)]),
        0.254, 0.739
    )
    color = s.mix(tone, dark, light)
    color = s.mix(
        s.mul(0.14, s.ramp(scuff, 0.305, 0.704)),
        color, light
    )

    oxidation = s.mul(
        s.ramp(s.weighted([(old, 0.68), (pits, 0.32)]),
               0.586 if not polished else 0.676, 0.755),
        s.invert(s.mul(edge, 0.72))
    )

    if brass:
        oxide_color = (0.035, 0.064, 0.036)
    elif polished or bore:
        oxide_color = (0.089, 0.067, 0.039)
    else:
        oxide_color = (0.122, 0.041, 0.010)

    if bore:
        oxidation = s.mul(oxidation, 0.13)

    color = s.mix(oxidation, color, oxide_color)
    color = s.mix(s.mul(edge, 0.17), color, light)

    wet = s.invert(s.ramp(s.z, 0.041, 0.310))
    roughness = s.add(rough, s.mul(0.123, pits))
    roughness = s.add(roughness, s.mul(0.213, oxidation))
    roughness = s.sub(roughness, s.mul(0.053, wet))
    roughness = s.sub(roughness, s.mul(0.032, edge))
    metal = s.sub(0.931 if not bore else 0.815, s.mul(0.68, oxidation))

    relief = s.weighted([(grain, 0.38), (scuff, 0.34)])
    relief = s.add(relief, s.mul(0.34, oxidation))

    return s.finish(
        color, metal, roughness, relief,
        0.000068 if polished or bore else 0.000148, 0.24
    )


STEEL = metal_surface(
    "05 | Weathered plated fasteners",
    (0.071, 0.081, 0.076),
    (0.315, 0.334, 0.303),
    0.271
)

BRIGHT = metal_surface(
    "06 | Burnished net runners and machined lips",
    (0.232, 0.259, 0.247),
    (0.630, 0.661, 0.612),
    0.173, polished=True
)

DARK_STEEL = metal_surface(
    "07 | Blackened steel and tie rods",
    (0.017, 0.022, 0.021),
    (0.102, 0.116, 0.107),
    0.283
)

BRASS = metal_surface(
    "08 | Tarnished grease nipples",
    (0.157, 0.074, 0.013),
    (0.485, 0.283, 0.067),
    0.248, brass=True
)

BORE = metal_surface(
    "09 | Dark oil-wet machined bearing bore",
    (0.013, 0.019, 0.018),
    (0.074, 0.089, 0.082),
    0.264, bore=True
)


def rubber_surface(name, seal=False):
    s = Surface(name)
    cloud = s.noise(23.5, 3.0, 0.65)
    micro = s.noise(872.0, 2.5, 0.60)
    grain = s.noise(284.0, 3.0, 0.66)

    color = s.mix(
        s.ramp(cloud, 0.272, 0.709),
        (0.0028, 0.0038, 0.0035),
        (0.0165, 0.0210, 0.0185)
        if not seal else (0.0080, 0.0100, 0.0090)
    )

    rough = s.add(0.235 if seal else 0.375, s.mul(0.139, grain))
    rough = s.sub(rough, s.mul(0.055, s.invert(s.ramp(s.z, 0.0, 0.4))))
    relief = s.weighted([(micro, 0.72), (grain, 0.28)])

    return s.finish(
        color, 0.0, rough, relief,
        0.000052 if seal else 0.000124, 0.23
    )


RUBBER = rubber_surface("10 | Reinforced hydraulic hose")
SEAL = rubber_surface("11 | Oil seals and compressed gaskets", True)


def weld_surface():
    s = Surface("12 | Irregular enamelled fillet weld")
    cloud = s.noise(38.0, 3.2, 0.64, 0.17)
    grain = s.noise(443.0, 2.5, 0.68)

    phase = s.add(
        s.mul(s.a, 1095.0),
        s.add(s.mul(cloud, 5.7), s.mul(s.b, 1.21))
    )
    ripple = s.add(0.5, s.mul(0.5, s.op('SINE', phase)))
    ripple = s.mul(ripple, s.add(0.37, s.mul(0.63, grain)))

    crown = s.ramp(s.b, 0.09, 0.89)
    hot = s.ramp(
        s.weighted([(cloud, 0.77), (grain, 0.23)]),
        0.566, 0.716
    )
    oxide = s.mul(hot, s.invert(s.mul(0.47, crown)))

    color = s.mix(
        crown,
        (0.0055, 0.0160, 0.0100),
        (0.0280, 0.0820, 0.0480)
    )
    color = s.mix(s.mul(0.13, ripple), color, (0.066, 0.115, 0.075))
    color = s.mix(s.mul(0.74, oxide), color, (0.139, 0.038, 0.010))

    wet = s.invert(s.ramp(s.z, 0.031, 0.278))
    rough = s.sub(s.add(0.425, s.mul(grain, 0.101)), s.mul(wet, 0.183))
    height = s.weighted([(ripple, 0.74), (grain, 0.26)])

    return s.finish(color, s.mul(0.17, hot), rough, height, 0.00037, 0.30)


WELD = weld_surface()


# ===========================================================================
# Geometry construction
# ===========================================================================

verts = []
faces = []
face_materials = []
face_smooth = []
corner_fields = []
weld_jobs = []
triangles = 0


def field(value):
    if isinstance(value, (int, float)):
        return (float(value), FAR, FAR, FAR)
    if len(value) == 2:
        return (float(value[0]), float(value[1]), FAR, FAR)
    return tuple(float(x) for x in value)


def vertex(p):
    verts.append(tuple(p))
    return len(verts) - 1


def face(indices, mat, smooth=False, weights=None):
    global triangles
    indices = tuple(indices)
    if len(indices) < 3 or len(set(indices)) != len(indices):
        raise ValueError("Invalid face")
    faces.append(indices)
    face_materials.append(mat)
    face_smooth.append(smooth)
    triangles += len(indices) - 2

    if weights is None:
        corner_fields.extend([(FAR, FAR, FAR, FAR)] * len(indices))
    elif isinstance(weights, (float, int)):
        corner_fields.extend([field(weights)] * len(indices))
    else:
        if len(weights) != len(indices):
            raise ValueError("Invalid corner attributes")
        corner_fields.extend(field(v) for v in weights)


def bridge(a, b, mat, smooth=False, da=FAR, db=FAR):
    n = len(a)
    for i in range(n):
        j = (i + 1) % n
        face((a[i], a[j], b[j], b[i]), mat, smooth,
             (da, da, db, db))


def signed_area(p):
    return 0.5 * sum(
        p[i][0] * p[(i + 1) % len(p)][1]
        - p[(i + 1) % len(p)][0] * p[i][1]
        for i in range(len(p))
    )


def normalized_poly(poly):
    p = [Vector((float(x), float(y))) for x, y in poly]
    if signed_area(p) < 0.0:
        p.reverse()
    return p


def inset_poly(poly, amount):
    result = []
    n = len(poly)
    for i, p in enumerate(poly):
        before = (p - poly[i - 1]).normalized()
        after = (poly[(i + 1) % n] - p).normalized()
        a = Vector((-before.y, before.x))
        b = Vector((-after.y, after.x))
        denominator = 1.0 + a.dot(b)
        if denominator < 1.0e-8:
            raise ValueError("Invalid polygon corner")
        result.append(p + (a + b) * (amount / denominator))
    return result


def safe_inset(poly, requested):
    amount = requested
    for _ in range(24):
        candidate = inset_poly(poly, amount)
        valid = signed_area(candidate) > 1.0e-10
        for i in range(len(poly)):
            j = (i + 1) % len(poly)
            original = poly[j] - poly[i]
            reduced = candidate[j] - candidate[i]
            if reduced.dot(original) <= 1.0e-9:
                valid = False
                break
        if valid:
            return candidate, amount
        amount *= 0.77
    raise ValueError("Could not safely inset a steel profile")


def coordinate(p, t, axis):
    if axis == 'Z':
        return Vector((p[0], p[1], t))
    if axis == 'Y':
        return Vector((p[0], t, p[1]))
    return Vector((t, p[0], p[1]))


def poly_ring(poly, t, axis):
    return [vertex(coordinate(p, t, axis)) for p in poly]


def rect(x0, x1, y0, y1, clip=0.0):
    if clip <= 0.0:
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    c = min(clip, (x1 - x0) * 0.42, (y1 - y0) * 0.42)
    return [
        (x0 + c, y0), (x1 - c, y0),
        (x1, y0 + c), (x1, y1 - c),
        (x1 - c, y1), (x0 + c, y1),
        (x0, y1 - c), (x0, y0 + c)
    ]


def prism(poly, lo, hi, mat, axis='Z', bevel=0.002,
          margin=0.014, cap_mat=None):
    p = normalized_poly(poly)
    bevel = min(bevel, (hi - lo) * 0.40)
    cap_mat = mat if cap_mat is None else cap_mat

    inner, bevel = safe_inset(p, bevel)
    l0 = poly_ring(inner, lo, axis)
    l1 = poly_ring(p, lo + bevel, axis)
    h1 = poly_ring(p, hi - bevel, axis)
    h0 = poly_ring(inner, hi, axis)

    bridge(l0, l1, mat, False, 0.0010, 0.0)
    bridge(h1, h0, mat, False, 0.0, 0.0010)

    thickness = hi - lo - 2.0 * bevel
    for i in range(len(p)):
        j = (i + 1) % len(p)
        length = (p[j] - p[i]).length

        # Four independent distances across the face prevent the
        # interpolation of edge wear through the flat panel interior.
        face(
            (l1[i], l1[j], h1[j], h1[i]), mat, False,
            (
                (0.0, length, 0.0, thickness),
                (length, 0.0, 0.0, thickness),
                (length, 0.0, thickness, 0.0),
                (0.0, length, thickness, 0.0)
            )
        )

    if margin > 0.0001:
        cap, cap_offset = safe_inset(p, bevel + margin)
        if cap_offset <= bevel + 0.00015:
            face(tuple(reversed(l0)), cap_mat, False, FAR)
            face(h0, cap_mat, False, FAR)
            return

        lc = poly_ring(cap, lo, axis)
        hc = poly_ring(cap, hi, axis)
        protected = max(0.022, cap_offset)
        bridge(l0, lc, cap_mat, False, 0.0010, protected)
        bridge(h0, hc, cap_mat, False, 0.0010, protected)
        face(tuple(reversed(lc)), cap_mat, False, protected)
        face(hc, cap_mat, False, protected)
    else:
        face(tuple(reversed(l0)), cap_mat, False, FAR)
        face(h0, cap_mat, False, FAR)


def basis(axis):
    w = Vector(axis).normalized()
    ref = Vector((0.0, 0.0, 1.0))
    if abs(w.dot(ref)) > 0.95:
        ref = Vector((1.0, 0.0, 0.0))
    u = w.cross(ref).normalized()
    v = w.cross(u).normalized()
    return u, v, w


def circle_ring(center, axis, radius, count, phase=0.0):
    u, v, _ = basis(axis)
    c = Vector(center)
    return [
        vertex(c + radius * (
            u * cos(phase + 2.0 * pi * i / count)
            + v * sin(phase + 2.0 * pi * i / count)
        ))
        for i in range(count)
    ]


def lathe(origin, axis, profile, count=24, closed=False,
          phase=0.0, smooth=True, cap_material=None):
    # Each profile row contains axial position, radius,
    # outgoing material and distance from a vulnerable edge.
    o = Vector(origin)
    w = Vector(axis).normalized()
    rings = [
        circle_ring(o + w * row[0], w, row[1], count, phase)
        for row in profile
    ]

    segments = len(profile) if closed else len(profile) - 1
    for k in range(segments):
        j = (k + 1) % len(profile)
        row = profile[k]
        nxt = profile[j]
        dz = abs(nxt[0] - row[0])
        dr = abs(nxt[1] - row[1])
        length = math.sqrt(dz * dz + dr * dr)

        if length < 1.0e-8:
            raise ValueError("Coincident lathe profile rings")

        sm = smooth and dz > 0.000001 and dr < dz * 2.4

        # Distances are evaluated independently from both ends of each
        # span. A long cylinder or flange face retains its painted middle.
        start = (row[3], length + nxt[3], FAR, FAR)
        end = (length + row[3], nxt[3], FAR, FAR)
        bridge(rings[k], rings[j], row[2], sm, start, end)

    if not closed:
        m0 = profile[0][2] if cap_material is None else cap_material
        m1 = profile[-1][2] if cap_material is None else cap_material
        face(tuple(reversed(rings[0])), m0, False, FAR)
        face(rings[-1], m1, False, FAR)


def cylinder(start, end, radius, mat, count=12, smooth=True, phase=0.0):
    p = Vector(start)
    q = Vector(end)
    direction = q - p
    lathe(
        p, direction,
        [
            (0.0, radius, mat, 0.0008),
            (direction.length, radius, mat, 0.0008)
        ],
        count, False, phase, smooth
    )


def bolt(position, normal, radius=0.015, height=0.012,
         washer=True, mat=STEEL, angle=None):
    p = Vector(position)
    w = Vector(normal).normalized()
    angle = rng.uniform(0.0, pi / 3.0) if angle is None else angle
    offset = 0.0

    if washer:
        thickness = min(0.0037, radius * 0.225)
        cylinder(
            p - w * 0.00055, p + w * thickness,
            radius * 1.31, DARK_STEEL, 10, True, angle * 0.35
        )
        offset = thickness * 0.88

    chamfer = min(height * 0.23, radius * 0.175)
    lathe(
        p + w * offset, w,
        [
            (-0.0003, radius, mat, 0.0005),
            (height - chamfer, radius, mat, 0.0002),
            (height, radius - chamfer * 0.82, mat, 0.0007)
        ],
        6, False, angle, False
    )


def weld(start, end, first, second, width=0.007):
    weld_jobs.append((
        Vector(start), Vector(end),
        Vector(first).normalized(), Vector(second).normalized(), width
    ))


def build_weld(job, count):
    start, end, u, v, width = job
    along = end - start
    length = along.length
    phase = rng.uniform(0.006, 0.387)
    loops = []
    values = []

    for i in range(count + 1):
        t = i / count
        p = start + along * t
        w = width * rng.uniform(0.886, 1.106)

        if i == 0 or i == count:
            w *= rng.uniform(0.72, 0.925)

        off = rng.uniform(-0.00035, 0.00035)
        crown = rng.uniform(0.498, 0.588)
        section = [
            (-0.00075, -0.00075),
            (w, -0.00026),
            (w * crown + off, w * crown - off),
            (-0.00026, w * rng.uniform(0.91, 1.075))
        ]
        loops.append([
            vertex(p + u * a + v * b) for a, b in section
        ])
        d = phase + length * t
        values.append([
            (d, 0.00, 0.0, 1.0),
            (d, 0.06, 0.0, 1.0),
            (d, 1.00, 0.0, 1.0),
            (d, 0.04, 0.0, 1.0)
        ])

    for k in range(count):
        a = loops[k]
        b = loops[k + 1]
        wa = values[k]
        wb = values[k + 1]
        for i in range(4):
            j = (i + 1) % 4
            face(
                (a[i], a[j], b[j], b[i]), WELD, i in (1, 2),
                (wa[i], wa[j], wb[j], wb[i])
            )

    face(tuple(reversed(loops[0])), WELD, False,
         tuple(reversed(values[0])))
    face(loops[-1], WELD, False, values[-1])


# ===========================================================================
# Deck-mounted fabricated pedestal
# ===========================================================================

prism(
    rect(-0.480, 0.480, -0.370, 0.370, 0.023),
    0.000, 0.024, GREEN, bevel=0.0032, margin=0.018
)

prism(
    rect(-0.400, 0.400, -0.342, 0.342, 0.015),
    0.022, 0.157, GREEN, bevel=0.0030, margin=0.015
)

prism(
    rect(-0.420, 0.420, -0.370, 0.370, 0.017),
    0.154, 0.180, GREEN, bevel=0.0033, margin=0.017
)

for z, vertical in ((0.024, 1.0), (0.154, -1.0)):
    for sign in (-1.0, 1.0):
        weld(
            (-0.383, sign * 0.342, z),
            (0.383, sign * 0.342, z),
            (0, sign, 0), (0, 0, vertical), 0.0075
        )
        weld(
            (sign * 0.400, -0.325, z),
            (sign * 0.400, 0.325, z),
            (sign, 0, 0), (0, 0, vertical), 0.0072
        )

# Six deck studs, washers, nuts and exposed stud ends.
for sx in (-1.0, 1.0):
    for y in (-0.294, 0.0, 0.294):
        x = sx * 0.447
        bolt((x, y, 0.024), (0, 0, 1),
             0.0185, 0.0148, True, STEEL)
        cylinder(
            (x, y, 0.0413), (x, y, 0.0466),
            0.0101, DARK_STEEL, 10
        )

# Sealed access cover on the front wall.
prism(
    rect(-0.218, 0.218, 0.041, 0.139, 0.012),
    -0.3455, -0.3412, SEAL, 'Y', 0.0008, 0.0
)

prism(
    rect(-0.214, 0.214, 0.044, 0.136, 0.010),
    -0.3530, -0.3450, GREEN_DARK, 'Y', 0.0016, 0.009
)

for x in (-0.193, 0.0, 0.193):
    for z in (0.062, 0.118):
        bolt((x, -0.353, z), (0, -1, 0),
             0.0077, 0.0058, False, STEEL)

cylinder(
    (0.305, -0.340, 0.065), (0.305, -0.347, 0.065),
    0.023, DARK_STEEL, 12
)
bolt((0.305, -0.347, 0.065), (0, -1, 0),
     0.016, 0.009, False, STEEL)

# Replaceable bright runners where the net bears against the side edges.
for sx in (-1.0, 1.0):
    xc = sx * 0.399
    prism(
        rect(xc - 0.017, xc + 0.017, -0.224, 0.224, 0.009),
        0.1792, 0.1915, BRIGHT, 'Z', 0.0032, 0.005
    )
    for y in (-0.192, 0.192):
        bolt((xc, y, 0.19145), (0, 0, 1),
             0.0069, 0.0031, False, DARK_STEEL)


# ===========================================================================
# Pierced, 80 mm thick steel uprights
# ===========================================================================

def upright(cy):
    outline = []

    for i in range(17):
        a = pi * i / 16.0
        outline.append((
            0.135 * cos(a),
            0.840 + 0.160 * sin(a)
        ))

    outline.extend([
        (-0.135, 0.784),
        (-0.135, 0.720),
        (-0.135, 0.614),
        (-0.135, 0.415),
        (-0.135, 0.199),
        (0.000, 0.199),
        (0.135, 0.199),
        (0.135, 0.415),
        (0.135, 0.614),
        (0.135, 0.720),
        (0.135, 0.784)
    ])

    poly = normalized_poly(outline)
    lo = cy - 0.040
    hi = cy + 0.040
    bevel = 0.0040

    lip = inset_poly(poly, bevel)
    inner = inset_poly(poly, 0.022)

    hole = []
    for p in poly:
        a = math.atan2(p.y - 0.840, p.x)
        hole.append(Vector((
            0.0805 * cos(a),
            0.840 + 0.0805 * sin(a)
        )))

    r0 = poly_ring(lip, lo, 'Y')
    r1 = poly_ring(poly, lo + bevel, 'Y')
    r2 = poly_ring(poly, hi - bevel, 'Y')
    r3 = poly_ring(lip, hi, 'Y')
    c0 = poly_ring(inner, lo, 'Y')
    c1 = poly_ring(inner, hi, 'Y')
    b0 = poly_ring(hole, lo, 'Y')
    b1 = poly_ring(hole, hi, 'Y')

    bridge(r0, r1, GREEN, False, 0.0010, 0.0)
    bridge(r2, r3, GREEN, False, 0.0, 0.0010)
    bridge(r0, c0, GREEN, False, 0.0010, 0.022)
    bridge(r3, c1, GREEN, False, 0.0010, 0.022)
    bridge(c0, b0, GREEN, False, 0.022, 0.024)
    bridge(c1, b1, GREEN, False, 0.022, 0.024)
    bridge(b0, b1, DARK_STEEL, True, FAR, FAR)

    n = len(poly)
    t = 0.080 - 2.0 * bevel

    for i in range(n):
        j = (i + 1) % n
        curved = i < 16
        left = FAR
        right = FAR

        if i == 20:
            left, right = FAR, (poly[j] - poly[i]).length
        elif i == 21:
            left, right = 0.0, 0.135
        elif i == 22:
            left, right = 0.135, 0.0
        elif i == 23:
            left, right = (poly[j] - poly[i]).length, FAR

        face(
            (r1[i], r1[j], r2[j], r2[i]), GREEN, curved,
            (
                (left, right, 0.0, t),
                (right, left, 0.0, t),
                (right, left, t, 0.0),
                (left, right, t, 0.0)
            )
        )


for cy in (-0.315, 0.315):
    prism(
        rect(-0.394, 0.394, cy - 0.049, cy + 0.049, 0.012),
        0.1792, 0.201, GREEN_DARK, 'Z', 0.0028, 0.011
    )

    upright(cy)

    for side in (-1.0, 1.0):
        bolt(
            (side * 0.365, cy, 0.201), (0, 0, 1),
            0.0148, 0.012, True, STEEL
        )

        knee = [
            (side * 0.133, 0.200),
            (side * 0.337, 0.200),
            (side * 0.337, 0.226),
            (side * 0.157, 0.561),
            (side * 0.133, 0.561)
        ]

        prism(
            knee, cy - 0.012, cy + 0.012,
            GREEN, 'Y', 0.0021, 0.0075
        )

        for sy in (-1.0, 1.0):
            y = cy + sy * 0.012
            weld(
                (side * 0.135, y, 0.205),
                (side * 0.135, y, 0.554),
                (side, 0, 0), (0, sy, 0), 0.0080
            )
            weld(
                (side * 0.138, y, 0.201),
                (side * 0.331, y, 0.201),
                (0, sy, 0), (0, 0, 1), 0.0074
            )

    for sy in (-1.0, 1.0):
        y = cy + sy * 0.040
        weld(
            (-0.129, y, 0.201), (0.129, y, 0.201),
            (0, sy, 0), (0, 0, 1), 0.0077
        )

        y = cy + sy * 0.049
        width = 0.0045 if abs(y) > 0.35 else 0.0066
        weld(
            (-0.380, y, 0.180), (0.380, y, 0.180),
            (0, sy, 0), (0, 0, 1), width
        )


# ===========================================================================
# Open bearing carriers and integrated hollow-shaft hydraulic motor
# ===========================================================================

def bearing(cy, sign):
    center = Vector((0.0, cy, 0.840))
    axis = Vector((0.0, sign, 0.0))

    # Both carriers share the same open, 136 mm clear bore.
    # The polished material is restricted to the machined entry chamfers.
    # The recessed bore wall is dark, greased steel throughout.

    if sign < 0.0:
        profile = [
            (-0.0630, 0.0730, BRIGHT,      0.0004),
            (-0.0600, 0.0690, BORE,        0.0010),
            (-0.0530, 0.0680, BORE,        0.0050),
            (-0.0470, 0.0680, SEAL,        0.0040),
            (-0.0440, 0.0695, BORE,        0.0040),
            ( 0.0440, 0.0695, BORE,        0.0040),
            ( 0.0470, 0.0680, BORE,        0.0030),
            ( 0.0590, 0.0680, BRIGHT,      0.0005),
            ( 0.0630, 0.0720, BRIGHT,      0.0004),
            ( 0.0630, 0.0780, BRIGHT,      0.0002),
            ( 0.0600, 0.0800, SEAL,        0.0004),
            ( 0.0600, 0.0850, SEAL,        0.0010),
            ( 0.0630, 0.0870, YELLOW,      0.0003),
            ( 0.0630, 0.1180, YELLOW,      0.0006),
            ( 0.0590, 0.1230, YELLOW,      0.0000),
            ( 0.0430, 0.1230, YELLOW,      0.0000),
            ( 0.0390, 0.1190, DARK_STEEL,  0.0007),
            ( 0.0390, 0.0830, DARK_STEEL,  0.0120),
            (-0.0390, 0.0830, GREEN_DARK,  0.0120),
            (-0.0390, 0.1110, YELLOW,      0.0010),
            (-0.0430, 0.1160, YELLOW,      0.0000),
            (-0.0530, 0.1160, YELLOW,      0.0000),
            (-0.0570, 0.1120, YELLOW,      0.0006),
            (-0.0570, 0.0870, YELLOW,      0.0006),
            (-0.0600, 0.0840, SEAL,        0.0004),
            (-0.0600, 0.0780, BRIGHT,      0.0010),
            (-0.0630, 0.0760, BRIGHT,      0.0002)
        ]

        lathe(center, axis, profile, 32, True)

        for i in range(8):
            a = 2.0 * pi * i / 8.0 + pi / 8.0
            p = center + axis * 0.063
            p += Vector((0.1045 * cos(a), 0, 0.1045 * sin(a)))
            bolt(p, axis, 0.0088, 0.0074, True, STEEL)

    else:
        # The output bearing and motor casing form a single continuous
        # annular assembly without any overlapping discs inside the bore.
        profile = [
            (-0.0630, 0.0730, BRIGHT,      0.0004),
            (-0.0600, 0.0690, BORE,        0.0010),
            (-0.0530, 0.0680, BORE,        0.0040),
            (-0.0460, 0.0680, SEAL,        0.0040),
            (-0.0430, 0.0695, BORE,        0.0040),
            ( 0.1930, 0.0695, BORE,        0.0060),
            ( 0.1970, 0.0680, BORE,        0.0008),
            ( 0.2100, 0.0680, BRIGHT,      0.0004),
            ( 0.2140, 0.0720, BRIGHT,      0.0002),
            ( 0.2140, 0.0790, SEAL,        0.0004),
            ( 0.2110, 0.0820, YELLOW,      0.0004),
            ( 0.2110, 0.0910, YELLOW,      0.0005),
            ( 0.2070, 0.0950, GREEN_DARK,  0.0010),
            ( 0.2070, 0.1200, GREEN_DARK,  0.0005),
            ( 0.2030, 0.1250, GREEN_DARK,  0.0002),
            ( 0.1850, 0.1250, GREEN_DARK,  0.0000),
            ( 0.1810, 0.1220, GREEN_DARK,  0.0010),
            ( 0.1810, 0.1090, MOTOR,       0.0015),
            ( 0.1750, 0.1090, MOTOR,       0.0015),
            ( 0.1710, 0.1060, DARK_STEEL,  0.0010),
            ( 0.1630, 0.1060, MOTOR,       0.0010),
            ( 0.1600, 0.1090, MOTOR,       0.0010),
            ( 0.1000, 0.1090, MOTOR,       0.0010),
            ( 0.0960, 0.1050, DARK_STEEL,  0.0010),
            ( 0.0900, 0.1050, GREEN_DARK,  0.0010),
            ( 0.0900, 0.1230, GREEN_DARK,  0.0006),
            ( 0.0860, 0.1270, GREEN_DARK,  0.0000),
            ( 0.0720, 0.1270, GREEN_DARK,  0.0000),
            ( 0.0680, 0.1230, DARK_STEEL,  0.0005),
            ( 0.0650, 0.1190, YELLOW,      0.0002),
            ( 0.0610, 0.1230, YELLOW,      0.0000),
            ( 0.0430, 0.1230, YELLOW,      0.0000),
            ( 0.0390, 0.1190, DARK_STEEL,  0.0010),
            ( 0.0390, 0.0830, DARK_STEEL,  0.0120),
            (-0.0390, 0.0830, GREEN_DARK,  0.0120),
            (-0.0390, 0.1110, YELLOW,      0.0010),
            (-0.0430, 0.1160, YELLOW,      0.0000),
            (-0.0530, 0.1160, YELLOW,      0.0000),
            (-0.0570, 0.1120, YELLOW,      0.0005),
            (-0.0570, 0.0870, YELLOW,      0.0006),
            (-0.0600, 0.0840, SEAL,        0.0005),
            (-0.0600, 0.0780, BRIGHT,      0.0008),
            (-0.0630, 0.0760, BRIGHT,      0.0002)
        ]

        lathe(center, axis, profile, 32, True)

    # Inner retainers remain fully visible in the empty drum opening.
    for i in range(6):
        a = 2.0 * pi * i / 6.0 + pi / 6.0
        p = center - axis * 0.057
        p += Vector((0.0995 * cos(a), 0, 0.0995 * sin(a)))
        bolt(p, -axis, 0.0079, 0.0065, True, DARK_STEEL)

    # Threaded grease nipple at the crown of each bearing carrier.
    p = Vector((0.0, cy + sign * 0.0515, 0.9615))
    cylinder(
        p, p + Vector((0, 0, 0.0088)),
        0.0090, BRASS, 6, False, pi / 6.0
    )
    lathe(
        p, (0, 0, 1),
        [
            (0.0070, 0.0064, BRASS, 0.0005),
            (0.0110, 0.0064, BRASS, 0.0005),
            (0.0140, 0.0040, BRASS, 0.0004),
            (0.0185, 0.0043, BRASS, 0.0003),
            (0.0220, 0.0064, STEEL, 0.0002),
            (0.0255, 0.0056, STEEL, 0.0003),
            (0.0275, 0.0036, STEEL, 0.0002)
        ], 8, False
    )


bearing(-0.315, -1.0)
bearing(0.315, 1.0)


# Motor tie rods, seated in the two cast end flanges.
for i in range(6):
    a = pi / 6.0 + i * pi / 3.0
    x = 0.1150 * cos(a)
    z = 0.840 + 0.1150 * sin(a)
    cylinder(
        (x, 0.4035, z), (x, 0.4975, z),
        0.0064, DARK_STEEL, 8
    )
    bolt(
        (x, 0.522, z), (0, 1, 0),
        0.0088, 0.0077, True, STEEL
    )

# Cast pressure and return port boss, embedded in the motor barrel.
prism(
    rect(0.410, 0.483, 0.789, 0.891, 0.008),
    0.093, 0.141, MOTOR, 'X', 0.0030, 0.008
)


# ===========================================================================
# Hydraulic plumbing
# ===========================================================================

def crimp(origin, direction, length, radius, phase):
    p = Vector(origin)
    w = Vector(direction).normalized()

    cylinder(
        p - w * 0.001, p + w * (length * 0.346),
        radius * 1.315, STEEL, 6, False, phase
    )

    rows = [
        (length * 0.315, radius * 1.03, DARK_STEEL, 0.0004),
        (length * 0.390, radius * 1.03, STEEL,      0.0005),
        (length * 0.435, radius * 1.23, STEEL,      0.0002),
        (length * 0.560, radius * 1.23, STEEL,      0.0003),
        (length * 0.590, radius * 1.15, DARK_STEEL, 0.0002),
        (length * 0.640, radius * 1.15, STEEL,      0.0003),
        (length * 0.675, radius * 1.23, STEEL,      0.0003),
        (length * 0.930, radius * 1.23, STEEL,      0.0005),
        (length,         radius * 1.11, STEEL,      0.0003)
    ]

    lathe(p, w, rows, 10, False, phase)
    return p + w * (length - 0.001)


def bezier(a, b, c, d, t):
    u = 1.0 - t
    return (
        a * (u ** 3)
        + b * (3.0 * u * u * t)
        + c * (3.0 * u * t * t)
        + d * (t ** 3)
    )


def tube(points, radius, mat, sides=10):
    tangents = []
    for i in range(len(points)):
        if i == 0:
            tangent = points[1] - points[0]
        elif i == len(points) - 1:
            tangent = points[-1] - points[-2]
        else:
            tangent = points[i + 1] - points[i - 1]
        tangents.append(tangent.normalized())

    u, v, _ = basis(tangents[0])
    loops = []

    for i, p in enumerate(points):
        tangent = tangents[i]
        if i > 0:
            rotation = tangents[i - 1].rotation_difference(tangent)
            u = rotation @ u
            u = (u - tangent * u.dot(tangent)).normalized()
            v = tangent.cross(u).normalized()

        r = radius * (1.0 + 0.004 * sin(i * 0.71))
        loops.append([
            vertex(p + r * (
                u * cos(2.0 * pi * j / sides)
                + v * sin(2.0 * pi * j / sides)
            ))
            for j in range(sides)
        ])

    for a, b in zip(loops[:-1], loops[1:]):
        bridge(a, b, mat, True)

    face(tuple(reversed(loops[0])), mat)
    face(loops[-1], mat)


# Bolted pass-through manifold connecting to under-deck hydraulics.
prism(
    rect(0.198, 0.382, 0.105, 0.229, 0.011),
    0.1795, 0.1910, DARK_STEEL, 'Z', 0.0020, 0.009
)

prism(
    rect(0.207, 0.373, 0.114, 0.220, 0.009),
    0.1905, 0.2390, GREEN_DARK, 'Z', 0.0026, 0.009
)

for x in (0.221, 0.359):
    for y in (0.128, 0.206):
        bolt((x, y, 0.239), (0, 0, 1),
             0.0070, 0.0056, False, STEEL)

hose_specs = [
    {
        "motor_z": 0.812,
        "motor_y": 0.441,
        "base_x": 0.251,
        "base_y": 0.169,
        "radius": 0.0158,
        "middle": (0.304, 0.402, 0.617),
        "first": (0.320, 0.441, 0.812),
        "second": (0.316, 0.432, 0.727),
        "third": (0.291, 0.358, 0.495),
        "fourth": (0.251, 0.169, 0.426),
        "length": 0.065
    },
    {
        "motor_z": 0.868,
        "motor_y": 0.450,
        "base_x": 0.331,
        "base_y": 0.170,
        "radius": 0.0178,
        "middle": (0.408, 0.392, 0.618),
        "first": (0.370, 0.450, 0.868),
        "second": (0.426, 0.442, 0.780),
        "third": (0.390, 0.318, 0.456),
        "fourth": (0.331, 0.170, 0.398),
        "length": 0.074
    }
]

for spec in hose_specs:
    radius = spec["radius"]
    start = crimp(
        (0.141, spec["motor_y"], spec["motor_z"]),
        (1, 0, 0), spec["length"], radius, rng.random()
    )
    end = crimp(
        (spec["base_x"], spec["base_y"], 0.239),
        (0, 0, 1), 0.071, radius, rng.random()
    )

    middle = Vector(spec["middle"])
    c1 = Vector(spec["first"])
    c2 = Vector(spec["second"])
    c3 = Vector(spec["third"])
    c4 = Vector(spec["fourth"])

    tangent = (c3 - c2).normalized()
    c2 = middle - tangent * (middle - c2).length
    c3 = middle + tangent * (c3 - middle).length

    points = [
        bezier(start, c1, c2, middle, i / 10.0)
        for i in range(11)
    ]
    points.extend(
        bezier(middle, c3, c4, end, i / 11.0)
        for i in range(1, 12)
    )

    tube(points, radius, RUBBER, 10)


# ===========================================================================
# Allocate the remaining silhouette budget to low welded fillets
# ===========================================================================

TRIANGLE_LIMIT = 15000
TARGET = 14928

remaining = TARGET - triangles
minimum = len(weld_jobs) * 12

if remaining < minimum:
    raise RuntimeError("Insufficient triangle budget for closed welds")

lengths = [(job[1] - job[0]).length for job in weld_jobs]
total_length = sum(lengths)
available_segments = (remaining - len(weld_jobs) * 4) // 8
allocation = [1] * len(weld_jobs)
additional = available_segments - len(weld_jobs)

if additional > 0:
    ideal = [additional * length / total_length for length in lengths]
    extra = [int(n) for n in ideal]
    allocation = [1 + n for n in extra]
    unassigned = additional - sum(extra)

    order = sorted(
        range(len(ideal)),
        key=lambda i: ideal[i] - extra[i],
        reverse=True
    )

    for i in order[:unassigned]:
        allocation[i] += 1

for job, count in zip(weld_jobs, allocation):
    build_weld(job, count)


# ===========================================================================
# One mesh with bakeable materials and consistently outward normals
# ===========================================================================

if triangles > TRIANGLE_LIMIT:
    raise RuntimeError("Triangle budget exceeded")

mesh = bpy.data.meshes.new("NetWinchFrame")
mesh.from_pydata(verts, [], faces)
mesh.update()

for mat in MATERIALS:
    mesh.materials.append(mat)

for i, polygon in enumerate(mesh.polygons):
    polygon.material_index = face_materials[i]
    polygon.use_smooth = face_smooth[i]

if len(corner_fields) != len(mesh.loops):
    raise RuntimeError("Corner attribute count does not match topology")

fabrication = mesh.color_attributes.new(
    name="Fabrication", type='FLOAT_COLOR', domain='CORNER'
)

for item, values in zip(fabrication.data, corner_fields):
    item.color = values

bm = bmesh.new()
bm.from_mesh(mesh)
bm.faces.ensure_lookup_table()
bm.edges.ensure_lookup_table()

if any(not e.is_manifold for e in bm.edges):
    bm.free()
    raise RuntimeError("Non-manifold edge in fabricated steel assembly")

bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

# Verify the orientation of each disconnected solid, including the
# hollow bearing carriers, by its signed enclosed volume.
unvisited = set(bm.faces)

while unvisited:
    seed = unvisited.pop()
    stack = [seed]
    shell = [seed]

    while stack:
        current = stack.pop()
        for edge in current.edges:
            for neighbour in edge.link_faces:
                if neighbour in unvisited:
                    unvisited.remove(neighbour)
                    stack.append(neighbour)
                    shell.append(neighbour)

    origin = shell[0].verts[0].co.copy()
    signed_volume = 0.0

    for f in shell:
        points = [v.co - origin for v in f.verts]
        a = points[0]
        for k in range(1, len(points) - 1):
            signed_volume += a.dot(points[k].cross(points[k + 1])) / 6.0

    if signed_volume < 0.0:
        bmesh.ops.reverse_faces(bm, faces=shell)

bm.normal_update()

for edge in bm.edges:
    if len(edge.link_faces) != 2:
        edge.smooth = False
        continue

    a, b = edge.link_faces

    if not a.smooth or not b.smooth:
        edge.smooth = False
    elif a.material_index != b.material_index:
        edge.smooth = False
    else:
        edge.smooth = a.normal.dot(b.normal) > 0.70

bm.to_mesh(mesh)
bm.free()

mesh.update()
mesh.calc_loop_triangles()

if len(mesh.loop_triangles) > TRIANGLE_LIMIT:
    raise RuntimeError("Final mesh exceeds the 15000 triangle limit")

obj = bpy.data.objects.new("NetWinchFrame", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

obj["triangle_count"] = len(mesh.loop_triangles)
obj["bearing_axis_height_m"] = 0.840
obj["bearing_clear_bore_m"] = 0.136
obj["upright_width_m"] = 0.270
obj["upright_thickness_m"] = 0.080
obj["upright_center_spacing_m"] = 0.630
obj["base_width_m"] = 0.960
obj["base_depth_m"] = 0.740
obj["base_height_m"] = 0.180
obj["overall_height_m"] = 1.000

bpy.context.view_layer.objects.active = obj
obj.select_set(True)
