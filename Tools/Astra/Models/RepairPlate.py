import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(731905)

PI = math.pi
TAU = 2.0 * PI
MM = 0.001


# ---------------------------------------------------------------------------
# Procedural surface construction. All spatial calculations use millimetres.
# Each material terminates in exactly one Principled BSDF.
# ---------------------------------------------------------------------------

class Surface:
    def __init__(self, name, color):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.mat.diffuse_color = (*color, 1.0)
        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()
        self.depth = {}
        self.rows = {}

        coord = self.node("ShaderNodeTexCoord")
        self.p = self.vector("SCALE", coord.outputs["Object"], 1000.0)
        self.x, self.y, self.z = self.split(self.p)
        self.ax = self.absolute(self.x)
        self.az = self.absolute(self.z)

        offset = tuple(random.uniform(-375.0, 375.0) for _ in range(3))
        self.q = self.vector("ADD", self.p, offset)
        self.cloud = self.noise(self.q, 0.031, 5.0, 0.68)
        self.flake = self.noise(self.q, 0.225, 4.0, 0.69)
        self.grain = self.noise(self.q, 1.82, 2.5, 0.62)

    def node(self, kind):
        n = self.nodes.new(kind)
        self.depth[n] = 0
        return n

    def put(self, node, key, value):
        socket = node.inputs[key]
        if isinstance(value, bpy.types.NodeSocket):
            self.links.new(value, socket)
            self.depth[node] = max(
                self.depth[node], self.depth.get(value.node, 0) + 1
            )
        else:
            if isinstance(value, tuple) and len(value) == 3:
                if socket.type == 'RGBA':
                    value = (*value, 1.0)
            socket.default_value = value

    def op(self, operation, a, b=None, clamp=False):
        n = self.node("ShaderNodeMath")
        n.operation = operation
        n.use_clamp = clamp
        self.put(n, 0, a)
        if b is not None:
            self.put(n, 1, b)
        return n.outputs[0]

    def add(self, a, b):
        return self.op("ADD", a, b)

    def sub(self, a, b):
        return self.op("SUBTRACT", a, b)

    def mul(self, a, b):
        return self.op("MULTIPLY", a, b)

    def maximum(self, a, b):
        return self.op("MAXIMUM", a, b)

    def minimum(self, a, b):
        return self.op("MINIMUM", a, b)

    def absolute(self, a):
        return self.op("ABSOLUTE", a)

    def sat(self, a):
        return self.op("ADD", a, 0.0, True)

    def inv(self, a):
        return self.sub(1.0, a)

    def ramp(self, a, start, end):
        return self.op(
            "MULTIPLY", self.sub(a, start), 1.0 / (end - start), True
        )

    def blend(self, a, b, f):
        return self.add(a, self.mul(self.sub(b, a), f))

    def mix(self, a, b, f):
        n = self.node("ShaderNodeMixRGB")
        n.blend_type = 'MIX'
        self.put(n, 0, f)
        self.put(n, 1, a)
        self.put(n, 2, b)
        return n.outputs[0]

    def vector(self, operation, a, b):
        n = self.node("ShaderNodeVectorMath")
        n.operation = operation
        self.put(n, 0, a)
        self.put(n, "Scale" if operation == "SCALE" else 1, b)
        return n.outputs[0]

    def combine(self, x, y, z):
        n = self.node("ShaderNodeCombineXYZ")
        self.put(n, 0, x)
        self.put(n, 1, y)
        self.put(n, 2, z)
        return n.outputs[0]

    def split(self, p):
        n = self.node("ShaderNodeSeparateXYZ")
        self.put(n, 0, p)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def length2(self, a, b):
        return self.op(
            "SQRT", self.add(self.mul(a, a), self.mul(b, b))
        )

    def noise(self, p, scale, detail=3.0, roughness=0.62):
        n = self.node("ShaderNodeTexNoise")
        n.noise_dimensions = '3D'
        self.put(n, "Vector", p)
        self.put(n, "Scale", scale)
        self.put(n, "Detail", detail)
        self.put(n, "Roughness", roughness)
        return n.outputs["Fac"]

    def bump(self, height, distance, strength, normal=None):
        n = self.node("ShaderNodeBump")
        self.put(n, "Height", height)
        self.put(n, "Distance", distance)
        self.put(n, "Strength", strength)
        if normal is not None:
            self.put(n, "Normal", normal)
        return n.outputs["Normal"]

    def finish(self, color, metal, roughness, normal):
        bsdf = self.node("ShaderNodeBsdfPrincipled")
        self.put(bsdf, "Base Color", color)
        self.put(bsdf, "Metallic", metal)
        self.put(bsdf, "Roughness", roughness)
        self.put(bsdf, "Normal", normal)

        output = self.node("ShaderNodeOutputMaterial")
        self.put(output, "Surface", bsdf.outputs["BSDF"])

        for n in self.nodes:
            d = self.depth[n]
            row = self.rows.get(d, 0)
            n.location = (d * 235 - 2400, 600 - row * 235)
            self.rows[d] = row + 1

        return self.mat

    def scratches(self, tilt, density=1.0):
        slant = self.add(self.z, self.mul(self.x, tilt))
        p = self.combine(
            self.mul(self.x, 0.049),
            self.mul(self.y, 0.53),
            self.mul(slant, 1.15)
        )
        n = self.noise(p, 1.0, 2.0, 0.52)
        line = self.ramp(self.absolute(self.sub(n, 0.5)), 0.039, 0.004)
        broken = self.ramp(self.flake, 0.49, 0.69)
        return self.mul(self.mul(line, broken), density)

    def perimeter(self):
        qx = self.sub(self.ax, 200.0)
        qz = self.sub(self.az, 130.0)
        outside = self.length2(
            self.maximum(qx, 0.0), self.maximum(qz, 0.0)
        )
        inside = self.minimum(self.maximum(qx, qz), 0.0)
        return self.sub(20.0, self.add(outside, inside))

    def bolt_distance(self):
        return self.length2(
            self.sub(self.ax, 165.0),
            self.sub(self.az, 100.0)
        )


