import bpy
import math
import random
import mathutils

random.seed(647193)

V = mathutils.Vector
PI = math.pi
TAU = 2.0 * PI
MM = 0.001

# Construction coordinates in millimetres.
# s is the longitudinal station measured toward negative Y.
X = V((1.0, 0.0, 0.0))
Y = V((0.0, 1.0, 0.0))
Z = V((0.0, 0.0, 1.0))
S = -Y


# ---------------------------------------------------------------------------
# Procedural surface construction
# ---------------------------------------------------------------------------

class Surface:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.tree = self.mat.node_tree
        self.tree.nodes.clear()
        self.rows = {}

        self.out = self.node("ShaderNodeOutputMaterial", 13)
        self.bsdf = self.node("ShaderNodeBsdfPrincipled", 12)
        self.tree.links.new(
            self.bsdf.outputs["BSDF"], self.out.inputs["Surface"]
        )

        position = self.node("ShaderNodeAttribute", 0)
        position.attribute_name = "stock_mm"
        self.p = position.outputs["Vector"]

        contact = self.node("ShaderNodeAttribute", 0)
        contact.attribute_name = "contact"
        self.contact = contact.outputs["Fac"]

        xyz = self.node("ShaderNodeSeparateXYZ", 1)
        self.connect(xyz.inputs[0], self.p)
        self.x = xyz.outputs["X"]
        self.s = xyz.outputs["Y"]
        self.z = xyz.outputs["Z"]

    def node(self, kind, column=5):
        n = self.tree.nodes.new(kind)
        row = self.rows.get(column, 0)
        self.rows[column] = row + 1
        n.location = (column * 225 - 1900, 700 - row * 235)
        return n

    def connect(self, socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, socket)
        else:
            socket.default_value = value

    def math(self, operation, a, b=None, column=5):
        n = self.node("ShaderNodeMath", column)
        n.operation = operation
        self.connect(n.inputs[0], a)
        if b is not None:
            self.connect(n.inputs[1], b)
        return n.outputs[0]

    def add(self, a, b):
        return self.math("ADD", a, b)

    def sub(self, a, b):
        return self.math("SUBTRACT", a, b)

    def mul(self, a, b):
        return self.math("MULTIPLY", a, b)

    def absolute(self, a):
        return self.math("ABSOLUTE", a)

    def maximum(self, a, b):
        return self.math("MAXIMUM", a, b)

    def minimum(self, a, b):
        return self.math("MINIMUM", a, b)

    def sine(self, a):
        return self.math("SINE", a)

    def remap(self, value, low, high, a=0.0, b=1.0):
        n = self.node("ShaderNodeMapRange", 6)
        n.clamp = True
        self.connect(n.inputs["Value"], value)
        self.connect(n.inputs["From Min"], low)
        self.connect(n.inputs["From Max"], high)
        self.connect(n.inputs["To Min"], a)
        self.connect(n.inputs["To Max"], b)
        return n.outputs[0]

    def vector_scale(self, vec, factors):
        n = self.node("ShaderNodeVectorMath", 2)
        n.operation = "MULTIPLY"
        self.connect(n.inputs[0], vec)
        self.connect(n.inputs[1], factors)
        return n.outputs[0]

    def noise(self, scale, detail=3.0, rough=0.66, vec=None):
        n = self.node("ShaderNodeTexNoise", 3)
        n.noise_dimensions = "3D"
        self.connect(n.inputs["Vector"], self.p if vec is None else vec)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        return n.outputs["Fac"]

    def mix(self, factor, first, second):
        n = self.node("ShaderNodeMixRGB", 8)
        n.blend_type = "MIX"
        self.connect(n.inputs[0], factor)
        self.connect(n.inputs[1], first)
        self.connect(n.inputs[2], second)
        return n.outputs[0]

    def interval(self, value, start, end, softness=0.18):
        left = self.remap(value, start - softness, start + softness)
        right = self.remap(value, end - softness, end + softness, 1.0, 0.0)
        return self.mul(left, right)

    def finish(self, color, metallic, roughness, height,
               distance=0.000045, strength=0.28):
        self.connect(self.bsdf.inputs["Base Color"], color)
        self.connect(self.bsdf.inputs["Metallic"], metallic)
        self.connect(self.bsdf.inputs["Roughness"], roughness)

        bump = self.node("ShaderNodeBump", 11)
        bump.inputs["Distance"].default_value = distance
        bump.inputs["Strength"].default_value = strength
        self.connect(bump.inputs["Height"], height)
        self.tree.links.new(
            bump.outputs["Normal"], self.bsdf.inputs["Normal"]
        )
        return self.mat


def rgba(r, g, b):
    return (r, g, b, 1.0)


