import bpy
import bmesh
import math
import random
from mathutils import Vector

# NetControlStand
# Blender 5.3
# Dimensions in metres. Z up, front facing -Y.
# Geometry is constructed directly without modifiers or UV coordinates.

random.seed(17423)

PI = math.pi
TAU = 2.0 * PI

X = Vector((1.0, 0.0, 0.0))
Y = Vector((0.0, 1.0, 0.0))
Z = Vector((0.0, 0.0, 1.0))
O = Vector((0.0, 0.0, 0.0))

verts = []
faces = []
face_materials = []
face_smooth = []
abrasion = []
materials = []


# ---------------------------------------------------------------------------
# Procedural material utilities
# ---------------------------------------------------------------------------

def rgb(value):
    value = value.lstrip("#")
    result = []
    for i in (0, 2, 4):
        c = int(value[i:i + 2], 16) / 255.0
        result.append(
            c / 12.92 if c <= 0.04045
            else ((c + 0.055) / 1.055) ** 2.4
        )
    return tuple(result) + (1.0,)


class Surface:
    def __init__(self, name, preview, metallic, roughness):
        self.mat = bpy.data.materials.new(name)

        if self.mat.node_tree is None:
            self.mat.use_nodes = True

        self.mat.diffuse_color = rgb(preview)
        self.mat.metallic = metallic
        self.mat.roughness = roughness

        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()
        self.rows = {}

        self.out = self.node("ShaderNodeOutputMaterial", 12)
        self.bsdf = self.node("ShaderNodeBsdfPrincipled", 11)

        self.link(self.bsdf.outputs["BSDF"], self.out.inputs["Surface"])

        self.tex = self.node("ShaderNodeTexCoord", 0)
        self.p = self.tex.outputs["Object"]

        sep = self.node("ShaderNodeSeparateXYZ", 1)
        self.link(self.p, sep.inputs[0])

        self.x = sep.outputs[0]
        self.y = sep.outputs[1]
        self.z = sep.outputs[2]

        attr = self.node("ShaderNodeAttribute", 0)
        attr.attribute_type = 'GEOMETRY'
        attr.attribute_name = "Wear"
        self.wear = attr.outputs["Fac"]

    def node(self, kind, column=3):
        n = self.nodes.new(kind)
        row = self.rows.get(column, 0)
        n.location = (column * 235 - 1500, 700 - row * 185)
        self.rows[column] = row + 1
        return n

    def link(self, source, socket):
        if isinstance(source, (int, float, tuple, list)):
            socket.default_value = source
        else:
            self.links.new(source, socket)

    def math(self, operation, a, b=None, c=None, column=4, clamp=False):
        n = self.node("ShaderNodeMath", column)
        n.operation = operation
        n.use_clamp = clamp
        self.link(a, n.inputs[0])

        if b is not None:
            self.link(b, n.inputs[1])

        if c is not None:
            self.link(c, n.inputs[2])

        return n.outputs[0]

    def add(self, a, b, col=4):
        return self.math("ADD", a, b, column=col)

    def sub(self, a, b, col=4):
        return self.math("SUBTRACT", a, b, column=col)

    def mul(self, a, b, col=4):
        return self.math("MULTIPLY", a, b, column=col)

    def mad(self, a, b, c, col=4, clamp=False):
        return self.math("MULTIPLY_ADD", a, b, c, col, clamp)

    def absolute(self, value):
        return self.math("ABSOLUTE", value, column=3)

    def ramp(self, value, low, high, col=5):
        return self.mad(
            value,
            1.0 / (high - low),
            -low / (high - low),
            col,
            True
        )

    def mix(self, factor, a, b, column=7):
        n = self.node("ShaderNodeMix", column)
        n.data_type = 'RGBA'
        n.blend_type = 'MIX'
        n.clamp_factor = True

        self.link(factor, n.inputs[0])
        self.link(a, n.inputs[6])
        self.link(b, n.inputs[7])

        return n.outputs[2]

    def scale_vector(self, scale):
        n = self.node("ShaderNodeVectorMath", 1)
        n.operation = 'MULTIPLY'
        self.link(self.p, n.inputs[0])
        n.inputs[1].default_value = scale
        return n.outputs[0]

    def noise(self, scale, detail=3.0, roughness=0.63,
              distortion=0.0, vector=None):
        n = self.node("ShaderNodeTexNoise", 2)
        n.noise_dimensions = '3D'

        self.link(
            self.p if vector is None else vector,
            n.inputs["Vector"]
        )

        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = roughness
        n.inputs["Distortion"].default_value = distortion

        return n.outputs["Fac"]

    def finish(self, color, metallic, roughness,
               height=None, strength=0.25, distance=0.00018):

        self.link(color, self.bsdf.inputs["Base Color"])
        self.link(metallic, self.bsdf.inputs["Metallic"])
        self.link(roughness, self.bsdf.inputs["Roughness"])

        if height is not None:
            bump = self.node("ShaderNodeBump", 10)
            bump.inputs["Strength"].default_value = strength
            bump.inputs["Distance"].default_value = distance

            self.link(height, bump.inputs["Height"])
            self.link(bump.outputs["Normal"], self.bsdf.inputs["Normal"])

        materials.append(self.mat)
        return len(materials) - 1