def weathered_steel(s, risk, recess, polished, heat=0.0,
                    runoff=0.0, marker=None, dark=False, scratch_tilt=0.16):
    cloud, flake, grain = s.cloud, s.flake, s.grain

    grain_field = s.add(
        s.mul(cloud, 0.58),
        s.add(s.mul(flake, 0.30), s.mul(grain, 0.12))
    )

    if dark:
        c0 = (0.073, 0.087, 0.094)
        c1 = (0.245, 0.269, 0.272)
    else:
        c0 = (0.125, 0.151, 0.165)
        c1 = (0.355, 0.383, 0.386)

    base = s.mix(c0, c1, s.ramp(grain_field, 0.28, 0.72))

    zinc = s.noise(
        s.vector("MULTIPLY", s.q, (0.79, 1.18, 1.43)),
        0.44, 2.3, 0.54
    )
    spangle = s.mul(s.ramp(zinc, 0.48, 0.61), 0.13)
    base = s.mix(base, (0.421, 0.442, 0.440), spangle)

    heat_tone = s.mix(
        (0.069, 0.079, 0.103),
        (0.194, 0.115, 0.058),
        s.ramp(flake, 0.35, 0.66)
    )
    base = s.mix(base, heat_tone, s.mul(heat, 0.66))

    contamination = s.add(
        s.mul(cloud, 0.47),
        s.add(s.mul(flake, 0.36), s.mul(grain, 0.17))
    )
    corrosion_field = s.add(
        contamination,
        s.add(s.mul(risk, 0.275), s.mul(runoff, 0.115))
    )
    ox_halo = s.ramp(corrosion_field, 0.625, 0.787)
    oxide = s.ramp(corrosion_field, 0.735, 0.823)
    oxide = s.mul(oxide, s.sub(1.0, s.mul(polished, 0.77)))

    base = s.mix(base, (0.183, 0.089, 0.035), s.mul(ox_halo, 0.43))
    rust_color = s.mix(
        (0.049, 0.016, 0.006),
        (0.286, 0.081, 0.019),
        s.ramp(s.add(s.mul(flake, 0.66), s.mul(grain, 0.34)), 0.30, 0.71)
    )
    base = s.mix(base, rust_color, oxide)
    base = s.mix(base, (0.102, 0.048, 0.019), s.mul(runoff, 0.43))

    grime = s.sat(s.add(
        s.mul(recess, s.add(0.36, s.mul(cloud, 0.55))),
        s.mul(s.ramp(cloud, 0.23, 0.39), 0.025)
    ))
    base = s.mix(base, (0.014, 0.021, 0.020), grime)

    salt_field = s.add(
        s.add(s.mul(flake, 0.46), s.mul(grain, 0.31)),
        s.add(s.mul(recess, 0.15), s.mul(risk, 0.13))
    )
    salt = s.mul(
        s.ramp(salt_field, 0.602, 0.716),
        s.ramp(cloud, 0.31, 0.57)
    )
    salt = s.mul(salt, 0.64)
    base = s.mix(base, (0.626, 0.644, 0.598), salt)

    scratches = s.scratches(scratch_tilt)
    wear = s.sat(s.add(
        s.mul(polished, s.add(0.55, s.mul(grain, 0.39))),
        s.mul(scratches, 0.49)
    ))
    base = s.mix(base, (0.474, 0.502, 0.505), wear)

    metal = s.sub(0.84, s.mul(cloud, 0.14))
    metal = s.blend(metal, 0.065, oxide)
    metal = s.blend(metal, 0.12, grime)
    metal = s.blend(metal, 0.025, salt)
    metal = s.blend(metal, 0.94, wear)

    wet = s.ramp(
        s.add(s.mul(cloud, 0.67), s.mul(flake, 0.33)), 0.37, 0.59
    )
    rough = s.sub(
        s.add(0.405, s.mul(grain, 0.19)),
        s.mul(wet, 0.205)
    )
    rough = s.blend(rough, 0.655, oxide)
    rough = s.blend(rough, 0.245, grime)
    rough = s.blend(rough, 0.748, salt)
    rough = s.blend(rough, 0.236, wear)

    height = s.add(
        s.mul(grain, 0.28),
        s.add(s.mul(flake, 0.17), s.mul(zinc, 0.105))
    )
    height = s.add(height, s.mul(salt, 0.25))
    height = s.sub(height, s.mul(oxide, 0.33))
    height = s.sub(height, s.mul(scratches, 0.34))

    if marker is not None:
        yellow = s.mix(
            (0.585, 0.326, 0.009),
            (0.949, 0.694, 0.041),
            s.ramp(flake, 0.27, 0.70)
        )
        base = s.mix(base, yellow, marker)
        metal = s.blend(metal, 0.025, marker)
        rough = s.blend(rough, 0.475, marker)
        height = s.add(height, s.mul(marker, 0.31))

    normal = s.bump(height, 0.00029, 0.52)
    return s.finish(base, s.sat(metal), s.sat(rough), normal)