def make_metal(name, kind):
    q = Surface(name)
    cloud = q.noise(0.074, 5.0)
    patches = q.noise(0.46, 4.0)
    fine = q.noise(4.7, 2.0)

    grain_vector = q.vector_scale(q.p, (0.28, 2.8, 3.7))
    grain = q.noise(1.65, 2.0, 0.62, grain_vector)

    scratch_vector = q.vector_scale(q.p, (4.8, 0.16, 3.4))
    scratches = q.noise(1.25, 2.0, 0.62, scratch_vector)
    scratches = q.remap(scratches, 0.655, 0.765)

    recess = q.sub(1.0, q.contact)
    dirt_signal = q.add(q.mul(cloud, 0.60), q.mul(patches, 0.40))
    dirt = q.remap(
        q.add(dirt_signal, q.mul(recess, 0.15)), 0.565, 0.805
    )

    wear_signal = q.add(
        q.add(q.mul(q.contact, 0.48), q.mul(patches, 0.45)),
        q.mul(cloud, 0.26)
    )
    wear = q.remap(wear_signal, 0.665, 0.865)
    wear = q.maximum(wear, q.mul(scratches, 0.72))

    salt_seed = q.add(q.mul(fine, 0.46), q.mul(patches, 0.54))
    salt = q.mul(
        q.remap(salt_seed, 0.625, 0.735),
        q.remap(q.add(cloud, q.mul(recess, 0.16)), 0.46, 0.72)
    )

    if kind == "gold" or kind == "lock":
        base = q.mix(
            q.remap(cloud, 0.26, 0.73),
            rgba(0.294, 0.130, 0.033),
            rgba(0.632, 0.369, 0.102)
        )
        color = q.mix(wear, base, rgba(0.567, 0.565, 0.519))
        color = q.mix(
            q.mul(dirt, 0.84), color, rgba(0.081, 0.060, 0.032)
        )

        oxidation = q.mul(
            q.remap(patches, 0.57, 0.735),
            q.remap(cloud, 0.495, 0.68)
        )
        oxidation = q.mul(oxidation, q.add(0.28, q.mul(recess, 0.72)))
        color = q.mix(
            q.mul(oxidation, 0.69), color, rgba(0.100, 0.140, 0.103)
        )

        rough = q.add(0.275, q.mul(patches, 0.22))
        rough = q.sub(rough, q.mul(wear, 0.135))
        metallic = q.sub(0.96, q.mul(oxidation, 0.49))

    elif kind == "dark":
        base = q.mix(
            q.remap(cloud, 0.27, 0.74),
            rgba(0.023, 0.030, 0.033),
            rgba(0.097, 0.113, 0.121)
        )
        color = q.mix(q.mul(wear, 0.70), base, rgba(0.337, 0.349, 0.350))
        color = q.mix(q.mul(dirt, 0.77), color, rgba(0.019, 0.018, 0.014))
        rough = q.sub(q.add(0.31, q.mul(patches, 0.24)),
                      q.mul(wear, 0.15))
        metallic = 0.87

    else:
        base = q.mix(
            q.remap(cloud, 0.24, 0.76),
            rgba(0.219, 0.245, 0.254),
            rgba(0.527, 0.557, 0.563)
        )
        color = q.mix(wear, base, rgba(0.671, 0.677, 0.665))
        color = q.mix(q.mul(dirt, 0.68), color, rgba(0.082, 0.086, 0.078))

        rust = q.mul(
            q.remap(cloud, 0.565, 0.72),
            q.remap(patches, 0.56, 0.74)
        )
        rust = q.mul(rust, q.add(0.16, q.mul(recess, 0.84)))
        color = q.mix(q.mul(rust, 0.82), color, rgba(0.214, 0.075, 0.024))
        rough = q.sub(q.add(0.236, q.mul(patches, 0.25)),
                      q.mul(wear, 0.10))
        metallic = q.sub(0.965, q.mul(rust, 0.55))

    height = q.add(q.mul(grain, 0.30), q.mul(fine, 0.37))
    height = q.sub(height, q.mul(scratches, 0.48))

    if kind == "lock":
        angle = q.math("ARCTAN2", q.z, q.x)
        tooth_a = q.sine(q.add(q.mul(angle, 63.0), q.mul(q.s, 3.3)))
        tooth_b = q.sine(q.sub(q.mul(angle, 63.0), q.mul(q.s, 3.3)))
        knurl = q.mul(q.add(q.minimum(tooth_a, tooth_b), 1.0), 0.50)
        height = q.add(height, q.mul(knurl, 0.93))
        color = q.mix(q.mul(knurl, 0.14), color, rgba(0.077, 0.049, 0.021))

    if kind == "seat":
        thread = q.mul(
            q.add(q.sine(q.mul(q.s, TAU / 1.35)), 1.0), 0.50
        )
        height = q.add(height, q.mul(thread, 0.76))
        color = q.mix(
            q.mul(thread, 0.20), color, rgba(0.072, 0.081, 0.084)
        )

    color = q.mix(q.mul(salt, 0.77), color, rgba(0.710, 0.724, 0.680))
    rough = q.add(rough, q.mul(dirt, 0.145))
    rough = q.add(rough, q.mul(salt, 0.22))
    metallic = q.mul(metallic, q.sub(1.0, q.mul(salt, 0.78)))
    height = q.add(height, q.mul(salt, 0.85))

    return q.finish(
        color, metallic, rough, height,
        0.000072 if kind in {"lock", "seat"} else 0.000038,
        0.34
    )


