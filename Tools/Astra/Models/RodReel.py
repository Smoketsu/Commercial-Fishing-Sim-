import bpy
import bmesh
import mathutils
import math
import random

random.seed(740193)

V = mathutils.Vector
PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos

# All dimensions are in metres.
# The fixed assembly is Seat. Its mesh and shared material are named RodReel.

# ---------------------------------------------------------------------------
# Surface specifications
# Linear RGB, metallic, roughness, paint exposure, surface pattern.
# ---------------------------------------------------------------------------

def finish(rgb, metal, rough, paint=0.0, pattern=0):
    return (rgb, (metal, rough, paint), float(pattern))

EVA = finish((0.012, 0.015, 0.014), 0.0, 0.79, 0.0, 1)
RUBBER = finish((0.008, 0.010, 0.011), 0.0, 0.71, 0.0, 1)
GRAPHITE = finish((0.009, 0.028, 0.023), 0.22, 0.31, 0.0, 2)
BINDING = finish((0.007, 0.014, 0.015), 0.09, 0.235, 0.0, 3)
PAINT = finish((0.028, 0.035, 0.038), 0.34, 0.36, 1.0)
DARKPAINT = finish((0.013, 0.018, 0.021), 0.32, 0.39, 1.0)
CAST = finish((0.039, 0.047, 0.049), 0.39, 0.425, 1.0)
STEEL = finish((0.335, 0.375, 0.382), 0.94, 0.32, 0.0, 4)
DULLSTEEL = finish((0.180, 0.211, 0.218), 0.89, 0.415, 0.0, 4)
ALLOY = finish((0.410, 0.444, 0.439), 0.93, 0.285, 0.0, 4)
BLACKMETAL = finish((0.042, 0.052, 0.055), 0.77, 0.325, 0.45)
CERAMIC = finish((0.013, 0.020, 0.022), 0.12, 0.185)
BRAID = finish((0.183, 0.212, 0.151), 0.02, 0.64, 0.0, 5)
THREAD = finish((0.064, 0.074, 0.075), 0.75, 0.41, 0.36, 6)
KNURL = finish((0.033, 0.041, 0.043), 0.61, 0.42, 0.82, 7)
RECESS = finish((0.0045, 0.006, 0.0065), 0.23, 0.68)
ROLLER = finish((0.333, 0.302, 0.209), 0.87, 0.285, 0.0, 4)

# ---------------------------------------------------------------------------
# One shared, bakeable Principled material.
# Rest coordinates keep all procedural detail attached to animated components.
# ---------------------------------------------------------------------------

mat = bpy.data.materials.new("RodReel")
mat.use_nodes = True
mat.diffuse_color = (0.035, 0.042, 0.041, 1.0)

nt = mat.node_tree
nodes = nt.nodes
links = nt.links
nodes.clear()

node_count = 0