def enamel(name, dark, light, yellow=False, weld=False):
    s = Surface(name, dark, 0.10, 0.48)

    broad = s.noise(5.4, 5.0, 0.67, 0.22)
    clouds = s.noise(26.0, 4.0, 0.68, 0.13)
    chips = s.noise(136.0, 4.5, 0.73, 0.28)
    grain = s.noise(710.0, 2.5, 0.67)
    pits = s.noise(1450.0, 2.0, 0.66)

    streak_vector = s.scale_vector((105.0, 105.0, 4.5))
    streaks = s.noise(1.0, 4.5, 0.69, 0.32, streak_vector)

    thin_vector = s.scale_vector((335.0, 335.0, 11.0))
    thin = s.noise(1.0, 3.0, 0.65, 0.18, thin_vector)

    # Uneven fading and chalking of the marine enamel.
    fade = s.add(s.mul(broad, 0.72), s.mul(clouds, 0.28))
    fade = s.ramp(fade, 0.23, 0.78)

    paint = s.mix(fade, rgb(dark), rgb(light))

    # Vertical runoff beneath the lid and around the lower cabinet.
    lid_run = s.ramp(s.z, 0.68, 0.966)
    foot_run = s.ramp(s.z, 0.24, 0.015)

    # Localized deposits beneath the access cover fasteners.
    side = s.ramp(s.x, 0.091, 0.102)

    bolt_y = s.absolute(s.add(s.y, 0.018))
    bolt_line = s.absolute(s.sub(bolt_y, 0.066))
    bolt_line = s.ramp(bolt_line, 0.014, 0.001)

    upper_tail = s.mul(
        s.ramp(s.z, 0.55, 0.746),
        s.ramp(s.z, 0.761, 0.744)
    )

    lower_tail = s.mul(
        s.ramp(s.z, 0.18, 0.35),
        s.ramp(s.z, 0.37, 0.35)
    )

    bolt_tails = s.mul(
        side,
        s.mul(bolt_line, s.add(upper_tail, lower_tail))
    )

    runs = s.add(s.mul(streaks, 0.74), s.mul(thin, 0.26))
    run_mask = s.ramp(runs, 0.528, 0.714)

    run_strength = s.add(
        0.14,
        s.add(s.mul(lid_run, 0.28), s.mul(foot_run, 0.21))
    )

    run_strength = s.add(run_strength, s.mul(bolt_tails, 0.65))
    grime = s.mul(run_mask, run_strength)

    paint = s.mix(
        grime,
        paint,
        rgb("61412a" if yellow else "28322a"),
        7
    )

    salt = s.mul(
        s.ramp(thin, 0.625, 0.765),
        s.add(0.10, s.mul(run_strength, 0.42))
    )

    salt = s.mul(salt, s.ramp(clouds, 0.31, 0.66))
    paint = s.mix(salt, paint, rgb("b8b9a5"), 7)

    # Broken topcoat, exposed grey primer and oxidized steel.
    patch = s.add(s.mul(chips, 0.47), s.mul(grain, 0.30))
    patch = s.add(patch, s.mul(clouds, 0.23))

    edge = s.mul(s.wear, 0.304 if yellow else 0.275)

    damage = s.add(patch, edge, 5)
    damage = s.add(damage, s.mul(foot_run, 0.027), 5)
    damage = s.add(damage, s.mul(bolt_tails, 0.059), 5)

    primer_mask = s.ramp(damage, 0.687, 0.730, 6)
    exposed = s.ramp(damage, 0.758, 0.793, 6)

    primer = s.mix(clouds, rgb("525b59"), rgb("94958a"), 6)
    paint = s.mix(primer_mask, paint, primer, 8)

    corrosion = s.add(s.mul(clouds, 0.68), s.mul(chips, 0.32))
    corrosion = s.ramp(corrosion, 0.32, 0.68, 6)

    rust = s.mix(corrosion, rgb("3e2318"), rgb("a15428"), 6)
    steel = s.mix(grain, rgb("606965"), rgb("b0b9b5"), 6)

    polish = s.add(s.mul(s.wear, 0.48), s.mul(broad, 0.72))
    polish = s.sub(polish, s.mul(foot_run, 0.21))
    polish = s.ramp(polish, 0.565, 0.915, 6)

    bare = s.mix(polish, rust, steel, 7)
    color = s.mix(exposed, paint, bare, 8)

    # Wet lower surfaces retain irregular patches of water.
    wet = s.ramp(
        s.add(s.z, s.mul(clouds, 0.12)),
        0.275,
        0.048
    )
    wet = s.mul(wet, s.ramp(broad, 0.16, 0.62))

    color = s.mix(s.mul(wet, 0.23), color, rgb("101b17"), 9)

    metal = s.add(
        0.035,
        s.mul(exposed, s.add(0.075, s.mul(polish, 0.85))),
        8
    )

    rough = s.mad(grain, 0.215, 0.356, 7)
    rough = s.add(rough, s.mul(primer_mask, 0.085), 8)
    rough = s.add(rough, s.mul(grime, 0.104), 8)
    rough = s.sub(rough, s.mul(s.mul(polish, exposed), 0.235), 8)
    rough = s.sub(rough, s.mul(wet, 0.218), 9)
    rough = s.ramp(rough, -0.035, 1.07, 9)

    height = s.add(s.mul(grain, 0.24), s.mul(pits, 0.14), 7)
    height = s.add(height, s.mul(chips, 0.13), 7)
    height = s.sub(height, s.mul(primer_mask, 0.24), 8)
    height = s.sub(height, s.mul(exposed, 0.24), 8)

    if weld:
        run = s.add(s.add(s.x, s.y), s.mul(s.z, 0.82))
        run = s.add(s.mul(run, 1930.0), s.mul(clouds, 4.6))

        ripple = s.math("SINE", run, column=6)
        ripple = s.mad(ripple, 0.5, 0.5, 6)

        height = s.add(height, s.mul(ripple, 0.57), 9)
        color = s.mix(
            s.mul(ripple, 0.085),
            color,
            rgb("a8a185"),
            9
        )

    return s.finish(
        color,
        metal,
        rough,
        height,
        0.43 if weld else 0.31,
        0.00076 if weld else 0.00034
    )


def metal_surface(name, dark, light, base_rough,
                  oxidation=0.22, bright=False):

    s = Surface(name, light, 0.90, base_rough)

    broad = s.noise(22.0, 4.0, 0.68)
    patina = s.noise(185.0, 3.5, 0.72, 0.18)
    fine = s.noise(1250.0, 2.0, 0.62)

    brushing = s.noise(
        1.0, 3.0, 0.58, 0.12,
        s.scale_vector((95.0, 130.0, 1850.0))
    )

    shade = s.add(s.mul(broad, 0.45), s.mul(patina, 0.55))
    shade = s.ramp(shade, 0.24, 0.77)

    color = s.mix(shade, rgb(dark), rgb(light), 6)

    wet = s.ramp(s.z, 0.21, 0.018)

    oxide_field = s.add(s.mul(patina, 0.64), s.mul(broad, 0.36))
    oxide_field = s.add(oxide_field, s.mul(wet, 0.044))
    oxide_field = s.sub(oxide_field, s.mul(s.wear, 0.055))

    oxide = s.mul(
        s.ramp(oxide_field, 0.545, 0.705),
        oxidation
    )

    rust = s.mix(fine, rgb("3a271c"), rgb("995630"), 6)

    color = s.mix(oxide, color, rust)
    color = s.mix(
        s.mul(s.wear, 0.22 if bright else 0.15),
        color,
        rgb("d9ded8"),
        8
    )

    metal = s.sub(0.965, s.mul(oxide, 0.84), 8)

    rough = s.mad(brushing, 0.16, base_rough - 0.08, 7)
    rough = s.add(rough, s.mul(oxide, 0.36), 8)
    rough = s.sub(rough, s.mul(wet, 0.065), 8)
    rough = s.sub(rough, s.mul(s.wear, 0.048), 9)

    height = s.add(s.mul(fine, 0.50), s.mul(brushing, 0.30))
    height = s.sub(height, s.mul(oxide, 0.28))

    return s.finish(
        color, metal, rough, height, 0.22, 0.000115
    )