def make_plate_material():
    s = Surface("RepairPlate | Aged zinc and marine oxidation",
                (0.233, 0.257, 0.267))

    edge_distance = s.perimeter()
    bolt_r = s.bolt_distance()
    outer_face = s.ramp(s.y, 14.0, 17.8)

    distortion = s.mul(s.sub(s.flake, 0.5), 4.5)
    cut = s.ramp(s.add(edge_distance, distortion), 9.0, 0.2)
    rim = s.ramp(edge_distance, 2.35, 0.0)

    washer_delta = s.sub(bolt_r, 27.4)
    washer_oxide = s.mul(
        s.ramp(s.add(washer_delta, distortion), 15.5, 0.0),
        outer_face
    )
    washer_dirt = s.mul(
        s.ramp(washer_delta, 4.3, -0.5), outer_face
    )

    # Distance to the clipped rectangular weld footprint.
    rib_dist = s.maximum(
        s.maximum(s.sub(s.ax, 180.0), s.sub(s.az, 15.0)),
        s.mul(s.sub(s.add(s.ax, s.az), 189.0), 0.70710678)
    )
    eye_dist = s.sub(
        s.length2(
            s.sub(s.ax, 23.0),
            s.mul(s.sub(s.z, 67.0), 0.66)
        ),
        8.3
    )
    weld_dist = s.minimum(rib_dist, eye_dist)

    heat = s.mul(
        outer_face,
        s.ramp(s.add(weld_dist, distortion), 13.0, 1.0)
    )
    heat = s.mul(heat, s.add(0.49, s.mul(s.cloud, 0.70)))

    weld_dirt = s.mul(outer_face, s.ramp(weld_dist, 3.7, -0.9))
    weld_rust = s.mul(
        outer_face,
        s.ramp(s.add(weld_dist, distortion), 7.5, -0.5)
    )

    # Long gravity-directed streaks under the clamp washers.
    streak_xyz = s.vector("MULTIPLY", s.q, (0.53, 0.21, 0.032))
    streak = s.noise(streak_xyz, 1.0, 3.5, 0.63)
    dx = s.absolute(s.sub(s.ax, 165.0))
    stripe_zone = s.ramp(dx, 33.0, 11.0)
    under_top = s.mul(s.ramp(s.z, 82.0, 69.0), s.ramp(s.z, -27.0, 62.0))
    under_bottom = s.ramp(s.z, -117.0, -134.0)
    below = s.maximum(under_top, under_bottom)
    runoff = s.mul(
        s.mul(outer_face, stripe_zone),
        s.mul(below, s.ramp(streak, 0.44, 0.70))
    )

    risk = s.sat(s.maximum(
        s.maximum(cut, washer_oxide),
        s.maximum(weld_rust, s.mul(runoff, 0.82))
    ))
    recess = s.sat(s.maximum(
        s.maximum(washer_dirt, weld_dirt),
        s.mul(s.ramp(edge_distance, 2.8, 0.0), 0.31)
    ))
    polished = s.mul(
        s.mul(rim, s.ramp(s.cloud, 0.34, 0.65)), 0.71
    )

    return weathered_steel(
        s, risk, recess, polished, heat, runoff,
        scratch_tilt=-0.116
    )