def make_elastomer(name, foam):
    q = Surface(name)
    broad = q.noise(0.052, 5.0)
    mottle = q.noise(0.55, 3.0)
    grain = q.noise(5.4 if foam else 3.2, 2.0)
    pinholes = q.remap(grain, 0.565, 0.755)

    if foam:
        palm_a = q.interval(q.s, -58.0, 55.0, 9.0)
        palm_b = q.interval(q.s, 264.0, 398.0, 10.0)
        palm = q.maximum(palm_a, palm_b)
        polish = q.mul(
            palm,
            q.remap(q.add(broad, q.mul(mottle, 0.27)), 0.36, 0.84)
        )
        base = q.mix(
            q.remap(broad, 0.25, 0.73),
            rgba(0.009, 0.013, 0.015),
            rgba(0.036, 0.042, 0.042)
        )
        color = q.mix(
            q.mul(polish, 0.72), base, rgba(0.053, 0.049, 0.041)
        )
        rough = q.sub(q.add(0.658, q.mul(mottle, 0.14)),
                      q.mul(polish, 0.29))
        height = q.sub(q.mul(grain, 0.67), q.mul(pinholes, 0.88))
        height = q.mul(height, q.sub(1.0, q.mul(polish, 0.49)))
    else:
        base = q.mix(
            q.remap(broad, 0.24, 0.75),
            rgba(0.009, 0.012, 0.013),
            rgba(0.031, 0.035, 0.035)
        )
        rub = q.mul(q.contact, q.remap(mottle, 0.30, 0.71))
        color = q.mix(q.mul(rub, 0.72), base, rgba(0.068, 0.067, 0.061))
        rough = q.sub(q.add(0.54, q.mul(mottle, 0.18)), q.mul(rub, 0.22))
        height = q.add(q.mul(grain, 0.51), q.mul(mottle, 0.20))

    scuff_vector = q.vector_scale(q.p, (2.1, 0.29, 2.6))
    scuff = q.remap(q.noise(1.8, 2.0, 0.61, scuff_vector), 0.67, 0.79)
    scuff = q.mul(scuff, q.remap(broad, 0.34, 0.63))
    color = q.mix(q.mul(scuff, 0.36), color, rgba(0.107, 0.108, 0.100))

    salt = q.mul(q.remap(grain, 0.68, 0.795),
                 q.remap(broad, 0.525, 0.715))
    color = q.mix(q.mul(salt, 0.52), color, rgba(0.416, 0.429, 0.404))
    height = q.add(height, q.mul(salt, 0.60))
    return q.finish(color, 0.0, rough, height,
                    0.000085 if foam else 0.000045, 0.37)


def make_blank():
    q = Surface("Glass composite | navy lacquer and bound guides")
    cloud = q.noise(0.067, 4.0)
    fleck = q.noise(1.5, 3.0)
    fine = q.noise(5.2, 2.0)

    longitudinal = q.vector_scale(q.p, (2.3, 0.085, 2.6))
    grain = q.noise(1.15, 3.0, 0.60, longitudinal)

    base = q.mix(
        q.remap(cloud, 0.22, 0.79),
        rgba(0.0035, 0.009, 0.018),
        rgba(0.016, 0.036, 0.064)
    )
    base = q.mix(q.mul(grain, 0.14), base, rgba(0.038, 0.058, 0.075))

    # The binding pattern follows the guide feet in the undeformed rod.
    period = q.math("FLOORED_MODULO", q.sub(q.s, 266.0), 380.0)
    guide_distance = q.absolute(q.sub(period, 190.0))

    regular = q.interval(guide_distance, 16.5, 33.7, 0.18)
    regular = q.mul(regular, q.remap(q.s, 1435.0, 1440.0, 1.0, 0.0))
    tip = q.interval(q.s, 1609.0, 1634.2, 0.20)

    joint_station = q.math(
        "FLOORED_MODULO", q.sub(q.s, 130.0), 380.0
    )
    ferrule_wrap = q.interval(joint_station, 2.0, 18.5, 0.20)
    wraps = q.maximum(q.maximum(regular, tip), ferrule_wrap)

    white_regular = q.maximum(
        q.interval(guide_distance, 18.0, 20.1),
        q.interval(guide_distance, 29.0, 31.7)
    )
    white_regular = q.mul(white_regular, regular)

    white_joint = q.maximum(
        q.interval(joint_station, 3.6, 5.6),
        q.interval(joint_station, 14.8, 16.8)
    )
    white_joint = q.mul(white_joint, ferrule_wrap)

    white_tip = q.maximum(
        q.interval(q.s, 1611.0, 1614.0),
        q.interval(q.s, 1627.8, 1631.5)
    )
    white = q.maximum(q.maximum(white_regular, white_joint), white_tip)

    angle = q.math("ARCTAN2", q.z, q.x)
    thread_phase = q.add(q.mul(q.s, TAU / 0.43), angle)
    thread = q.mul(q.add(q.sine(thread_phase), 1.0), 0.50)

    gold = q.mix(
        q.remap(fleck, 0.27, 0.73),
        rgba(0.228, 0.108, 0.025),
        rgba(0.597, 0.394, 0.121)
    )
    ivory = q.mix(
        q.remap(cloud, 0.30, 0.65),
        rgba(0.393, 0.363, 0.282),
        rgba(0.731, 0.710, 0.617)
    )
    binding = q.mix(white, gold, ivory)
    binding = q.mix(q.mul(thread, 0.13), binding, rgba(0.074, 0.046, 0.021))

    abrasion = q.mul(
        q.remap(fleck, 0.585, 0.735),
        q.remap(cloud, 0.39, 0.68)
    )
    binding = q.mix(q.mul(abrasion, 0.75), binding,
                    rgba(0.107, 0.081, 0.045))
    color = q.mix(wraps, base, binding)

    # Short metal socket at the roller tip.
    socket = q.remap(q.s, 1634.1, 1634.5)
    socket_color = q.mix(
        q.remap(fleck, 0.26, 0.75),
        rgba(0.145, 0.161, 0.159),
        rgba(0.395, 0.415, 0.409)
    )
    color = q.mix(socket, color, socket_color)

    scrape = q.mul(q.remap(grain, 0.645, 0.765),
                   q.remap(cloud, 0.43, 0.69))
    color = q.mix(q.mul(scrape, 0.57), color, rgba(0.096, 0.112, 0.114))

    salt = q.mul(q.remap(fine, 0.671, 0.79),
                 q.remap(cloud, 0.514, 0.69))
    color = q.mix(q.mul(salt, 0.61), color, rgba(0.595, 0.607, 0.554))

    rough = q.add(0.205, q.mul(fleck, 0.195))
    rough = q.add(rough, q.mul(wraps, 0.095))
    rough = q.add(rough, q.mul(scrape, 0.23))
    rough = q.add(rough, q.mul(salt, 0.20))

    metallic = q.add(q.mul(wraps, 0.23), q.mul(socket, 0.89))
    metallic = q.mul(metallic, q.sub(1.0, q.mul(white, 0.80)))

    height = q.add(q.mul(grain, 0.15), q.mul(fine, 0.13))
    height = q.add(height, q.mul(q.mul(wraps, thread), 0.94))
    height = q.sub(height, q.mul(scrape, 0.47))
    height = q.add(height, q.mul(salt, 0.58))
    return q.finish(color, metallic, rough, height, 0.000054, 0.34)