def rubber_surface(name, dark, light, roughness, hose=False):
    s = Surface(name, dark, 0.0, roughness)

    grime = s.noise(38.0, 4.0, 0.7)
    grain = s.noise(1150.0, 3.0, 0.66)

    shade = s.add(s.mul(grime, 0.67), s.mul(grain, 0.33))

    color = s.mix(
        s.ramp(shade, 0.20, 0.80),
        rgb(dark),
        rgb(light)
    )

    wet = s.ramp(s.z, 0.31, 0.025)

    rough = s.mad(grain, 0.185, roughness - 0.09)
    rough = s.sub(rough, s.mul(wet, 0.13))

    height = grain

    if hose:
        along = s.add(s.mul(s.z, 2550.0), s.mul(s.x, 820.0))
        along = s.add(along, s.mul(grime, 1.3))

        cloth = s.math("SINE", along)
        height = s.add(s.mul(grain, 0.7), s.mul(cloth, 0.085))

        color = s.mix(
            s.mul(s.wear, 0.18),
            color,
            rgb("77796c"),
            8
        )

    return s.finish(
        color, 0.0, rough, height, 0.27, 0.000145
    )


def stop_material():
    s = Surface(
        "Stop | weathered red thermoset",
        "ad2118", 0.0, 0.36
    )

    broad = s.noise(42.0, 4.0, 0.66, 0.12)
    scuff = s.noise(272.0, 4.0, 0.71)
    fine = s.noise(1350.0, 2.0, 0.6)

    shade = s.ramp(
        s.add(s.mul(broad, 0.68), s.mul(scuff, 0.32)),
        0.22,
        0.76
    )

    color = s.mix(shade, rgb("831610"), rgb("d43422"))

    wear = s.add(scuff, s.mul(s.wear, 0.205))
    wear = s.ramp(wear, 0.715, 0.865)

    color = s.mix(
        s.mul(wear, 0.57),
        color,
        rgb("eb8a65"),
        8
    )

    rough = s.mad(fine, 0.18, 0.24)
    rough = s.add(rough, s.mul(wear, 0.20))

    height = s.sub(s.mul(fine, 0.42), s.mul(wear, 0.22))

    return s.finish(
        color, 0.0, rough, height, 0.23, 0.00012
    )


GREEN = enamel(
    "Enamel | deep Atlantic green",
    "18382e", "486957"
)

COVER = enamel(
    "Enamel | faded service panels",
    "214438", "577361"
)

YELLOW = enamel(
    "Enamel | worn safety ochre",
    "ad6a12", "edba41", True
)

WELD = enamel(
    "Enamel | welded fillets",
    "203d31", "536953", weld=True
)

STEEL = metal_surface(
    "Steel | galvanized fasteners",
    "59615e", "aeb4ad", 0.34, 0.44
)

BRIGHT = metal_surface(
    "Steel | rubbed stainless",
    "838c8b", "d1d6ce", 0.235, 0.13, True
)

DARKSTEEL = metal_surface(
    "Steel | phosphate and grease",
    "202726", "505955", 0.43, 0.49
)

FITTING = metal_surface(
    "Steel | hydraulic zinc plating",
    "686b5e", "b7b49b", 0.30, 0.32
)

RUBBER = rubber_surface(
    "Rubber | aged sealing compound",
    "090d0c", "282f2b", 0.60
)

HOSE = rubber_surface(
    "Rubber | reinforced hydraulic hose",
    "101514", "373d37", 0.51, True
)

RECESS = rubber_surface(
    "Recess | oil-darkened interior",
    "050706", "131917", 0.69
)

RED = stop_material()


# ---------------------------------------------------------------------------
# Geometry utilities
# ---------------------------------------------------------------------------

def frame(origin=O, u=X, v=Y, w=Z):
    return (Vector(origin), Vector(u), Vector(v), Vector(w))


WORLD = frame()


def point(f, x=0.0, y=0.0, z=0.0):
    return f[0] + f[1] * x + f[2] * y + f[3] * z


def offset(f, x=0.0, y=0.0, z=0.0):
    return (point(f, x, y, z), f[1], f[2], f[3])


def spin_frame(f, angle):
    c = math.cos(angle)
    s = math.sin(angle)

    return (
        f[0],
        f[1] * c + f[2] * s,
        -f[1] * s + f[2] * c,
        f[3]
    )


def axis_frame(origin, direction):
    w = Vector(direction).normalized()
    guide = Z if abs(w.dot(Z)) < 0.94 else X

    u = guide.cross(w).normalized()
    v = w.cross(u).normalized()

    return frame(origin, u, v, w)


def vertex(p, wear=0.0):
    verts.append(tuple(p))
    abrasion.append(max(0.0, min(1.0, float(wear))))
    return len(verts) - 1


def face(indices, material, smooth=False):
    faces.append(tuple(indices))
    face_materials.append(material)
    face_smooth.append(smooth)


def bridge(a, b, material, smooth=True):
    assert len(a) == len(b)
    n = len(a)

    for i in range(n):
        j = (i + 1) % n
        face((a[i], a[j], b[j], b[i]), material, smooth)


def band_material(material, index):
    if isinstance(material, (list, tuple)):
        return material[min(index, len(material) - 1)]

    return material


def close_loft(rings, material, smooth=True, cyclic=False,
               cap_material=None, flat_bands=()):

    count = len(rings) if cyclic else len(rings) - 1

    for i in range(count):
        bridge(
            rings[i],
            rings[(i + 1) % len(rings)],
            band_material(material, i),
            smooth and i not in flat_bands
        )

    if not cyclic:
        m0 = (
            band_material(material, 0)
            if cap_material is None else cap_material
        )
        m1 = (
            band_material(material, count - 1)
            if cap_material is None else cap_material
        )

        face(reversed(rings[0]), m0, False)
        face(rings[-1], m1, False)


def rounded_rectangle(hx, hy, radius, segments=3):
    radius = min(radius, hx * 0.999, hy * 0.999)
    result = []

    for quadrant in range(4):
        a = quadrant * PI * 0.5

        cx = (hx - radius) * (
            1 if quadrant in (0, 3) else -1
        )
        cy = (hy - radius) * (
            1 if quadrant in (0, 1) else -1
        )

        for j in range(segments + 1):
            t = a + PI * 0.5 * j / segments

            result.append((
                cx + radius * math.cos(t),
                cy + radius * math.sin(t)
            ))

    return result


def rect_loft(f, profile, material, segments=3, cyclic=False,
              smooth=True, cap_material=None):

    rings = []

    for hx, hy, r, z, wear in profile:
        ring = [
            vertex(point(f, x, y, z), wear)
            for x, y in rounded_rectangle(hx, hy, r, segments)
        ]
        rings.append(ring)

    flat = []
    count = len(profile) if cyclic else len(profile) - 1

    for i in range(count):
        z0 = profile[i][3]
        z1 = profile[(i + 1) % len(profile)][3]

        if abs(z0 - z1) < 1e-9:
            flat.append(i)

    close_loft(
        rings, material, smooth, cyclic,
        cap_material, flat
    )

    return rings