def make_gasket_material():
    s = Surface("RepairPlate | Compressed black marine rubber",
                (0.018, 0.023, 0.024))

    perimeter = s.perimeter()
    outside = s.ramp(perimeter, 1.3, -1.6)
    seam = s.ramp(s.y, -2.0, 3.5)
    rear_cut = s.ramp(s.y, -19.0, -23.8)

    grain_p = s.vector("MULTIPLY", s.q, (0.34, 2.45, 0.39))
    cut_grain = s.noise(grain_p, 1.0, 3.0, 0.68)
    mottling = s.add(s.mul(s.cloud, 0.68), s.mul(s.grain, 0.32))
    base = s.mix(
        (0.0065, 0.009, 0.009),
        (0.035, 0.042, 0.042),
        s.ramp(mottling, 0.28, 0.72)
    )

    abrasion = s.mul(
        outside,
        s.mul(
            s.ramp(cut_grain, 0.39, 0.69),
            s.ramp(s.flake, 0.38, 0.63)
        )
    )
    base = s.mix(base, (0.072, 0.077, 0.072), s.mul(abrasion, 0.55))
    base = s.mix(base, (0.0038, 0.006, 0.005), s.mul(seam, 0.68))

    salt = s.add(
        s.mul(s.flake, 0.54),
        s.add(s.mul(s.grain, 0.29), s.mul(seam, 0.17))
    )
    salt = s.mul(
        s.mul(s.ramp(salt, 0.636, 0.756), outside),
        s.ramp(s.cloud, 0.37, 0.65)
    )
    base = s.mix(base, (0.353, 0.355, 0.325), s.mul(salt, 0.68))

    rough = s.add(0.415, s.mul(s.grain, 0.195))
    rough = s.sub(rough, s.mul(s.cloud, 0.215))
    rough = s.add(rough, s.mul(rear_cut, 0.08))
    rough = s.blend(rough, 0.69, salt)
    height = s.add(
        s.mul(s.grain, 0.53),
        s.add(s.mul(cut_grain, 0.26), s.mul(salt, 0.34))
    )
    normal = s.bump(height, 0.000215, 0.48)
    return s.finish(base, 0.0, s.sat(rough), normal)


def make_washer_material():
    s = Surface("RepairPlate | Bearing washers",
                (0.21, 0.232, 0.236))
    r = s.bolt_distance()
    bottom = s.ramp(s.y, 22.0, 18.0)
    head_shadow = s.ramp(r, 23.3, 18.5)
    outer = s.ramp(r, 25.3, 28.3)
    crown = s.ramp(s.y, 24.3, 26.0)

    risk = s.sat(s.add(
        s.maximum(bottom, s.mul(head_shadow, 0.79)),
        s.mul(outer, 0.53)
    ))
    recess = s.maximum(s.mul(bottom, 0.92), s.mul(head_shadow, 0.65))
    polished = s.mul(
        crown,
        s.mul(
            s.ramp(r, 18.5, 23.0),
            s.add(0.40, s.mul(s.flake, 0.55))
        )
    )
    return weathered_steel(
        s, risk, recess, polished, dark=True, scratch_tilt=0.47
    )


def make_weld_material():
    s = Surface("RepairPlate | Ground stiffener and weld fillet",
                (0.185, 0.202, 0.209))
    foot = s.ramp(s.y, 23.1, 18.1)
    crown = s.ramp(s.y, 24.0, 25.9)
    margin = s.maximum(
        s.ramp(s.az, 7.3, 10.7),
        s.ramp(s.ax, 171.0, 175.8)
    )
    risk = s.maximum(foot, s.mul(margin, 0.48))
    polished = s.mul(
        s.mul(crown, margin),
        s.add(0.34, s.mul(s.flake, 0.66))
    )
    return weathered_steel(
        s, risk, s.mul(foot, 0.59), polished,
        heat=s.mul(foot, 0.92), scratch_tilt=0.025
    )


def make_eye_material():
    s = Surface("RepairPlate | Forged lifting eye",
                (0.175, 0.192, 0.195))
    foot = s.ramp(s.y, 29.0, 17.8)
    inside = s.ramp(s.ax, 22.0, 15.0)
    upper = s.ramp(s.z, 85.0, 106.0)
    contact = s.maximum(s.mul(inside, 0.48), upper)
    polished = s.mul(
        s.mul(contact, s.ramp(s.y, 27.0, 44.0)),
        s.add(0.47, s.mul(s.flake, 0.49))
    )
    return weathered_steel(
        s, s.maximum(foot, s.mul(s.cloud, 0.54)),
        s.mul(foot, 0.67), polished, heat=s.mul(foot, 0.81),
        dark=True, scratch_tilt=-0.4
    )


def make_bore_material():
    s = Surface("RepairPlate | Clamp bore interior",
                (0.034, 0.037, 0.035))
    steel = s.ramp(s.y, 3.8, 4.2)
    near_lip = s.ramp(s.y, 19.0, 25.9)
    rubber = s.mix(
        (0.006, 0.008, 0.008),
        (0.021, 0.024, 0.022), s.flake
    )
    iron = s.mix(
        (0.020, 0.025, 0.025),
        (0.111, 0.069, 0.035), s.cloud
    )
    iron = s.mix(iron, (0.185, 0.189, 0.178), s.mul(near_lip, 0.68))
    base = s.mix(rubber, iron, steel)
    normal = s.bump(s.grain, 0.00016, 0.54)
    return s.finish(
        base, s.mul(steel, 0.55),
        s.add(0.345, s.mul(s.grain, 0.21)), normal
    )