def make_line():
    q = Surface("Spool | weathered heavy braided line")
    cloud = q.noise(0.094, 4.0)
    grain = q.noise(3.8, 2.0)

    a = q.math("ARCTAN2", q.sub(q.z, 64.43), q.sub(q.s, 140.0))
    winding = q.add(q.mul(q.x, TAU / 0.61), a)
    winding = q.add(winding, q.mul(cloud, 2.4))
    ridges = q.mul(q.add(q.sine(winding), 1.0), 0.50)

    braid = q.sine(q.add(q.mul(q.x, 29.0), q.mul(a, 124.0)))
    braid = q.mul(q.add(braid, 1.0), 0.50)

    base = q.mix(
        q.remap(cloud, 0.235, 0.76),
        rgba(0.084, 0.109, 0.091),
        rgba(0.279, 0.313, 0.235)
    )
    color = q.mix(q.mul(ridges, 0.44), base, rgba(0.039, 0.055, 0.043))
    color = q.mix(q.mul(grain, 0.17), color, rgba(0.353, 0.366, 0.295))

    height = q.add(q.mul(ridges, 0.88), q.mul(braid, 0.12))
    height = q.add(height, q.mul(grain, 0.19))
    rough = q.add(0.372, q.mul(grain, 0.24))
    return q.finish(color, 0.0, rough, height, 0.00014, 0.52)


GOLD = make_metal("Reel | abraded gold anodising", "gold")
STEEL = make_metal("Marine steel | salt and pitting", "steel")
DARK = make_metal("Blackened metal | greasy recesses", "dark")
LOCK = make_metal("Lock ring | worn diamond knurl", "lock")
SEAT = make_metal("Reel seat | turned aluminium", "seat")
FOAM = make_elastomer("Grip | compressed charcoal EVA", True)
RUBBER = make_elastomer("Rubber | weathered and polished", False)
BLANK = make_blank()
LINE = make_line()

MATERIALS = [GOLD, STEEL, DARK, LOCK, SEAT, FOAM, RUBBER, BLANK, LINE]
MAT_INDEX = {m.name: i for i, m in enumerate(MATERIALS)}


# ---------------------------------------------------------------------------
# Closed mesh primitives with explicit winding and split shading normals
# ---------------------------------------------------------------------------

def unit(v):
    if v.length_squared < 1.0e-18:
        return V((0.0, 0.0, 1.0))
    return v.normalized()


def blend_normal(a, b, amount):
    return unit(a * (1.0 - amount) + b * amount)