def box(f, hx, hy, z0, z1, radius, bevel, material,
        segments=2, wear=0.6):

    b = min(bevel, (z1 - z0) * 0.43, radius * 0.80)

    if b > 0.000001:
        profile = [
            (hx - b, hy - b, radius - b, z0, 0.15),
            (hx, hy, radius, z0 + b, wear * 0.72),
            (hx, hy, radius, z1 - b, wear),
            (hx - b, hy - b, radius - b, z1, 0.10)
        ]
    else:
        profile = [
            (hx, hy, radius, z0, 0.08),
            (hx, hy, radius, z1, wear)
        ]

    return rect_loft(f, profile, material, segments)


def lathe(f, profile, material, sides=16, phase=0.0,
          cyclic=False, smooth=True, cap_material=None):

    rings = []

    for row in profile:
        r, z = row[0], row[1]
        wear = row[2] if len(row) > 2 else 0.10

        ring = []

        for j in range(sides):
            a = phase + TAU * j / sides

            ring.append(vertex(
                point(f, r * math.cos(a), r * math.sin(a), z),
                wear
            ))

        rings.append(ring)

    flat = []
    count = len(profile) if cyclic else len(profile) - 1

    for i in range(count):
        z0 = profile[i][1]
        z1 = profile[(i + 1) % len(profile)][1]

        if abs(z0 - z1) < 1e-9:
            flat.append(i)

    close_loft(
        rings, material, smooth, cyclic,
        cap_material, flat
    )

    return rings


def cylinder(f, radius, z0, z1, material, sides=12,
             bevel=0.0, wear=0.3, smooth=True, phase=0.0):

    b = min(bevel, 0.45 * (z1 - z0), radius * 0.4)

    if b > 0.000001:
        profile = [
            (radius - b, z0, 0.08),
            (radius, z0 + b, wear * 0.65),
            (radius, z1 - b, wear),
            (radius - b, z1, 0.12)
        ]
    else:
        profile = [
            (radius, z0, 0.12),
            (radius, z1, wear)
        ]

    return lathe(
        f, profile, material, sides, phase,
        smooth=smooth
    )


def tube_between(a, b, radius, material, sides=8,
                 bevel=0.0, wear=0.35):

    a = Vector(a)
    b = Vector(b)

    return cylinder(
        axis_frame(a, b - a),
        radius, 0.0, (b - a).length,
        material, sides, bevel, wear
    )


def sweep(path, radii, material, sides=10, wear=0.12):
    path = [Vector(p) for p in path]

    rings = []
    last_u = None

    for i, p in enumerate(path):
        if i == 0:
            tangent = (path[1] - p).normalized()

        elif i == len(path) - 1:
            tangent = (p - path[i - 1]).normalized()

        else:
            tangent = (
                (p - path[i - 1]).normalized()
                + (path[i + 1] - p).normalized()
            ).normalized()

        if last_u is None:
            guide = X if abs(tangent.dot(X)) < 0.88 else Y

            u = (
                guide - tangent * tangent.dot(guide)
            ).normalized()
        else:
            u = (
                last_u - tangent * last_u.dot(tangent)
            ).normalized()

        v = tangent.cross(u).normalized()
        last_u = u

        r = radii[i] if isinstance(radii, (tuple, list)) else radii

        ring = []

        for j in range(sides):
            a = TAU * j / sides

            ring.append(vertex(
                p + (u * math.cos(a) + v * math.sin(a)) * r,
                wear
            ))

        rings.append(ring)

    close_loft(rings, material, True)


def hex_head(f, radius, z0, z1, material=STEEL, phase=None):
    if phase is None:
        phase = random.uniform(0.0, PI / 3.0)

    b = min(radius * 0.145, (z1 - z0) * 0.21)

    lathe(f, [
        (radius * 0.91, z0, 0.28),
        (radius, z0 + b, 0.60),
        (radius, z1 - b, 0.76),
        (radius * 0.85, z1, 0.32)
    ], material, 6, phase, smooth=False)


def washer(f, radius, z0, z1, material=STEEL, sides=10):
    # Thin hardware uses two rings to keep triangles on the silhouette.
    lathe(f, [
        (radius, z0, 0.22),
        (radius * 0.985, z1, 0.53)
    ], material, sides)


def bolt(f, radius=0.009, washer_radius=None, stud=False,
         material=STEEL, phase=None):

    wr = (
        washer_radius
        if washer_radius is not None
        else radius * 1.37
    )

    h = radius * 0.20

    washer(
        f, wr, -0.00024, h,
        DARKSTEEL if stud else material,
        12 if stud else 10
    )

    hex_head(
        f, radius, h - 0.00012,
        h + radius * 0.69,
        material, phase
    )

    if stud:
        z = h + radius * 0.69

        lathe(f, [
            (radius * 0.54, z - 0.0002, 0.20),
            (radius * 0.54, z + radius * 0.20, 0.59),
            (radius * 0.45, z + radius * 0.28, 0.25)
        ], STEEL, 8)


def slotted_screw(f, radius=0.0055, with_washer=True,
                   half_count=6):

    f = spin_frame(f, random.uniform(-1.45, 1.45))
    base = 0.0

    if with_washer:
        washer(
            f, radius * 1.31,
            -0.00018, radius * 0.18,
            STEEL, 10
        )
        base = radius * 0.14

    z0 = base - 0.00015
    z1 = base + radius * 0.29
    z2 = base + radius * 0.50
    z3 = base + radius * 0.61

    gap = radius * 0.118

    def half_coords(r, upper):
        alpha = math.asin(gap / r)
        result = []

        for k in range(half_count):
            a = alpha + (PI - 2.0 * alpha) * k / (half_count - 1)

            if not upper:
                a += PI

            result.append((r * math.cos(a), r * math.sin(a)))

        return result

    outline = (
        half_coords(radius, True)
        + half_coords(radius, False)
    )

    bottom = [
        vertex(point(f, x, y, z0), 0.12)
        for x, y in outline
    ]

    rim = [
        vertex(point(f, x, y, z1), 0.28)
        for x, y in outline
    ]

    bridge(bottom, rim, STEEL, True)
    face(reversed(bottom), STEEL)

    face(
        (rim[0], rim[half_count - 1], rim[half_count], rim[-1]),
        DARKSTEEL
    )

    for side_index in range(2):
        upper = side_index == 0
        lo = rim[
            side_index * half_count:
            (side_index + 1) * half_count
        ]

        mid = [
            vertex(point(f, x, y, z2), 0.72)
            for x, y in half_coords(radius * 0.94, upper)
        ]

        top = [
            vertex(point(f, x, y, z3), 0.35)
            for x, y in half_coords(radius * 0.78, upper)
        ]

        for lower, higher in ((lo, mid), (mid, top)):
            for i in range(half_count):
                j = (i + 1) % half_count

                face(
                    (lower[i], lower[j], higher[j], higher[i]),
                    DARKSTEEL if j == 0 else STEEL,
                    j != 0
                )

        face(top, STEEL)