def node(kind, label=""):
    global node_count
    n = nodes.new(kind)
    n.label = label
    n.location = (-3000 + (node_count % 12) * 245,
                  1500 - (node_count // 12) * 260)
    node_count += 1
    return n

def put(socket, value):
    if isinstance(value, (float, int)):
        socket.default_value = float(value)
    elif isinstance(value, (tuple, list)):
        socket.default_value = value
    else:
        links.new(value, socket)

def scalar(operation, a, b=None, clamp=False):
    n = node("ShaderNodeMath")
    n.operation = operation
    n.use_clamp = clamp
    put(n.inputs[0], a)
    if b is not None:
        put(n.inputs[1], b)
    return n.outputs[0]

def add(a, b):
    return scalar("ADD", a, b)

def sub(a, b):
    return scalar("SUBTRACT", a, b)

def mul(a, b):
    return scalar("MULTIPLY", a, b)

def saturate(a):
    return scalar("MULTIPLY", a, 1.0, True)

def ramp(a, low, high):
    return saturate(mul(sub(a, low), 1.0 / (high - low)))

def mix(a, b, factor):
    n = node("ShaderNodeMixRGB")
    n.blend_type = 'MIX'
    put(n.inputs[0], factor)
    put(n.inputs[1], a)
    put(n.inputs[2], b)
    return n.outputs[0]

def color_scale(color, factor):
    n = node("ShaderNodeVectorMath")
    n.operation = 'SCALE'
    put(n.inputs[0], color)
    put(n.inputs["Scale"], factor)
    return n.outputs["Vector"]

def vmul(a, b):
    n = node("ShaderNodeVectorMath")
    n.operation = 'MULTIPLY'
    put(n.inputs[0], a)
    put(n.inputs[1], b)
    return n.outputs["Vector"]

def attr(name, socket):
    n = node("ShaderNodeAttribute", name)
    n.attribute_type = 'GEOMETRY'
    n.attribute_name = name
    return n.outputs[socket]

def split(vector):
    n = node("ShaderNodeSeparateXYZ")
    put(n.inputs[0], vector)
    return tuple(n.outputs[i] for i in range(3))

def noise(vector, scale, detail=3.0, rough=0.62, distortion=0.0):
    n = node("ShaderNodeTexNoise")
    n.noise_dimensions = '3D'
    put(n.inputs["Vector"], vector)
    put(n.inputs["Scale"], scale)
    put(n.inputs["Detail"], detail)
    put(n.inputs["Roughness"], rough)
    put(n.inputs["Distortion"], distortion)
    return n.outputs["Fac"]

def is_pattern(value, number):
    return scalar("LESS_THAN",
                  scalar("ABSOLUTE", sub(value, float(number))), 0.25)

rest = attr("rest_position_rod", "Vector")
tint = attr("surface_tint", "Vector")
physical = attr("surface_physics", "Vector")
pattern = attr("surface_pattern", "Fac")
contact = attr("contact_wear", "Fac")
pocket = attr("salt_pocket", "Fac")

metal0, rough0, painted = split(physical)
px, py, pz = split(rest)

foam_mask = is_pattern(pattern, 1)
graphite_mask = is_pattern(pattern, 2)
binding_mask = is_pattern(pattern, 3)
steel_mask = is_pattern(pattern, 4)
line_mask = is_pattern(pattern, 5)
thread_mask = is_pattern(pattern, 6)
knurl_mask = is_pattern(pattern, 7)

large = noise(rest, 18.0, 4.0, 0.69, 0.17)
patch = noise(rest, 104.0, 4.0, 0.71, 0.22)
grain = noise(rest, 730.0, 3.0, 0.67, 0.08)
micro = noise(rest, 4700.0, 2.0, 0.62)
pore = noise(rest, 2450.0, 2.5, 0.68, 0.13)

long_vector = vmul(rest, (2700.0, 52.0, 2450.0))
long_grain = noise(long_vector, 1.0, 2.0, 0.55, 0.035)

scratch_vector = vmul(rest, (5100.0, 85.0, 3800.0))
scratch_field = noise(scratch_vector, 1.0, 2.0, 0.61, 0.055)
scratches = mul(ramp(scratch_field, 0.695, 0.802),
                ramp(patch, 0.39, 0.63))

# Irregular wear is concentrated on the actual machined edges and hand contacts.
rub = saturate(mul(contact, add(0.50, mul(large, 1.02))))
chipping_field = add(
    add(mul(patch, 0.43), mul(grain, 0.40)),
    add(mul(rub, 0.50), mul(scratches, 0.35))
)
chips = mul(painted, ramp(chipping_field, 0.93, 1.03))

salt_field = add(
    add(mul(patch, 0.39), mul(grain, 0.41)),
    add(mul(micro, 0.20), mul(pocket, 0.32))
)
salt = mul(ramp(salt_field, 0.735, 0.865),
           add(0.19, mul(pocket, 0.53)))
salt = mul(salt, sub(1.0, mul(rub, 0.68)))

grime = mul(
    ramp(add(mul(large, 0.49), mul(patch, 0.51)), 0.40, 0.73),
    add(0.085, mul(pocket, 0.62))
)

oxide = mul(
    mul(steel_mask, ramp(add(mul(patch, 0.5), mul(grain, 0.5)),
                         0.625, 0.755)),
    mul(pocket, 0.42)
)

variation = add(0.765, add(mul(large, 0.26), mul(grain, 0.205)))
variation = add(variation,
                mul(graphite_mask, mul(sub(long_grain, 0.5), 0.40)))
variation = add(variation, mul(foam_mask, mul(sub(pore, 0.5), 0.35)))
base = color_scale(tint, variation)

# True helical appearance in the material for line, thread and rod bindings.
rod_angle = scalar("ARCTAN2", pz, px)
spool_angle = scalar("ARCTAN2", add(pz, 0.087), px)

line_phase = add(
    add(mul(py, TAU / 0.000425), spool_angle),
    add(mul(patch, 1.55), mul(grain, 0.48))
)
line_ridge = add(0.5, mul(0.5, scalar("COSINE", line_phase)))

cross_phase = add(mul(py, TAU / 0.000163), mul(spool_angle, -26.0))
cross_weave = add(0.5, mul(0.5, scalar("SINE", cross_phase)))

binding_phase = add(mul(py, TAU / 0.000345), rod_angle)
binding_ridge = add(0.5, mul(0.5, scalar("COSINE", binding_phase)))

thread_phase = add(mul(py, TAU / 0.00142), rod_angle)
thread_ridge = add(0.5, mul(0.5, scalar("COSINE", thread_phase)))

knurl_phase = mul(rod_angle, 54.0)
knurl_ridge = add(0.5, mul(0.5, scalar("COSINE", knurl_phase)))

line_value = add(0.705, add(mul(line_ridge, 0.31), mul(cross_weave, 0.15)))
line_value = add(line_value, mul(sub(patch, 0.5), 0.35))
base = mix(base, color_scale(base, line_value), line_mask)
base = mix(base, color_scale(base, add(0.90, mul(patch, 0.12))),
           binding_mask)
base = mix(base, color_scale(base, add(0.59, mul(thread_ridge, 0.48))),
           thread_mask)
base = mix(base, color_scale(base, add(0.68, mul(knurl_ridge, 0.41))),
           knurl_mask)

bare_metal = color_scale((0.334, 0.358, 0.356),
                         add(0.70, mul(grain, 0.53)))
base = mix(base, bare_metal, chips)

scuff_mask = mul(scratches, add(0.085, mul(rub, 0.24)))
base = mix(base, (0.205, 0.219, 0.213, 1.0), scuff_mask)
base = mix(base, (0.025, 0.022, 0.014, 1.0), grime)
base = mix(base, (0.119, 0.049, 0.017, 1.0), oxide)
base = mix(base, (0.439, 0.466, 0.419, 1.0), salt)

metallic = add(metal0, mul(chips, sub(0.94, metal0)))
metallic = saturate(mul(metallic,
                       sub(1.0, saturate(add(salt, add(grime, oxide))))))

roughness = add(rough0, mul(sub(grain, 0.5), 0.13))
roughness = add(roughness, mul(sub(patch, 0.5), 0.105))
roughness = sub(roughness, mul(rub, add(0.084, mul(foam_mask, 0.19))))
roughness = add(roughness, mul(salt, 0.30))
roughness = add(roughness, mul(grime, 0.16))
roughness = add(roughness, mul(oxide, 0.26))
roughness = saturate(roughness)

fine_height = add(mul(micro, 0.18), mul(grain, 0.14))
fine_height = add(fine_height, mul(foam_mask, mul(pore, 0.67)))
fine_height = add(fine_height, mul(graphite_mask, mul(long_grain, 0.19)))
fine_height = add(fine_height, mul(steel_mask, mul(long_grain, 0.12)))
fine_height = sub(fine_height, mul(scratches, 0.33))
fine_height = sub(fine_height, mul(chips, 0.28))
fine_height = add(fine_height, mul(salt, 0.38))
fine_height = add(fine_height, mul(line_mask, mul(cross_weave, 0.24)))

fine_bump = node("ShaderNodeBump", "Pores, scratches and weathering")
put(fine_bump.inputs["Strength"], 0.63)
put(fine_bump.inputs["Distance"], 0.000079)
put(fine_bump.inputs["Height"], fine_height)

relief = add(
    add(mul(line_mask, mul(line_ridge, 0.46)),
        mul(binding_mask, 0.16)),
    add(mul(thread_mask, thread_ridge),
        mul(knurl_mask, mul(knurl_ridge, 0.71)))
)

wrap_bump = node("ShaderNodeBump", "Braid, epoxy bindings and machined threads")
put(wrap_bump.inputs["Strength"], 0.82)
put(wrap_bump.inputs["Distance"], 0.00032)
put(wrap_bump.inputs["Height"], relief)
put(wrap_bump.inputs["Normal"], fine_bump.outputs["Normal"])

bsdf = node("ShaderNodeBsdfPrincipled", "Weathered marine equipment")
bsdf.location = (930, 200)
put(bsdf.inputs["Base Color"], base)
put(bsdf.inputs["Metallic"], metallic)
put(bsdf.inputs["Roughness"], roughness)
put(bsdf.inputs["Normal"], wrap_bump.outputs["Normal"])

output = node("ShaderNodeOutputMaterial")
output.location = (1250, 200)
links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])