class Part:
    def __init__(self, name, station):
        self.name = name
        self.station = station
        self.origin = V((0.0, -station, 0.0))
        self.verts = []
        self.stock = []
        self.contact = []
        self.faces = []
        self.face_material = []
        self.detail = []
        self.normals = []
        self.triangles = 0

    def vertex(self, world, contact=0.4):
        i = len(self.verts)
        self.verts.append(tuple((world - self.origin) * MM))
        self.stock.append((world.x, -world.y, world.z))
        self.contact.append(float(contact))
        return i

    def face(self, indices, material, normals, detail=0.75):
        self.faces.append(tuple(indices))
        self.face_material.append(MAT_INDEX[material.name])
        self.detail.append(float(detail))
        self.normals.extend([tuple(unit(n)) for n in normals])
        self.triangles += len(indices) - 2

    def lathe(self, center, axis, u, v, profile, sides, materials,
              cap_start=None, cap_end=None, detail=0.75, phase=0.0):
        # Profile entries contain axial position, radius and exposure to wear.
        # u cross v points in the positive axial direction.
        if not isinstance(materials, (tuple, list)):
            materials = [materials] * (len(profile) - 1)

        assert len(materials) == len(profile) - 1
        cap_start = materials[0] if cap_start is None else cap_start
        cap_end = materials[-1] if cap_end is None else cap_end

        radial = [
            u * math.cos(phase + TAU * i / sides)
            + v * math.sin(phase + TAU * i / sides)
            for i in range(sides)
        ]

        rings = []
        for position, radius, exposure in profile:
            rings.append([
                self.vertex(center + axis * position + r * radius, exposure)
                for r in radial
            ])

        segments = []
        for i in range(len(profile) - 1):
            da = profile[i + 1][0] - profile[i][0]
            dr = profile[i + 1][1] - profile[i][1]
            assert da >= 0.0 and (da > 0.0 or abs(dr) > 1.0e-9)
            segments.append([unit(r * da - axis * dr) for r in radial])

        def side_normal(k, ring_index, j):
            current = segments[k][j]
            neighbor = k - 1 if ring_index == k else k + 1
            if 0 <= neighbor < len(segments):
                other = segments[neighbor][j]
                d = current.dot(other)
                if d > 0.74:
                    factor = 0.5
                elif d > 0.20:
                    factor = 0.19
                else:
                    factor = 0.035
                return blend_normal(current, other, factor)

            axial = -axis if ring_index == 0 else axis
            return blend_normal(current, axial, 0.075)

        for k in range(len(rings) - 1):
            lo = rings[k]
            hi = rings[k + 1]
            for i in range(sides):
                j = (i + 1) % sides
                self.face(
                    (lo[i], lo[j], hi[j], hi[i]),
                    materials[k],
                    (
                        side_normal(k, k, i),
                        side_normal(k, k, j),
                        side_normal(k, k + 1, j),
                        side_normal(k, k + 1, i)
                    ),
                    detail
                )

        self.face(
            list(reversed(rings[0])),
            cap_start,
            [-axis] * sides,
            min(detail, 0.58)
        )
        self.face(
            rings[-1],
            cap_end,
            [axis] * sides,
            min(detail, 0.58)
        )

    def shaft(self, profile, sides, materials,
              cap_start=None, cap_end=None, detail=0.75):
        self.lathe(
            V((0.0, 0.0, 0.0)), S, X, Z,
            profile, sides, materials, cap_start, cap_end, detail
        )

    def across(self, station, height, profile, sides, materials,
               cap_start=None, cap_end=None, detail=0.85, phase=0.0):
        self.lathe(
            V((0.0, -station, height)), X, Y, Z,
            profile, sides, materials, cap_start, cap_end, detail, phase
        )

    def prism(self, center, axis, u, v, start, end, polygon, material,
              exposure=0.62, detail=0.78, edge_softness=0.15):
        assert end > start
        p = list(polygon)
        count = len(p)
        area = sum(
            p[i][0] * p[(i + 1) % count][1]
            - p[(i + 1) % count][0] * p[i][1]
            for i in range(count)
        )
        if area < 0.0:
            p.reverse()

        offsets = [u * a + v * b for a, b in p]
        lo = [
            self.vertex(center + axis * start + offset, exposure)
            for offset in offsets
        ]
        hi = [
            self.vertex(center + axis * end + offset, exposure)
            for offset in offsets
        ]

        edges = []
        for i in range(count):
            j = (i + 1) % count
            edges.append(unit((offsets[j] - offsets[i]).cross(axis)))

        for i in range(count):
            j = (i + 1) % count
            prev = edges[(i - 1) % count]
            current = edges[i]
            nex = edges[j]

            f0 = 0.5 if current.dot(prev) > 0.86 else 0.10
            f1 = 0.5 if current.dot(nex) > 0.86 else 0.10
            ni = blend_normal(current, prev, f0)
            nj = blend_normal(current, nex, f1)

            self.face(
                (lo[i], lo[j], hi[j], hi[i]),
                material,
                (
                    blend_normal(ni, -axis, edge_softness),
                    blend_normal(nj, -axis, edge_softness),
                    blend_normal(nj, axis, edge_softness),
                    blend_normal(ni, axis, edge_softness)
                ),
                detail
            )

        self.face(list(reversed(lo)), material, [-axis] * count, detail)
        self.face(hi, material, [axis] * count, detail)

    def plate(self, x0, x1, station_height, material,
              exposure=0.62, detail=0.86, edge_softness=0.15):
        self.prism(
            V((0.0, 0.0, 0.0)), X, Y, Z,
            x0, x1, [(-s, z) for s, z in station_height],
            material, exposure, detail, edge_softness
        )

    def build(self, parent=None, parent_station=0.0):
        data_name = "TrollingRod" if self.name == "Butt" else self.name + "_Mesh"
        mesh = bpy.data.meshes.new(data_name)
        mesh.from_pydata(self.verts, [], self.faces)

        for mat in MATERIALS:
            mesh.materials.append(mat)

        mesh.polygons.foreach_set("material_index", self.face_material)
        mesh.polygons.foreach_set("use_smooth", [True] * len(self.faces))

        attr = mesh.attributes.new(
            name="stock_mm", type="FLOAT_VECTOR", domain="POINT"
        )
        attr.data.foreach_set(
            "vector", [c for coord in self.stock for c in coord]
        )

        attr = mesh.attributes.new(
            name="contact", type="FLOAT", domain="POINT"
        )
        attr.data.foreach_set("value", self.contact)

        attr = mesh.attributes.new(
            name="detail", type="FLOAT", domain="FACE"
        )
        attr.data.foreach_set("value", self.detail)

        mesh.update()
        assert len(self.normals) == len(mesh.loops)
        mesh.normals_split_custom_set(self.normals)
        mesh.update()
        mesh.calc_loop_triangles()
        assert len(mesh.loop_triangles) == self.triangles

        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)

        if parent is not None:
            obj.parent = parent
            obj.matrix_parent_inverse = mathutils.Matrix.Identity(4)

        obj.location = (0.0, -(self.station - parent_station) * MM, 0.0)
        obj.rotation_mode = "XYZ"
        return obj