def make_shank_material():
    s = Surface("RepairPlate | Rolled threads and oily shanks",
                (0.115, 0.131, 0.136))

    angle = s.op("ARCTAN2", s.z, s.x)
    helix = s.sub(s.mul(s.y, TAU / 2.5), angle)
    wave = s.op("SINE", helix)
    rounded = s.op("ARCSINE", s.mul(wave, 0.964))
    thread_profile = s.add(0.5, s.mul(rounded, 0.377))

    thread_start = s.ramp(s.y, -11.5, -17.0)
    thread_end = s.ramp(s.y, -46.0, -44.7)
    thread_mask = s.mul(thread_start, thread_end)
    crest = s.blend(0.58, thread_profile, thread_mask)

    base = s.mix(
        (0.041, 0.050, 0.052),
        (0.241, 0.254, 0.249),
        s.mul(crest, s.add(0.45, s.mul(s.flake, 0.57)))
    )
    oxidation = s.mul(
        s.ramp(s.cloud, 0.49, 0.70),
        s.mul(s.inv(crest), 0.87)
    )
    base = s.mix(base, (0.126, 0.048, 0.014), oxidation)
    metal = s.blend(0.83, 0.13, oxidation)
    rough = s.add(0.238, s.mul(s.grain, 0.214))
    rough = s.add(rough, s.mul(oxidation, 0.22))
    micro = s.bump(s.grain, 0.000105, 0.37)
    normal = s.bump(crest, 0.00087, 0.86, micro)
    return s.finish(base, metal, rough, normal)


def make_head_material(index, hex_angle, marker_angle, marker_offset):
    s = Surface("RepairPlate | Bolt %d yellow witness paint" % index,
                (0.216, 0.231, 0.233))

    # The witness line is projected in local bolt coordinates, so it
    # continues over the machined chamfer and down the side flats.
    across = s.add(
        s.mul(s.x, -math.sin(marker_angle)),
        s.mul(s.z, math.cos(marker_angle))
    )
    across = s.sub(across, marker_offset)

    fine_edge = s.mul(s.sub(s.grain, 0.5), 0.25)
    half_width = 1.78 + random.uniform(-0.12, 0.15)
    stripe = s.ramp(
        s.add(s.absolute(across), fine_edge),
        half_width + 0.125, half_width - 0.125
    )
    paint_end = random.uniform(-5.7, -2.5)
    down_side = s.ramp(
        s.add(s.y, s.mul(s.sub(s.flake, 0.5), 0.94)),
        paint_end, paint_end + 0.53
    )
    skips = s.ramp(
        s.add(s.mul(s.grain, 0.55), s.mul(s.flake, 0.45)),
        0.245, 0.345
    )
    marker = s.mul(s.mul(stripe, down_side), skips)

    flat = None
    for k in range(3):
        a = hex_angle + PI / 6.0 + k * PI / 3.0
        projection = s.absolute(s.add(
            s.mul(s.x, math.cos(a)),
            s.mul(s.z, math.sin(a))
        ))
        flat = projection if flat is None else s.maximum(flat, projection)

    radius = s.length2(s.x, s.z)
    corner = s.ramp(radius, 19.45, 21.95)
    spanner = s.mul(
        s.ramp(flat, 18.15, 19.28),
        s.ramp(s.y, -9.8, -5.0)
    )
    top_lip = s.mul(s.ramp(s.y, 7.0, 9.6), s.ramp(radius, 16.4, 19.3))
    underside = s.ramp(s.y, -5.2, -9.8)

    polished = s.maximum(
        s.mul(corner, 0.82),
        s.maximum(s.mul(spanner, 0.49), s.mul(top_lip, 0.68))
    )
    polished = s.mul(polished, s.add(0.49, s.mul(s.flake, 0.73)))
    risk = s.maximum(underside, s.mul(corner, 0.57))
    risk = s.maximum(risk, s.mul(top_lip, 0.44))

    return weathered_steel(
        s, risk, s.mul(underside, 0.77), polished,
        marker=marker, dark=True,
        scratch_tilt=random.uniform(-0.8, 0.8)
    )


plate_mat = make_plate_material()
rubber_mat = make_gasket_material()
washer_mat = make_washer_material()
weld_mat = make_weld_material()
eye_mat = make_eye_material()
bore_mat = make_bore_material()
shank_mat = make_shank_material()

hex_angles = [math.radians(v) for v in (8.0, -12.0, 19.0, -5.0)]
marker_angles = [math.radians(v) for v in (31.0, -21.0, 12.0, 54.0)]
marker_offsets = (0.22, -0.29, 0.11, -0.18)

head_mats = [
    make_head_material(i, hex_angles[i], marker_angles[i], marker_offsets[i])
    for i in range(4)
]


# ---------------------------------------------------------------------------
# Low-overhead mesh construction.
# Closed connected components are oriented independently before assembly.
# ---------------------------------------------------------------------------