def torus(f, major_radius, minor_radius, z, material,
          major_segments=32, minor_segments=8):

    profile = []

    for i in range(minor_segments):
        a = TAU * i / minor_segments

        profile.append((
            major_radius + minor_radius * math.cos(a),
            z + minor_radius * math.sin(a),
            0.55 + 0.36 * max(0.0, math.sin(a))
        ))

    lathe(
        f, profile, material,
        major_segments, cyclic=True
    )


def grease_nipple(f, size=1.0):
    hex_head(
        f, 0.0061 * size,
        -0.0003 * size, 0.0044 * size,
        FITTING
    )

    profile = [
        (0.00375, 0.0040, 0.25),
        (0.00365, 0.0060, 0.44),
        (0.00275, 0.0076, 0.34),
        (0.00275, 0.0090, 0.38),
        (0.00405, 0.0103, 0.72),
        (0.00385, 0.0120, 0.78),
        (0.00225, 0.0138, 0.44)
    ]

    lathe(
        f,
        [(r * size, z * size, w) for r, z, w in profile],
        FITTING, 8
    )

    cylinder(
        f, 0.0013 * size,
        0.01365 * size, 0.01415 * size,
        DARKSTEEL, 8
    )


# ---------------------------------------------------------------------------
# Base flange and deck anchors
# ---------------------------------------------------------------------------

rect_loft(WORLD, [
    (0.1330, 0.1580, 0.0100, 0.0000, 0.40),
    (0.1350, 0.1600, 0.0120, 0.0020, 0.95),
    (0.1350, 0.1600, 0.0120, 0.0154, 0.86),
    (0.1330, 0.1580, 0.0100, 0.0175, 0.96),
    (0.1240, 0.1490, 0.0080, 0.0180, 0.12)
], GREEN, 3)

for sx in (-1, 1):
    for sy in (-1, 1):
        bolt(
            offset(WORLD, sx * 0.109, sy * 0.134, 0.0180),
            0.0117, 0.0162, True, STEEL
        )


# ---------------------------------------------------------------------------
# Folded cabinet with pressed stiffening channels
# ---------------------------------------------------------------------------

cab_y = -0.018
cab_hx = 0.103
cab_hy = 0.102
cab_r = 0.009

front_y = cab_y - cab_hy
back_y = cab_y + cab_hy

angle = math.radians(5.0)
ca = math.cos(angle)
sa = math.sin(angle)

stop_x = 0.076
stop_y = -0.062

mushroom_profile = [
    (0.0150, 0.0400, 0.10),
    (0.0175, 0.0435, 0.23),
    (0.0265, 0.0465, 0.45),
    (0.0306, 0.0495, 0.62),
    (0.0320, 0.0535, 0.78),
    (0.0320, 0.0647, 0.82),
    (0.0310, 0.0695, 0.75),
    (0.0288, 0.0730, 0.68),
    (0.0245, 0.0757, 0.42),
    (0.0170, 0.0776, 0.25),
    (0.0085, 0.0785, 0.15)
]

highest_stop = max(
    z * ca + r * sa
    for r, z, wear in mushroom_profile
)

deck_z = 1.080 - stop_y * sa - highest_stop

TOP = frame(
    (0, 0, deck_z),
    X,
    (0, ca, sa),
    (0, -sa, ca)
)


def deck_height(y, normal_offset=0.0):
    return (
        deck_z
        + y * math.tan(angle)
        + normal_offset / ca
    )


def cabinet_outline(depth_factor):
    pts = []

    hw = cab_hx
    hd = cab_hy
    r = cab_r

    def add(x, y, wear):
        pts.append((x, cab_y + y, wear))

    def corner(cx, cy, a0):
        for j in range(4):
            a = a0 + (PI * 0.5) * j / 3.0

            add(
                cx + r * math.cos(a),
                cy + r * math.sin(a),
                0.58 + 0.18 * math.sin(PI * j / 3.0)
            )

    corner(hw - r, hd - r, 0.0)

    add(hw - r - 0.010, hd, 0.06)
    add(-hw + r + 0.010, hd, 0.07)

    corner(-hw + r, hd - r, PI * 0.5)

    add(-hw, hd - r - 0.011, 0.08)
    add(-hw, -hd + r + 0.011, 0.07)

    corner(-hw + r, -hd + r, PI)

    add(-hw + r + 0.010, -hd, 0.06)

    for center in (-0.052, 0.052):
        for dx, dz, wear in [
            (-0.0190, 0.0000, 0.03),
            (-0.0155, 0.0003, 0.24),
            (-0.0125, 0.0027, 0.35),
            (-0.0090, 0.0043, 0.07),
            ( 0.0090, 0.0043, 0.06),
            ( 0.0125, 0.0027, 0.31),
            ( 0.0155, 0.0003, 0.22),
            ( 0.0190, 0.0000, 0.03)
        ]:
            add(
                center + dx,
                -hd + dz * depth_factor,
                wear * depth_factor + 0.015
            )

    add(hw - r - 0.010, -hd, 0.06)

    corner(hw - r, -hd + r, 1.5 * PI)

    add(hw, -hd + r + 0.011, 0.09)
    add(hw, hd - r - 0.011, 0.08)

    return pts


cabinet_sections = [
    (0.0163, 0.0, 0.38),
    (0.0260, 0.0, 0.35),
    (0.0460, 0.0, 0.04),
    (0.1470, 0.0, 0.00),
    (0.1520, 0.18, 0.00),
    (0.1580, 0.76, 0.00),
    (0.1650, 1.0, 0.00),
    (0.8360, 1.0, 0.00),
    (0.8430, 0.76, 0.00),
    (0.8490, 0.18, 0.00),
    (0.8540, 0.0, 0.00),
    (0.9120, 0.0, 0.03),
    (None, 0.0, 0.17)
]

cab_rings = []

for z, depth, extra_wear in cabinet_sections:
    ring = []

    for x, y, wear in cabinet_outline(depth):
        height = (
            z if z is not None
            else deck_height(y, -0.026)
        )

        ring.append(vertex(
            (x, y, height),
            wear + extra_wear
        ))

    cab_rings.append(ring)

close_loft(cab_rings, GREEN, True)


# Continuous convex weld toe around the foot of the cabinet.