# ---------------------------------------------------------------------------
# Butt, gimbal, rear grip and reel seat
# ---------------------------------------------------------------------------

butt = Part("Butt", 0.0)

butt.shaft(
    [
        (-250.0, 15.40, 0.78),
        (-247.0, 19.30, 0.96),
        (-237.0, 19.30, 0.79),
        (-236.0, 11.70, 0.13),
        (-214.0, 11.70, 0.10),
        (-213.0, 18.70, 0.86),
        (-205.0, 18.70, 0.81),
        (-202.0, 16.40, 0.32),
        (-196.0, 18.85, 0.56),
        (55.0, 19.00, 0.82),
        (61.0, 18.10, 0.57),
        (65.0, 15.40, 0.26),
        (78.0, 15.40, 0.31),
        (81.0, 18.65, 0.88),
        (91.0, 18.65, 0.91),
        (94.0, 16.30, 0.34),
        (130.0, 17.00, 0.45),
    ],
    20,
    [
        RUBBER, RUBBER, RUBBER, DARK,
        STEEL, STEEL, STEEL,
        FOAM, FOAM, FOAM,
        DARK, SEAT, GOLD, LOCK, GOLD, SEAT
    ],
    cap_start=RUBBER,
    cap_end=DARK,
    detail=0.80
)

# Two cast aluminium cheeks leave opposing open indexing slots.
# The recessed central spindle remains visible through both slots.
gimbal_radius = 18.40
gimbal_angle = math.asin(4.05 / gimbal_radius)

for half in range(2):
    arc = []
    for i in range(10):
        theta = (
            half * PI + gimbal_angle
            + (PI - 2.0 * gimbal_angle) * i / 9.0
        )
        arc.append((
            gimbal_radius * math.cos(theta),
            gimbal_radius * math.sin(theta)
        ))
    butt.prism(
        V((0.0, 0.0, 0.0)), S, X, Z,
        -236.985, -212.91, arc, STEEL,
        exposure=0.73, detail=0.76, edge_softness=0.12
    )


# ---------------------------------------------------------------------------
# Conventional multiplier reel
# ---------------------------------------------------------------------------

REEL_S = 140.0
REEL_Z = 64.43

# A connected turned profile forms the plate rims, interior spool flanges
# and the wound line. The bottom of each rim clears the blank by 5 mm.
butt.across(
    REEL_S, REEL_Z,
    [
        (-46.0, 34.0, 0.53),
        (-42.0, 42.5, 0.98),
        (-33.0, 42.5, 0.89),
        (-32.0, 34.0, 0.19),
        (-29.5, 33.5, 0.69),
        (-29.5, 28.7, 0.22),
        (29.5, 28.7, 0.26),
        (29.5, 33.5, 0.74),
        (32.0, 34.0, 0.15),
        (33.0, 42.5, 0.88),
        (42.0, 42.5, 0.96),
        (46.0, 34.0, 0.55)
    ],
    32,
    [
        GOLD, GOLD, GOLD, DARK, GOLD,
        LINE,
        GOLD, DARK, GOLD, GOLD, GOLD
    ],
    cap_start=GOLD,
    cap_end=GOLD,
    detail=1.0
)