class Assembly:
    def __init__(self, name, materials):
        self.name = name
        self.materials = materials
        self.bm = bmesh.new()
        self.detail = self.bm.faces.layers.float.new("detail")
        self.groups = {}
        self.component = []

    def v(self, x, y, z):
        return self.bm.verts.new((x * MM, y * MM, z * MM))

    def f(self, vertices, material, detail=1.0, smooth=None):
        face = self.bm.faces.new(tuple(vertices))
        face.material_index = material
        face[self.detail] = detail
        face.smooth = smooth is not None
        self.groups[face] = smooth
        self.component.append(face)
        return face

    def band(self, first, second, material, detail, smooth=None):
        assert len(first) == len(second)
        n = len(first)
        faces = []
        for i in range(n):
            j = (i + 1) % n
            faces.append(self.f(
                (first[i], second[i], second[j], first[j]),
                material, detail, smooth
            ))
        return faces

    def orient(self, reference, axis, sign):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.component)
        self.bm.normal_update()
        if reference.normal[axis] * sign < 0.0:
            bmesh.ops.reverse_faces(self.bm, faces=self.component)
        self.bm.normal_update()
        self.component = []

    def finish(self, location=(0.0, 0.0, 0.0)):
        assert not self.component

        for edge in self.bm.edges:
            assert len(edge.link_faces) == 2, "Open or non-manifold mesh"
            a, b = edge.link_faces
            ga = self.groups.get(a)
            gb = self.groups.get(b)
            edge.smooth = ga is not None and ga == gb

        self.bm.normal_update()
        mesh = bpy.data.meshes.new(self.name + "_Mesh")
        for mat in self.materials:
            mesh.materials.append(mat)

        self.bm.to_mesh(mesh)
        self.bm.free()
        mesh.update()
        mesh.calc_loop_triangles()

        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = location
        return obj


BODY_STEEL = 0
BODY_RUBBER = 1
BODY_WASHER = 2
BODY_WELD = 3
BODY_EYE = 4
BODY_BORE = 5

body = Assembly(
    "RepairPlate",
    [plate_mat, rubber_mat, washer_mat, weld_mat, eye_mat, bore_mat]
)

# The two terminal perimeter loops have four additional side midpoints.
# They permit exact, hole-aware triangulation of the broad plate faces.
QUADRANTS = ((1, 1), (-1, 1), (-1, -1), (1, -1))
SIDE_KEYS = ((0, 1), (-1, 0), (0, -1), (1, 0))


def perimeter_ring(y, expansion, split_sides=False):
    radius = 20.0 + expansion
    corners = {}
    ordered = []

    for sx, sz in QUADRANTS:
        quarter = []
        for i in range(5):
            a = i * PI / 8.0
            x = sx * (200.0 + radius * math.cos(a))
            z = sz * (130.0 + radius * math.sin(a))
            quarter.append(body.v(x, y, z))
        corners[(sx, sz)] = quarter
        ordered.extend(quarter if sx * sz > 0 else reversed(quarter))

    mids = {}
    if split_sides:
        for sx, sz in SIDE_KEYS:
            mids[(sx, sz)] = body.v(
                sx * (220.0 + expansion),
                y,
                sz * (150.0 + expansion)
            )
    return ordered, corners, mids


# Rear cut lip, compressed bulge, gasket shoulder, steel rear bevel,
# flame-cut edge and ground outer bevel.
perimeter_profile = (
    (-24.0,  0.35),
    (-22.0,  2.75),
    (-11.1,  4.10),
    (  1.65, 2.95),
    (  4.0,  1.05),
    (  4.0, -1.15),
    (  5.25, 0.00),
    ( 16.55, 0.00),
    ( 18.0, -1.45),
)

perimeter = [
    perimeter_ring(y, ex, i in (0, 8))
    for i, (y, ex) in enumerate(perimeter_profile)
]

wall_settings = (
    (BODY_RUBBER, 0.58, "rubber_bulge"),
    (BODY_RUBBER, 0.68, "rubber_bulge"),
    (BODY_RUBBER, 0.72, "rubber_bulge"),
    (BODY_RUBBER, 0.69, "rubber_bulge"),
    (BODY_RUBBER, 0.55, None),
    (BODY_STEEL,  0.67, "rear_bevel"),
    (BODY_STEEL,  0.78, "ground_edge"),
    (BODY_STEEL,  0.96, "front_bevel"),
)