cab_base = offset(WORLD, 0, cab_y, 0)

rect_loft(cab_base, [
    (0.1098, 0.1088, 0.0145, 0.0175, 0.27),
    (0.1094, 0.1084, 0.0140, 0.0192, 0.47),
    (0.1070, 0.1060, 0.0120, 0.0225, 0.58),
    (0.1039, 0.1029, 0.0098, 0.0248, 0.43),
    (0.1024, 0.1014, 0.0080, 0.0256, 0.18)
], WELD, 3)


# ---------------------------------------------------------------------------
# Welded base gussets
# ---------------------------------------------------------------------------

def gusset(x, front):
    sign = -1.0 if front else 1.0
    y0 = front_y if front else back_y

    length = 0.028 if front else 0.038
    h = 0.086 if front else 0.075

    outline = [
        (-0.0012, 0.0174),
        (length, 0.0174),
        (length, 0.0242),
        (0.0052, h),
        (-0.0012, h)
    ]

    rings = []

    for dx, shrink, wear in [
        (-0.0047, 0.0008, 0.56),
        (-0.0038, 0.0000, 0.71),
        ( 0.0038, 0.0000, 0.74),
        ( 0.0047, 0.0008, 0.48)
    ]:
        ring = []

        for d, z in outline:
            d2 = d + (length * 0.38 - d) * shrink / length
            z2 = z + (0.038 - z) * shrink / h

            ring.append(vertex(
                (x + dx, y0 + sign * d2, z2),
                wear
            ))

        rings.append(ring)

    close_loft(rings, GREEN, False)

    for dx in (-0.0047, 0.0047):
        tube_between(
            (x + dx, y0, 0.0200),
            (x + dx, y0, h - 0.003),
            0.00215, WELD, 6
        )

        tube_between(
            (x + dx, y0 + sign * 0.002, 0.0190),
            (x + dx, y0 + sign * (length - 0.002), 0.0190),
            0.0021, WELD, 6
        )


for side_x in (-0.067, 0.067):
    gusset(side_x, True)
    gusset(side_x, False)


# ---------------------------------------------------------------------------
# Side access cover with four captive slotted screws
# ---------------------------------------------------------------------------

SIDE = frame((cab_hx, cab_y, 0.550), Y, Z, X)

box(
    SIDE,
    0.0875, 0.2180,
    -0.00045, 0.0023,
    0.013, 0.0,
    RUBBER, 2, 0.15
)

rect_loft(SIDE, [
    (0.0852, 0.2158, 0.0110, 0.0018, 0.24),
    (0.0860, 0.2166, 0.0118, 0.0028, 0.77),
    (0.0860, 0.2166, 0.0118, 0.0069, 0.84),
    (0.0847, 0.2153, 0.0105, 0.0083, 0.78),
    (0.0790, 0.2096, 0.0095, 0.0088, 0.13),
    (0.0725, 0.2031, 0.0080, 0.0088, 0.02)
], COVER, 3)

for dy in (-0.066, 0.066):
    for dz in (-0.195, 0.195):
        slotted_screw(
            offset(SIDE, dy, dz, 0.00885),
            0.00665
        )


# Narrow folded return seam along the rear.

REAR = frame((0, back_y, 0), -X, Z, Y)

box(
    offset(REAR, 0.0897, 0.508, 0),
    0.0058, 0.445,
    -0.0005, 0.0015,
    0.0022, 0.0,
    GREEN, 2, 0.42
)


# ---------------------------------------------------------------------------
# Upper collar and sloped overhanging drip apron
# ---------------------------------------------------------------------------

COLLAR = offset(TOP, 0.0, cab_y / ca, 0.0)

rect_loft(COLLAR, [
    (0.1030, 0.1027, 0.0090, -0.0610, 0.26),
    (0.1068, 0.1065, 0.0118, -0.0580, 0.55),
    (0.1080, 0.1077, 0.0130, -0.0550, 0.73),
    (0.1080, 0.1077, 0.0130, -0.0230, 0.22),
    (0.1067, 0.1064, 0.0117, -0.0215, 0.21)
], GREEN, 3)

rect_loft(COLLAR, [
    (0.1058, 0.1054, 0.0113, -0.0618, 0.25),
    (0.1070, 0.1067, 0.0120, -0.0610, 0.48),
    (0.1073, 0.1070, 0.0123, -0.0593, 0.53),
    (0.1064, 0.1061, 0.0114, -0.0575, 0.27)
], WELD, 2)

# A perimeter gasket leaves the control slot unobstructed.

rect_loft(COLLAR, [
    (0.1100, 0.1090, 0.0125, -0.0220, 0.08),
    (0.1100, 0.1090, 0.0125, -0.0090, 0.14),
    (0.0990, 0.0980, 0.0090, -0.0090, 0.05),
    (0.0990, 0.0980, 0.0090, -0.0220, 0.05)
], RUBBER, 2, cyclic=True)

# Solid folded top sheet with a true central opening.

drip_profile = [
    (0.1310, 0.1470, 0.0150, -0.0275, 0.64),
    (0.1335, 0.1495, 0.0175, -0.0255, 0.97),
    (0.1340, 0.1500, 0.0180, -0.0205, 0.84),
    (0.1335, 0.1495, 0.0175, -0.0160, 0.78),
    (0.1310, 0.1470, 0.0160, -0.0115, 0.69),
    (0.1240, 0.1400, 0.0130, -0.0031, 0.82),
    (0.1208, 0.1368, 0.0118, -0.0006, 0.84),
    (0.1170, 0.1330, 0.0105,  0.0000, 0.41),
    (0.1090, 0.1250, 0.0090,  0.0000, 0.06),
    (0.0320, 0.1080, 0.0080,  0.0000, 0.10),
    (0.0147, 0.0860, 0.0069,  0.0000, 0.64),
    (0.0147, 0.0860, 0.0069, -0.0100, 0.43),
    (0.1187, 0.1347, 0.0110, -0.0100, 0.09),
    (0.1272, 0.1432, 0.0142, -0.0193, 0.32),
    (0.1280, 0.1440, 0.0140, -0.0268, 0.58)
]

drip_materials = [
    GREEN, GREEN, YELLOW, YELLOW, YELLOW,
    GREEN, GREEN, GREEN, GREEN, GREEN,
    DARKSTEEL, GREEN, GREEN, GREEN, GREEN
]

rect_loft(
    TOP, drip_profile,
    drip_materials, 3, cyclic=True
)

for bx in (-0.1005, 0.1005):
    for by in (-0.1170, 0.1170):
        bolt(
            offset(TOP, bx, by, 0.0001),
            0.0072, 0.01035, False, STEEL
        )


# ---------------------------------------------------------------------------
# Empty central lever guide and split rubber seal
# ---------------------------------------------------------------------------