# ---------------------------------------------------------------------------
# Mesh construction.
# Every component is a closed manifold shell with consistent winding.
# All coordinates supplied to a Builder are local to its specified pivot.
# ---------------------------------------------------------------------------

class Builder:
    def __init__(self, name, origin):
        self.name = name
        self.origin = V(origin)
        self.verts = []
        self.faces = []
        self.specs = []
        self.detail = []
        self.wear = []
        self.dirt = []
        self.sharp = set()
        self.flat = set()

    def vertex(self, p, exposure=0.0, recess=0.0):
        idx = len(self.verts)
        self.verts.append(tuple(p))
        self.wear.append(float(exposure))
        self.dirt.append(float(recess))
        return idx

    def face(self, indices, surface, importance=0.75, smooth=True):
        if not smooth:
            self.flat.add(len(self.faces))
        self.faces.append(tuple(indices))
        self.specs.append(surface)
        self.detail.append(float(importance))

    def ring_sharp(self, ring):
        for j in range(len(ring)):
            a, b = ring[j], ring[(j + 1) % len(ring)]
            self.sharp.add((min(a, b), max(a, b)))

    def loft(self, rings, surfaces, importance=0.8,
             closed=False, hard=(), caps=None):
        n = len(rings[0])
        count = len(rings)
        sections = count if closed else count - 1

        for i in range(sections):
            r0 = rings[i]
            r1 = rings[(i + 1) % count]
            surface = surfaces[i]
            d = importance[i] if isinstance(importance, list) else importance

            for j in range(n):
                k = (j + 1) % n
                self.face((r0[j], r0[k], r1[k], r1[j]), surface, d)

        for i in hard:
            self.ring_sharp(rings[i])

        if not closed:
            first, last = caps if caps else (surfaces[0], surfaces[-1])
            d = importance[0] if isinstance(importance, list) else importance
            self.face(tuple(reversed(rings[0])), first, d * 0.84, False)
            self.face(rings[-1], last, d * 0.84, False)
            self.ring_sharp(rings[0])
            self.ring_sharp(rings[-1])

    def build(self, parent=None):
        meshname = "RodReel" if self.name == "Seat" else self.name + "_Mesh"
        mesh = bpy.data.meshes.new(meshname)
        mesh.from_pydata(self.verts, [], self.faces)
        mesh.update()

        for i, polygon in enumerate(mesh.polygons):
            polygon.use_smooth = i not in self.flat

        for edge in mesh.edges:
            a, b = edge.vertices
            if (min(a, b), max(a, b)) in self.sharp:
                edge.use_edge_sharp = True

        def face_vector(name, values):
            a = mesh.attributes.new(name, 'FLOAT_VECTOR', 'FACE')
            a.data.foreach_set("vector", [c for value in values for c in value])

        def scalar_attr(name, domain, values):
            a = mesh.attributes.new(name, 'FLOAT', domain)
            a.data.foreach_set("value", values)

        face_vector("surface_tint", [s[0] for s in self.specs])
        face_vector("surface_physics", [s[1] for s in self.specs])
        scalar_attr("surface_pattern", 'FACE', [s[2] for s in self.specs])
        scalar_attr("detail", 'FACE', self.detail)
        scalar_attr("contact_wear", 'POINT', self.wear)
        scalar_attr("salt_pocket", 'POINT', self.dirt)

        rest_attr = mesh.attributes.new("rest_position_rod",
                                        'FLOAT_VECTOR', 'POINT')
        rest_attr.data.foreach_set(
            "vector",
            [c for p in self.verts for c in (V(p) + self.origin)]
        )

        mesh.materials.append(mat)
        mesh.update()

        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        if parent is not None:
            obj.parent = parent
        obj.location = self.origin
        return obj