for h, (material, detail, group) in enumerate(wall_settings):
    lower, _, lower_mids = perimeter[h]
    upper, _, upper_mids = perimeter[h + 1]
    for i in range(20):
        j = (i + 1) % 20
        face = [lower[i], upper[i]]
        if i % 5 == 4:
            key = SIDE_KEYS[i // 5]
            if key in upper_mids:
                face.append(upper_mids[key])
        face.extend((upper[j], lower[j]))
        if i % 5 == 4:
            key = SIDE_KEYS[i // 5]
            if key in lower_mids:
                face.append(lower_mids[key])
        body.f(face, material, detail, group)


# Each washer is built continuously into the surrounding plate topology.
# The bore remains completely open through both steel and rubber.
washer_profile = (
    (-24.0, 12.45),
    ( 26.1, 12.45),
    ( 26.1, 27.05),
    ( 24.75, 28.40),
    ( 19.1, 28.40),
    ( 18.0, 27.30),
)

washer_loops = {}

for sx, sz in QUADRANTS:
    loops = []
    for y, r in washer_profile:
        ring = []
        for i in range(20):
            a = TAU * i / 20.0
            ring.append(body.v(
                sx * (165.0 + r * math.cos(a)),
                y,
                sz * (100.0 + r * math.sin(a))
            ))
        loops.append(ring)

    washer_loops[(sx, sz)] = loops

    body.band(loops[0], loops[1], BODY_BORE, 0.36, "bore")
    body.band(loops[1], loops[2], BODY_WASHER, 0.96)
    body.band(loops[2], loops[3], BODY_WASHER, 1.00, "washer_crown")
    body.band(loops[3], loops[4], BODY_WASHER, 0.91, "washer_wall")
    body.band(loops[4], loops[5], BODY_WASHER, 0.84, "washer_foot")


def quadrant_surface(outer, inner, material, detail):
    # Each outer edge sees one designated point on the circular bore.
    # Intermediate arcs are filled with fans from convex outer vertices.
    # The resulting annulus contains no internal caps or overlapping faces.
    spokes = (0, 2, 2, 3, 3, 5, 10, 15)
    first = None
    for i in range(8):
        j = (i + 1) % 8
        a = spokes[i]
        b = spokes[j] if j else 20
        face = body.f(
            (outer[i], outer[j], inner[a % 20]),
            material, detail
        )
        if first is None:
            first = face
        for k in range(a, b):
            body.f(
                (outer[j], inner[(k + 1) % 20], inner[k % 20]),
                material, detail
            )
    return first


front_reference = None

for side_index, washer_index, y, material, importance in (
    (0, 0, -24.0, BODY_RUBBER, 0.30),
    (8, 5,  18.0, BODY_STEEL,  1.00),
):
    _, corners, mids = perimeter[side_index]
    center = body.v(0.0, y, 0.0)

    for sx, sz in QUADRANTS:
        outer = (
            [mids[(sx, 0)]]
            + corners[(sx, sz)]
            + [mids[(0, sz)], center]
        )
        inner = washer_loops[(sx, sz)][washer_index]
        reference = quadrant_surface(outer, inner, material, importance)
        if side_index == 8 and (sx, sz) == (1, 1):
            front_reference = reference

body.orient(front_reference, 1, 1.0)


# ---------------------------------------------------------------------------
# Shallow welded horizontal stiffener.
# The lower footprint intersects the plate. Its sloping fillet, straight
# web and upper ground chamfer have distinct physical profiles.
# ---------------------------------------------------------------------------

def stiffener_ring(y, hx, hz, cut):
    points = (
        ( hx,       -hz + cut),
        ( hx,        hz - cut),
        ( hx - cut,  hz),
        (-hx + cut,  hz),
        (-hx,        hz - cut),
        (-hx,       -hz + cut),
        (-hx + cut, -hz),
        ( hx - cut, -hz),
    )
    return [body.v(x, y, z) for x, z in points]


rib = [
    stiffener_ring(17.35, 180.50, 15.50, 6.15),
    stiffener_ring(21.55, 175.80, 10.80, 3.65),
    stiffener_ring(24.55, 175.80, 10.80, 3.65),
    stiffener_ring(26.00, 174.35,  9.35, 2.80),
]

body.f(rib[0], BODY_WELD, 0.30)
body.band(rib[0], rib[1], BODY_WELD, 0.94)
body.band(rib[1], rib[2], BODY_WELD, 0.82)
body.band(rib[2], rib[3], BODY_WELD, 0.96)
rib_top = body.f(rib[3], BODY_WELD, 0.98)
body.orient(rib_top, 1, 1.0)


# ---------------------------------------------------------------------------
# Forged lifting eye, bent from 11.3 mm stock.
# A tilted semicircular crown leaves a real opening for a hook.
# Its two enlarged weld feet penetrate the front plate.
# ---------------------------------------------------------------------------

eye_radius = 23.0
eye_stock = 5.65
eye_y = 35.0
foot_y = 18.0
foot_z = 67.0
tilt_y = 0.66
tilt_z = math.sqrt(1.0 - tilt_y * tilt_y)

ux = Vector((1.0, 0.0, 0.0))
up = Vector((0.0, tilt_y, tilt_z))
cross = Vector((0.0, -tilt_z, tilt_y))
eye_center = Vector((
    0.0,
    eye_y,
    foot_z + (eye_y - foot_y) * tilt_z / tilt_y
))


def eye_section(center, radial, radius, foot=False):
    vertices = []
    for i in range(8):
        t = TAU * i / 8.0
        if foot:
            p = (
                center
                + radial * (radius * math.cos(t))
                + Vector((0.0, 0.0, radius * math.sin(t) / tilt_y))
            )
        else:
            p = (
                center
                + radial * (radius * math.cos(t))
                + cross * (radius * math.sin(t))
            )
        vertices.append(body.v(p.x, p.y, p.z))
    return vertices


def eye_foot(side):
    return eye_section(
        Vector((
            side * eye_radius, 17.1,
            foot_z - 0.9 * tilt_z / tilt_y
        )),
        ux * side, 8.65, True
    )


def eye_neck(side):
    y = 24.55
    return eye_section(
        Vector((
            side * eye_radius, y,
            foot_z + (y - foot_y) * tilt_z / tilt_y
        )),
        ux * side, eye_stock
    )


eye = [eye_foot(-1.0), eye_neck(-1.0)]

for i in range(11):
    angle = PI - i * PI / 10.0
    radial = ux * math.cos(angle) + up * math.sin(angle)
    eye.append(eye_section(
        eye_center + radial * eye_radius, radial, eye_stock
    ))

eye.extend((eye_neck(1.0), eye_foot(1.0)))

eye_base = body.f(eye[0], BODY_EYE, 0.30)
for i in range(len(eye) - 1):
    group = "eye_foot" if i in (0, len(eye) - 2) else "eye_bar"
    body.band(eye[i], eye[i + 1], BODY_EYE, 0.91, group)

body.f(eye[-1], BODY_EYE, 0.30)
body.orient(eye_base, 1, -1.0)

repair_plate = body.finish()


# ---------------------------------------------------------------------------
# Four individually movable bolts. Mesh coordinates are local to the
# precise animation pivots, with the driving axis parallel to world Y.
# ---------------------------------------------------------------------------

pivots = (
    ( 0.165, 0.036,  0.100),
    (-0.165, 0.036,  0.100),
    ( 0.165, 0.036, -0.100),
    (-0.165, 0.036, -0.100),
)


def circular_ring(builder, radius, y, sides, phase):
    return [
        builder.v(
            radius * math.cos(phase + TAU * i / sides),
            y,
            radius * math.sin(phase + TAU * i / sides)
        )
        for i in range(sides)
    ]


def hex_ring(builder, radius, y, phase, corner_angle):
    result = []
    for i in range(6):
        direction = phase + i * PI / 3.0
        for d in (-corner_angle, corner_angle):
            a = direction + d
            result.append(builder.v(
                radius * math.cos(a), y, radius * math.sin(a)
            ))
    return result


def connect_shank_to_head(builder, inner, outer, angle_offset):
    # Both boundaries lie in the underside bearing plane.
    # Merge their angular sequences to tessellate the annulus.
    inner_angles = [i * TAU / 20.0 for i in range(20)]
    outer_angles = []
    for i in range(6):
        outer_angles.extend((
            i * PI / 3.0 - angle_offset,
            i * PI / 3.0 + angle_offset
        ))

    i = 0
    j = 0
    while i < 20 or j < 12:
        ai = (
            inner_angles[(i + 1) % 20] + (TAU if i + 1 >= 20 else 0.0)
            if i < 20 else float("inf")
        )
        aj = (
            outer_angles[(j + 1) % 12] + (TAU if j + 1 >= 12 else 0.0)
            if j < 12 else float("inf")
        )
        if ai < aj:
            builder.f(
                (inner[i % 20], inner[(i + 1) % 20], outer[j % 12]),
                0, 0.42
            )
            i += 1
        else:
            builder.f(
                (inner[i % 20], outer[(j + 1) % 12], outer[j % 12]),
                0, 0.42
            )
            j += 1


def build_bolt(index):
    phase = hex_angles[index]
    bolt = Assembly(
        "Move_bolt%d" % index,
        [head_mats[index], shank_mat]
    )

    # The tip reaches exactly 46 mm behind the local pivot.
    # The conical lead ends in a small machined flat.
    shaft = [
        circular_ring(bolt,  5.35, -46.0, 20, phase),
        circular_ring(bolt, 11.00, -40.6, 20, phase),
        circular_ring(bolt, 11.00, -10.0, 20, phase),
    ]

    tip = bolt.f(shaft[0], 1, 0.43)
    bolt.band(shaft[0], shaft[1], 1, 0.68, "lead_chamfer")
    bolt.band(shaft[1], shaft[2], 1, 0.80, "threaded_shank")

    # Narrow corner flats prevent knife edges while maintaining the exact
    # 44 mm maximum head diameter. The crown has a turned upper chamfer.
    corner = math.radians(1.95)
    head = [
        hex_ring(bolt, 21.02, -10.0, phase, corner),
        hex_ring(bolt, 22.00,  -8.9, phase, corner),
        hex_ring(bolt, 22.00,   7.7, phase, corner),
        hex_ring(bolt, 18.98,  10.0, phase, math.radians(13.6)),
    ]

    connect_shank_to_head(bolt, shaft[-1], head[0], corner)
    bolt.band(head[0], head[1], 0, 0.79)
    bolt.band(head[1], head[2], 0, 1.00)
    bolt.band(head[2], head[3], 0, 1.00)
    bolt.f(head[3], 0, 1.00)

    bolt.orient(tip, 1, -1.0)
    obj = bolt.finish(pivots[index])
    obj.parent = repair_plate
    obj.rotation_mode = 'XYZ'
    return obj


bolts = [build_bolt(i) for i in range(4)]


# ---------------------------------------------------------------------------
# Final topology and budget checks. No modifiers, UV generation, scene
# operators, external resources or auxiliary objects are required.
# ---------------------------------------------------------------------------

finished_objects = [repair_plate] + bolts
triangle_count = 0

for obj in finished_objects:
    mesh = obj.data
    mesh.calc_loop_triangles()
    triangle_count += len(mesh.loop_triangles)
    assert len(mesh.materials) > 0
    assert mesh.attributes.get("detail") is not None
    assert len(mesh.uv_layers) == 0

assert triangle_count == 2496, "Unexpected triangulation"
assert triangle_count <= 2500