rect_loft(TOP, [
    (0.0268, 0.1048, 0.0104, -0.0003, 0.08),
    (0.0268, 0.1048, 0.0104,  0.0018, 0.10),
    (0.0137, 0.0844, 0.0061,  0.0018, 0.12),
    (0.0137, 0.0844, 0.0061, -0.0003, 0.08)
], RUBBER, 3, cyclic=True)

rect_loft(TOP, [
    (0.0258, 0.1038, 0.0098, 0.0014, 0.15),
    (0.0258, 0.1038, 0.0098, 0.0041, 0.52),
    (0.0246, 0.1026, 0.0086, 0.0053, 0.64),
    (0.0203, 0.0950, 0.0080, 0.0053, 0.32),
    (0.0154, 0.0868, 0.0076, 0.0053, 0.81),
    (0.0134, 0.0848, 0.0056, 0.0034, 0.98),
    (0.0134, 0.0848, 0.0056, 0.0014, 0.65)
], [
    STEEL, BRIGHT, STEEL, BRIGHT,
    BRIGHT, BRIGHT, STEEL
], 3, cyclic=True)

# Deep, dark sleeve beneath the polished guide.

rect_loft(TOP, [
    (0.0140, 0.0853, 0.0064, -0.0205, 0.02),
    (0.0140, 0.0853, 0.0064,  0.0019, 0.04),
    (0.0127, 0.0840, 0.0051,  0.0019, 0.06),
    (0.0127, 0.0840, 0.0051, -0.0205, 0.02)
], DARKSTEEL, 2, cyclic=True)

box(
    TOP,
    0.0142, 0.0855,
    -0.0218, -0.0198,
    0.0062, 0.0,
    RECESS, 2, 0.05
)

for sign in (-1, 1):
    seal = offset(TOP, sign * 0.0082, 0, 0)

    box(
        seal,
        0.0049, 0.0818,
        -0.0080, -0.0028,
        0.0036, 0.00085,
        RUBBER, 2, 0.20
    )

for sy in (-1, 1):
    slotted_screw(
        offset(TOP, 0, sy * 0.095, 0.00538),
        0.00455, False
    )


# ---------------------------------------------------------------------------
# Emergency mushroom stop and stainless guard ring
# ---------------------------------------------------------------------------

STOP = offset(TOP, stop_x, stop_y, 0.0)

# Sealing washer.

lathe(STOP, [
    (0.0430, -0.0003, 0.10),
    (0.0440,  0.0012, 0.18),
    (0.0427,  0.0033, 0.12)
], RUBBER, 16)

# Safety-yellow mounting flange.

lathe(STOP, [
    (0.0430, 0.0028, 0.32),
    (0.0447, 0.0042, 0.76),
    (0.0447, 0.0072, 0.89),
    (0.0432, 0.0087, 0.75),
    (0.0370, 0.0090, 0.15),
    (0.0230, 0.0090, 0.07)
], YELLOW, 20)

# Dark metal retaining gland.

lathe(STOP, [
    (0.0228, 0.0086, 0.15),
    (0.0237, 0.0101, 0.61),
    (0.0237, 0.0148, 0.72),
    (0.0218, 0.0166, 0.50),
    (0.0196, 0.0168, 0.24)
], DARKSTEEL, 16)

# Protective rubber bellows.

lathe(STOP, [
    (0.0175, 0.0162, 0.06),
    (0.0191, 0.0181, 0.17),
    (0.0191, 0.0207, 0.18),
    (0.0161, 0.0223, 0.11),
    (0.0175, 0.0240, 0.14),
    (0.0175, 0.0260, 0.13),
    (0.0136, 0.0315, 0.08)
], RUBBER, 12)

cylinder(
    STOP,
    0.0135, 0.0290, 0.0434,
    BRIGHT, 12, 0.0, 0.57
)

# Broad domed mushroom head.

lathe(STOP, mushroom_profile, RED, 32)

guard_radius = 0.0412
guard_z = 0.0493

for i in range(3):
    a = PI * 0.5 + i * TAU / 3.0

    gx = guard_radius * math.cos(a)
    gy = guard_radius * math.sin(a)

    post = offset(STOP, gx, gy, 0)

    # Integrated widened welded foot on each guard stanchion.
    lathe(post, [
        (0.0053, 0.0081, 0.31),
        (0.0051, 0.0101, 0.63),
        (0.00355, 0.0127, 0.62),
        (0.00355, guard_z, 0.72)
    ], [STEEL, BRIGHT, BRIGHT], 8)

    b = a + PI / 3.0

    slotted_screw(
        offset(
            STOP,
            0.0340 * math.cos(b),
            0.0340 * math.sin(b),
            0.00905
        ),
        0.00355,
        False,
        5
    )

torus(
    STOP,
    guard_radius, 0.00355,
    guard_z,
    BRIGHT, 32, 8
)


# ---------------------------------------------------------------------------
# Rear hydraulic manifold
# ---------------------------------------------------------------------------

MANIFOLD = offset(REAR, 0, 0.276, 0)

box(
    MANIFOLD,
    0.0830, 0.0630,
    -0.0004, 0.0018,
    0.0090, 0.0,
    RUBBER, 2, 0.09
)

rect_loft(MANIFOLD, [
    (0.0800, 0.0600, 0.0070, 0.0014, 0.18),
    (0.0815, 0.0615, 0.0085, 0.0029, 0.62),
    (0.0815, 0.0615, 0.0085, 0.0098, 0.79),
    (0.0800, 0.0600, 0.0070, 0.0113, 0.65),
    (0.0740, 0.0540, 0.0050, 0.0113, 0.10)
], COVER, 2)

for sx in (-1, 1):
    for sz in (-1, 1):
        hex_head(
            offset(
                MANIFOLD,
                sx * 0.0660,
                sz * 0.0460,
                0.0113
            ),
            0.0056,
            -0.0002, 0.0041,
            STEEL
        )

grease_nipple(
    offset(MANIFOLD, 0.0, 0.021, 0.0114),
    0.86
)

# Additional service nipple on the upper bearing housing.

TOP_NIPPLE = offset(TOP, -0.068, 0.083, 0)

washer(
    TOP_NIPPLE,
    0.0088, -0.0002, 0.0018,
    DARKSTEEL, 10
)

grease_nipple(
    offset(TOP_NIPPLE, 0, 0, 0.0016),
    0.88
)


# ---------------------------------------------------------------------------
# Flexible hydraulic hoses, crimp sleeves and rigid elbows
# ---------------------------------------------------------------------------

def bezier(a, b, c, d, t):
    q = 1.0 - t

    return (
        a * (q * q * q)
        + b * (3.0 * q * q * t)
        + c * (3.0 * q * t * t)
        + d * (t * t * t)
    )