def signed_power(x, power):
    if abs(x) < 1.0e-12:
        return 0.0
    return math.copysign(abs(x) ** power, x)

def make_ring(builder, centre, u, v, a, b, sides,
              wear=0.0, dirt=0.0, phase=0.0, power=1.0, deform=None):
    c = V(centre)
    u = V(u)
    v = V(v)
    indices = []
    for j in range(sides):
        t = phase + TAU * j / sides
        x = signed_power(cos(t), power)
        y = signed_power(sin(t), power)
        scale = deform(t, j) if deform else 1.0
        p = c + u * (a * x * scale) + v * (b * y * scale)
        local_wear = wear * (0.94 + 0.06 * sin(3.0 * t + 0.63))
        indices.append(builder.vertex(p, local_wear, dirt))
    return indices

# Profile entries contain axial coordinate, radius, material for the next
# section, contact exposure and recess accumulation.

def profile_y(builder, profile, sides=20, x=0.0, z=0.0,
              importance=0.8, closed=False, hard=(), caps=None,
              phase=0.0, deform=None):
    rings = []
    for i, row in enumerate(profile):
        y, r, surface, wear, dirt = row[:5]
        centre_z = row[5] if len(row) > 5 else z
        centre_x = row[6] if len(row) > 6 else x
        deformation = None
        if deform is not None:
            deformation = lambda t, j, i=i: deform(i, t, j)
        rings.append(make_ring(
            builder, (centre_x, y, centre_z),
            (1, 0, 0), (0, 0, 1), r, r, sides,
            wear, dirt, phase, 1.0, deformation
        ))
    builder.loft(rings, [r[2] for r in profile], importance,
                 closed, hard, caps)

def profile_x(builder, profile, y, z, sides=20, direction=1,
              importance=0.8, closed=False, hard=(), caps=None,
              phase=0.0):
    rings = []
    for row in profile:
        x, r, surface, wear, dirt = row[:5]
        rings.append(make_ring(
            builder, (x, y, z), (0, 1, 0), (0, 0, direction),
            r, r, sides, wear, dirt, phase
        ))
    builder.loft(rings, [r[2] for r in profile], importance,
                 closed, hard, caps)

def sweep(builder, points, sides, surface, reference,
          importance=0.8, power=1.0, phase=0.0,
          hard=(), caps=None):
    # Each section is centre, two cross-section radii, wear and recess.
    centres = [V(row[0]) for row in points]
    ref = V(reference).normalized()
    rings = []
    for i, row in enumerate(points):
        if i == 0:
            tangent = (centres[1] - centres[0]).normalized()
        elif i == len(points) - 1:
            tangent = (centres[i] - centres[i - 1]).normalized()
        else:
            before = (centres[i] - centres[i - 1]).normalized()
            after = (centres[i + 1] - centres[i]).normalized()
            tangent = (before + after).normalized()

        u = ref - tangent * ref.dot(tangent)
        if u.length < 0.00001:
            u = tangent.orthogonal()
        u.normalize()
        v = tangent.cross(u).normalized()

        rings.append(make_ring(
            builder, centres[i], u, v, row[1], row[2], sides,
            row[3], row[4], phase, power
        ))

    surfaces = surface if isinstance(surface, list) else [surface] * len(rings)
    builder.loft(rings, surfaces, importance, False, hard, caps)

def fixed_sections(builder, rows, u, v, sides, surfaces,
                   importance=0.8, power=1.0, phase=0.0, hard=()):
    rings = []
    for row in rows:
        rings.append(make_ring(
            builder, row[0], u, v, row[1], row[2], sides,
            row[3], row[4], phase, power
        ))
    if not isinstance(surfaces, list):
        surfaces = [surfaces] * len(rings)
    builder.loft(rings, surfaces, importance, False, hard)

# ---------------------------------------------------------------------------
# Fixed handle, reel seat and body.
# ---------------------------------------------------------------------------

body = Builder("Seat", (0.0, 0.0, 0.0))

handle_profile = [
    ( 0.3350, 0.0175, RUBBER,   0.67, 0.10),
    ( 0.3340, 0.0203, RUBBER,   0.91, 0.08),
    ( 0.3310, 0.0220, RUBBER,   0.94, 0.09),
    ( 0.3230, 0.0220, RUBBER,   0.75, 0.15),
    ( 0.3210, 0.0216, EVA,      0.48, 0.54),
    ( 0.2300, 0.0186, EVA,      0.69, 0.11),
    ( 0.2260, 0.0179, RUBBER,   0.65, 0.34),
    ( 0.2257, 0.0131, GRAPHITE, 0.28, 0.76),
    ( 0.2230, 0.0125, GRAPHITE, 0.22, 0.33),
    ( 0.1380, 0.0122, GRAPHITE, 0.22, 0.31),
    ( 0.1354, 0.0131, RUBBER,   0.28, 0.73),
    ( 0.1350, 0.0190, EVA,      0.52, 0.31),
    ( 0.1320, 0.0206, EVA,      0.67, 0.13),
    ( 0.1260, 0.0210, EVA,      0.85, 0.08),
    (-0.0420, 0.0176, EVA,      0.93, 0.13),
    (-0.0470, 0.0170, DARKPAINT,0.74, 0.52),
    (-0.0480, 0.0160, PAINT,    0.84, 0.34),
    (-0.0500, 0.0160, PAINT,    0.77, 0.43),
    (-0.0510, 0.0155, BLACKMETAL,0.51,0.58),
    (-0.0750, 0.0154, PAINT,    0.43, 0.67),
    (-0.0770, 0.0180, PAINT,    0.88, 0.19),
    (-0.0910, 0.0180, DULLSTEEL,0.68, 0.25),
    (-0.0920, 0.0167, THREAD,   0.53, 0.78),
    (-0.0990, 0.0167, DARKPAINT,0.51, 0.78),
    (-0.1000, 0.0180, KNURL,    0.83, 0.29),
    (-0.1100, 0.0180, PAINT,    0.91, 0.20),
    (-0.1110, 0.0168, THREAD,   0.61, 0.73),
    (-0.1168, 0.0167, RUBBER,   0.43, 0.71),
    (-0.1170, 0.0195, EVA,      0.64, 0.33),
    (-0.1200, 0.0208, EVA,      0.75, 0.17),
    (-0.1260, 0.0210, EVA,      0.89, 0.11),
    (-0.2640, 0.0183, EVA,      0.83, 0.14),
    (-0.2690, 0.0178, RUBBER,   0.66, 0.28),
    (-0.2740, 0.0150, GRAPHITE, 0.38, 0.47),
    (-0.2770, 0.0150, DULLSTEEL,0.63, 0.49),
    (-0.2780, 0.0157, BLACKMETAL,0.89,0.22),
    (-0.2940, 0.0148, DULLSTEEL,0.72, 0.27),
    (-0.2977, 0.0130, STEEL,    0.91, 0.19),
    (-0.2980, 0.0106, GRAPHITE, 0.43, 0.66),
    (-0.3060, 0.0105, GRAPHITE, 0.29, 0.24),
]