# Cross pillars meet the structural rims clear of the wound spool.
pillar_centers = [
    (114.0, 91.5),
    (171.5, 84.5),
    (116.0, 35.6)
]

for index, (station, height) in enumerate(pillar_centers):
    radius = 3.12 if index != 2 else 3.65
    butt.across(
        station, height,
        [(-35.4, radius, 0.32), (35.4, radius, 0.46)],
        7, STEEL, detail=0.78,
        phase=0.12 + index * 0.32
    )

# The narrow mounting foot finishes before the first articulation.
# Its upper saddle is buried into the rear lower cross pillar.
butt.plate(
    -8.5, 8.5,
    [
        (84.0, 12.90),
        (128.8, 12.90),
        (128.8, 18.30),
        (120.4, 21.15),
        (120.0, 33.30),
        (117.2, 37.20),
        (113.0, 36.30),
        (108.9, 23.0),
        (102.5, 19.20),
        (87.0, 18.05)
    ],
    STEEL, exposure=0.44, detail=0.77
)

# Front retaining hood overlaps the toe of the foot.
butt.plate(
    -10.7, 10.7,
    [
        (121.0, 10.8),
        (129.65, 10.8),
        (129.65, 18.4),
        (127.4, 20.45),
        (121.0, 20.45)
    ],
    DARK, exposure=0.59, detail=0.80
)

# Hexagonal structural fasteners on the two side plates.
# The drive-side forward fastener is covered by the crank.
for side in (-1, 1):
    for i, (station, height) in enumerate(pillar_centers):
        if side == -1 and i == 1:
            continue

        if side < 0:
            a, b = -47.5, -41.8
        else:
            a, b = 41.8, 47.5

        butt.across(
            station, height,
            [(a, 3.48, 0.91), (b, 3.48, 0.91)],
            6, STEEL, detail=0.94,
            phase=random.uniform(0.0, PI / 3.0)
        )

# Opposite-side bearing retainer.
butt.across(
    REEL_S, REEL_Z,
    [(44.6, 8.15, 0.27), (47.5, 8.15, 0.78)],
    6, DARK, detail=0.94, phase=0.19
)

# Drive boss and its protruding metal spindle.
DRIVE_S = 128.0
DRIVE_Z = 64.0

butt.across(
    DRIVE_S, DRIVE_Z,
    [
        (-68.4, 6.35, 0.91),
        (-56.1, 6.35, 0.55),
        (-45.4, 9.85, 0.31)
    ],
    9, [STEEL, DARK],
    cap_start=STEEL, cap_end=DARK,
    detail=0.97, phase=0.17
)

# Five broad-ended drag paddles.
star = []
for i in range(5):
    angle = TAU * i / 5.0 + 0.36
    for offset, radius in (
        (-0.46, 8.45),
        (-0.125, 17.4),
        (0.125, 17.4)
    ):
        t = angle + offset
        star.append((
            DRIVE_S + radius * math.cos(t),
            DRIVE_Z + radius * math.sin(t)
        ))

butt.plate(
    -58.6, -54.7, star, GOLD,
    exposure=0.89, detail=1.0, edge_softness=0.17
)

# Forged crank with a tapered shank and clipped corners.
arm_s = 0.90
arm_z = math.sqrt(1.0 - arm_s * arm_s)

def crank_point(along, across):
    return (
        DRIVE_S + along * arm_s - across * arm_z,
        DRIVE_Z + along * arm_z + across * arm_s
    )

arm_outline = [
    crank_point(-9.0, -4.0),
    crank_point(-5.0, -8.0),
    crank_point(44.0, -5.0),
    crank_point(54.0, -5.0),
    crank_point(57.0, 3.0),
    crank_point(52.0, 6.0),
    crank_point(1.0, 9.0),
    crank_point(-9.0, 5.0)
]

butt.plate(
    -65.0, -60.5, arm_outline, STEEL,
    exposure=0.84, detail=1.0, edge_softness=0.19
)

KNOB_S, KNOB_Z = crank_point(50.0, 0.0)

# Through-pin connects the free-running grip to the crank arm.
butt.across(
    KNOB_S, KNOB_Z,
    [(-102.0, 3.18, 0.84), (-59.7, 3.18, 0.57)],
    6, STEEL, detail=0.90, phase=0.20
)

butt.across(
    KNOB_S, KNOB_Z,
    [
        (-101.0, 5.15, 0.64),
        (-97.0, 9.15, 0.94),
        (-88.0, 9.85, 0.88),
        (-74.0, 8.95, 0.83),
        (-69.0, 5.50, 0.48)
    ],
    10, RUBBER, detail=1.0, phase=0.11
)


# ---------------------------------------------------------------------------
# Articulated tapered glass blank
# ---------------------------------------------------------------------------

joint_stations = [130.0, 510.0, 890.0, 1270.0]
joint_radii = [17.0, 14.3, 11.5, 8.8, 6.0]

joints = [
    Part("Move_Joint" + str(i + 1), joint_stations[i])
    for i in range(4)
]