for sign in (-1, 1):
    x_port = sign * 0.0370
    z_port = 0.255 if sign < 0 else 0.297

    x_base = sign * 0.0475
    y_base = 0.1260
    y_hose = 0.1370

    bend_r = 0.0220

    elbow_bottom = z_port - bend_r
    crimp_top = elbow_bottom - 0.0190
    crimp_bottom = crimp_top - 0.0460

    boot = offset(WORLD, x_base, y_base, 0)

    # Deck penetration retaining collar.

    lathe(boot, [
        (0.0175, 0.0177, 0.16),
        (0.0184, 0.0215, 0.35),
        (0.0163, 0.0252, 0.24)
    ], DARKSTEEL, 10)

    # Tapered rubber strain relief.

    lathe(boot, [
        (0.0154, 0.0242, 0.10),
        (0.0156, 0.0270, 0.19),
        (0.0145, 0.0310, 0.16),
        (0.0122, 0.0360, 0.12),
        (0.0113, 0.0415, 0.08)
    ], RUBBER, 10)

    # Curved hose with vertical tangency at each coupling.

    a = Vector((x_base, y_base, 0.0320))
    b = Vector((x_base, y_base, 0.0840))

    c = Vector((
        x_port,
        y_hose,
        crimp_bottom - 0.059
    ))

    d = Vector((
        x_port,
        y_hose,
        crimp_bottom + 0.0050
    ))

    hose_path = [
        bezier(a, b, c, d, i / 8.0)
        for i in range(9)
    ]

    sweep(hose_path, 0.0107, HOSE, 12, 0.13)

    # Swaged steel ferrule with circumferential crimp bands.

    ferrule = offset(
        WORLD, x_port, y_hose, crimp_bottom
    )

    lathe(ferrule, [
        (0.0115, -0.0020, 0.25),
        (0.0130,  0.0000, 0.61),
        (0.0130,  0.0040, 0.76),
        (0.0122,  0.0052, 0.32),
        (0.0122,  0.0118, 0.26),
        (0.0129,  0.0128, 0.70),
        (0.0129,  0.0164, 0.70),
        (0.0122,  0.0175, 0.32),
        (0.0122,  0.0285, 0.28),
        (0.0129,  0.0296, 0.69),
        (0.0129,  0.0334, 0.73),
        (0.0122,  0.0345, 0.28),
        (0.0122,  0.0437, 0.45),
        (0.0111,  0.0460, 0.52)
    ], FITTING, 12)

    cylinder(
        ferrule,
        0.0114,
        0.0455, 0.0482,
        RUBBER, 10
    )

    hex_head(
        ferrule,
        0.0143,
        0.0478, 0.0613,
        FITTING
    )

    cylinder(
        ferrule,
        0.0100,
        0.0608, 0.0660,
        BRIGHT, 10, 0.0, 0.65
    )

    # Ninety-degree formed steel hydraulic elbow.

    bend = [
        (x_port, y_hose, elbow_bottom - 0.0040)
    ]

    for j in range(6):
        t = (PI * 0.5) * j / 5.0

        bend.append((
            x_port,
            y_hose - bend_r * (1.0 - math.cos(t)),
            elbow_bottom + bend_r * math.sin(t)
        ))

    bend.append((x_port, 0.1084, z_port))

    sweep(bend, 0.0082, FITTING, 10, 0.55)

    # Manifold port boss, sealing washer and wrench flats.

    port = frame(
        (x_port, back_y + 0.0113, z_port),
        -X, Z, Y
    )

    washer(
        port,
        0.0171, -0.00025, 0.0028,
        DARKSTEEL, 12
    )

    cylinder(
        port,
        0.0144,
        0.0024, 0.0051,
        FITTING, 10, 0.0, 0.53
    )

    hex_head(
        port,
        0.0156,
        0.0046, 0.0155,
        FITTING
    )

    lathe(port, [
        (0.0115, 0.0150, 0.36),
        (0.0115, 0.0175, 0.61),
        (0.0091, 0.0193, 0.65)
    ], BRIGHT, 12)


# ---------------------------------------------------------------------------
# Assemble and validate the single finished mesh
# ---------------------------------------------------------------------------

# Every polygon is simple and has a known triangulation cost.
# No modifiers can increase this count after construction.

planned_triangles = sum(len(poly) - 2 for poly in faces)

mesh = bpy.data.meshes.new("NetControlStand")
mesh.from_pydata(verts, [], faces)
mesh.update(calc_edges=True)

for material in materials:
    mesh.materials.append(material)

for poly, material, smoothing in zip(
    mesh.polygons,
    face_materials,
    face_smooth
):
    poly.material_index = material
    poly.use_smooth = smoothing

# Geometric edge-wear weights survive the single-mesh assembly.

wear_attribute = mesh.attributes.new(
    name="Wear",
    type='FLOAT',
    domain='POINT'
)

wear_attribute.data.foreach_set("value", abrasion)

bm = bmesh.new()
bm.from_mesh(mesh)

bm.verts.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.faces.ensure_lookup_table()

# All individual solids are closed. Recalculate their outward normals.

bmesh.ops.recalc_face_normals(
    bm,
    faces=list(bm.faces)
)

bm.normal_update()

# Preserve hard machined transitions and smooth curved silhouettes.

crease_limit = math.cos(math.radians(47.0))

for edge in bm.edges:
    if not edge.is_manifold:
        edge.smooth = False
        continue

    f0, f1 = edge.link_faces

    edge.smooth = (
        f0.smooth
        and f1.smooth
        and f0.normal.dot(f1.normal) > crease_limit
    )

assert all(edge.is_manifold for edge in bm.edges), (
    "Unexpected open edge in NetControlStand"
)

bm.to_mesh(mesh)
bm.free()

mesh.update(calc_edges=True)
mesh.calc_loop_triangles()

triangles = len(mesh.loop_triangles)

assert triangles <= 12000, (
    "NetControlStand triangle count is %d" % triangles
)

obj = bpy.data.objects.new("NetControlStand", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

obj["triangle_count"] = triangles
obj["planned_triangle_count"] = planned_triangles

bounds_min = [
    min(v.co[i] for v in mesh.vertices)
    for i in range(3)
]

bounds_max = [
    max(v.co[i] for v in mesh.vertices)
    for i in range(3)
]

assert abs(bounds_min[2]) < 0.00001
assert abs(bounds_max[2] - 1.080) < 0.00001

assert abs(
    (bounds_max[0] - bounds_min[0]) - 0.270
) < 0.00001

assert abs(
    (bounds_max[1] - bounds_min[1]) - 0.320
) < 0.00001

assert len(mesh.uv_layers) == 0

obj.select_set(True)
bpy.context.view_layer.objects.active = obj