profile_y(
    body, handle_profile, sides=20, importance=0.80,
    hard=(4, 6, 7, 10, 11, 15, 18, 19, 22, 23, 26, 27, 28,
          33, 34, 37, 38),
    caps=(RUBBER, GRAPHITE),
    phase=PI / 20.0
)

# Flattened reel foot seated under the hoods.
fixed_sections(
    body,
    [
        ((0.0, -0.0360, -0.0155), 0.0059, 0.0017, 0.73, 0.57),
        ((0.0, -0.0490, -0.0162), 0.0087, 0.0033, 0.82, 0.43),
        ((0.0, -0.0905, -0.0158), 0.0071, 0.0022, 0.68, 0.65),
    ],
    (1, 0, 0), (0, 0, 1), 8, PAINT,
    0.92, 0.50, PI / 8.0
)

# Cast stem with a broad upper web and a flared gearbox joint.
fixed_sections(
    body,
    [
        ((0.0, -0.0510, -0.0100), 0.0064, 0.0095, 0.46, 0.61),
        ((0.0, -0.0505, -0.0185), 0.0080, 0.0103, 0.83, 0.42),
        ((0.0, -0.0470, -0.0265), 0.0060, 0.0080, 0.72, 0.22),
        ((0.0, -0.0385, -0.0470), 0.0052, 0.0069, 0.60, 0.12),
        ((0.0, -0.0347, -0.0590), 0.0075, 0.0098, 0.71, 0.36),
        ((0.0, -0.0340, -0.0660), 0.0105, 0.0122, 0.43, 0.72),
    ],
    (1, 0, 0), (0, -1, 0), 8, PAINT,
    0.98, 0.63, PI / 8.0
)

# Fore-and-aft gearbox casting.
gear_profile = [
    (-0.0090, 0.0120, CAST,      0.57, 0.24, -0.0880),
    (-0.0118, 0.0150, CAST,      0.77, 0.18, -0.0880),
    (-0.0260, 0.0197, CAST,      0.54, 0.31, -0.0878),
    (-0.0490, 0.0248, CAST,      0.34, 0.42, -0.0874),
    (-0.0695, 0.0260, DARKPAINT, 0.38, 0.50, -0.0871),
    (-0.0868, 0.0295, DARKPAINT, 0.55, 0.56, -0.0870),
    (-0.1050, 0.0310, DARKPAINT, 0.48, 0.62, -0.0870),
]
profile_y(body, gear_profile, 20, importance=0.94,
          caps=(CAST, DARKPAINT), phase=PI / 20.0)

# Crosswise crank housing and concentric side plates.
hub_profile = [
    (-0.0290, 0.0105, BLACKMETAL,0.57, 0.30),
    (-0.0280, 0.0120, PAINT,     0.88, 0.23),
    (-0.0260, 0.0130, PAINT,     0.67, 0.32),
    (-0.0260, 0.0220, PAINT,     0.52, 0.34),
    (-0.0250, 0.0240, DULLSTEEL, 0.86, 0.26),
    (-0.0240, 0.0243, DARKPAINT, 0.51, 0.64),
    (-0.0237, 0.0270, CAST,      0.66, 0.34),
    (-0.0210, 0.0290, CAST,      0.76, 0.22),
    ( 0.0210, 0.0290, CAST,      0.70, 0.25),
    ( 0.0230, 0.0283, CAST,      0.83, 0.25),
    ( 0.0240, 0.0265, DARKPAINT, 0.65, 0.38),
    ( 0.0242, 0.0245, PAINT,     0.43, 0.68),
    ( 0.0260, 0.0230, PAINT,     0.82, 0.21),
    ( 0.0260, 0.0145, PAINT,     0.50, 0.45),
    ( 0.0280, 0.0140, BLACKMETAL,0.86, 0.28),
    ( 0.0290, 0.0110, BLACKMETAL,0.69, 0.58),
]
profile_x(body, hub_profile, -0.055, -0.082, 20,
          importance=1.0, hard=(2, 3, 5, 6, 10, 11, 12, 13),
          caps=(BLACKMETAL, BLACKMETAL),
          phase=PI / 20.0)