# The first grip is part of the continuous turned cross-section.
# Its working surface runs from station 260 to station 400.
joints[0].shaft(
    [
        (110.0, 8.50, 0.12),
        (116.0, 15.00, 0.20),
        (130.0, 17.00, 0.36),
        (253.0, 16.126, 0.52),
        (260.0, 19.00, 0.78),
        (400.0, 19.00, 0.83),
        (407.0, 15.032, 0.52),
        (510.0, 14.30, 0.37)
    ],
    20,
    [BLANK, BLANK, BLANK, FOAM, FOAM, FOAM, BLANK],
    cap_start=BLANK, cap_end=BLANK, detail=0.84
)

for i in range(1, 4):
    station = joint_stations[i]
    r0 = joint_radii[i]
    r1 = joint_radii[i + 1]
    end_station = station + 380.0 if i < 3 else 1639.0

    joints[i].shaft(
        [
            (station - 20.0, r0 * 0.48, 0.10),
            (station - 13.0, r0 * 0.895, 0.19),
            (station, r0, 0.36),
            (end_station, r1, 0.47)
        ],
        20 if i < 3 else 14,
        BLANK,
        cap_start=BLANK,
        cap_end=STEEL if i == 3 else BLANK,
        detail=0.66 if i < 3 else 0.72
    )


# ---------------------------------------------------------------------------
# Roller guides
# ---------------------------------------------------------------------------

def add_running_guide(part, station, shaft_radius, scale):
    inner = 4.50 * scale
    outer = 6.15 * scale

    # The long tapered tangs enter the composite under the binding.
    outline_local = [
        (-25.0, -3.65),
        (-9.0, 1.40),
        (-4.2, 12.80),
        (0.0, 14.70),
        (4.2, 12.80),
        (9.0, 1.40),
        (25.0, -3.65)
    ]

    outline = [
        (station + ds, shaft_radius + dz * scale)
        for ds, dz in outline_local
    ]

    for side in (-1, 1):
        x0, x1 = (
            (-outer, -inner) if side < 0 else (inner, outer)
        )
        part.plate(
            x0, x1, outline, STEEL,
            exposure=0.65, detail=0.97, edge_softness=0.18
        )

    axle_z = shaft_radius + 8.25 * scale

    # Concave roller profile with raised shoulders.
    part.across(
        station, axle_z,
        [
            (-4.66 * scale, 6.25 * scale, 0.75),
            (-2.65 * scale, 4.68 * scale, 0.88),
            (2.65 * scale, 4.68 * scale, 0.91),
            (4.66 * scale, 6.25 * scale, 0.71)
        ],
        9, DARK, detail=0.98, phase=PI / 18.0
    )

    pin = 7.03 * scale
    part.across(
        station, axle_z,
        [(-pin, 1.94 * scale, 0.88), (pin, 1.94 * scale, 0.86)],
        6, STEEL, detail=0.92,
        phase=random.uniform(0.0, PI / 3.0)
    )


for i, scale in enumerate((1.0, 0.92, 0.82)):
    guide_station = joint_stations[i] + 326.0
    radius = (
        joint_radii[i]
        + (joint_radii[i + 1] - joint_radii[i]) * 326.0 / 380.0
    )
    add_running_guide(joints[i], guide_station, radius, scale)


# ---------------------------------------------------------------------------
# Terminal roller tip-top, ending at station 1650 mm
# ---------------------------------------------------------------------------

tip = joints[3]

tip_outline = [
    (1609.0, 2.00),
    (1636.0, 6.80),
    (1641.0, 13.80),
    (1645.0, 15.00),
    (1650.0, 13.00),
    (1650.0, 7.00),
    (1637.0, 2.60)
]

for side in (-1, 1):
    x0, x1 = (-4.60, -3.25) if side < 0 else (3.25, 4.60)
    tip.plate(
        x0, x1, tip_outline, STEEL,
        exposure=0.75, detail=1.0, edge_softness=0.17
    )

tip.across(
    1644.5, 10.70,
    [
        (-3.40, 4.60, 0.75),
        (-1.85, 3.28, 0.93),
        (1.85, 3.28, 0.91),
        (3.40, 4.60, 0.78)
    ],
    9, DARK, detail=1.0, phase=PI / 18.0
)

tip.across(
    1644.5, 10.70,
    [(-5.30, 1.55, 0.88), (5.30, 1.55, 0.92)],
    6, STEEL, detail=0.98, phase=0.24
)


# ---------------------------------------------------------------------------
# Assemble the five requested meshes and preserve the exact bend pivots.
# All stationary components already occupy the single Butt mesh.
# ---------------------------------------------------------------------------

parts = [butt] + joints
triangle_total = sum(part.triangles for part in parts)
assert triangle_total <= 3400, "TrollingRod exceeds the triangle budget"

root = butt.build()
root["asset_name"] = "TrollingRod"

parent = root
parent_station = 0.0

for part in joints:
    obj = part.build(parent, parent_station)
    parent = obj
    parent_station = part.station

bpy.context.view_layer.update()

assert sum(
    len(bpy.data.objects[part.name].data.loop_triangles)
    for part in parts
) <= 3400