# Actual recessed hex sockets formed by returning the profile inward.
for side, angle in [
    (1, 0.66), (1, 3.81), (-1, 2.28), (-1, 5.40)
]:
    sy = -0.055 + 0.01835 * cos(angle)
    sz = -0.082 + 0.01835 * sin(angle)
    screw_profile = [
        (side * 0.0253, 0.00255, DULLSTEEL, 0.46, 0.76),
        (side * 0.0268, 0.00285, STEEL,     0.77, 0.34),
        (side * 0.0275, 0.00240, STEEL,     0.90, 0.22),
        (side * 0.0275, 0.00125, DULLSTEEL, 0.74, 0.56),
        (side * 0.0266, 0.00125, RECESS,    0.13, 0.98),
    ]
    profile_x(body, screw_profile, sy, sz, 6, direction=side,
              importance=0.98, hard=(1, 2, 3, 4),
              caps=(DULLSTEEL, RECESS),
              phase=random.uniform(0.0, PI / 3.0))

# Anti-reverse pivot and short rounded paddle.
profile_x(
    body,
    [
        (-0.0105, 0.0044, BLACKMETAL, 0.55, 0.39),
        (-0.0090, 0.0054, DARKPAINT,  0.72, 0.48),
        ( 0.0095, 0.0054, DARKPAINT,  0.65, 0.53),
    ],
    -0.0230, -0.1048, 8, importance=0.78,
    caps=(DULLSTEEL, DULLSTEEL)
)

sweep(
    body,
    [
        ((0.0, -0.0230, -0.1040), 0.0044, 0.0032, 0.36, 0.71),
        ((0.0, -0.0185, -0.1103), 0.0035, 0.0023, 0.69, 0.32),
        ((0.0, -0.0108, -0.1154), 0.0060, 0.0028, 0.84, 0.21),
        ((0.0, -0.0078, -0.1168), 0.0054, 0.0022, 0.92, 0.19),
    ],
    8, DARKPAINT, (1, 0, 0), 0.86, 0.55, PI / 8.0
)

# The fixed spool has a narrow bearing surface inside the rotor cup,
# a flared skirt, shallow variations in the line pack and a rolled front lip.
spool_profile = [
    (-0.0870, 0.0300, DARKPAINT, 0.36, 0.64),
    (-0.0890, 0.0314, BLACKMETAL,0.45, 0.58),
    (-0.1090, 0.0314, PAINT,     0.52, 0.63),
    (-0.1120, 0.0340, PAINT,     0.83, 0.26),
    (-0.1205, 0.0345, BLACKMETAL,0.49, 0.38),
    (-0.1220, 0.0355, DULLSTEEL, 0.83, 0.25),
    (-0.1250, 0.0355, DULLSTEEL, 0.92, 0.32),
    (-0.1260, 0.0317, BRAID,     0.25, 0.75),
    (-0.1340, 0.0321, BRAID,     0.32, 0.27),
    (-0.1500, 0.0317, BRAID,     0.35, 0.24),
    (-0.1648, 0.0321, BRAID,     0.31, 0.25),
    (-0.1698, 0.0318, DULLSTEEL, 0.39, 0.70),
    (-0.1700, 0.0352, STEEL,     0.88, 0.30),
    (-0.1715, 0.0360, ALLOY,     0.98, 0.16),
    (-0.1750, 0.0360, ALLOY,     0.98, 0.13),
    (-0.1765, 0.0353, DULLSTEEL, 0.94, 0.21),
    (-0.1780, 0.0280, PAINT,     0.64, 0.32),
    (-0.1783, 0.0208, BLACKMETAL,0.43, 0.75),
    (-0.1800, 0.0200, DARKPAINT, 0.65, 0.46),
    (-0.1827, 0.0187, DARKPAINT, 0.91, 0.24),
    (-0.1840, 0.0172, DARKPAINT, 0.83, 0.21),
]

def spool_deform(i, t, j):
    if 7 <= i <= 11:
        return 1.0 + 0.0037 * sin(3.0 * t + i * 1.37) \
                   + 0.0022 * sin(7.0 * t - i * 0.61)
    if i >= 18:
        return 1.0 + 0.053 * cos(6.0 * t)
    return 1.0

profile_y(
    body, spool_profile, 24, z=-0.087,
    importance=1.0, hard=(2, 6, 7, 11, 12, 16, 17, 18),
    caps=(DARKPAINT, DARKPAINT), deform=spool_deform
)

seat = body.build()
seat.data.name = "RodReel"

# ---------------------------------------------------------------------------
# Rotor. All coordinates are relative to the exact Y-axis rotation pivot.
# ---------------------------------------------------------------------------

rotor = Builder("Move_Rotor", (0.0, -0.120, -0.087))

cup_profile = [
    (0.0300, 0.03165, BLACKMETAL, 0.36, 0.79),
    (0.0300, 0.03425, DARKPAINT,  0.60, 0.43),
    (0.0280, 0.03600, PAINT,      0.88, 0.23),
    (0.0140, 0.03600, PAINT,      0.73, 0.29),
    (0.0120, 0.03475, DULLSTEEL,  0.92, 0.26),
    (0.0120, 0.03155, BLACKMETAL, 0.46, 0.83),
]
profile_y(rotor, cup_profile, 24, importance=0.95,
          closed=True, hard=(0, 1, 4, 5))

# Paired rotor arms flare out before the fixed spool skirt widens.
for side in (-1, 1):
    arm_rows = [
        ((side * 0.0350,  0.0265, 0.0), 0.00315, 0.0071, 0.48, 0.64),
        ((side * 0.0354,  0.0210, 0.0), 0.00345, 0.0090, 0.71, 0.36),
        ((side * 0.0401,  0.0070, 0.0), 0.00335, 0.0081, 0.82, 0.23),
        ((side * 0.0431, -0.0120, 0.0), 0.00305, 0.0062, 0.65, 0.20),
        ((side * 0.0450, -0.0310, 0.0), 0.00400, 0.0073, 0.79, 0.32),
        ((side * 0.0450, -0.0380, 0.0), 0.00385, 0.0061, 0.72, 0.48),
    ]
    fixed_sections(
        rotor, arm_rows, (1, 0, 0), (0, 0, 1), 8,
        [DARKPAINT, PAINT, PAINT, PAINT, DARKPAINT],
        0.99, 0.60, PI / 8.0
    )

    bail_pivot = [
        (side * 0.0390, 0.0067, DARKPAINT,  0.50, 0.62),
        (side * 0.0405, 0.0083, PAINT,      0.74, 0.36),
        (side * 0.0481, 0.0083, PAINT,      0.72, 0.32),
        (side * 0.0501, 0.0072, DULLSTEEL,  0.91, 0.26),
        (side * 0.0512, 0.0048, BLACKMETAL, 0.82, 0.45),
    ]
    profile_x(
        rotor, bail_pivot, -0.0350, 0.0, 12, direction=side,
        importance=1.0, hard=(3,),
        caps=(DARKPAINT, BLACKMETAL), phase=PI / 12.0
    )

# Stainless bail wire. Its bow passes well forward of the drag knob.
bail_points = [
    ((-0.0470, -0.0355, 0.0000), 0.00137, 0.00137, 0.75, 0.49)
]
for j in range(13):
    t = PI * j / 12.0
    x = -0.0470 * cos(t)
    y = -0.0490 - 0.0400 * sin(t)
    z = -0.0100 * sin(t) + 0.00115 * sin(2.0 * t)
    bail_points.append(((x, y, z), 0.00132, 0.00132,
                        0.81 + 0.08 * sin(t), 0.12))
bail_points.append(
    ((0.0470, -0.0450, 0.0000), 0.00138, 0.00138, 0.79, 0.48)
)
sweep(rotor, bail_points, 8, STEEL, (0, 0, 1),
      importance=0.92, phase=PI / 8.0)

# Grooved line roller overlapping the right-hand bail pivot.
roller_profile = [
    (0.0393, 0.0042, DULLSTEEL, 0.61, 0.69),
    (0.0406, 0.0055, ROLLER,    0.87, 0.31),
    (0.0430, 0.0047, ROLLER,    0.93, 0.26),
    (0.0472, 0.0043, ROLLER,    0.98, 0.24),
    (0.0496, 0.0054, STEEL,     0.91, 0.32),
    (0.0520, 0.0046, DULLSTEEL, 0.74, 0.55),
]
profile_x(rotor, roller_profile, -0.0460, 0.0, 12,
          importance=1.0, hard=(1, 4),
          caps=(DULLSTEEL, BLACKMETAL), phase=PI / 12.0)

rotor_obj = rotor.build(seat)

# ---------------------------------------------------------------------------
# Crank. The axle and handle are concentric with their respective X axes.
# ---------------------------------------------------------------------------

crank = Builder("Move_Crank", (0.043, -0.055, -0.082))

stub_profile = [
    (-0.0175, 0.0064, DULLSTEEL, 0.44, 0.79),
    (-0.0145, 0.0080, STEEL,     0.80, 0.43),
    (-0.0115, 0.0094, PAINT,     0.83, 0.36),
    (-0.0020, 0.0094, PAINT,     0.71, 0.28),
    ( 0.0055, 0.0085, PAINT,     0.85, 0.25),
    ( 0.0085, 0.0062, PAINT,     0.76, 0.37),
]
profile_x(crank, stub_profile, 0.0, 0.0, 14,
          importance=0.98, hard=(1, 2),
          caps=(DULLSTEEL, PAINT), phase=PI / 14.0)

sweep(
    crank,
    [
        ((0.0000, 0.0, 0.0000), 0.0073, 0.0069, 0.57, 0.58),
        ((0.0090, 0.0, 0.0100), 0.0062, 0.0055, 0.84, 0.24),
        ((0.0240, 0.0, 0.0290), 0.0048, 0.0040, 0.77, 0.19),
        ((0.0370, 0.0, 0.0444), 0.0050, 0.0047, 0.86, 0.22),
        ((0.0450, 0.0, 0.0500), 0.0063, 0.0059, 0.72, 0.45),
    ],
    8, PAINT, (0, 1, 0), importance=1.0,
    power=0.56, phase=PI / 8.0
)

elbow_profile = [
    (0.0380, 0.0053, PAINT,     0.73, 0.36),
    (0.0410, 0.0072, PAINT,     0.92, 0.24),
    (0.0560, 0.0065, DULLSTEEL, 0.82, 0.45),
    (0.0630, 0.0052, STEEL,     0.75, 0.61),
]
profile_x(crank, elbow_profile, 0.0, 0.050, 12,
          importance=0.95, hard=(2,),
          caps=(BLACKMETAL, STEEL), phase=PI / 12.0)

knob_profile = [
    (0.0600, 0.0090, BLACKMETAL,0.43, 0.71),
    (0.0612, 0.0120, RUBBER,    0.57, 0.48),
    (0.0640, 0.0133, RUBBER,    0.68, 0.28),
    (0.0710, 0.0149, RUBBER,    0.89, 0.16),
    (0.0820, 0.0160, RUBBER,    0.98, 0.11),
    (0.0940, 0.0156, RUBBER,    0.95, 0.13),
    (0.1030, 0.0145, RUBBER,    0.82, 0.20),
    (0.1070, 0.0133, RUBBER,    0.79, 0.28),
    (0.1092, 0.0117, RUBBER,    0.72, 0.33),
    (0.1100, 0.0098, RUBBER,    0.61, 0.37),
]
profile_x(crank, knob_profile, 0.0, 0.050, 20,
          importance=1.0, hard=(1,),
          caps=(BLACKMETAL, RUBBER), phase=PI / 20.0)

crank_obj = crank.build(seat)

# ---------------------------------------------------------------------------
# Ten individually pivoted flexible blank sections and their line guides.
# Each guide has an integrated ceramic liner and two swept metal stays.
# ---------------------------------------------------------------------------

blank_objects = []

for i in range(10):
    pivot_y = -0.306 - 0.174 * i
    blank = Builder("Move_Blank" + str(i), (0.0, pivot_y, 0.0))

    r0 = 0.0105 - 0.0008 * i
    r1 = 0.0105 - 0.0008 * (i + 1)

    # A rounded male overlap remains inside the preceding part.
    # The binding is represented by a small change in the shaft profile.
    swelling = 0.00044 - 0.000014 * i

    blank_profile = [
        ( 0.0120, r0 * 0.46, GRAPHITE, 0.18, 0.33),
        ( 0.0087, r0 * 0.90, GRAPHITE, 0.25, 0.30),
        ( 0.0000, r0 * 0.998,GRAPHITE, 0.31, 0.23),
        (-0.1340, r1 + 0.00018, GRAPHITE, 0.32, 0.25),
        (-0.1420, r1 + swelling, BINDING, 0.39, 0.38),
        (-0.1740, r1, BINDING, 0.43, 0.36),
    ]

    profile_y(
        blank, blank_profile, 10,
        importance=[0.32, 0.40, 0.63, 0.73, 0.92],
        caps=(GRAPHITE, BINDING), phase=PI / 10.0
    )

    centre_z = -(0.010 + 0.033 * (1.0 - (i + 1) / 10.0) ** 2)
    guide_radius = 0.004 + 0.008 * (1.0 - 0.1 * i) ** 2
    guide_y = -0.174

    if i < 3:
        guide_sides = 20
    elif i < 6:
        guide_sides = 16
    else:
        guide_sides = 14

    # A closed annular profile gives genuine thickness and a ceramic bore.
    wire = 0.00120
    guide_profile = [
        (guide_y + wire * 0.66, guide_radius + wire * 0.08,
         DULLSTEEL, 0.62, 0.49),
        (guide_y + wire * 0.28, guide_radius + wire * 0.61,
         STEEL, 0.86, 0.22),
        (guide_y - wire * 0.45, guide_radius + wire * 0.53,
         BLACKMETAL, 0.75, 0.31),
        (guide_y - wire * 0.67, guide_radius - wire * 0.61,
         CERAMIC, 0.51, 0.39),
        (guide_y + wire * 0.59, guide_radius - wire * 0.72,
         CERAMIC, 0.56, 0.47),
    ]

    profile_y(
        blank, guide_profile, guide_sides,
        z=centre_z, importance=0.98, closed=True,
        phase=0.0
    )

    # The frame feet enter the epoxy swell and the outer guide rim.
    foot_radius = r1 + swelling * 0.75
    frame_scale = 1.0 - i * 0.021

    for side in (-1, 1):
        end_x = side * guide_radius * 0.866025403784
        end_z = centre_z + guide_radius * 0.5

        start_x = side * foot_radius * 0.50
        start_z = -foot_radius * 0.70

        mid_x = side * max(foot_radius * 0.70, guide_radius * 0.61)
        mid_z = start_z * 0.61 + end_z * 0.39

        if i == 9:
            mid_x = side * guide_radius * 0.68
            mid_z = start_z * 0.53 + end_z * 0.47

        stays = [
            ((start_x, -0.1450, start_z),
             0.00089 * frame_scale, 0.00067 * frame_scale, 0.46, 0.74),
            ((mid_x, -0.1585, mid_z),
             0.00078 * frame_scale, 0.00060 * frame_scale, 0.78, 0.31),
            ((end_x, guide_y, end_z),
             0.00071 * frame_scale, 0.00063 * frame_scale, 0.69, 0.52),
        ]

        sweep(
            blank, stays, 4, DULLSTEEL, (1, 0, 0),
            importance=0.87, power=0.80, phase=PI / 4.0
        )

    blank_objects.append(blank.build(seat))

# ---------------------------------------------------------------------------
# Final topology and budget checks.
# ---------------------------------------------------------------------------

objects = [seat, rotor_obj, crank_obj] + blank_objects

triangle_count = 0

for obj in objects:
    mesh = obj.data
    mesh.calc_loop_triangles()
    triangle_count += len(mesh.loop_triangles)

    # Check that all shell edges have exactly two incident faces,
    # and that adjacent faces traverse their common edge oppositely.
    bm = bmesh.new()
    bm.from_mesh(mesh)

    if any(not edge.is_manifold for edge in bm.edges):
        bm.free()
        raise RuntimeError("Open or non-manifold shell in " + obj.name)

    if any(not edge.is_contiguous for edge in bm.edges):
        bm.free()
        raise RuntimeError("Inconsistent shell winding in " + obj.name)

    bm.free()

    if len(mesh.materials) != 1 or mesh.materials[0] != mat:
        raise RuntimeError("Unexpected material assignment in " + obj.name)

if triangle_count > 9000:
    raise RuntimeError("RodReel exceeds its triangle budget")

assert len(objects) == 13
assert abs(rotor_obj.location.y + 0.120) < 0.000001
assert abs(crank_obj.location.x - 0.043) < 0.000001

for i, obj in enumerate(blank_objects):
    expected = V((0.0, -0.306 - 0.174 * i, 0.0))
    assert (obj.location - expected).length < 0.000001

bpy.context.view_layer.update()
