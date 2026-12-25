import bpy
import math
import random
from mathutils import Vector

random.seed(731904)
rng = random.Random(731904)

MM = 0.001
TAU = math.tau


# ------------------------------------------------------------
# Material construction
# All procedural coordinates are expressed in millimetres.
# ------------------------------------------------------------

def colour(hex_value):
    h = hex_value.lstrip("#")
    rgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    rgb = [
        c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        for c in rgb
    ]
    return (*rgb, 1.0)


class Surface:
    def __init__(self, name, preview):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.mat.diffuse_color = colour(preview)

        tree = self.mat.node_tree
        self.nodes = tree.nodes
        self.links = tree.links
        self.nodes.clear()
        self.order = []

        tex = self.node("ShaderNodeTexCoord", "Local coordinates")
        self.p = self.vector_math(
            "SCALE", tex.outputs["Object"], 1000.0, "Millimetres"
        )

        separate = self.node("ShaderNodeSeparateXYZ", "Local axes")
        self.put(separate, 0, self.p)
        self.x = separate.outputs["X"]
        self.y = separate.outputs["Y"]
        self.z = separate.outputs["Z"]
        self.d = self.mul(self.y, -1.0)

    def node(self, kind, label=""):
        n = self.nodes.new(kind)
        n.label = label
        self.order.append(n)
        return n

    def put(self, node, key, value):
        socket = node.inputs[key]
        if isinstance(value, bpy.types.NodeSocket):
            self.links.new(value, socket)
        else:
            socket.default_value = value

    def math(self, operation, a, b=None):
        n = self.node("ShaderNodeMath")
        n.operation = operation
        self.put(n, 0, a)
        if b is not None:
            self.put(n, 1, b)
        return n.outputs[0]

    def add(self, a, b):
        return self.math("ADD", a, b)

    def sub(self, a, b):
        return self.math("SUBTRACT", a, b)

    def mul(self, a, b):
        return self.math("MULTIPLY", a, b)

    def absolute(self, a):
        return self.math("ABSOLUTE", a)

    def vector_math(self, operation, a, b, label=""):
        n = self.node("ShaderNodeVectorMath", label)
        n.operation = operation
        self.put(n, 0, a)
        if operation == "SCALE":
            self.put(n, "Scale", b)
        else:
            self.put(n, 1, b)
        return n.outputs[0]

    def stretch(self, scales, p=None):
        return self.vector_math(
            "MULTIPLY", self.p if p is None else p, scales
        )

    def noise(self, scale, detail=3.0, roughness=0.58,
              distortion=0.0, p=None, label="", color=False):
        n = self.node("ShaderNodeTexNoise", label)
        n.noise_dimensions = '3D'
        self.put(n, "Vector", self.p if p is None else p)
        self.put(n, "Scale", scale)
        self.put(n, "Detail", detail)
        self.put(n, "Roughness", roughness)
        self.put(n, "Distortion", distortion)
        return n.outputs["Color" if color else "Fac"]

    def remap(self, value, low, high, out_low=0.0, out_high=1.0):
        n = self.node("ShaderNodeMapRange")
        n.data_type = 'FLOAT'
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        self.put(n, "Value", value)
        self.put(n, "From Min", low)
        self.put(n, "From Max", high)
        self.put(n, "To Min", out_low)
        self.put(n, "To Max", out_high)
        return n.outputs["Result"]

    def ramp(self, value, stops, label=""):
        n = self.node("ShaderNodeValToRGB", label)
        self.put(n, "Fac", value)
        ramp = n.color_ramp
        ramp.interpolation = 'EASE'

        ramp.elements[0].position = stops[0][0]
        ramp.elements[0].color = colour(stops[0][1])
        ramp.elements[1].position = stops[-1][0]
        ramp.elements[1].color = colour(stops[-1][1])

        for position, hex_value in stops[1:-1]:
            e = ramp.elements.new(position)
            e.color = colour(hex_value)

        return n.outputs["Color"]

    def mix(self, factor, a, b, label="", blend='MIX'):
        n = self.node("ShaderNodeMix", label)
        n.data_type = 'RGBA'
        n.blend_type = blend
        n.clamp_factor = True
        self.put(n, 0, factor)
        self.put(n, 6, colour(a) if isinstance(a, str) else a)
        self.put(n, 7, colour(b) if isinstance(b, str) else b)
        return n.outputs[2]

    def finish(self, base, roughness, height, distance, strength):
        bump = self.node("ShaderNodeBump", "Microscopic surface relief")
        self.put(bump, "Height", height)
        self.put(bump, "Distance", distance)
        self.put(bump, "Strength", strength)

        bsdf = self.node("ShaderNodeBsdfPrincipled", "Baked surface")
        self.put(bsdf, "Base Color", base)
        self.put(bsdf, "Metallic", 0.0)
        self.put(bsdf, "Roughness", roughness)
        self.put(bsdf, "Normal", bump.outputs["Normal"])

        output = self.node("ShaderNodeOutputMaterial")
        self.put(output, "Surface", bsdf.outputs["BSDF"])
        output.is_active_output = True

        # Arrange the node graph in dependency order.
        depth = {}
        columns = {}
        for n in self.order:
            level = 0
            for socket in n.inputs:
                if socket.is_linked:
                    source = socket.links[0].from_node
                    level = max(level, depth.get(source.name, 0) + 1)
            depth[n.name] = level
            columns.setdefault(level, []).append(n)

        for level, group in columns.items():
            for row, n in enumerate(group):
                n.location = (
                    level * 245.0,
                    (0.5 * (len(group) - 1) - row) * 360.0
                )

        return self.mat


# ------------------------------------------------------------
# Cork-pattern tipping paper with damp compression at the lips
# ------------------------------------------------------------

def make_filter():
    s = Surface("Cigarette | Damp cork tipping", "B7844C")

    mottling = s.noise(
        0.67, 4.0, 0.62, 0.22, label="Natural cork mottling"
    )
    chips = s.noise(
        2.9, 2.8, 0.59, 0.35,
        p=s.stretch((1.1, 0.63, 1.15)),
        label="Broken cork flecks"
    )
    grain = s.noise(
        12.0, 2.4, 0.63, 0.13, label="Tipping paper grain"
    )

    base = s.ramp(mottling, [
        (0.18, "80502E"),
        (0.37, "A66B38"),
        (0.53, "BD874B"),
        (0.69, "CD9C60"),
        (0.84, "DEB580"),
    ], "Cork colour variation")

    pale = s.remap(chips, 0.565, 0.715)
    pores = s.remap(chips, 0.22, 0.395, 1.0, 0.0)
    base = s.mix(s.mul(pale, 0.68), base, "E9C68F",
                 "Pale irregular cork chips")
    base = s.mix(s.mul(pores, 0.61), base, "744226",
                 "Dark cork pores")

    wet_noise = s.noise(
        0.38, 4.0, 0.65, 0.38, label="Saliva absorption"
    )
    wet_distance = s.add(
        s.d, s.mul(s.sub(wet_noise, 0.5), 9.0)
    )
    damp = s.remap(wet_distance, 0.45, 7.8, 0.94, 0.0)
    base = s.mix(damp, base, "AC895F",
                 "Dampened tipping", blend='MULTIPLY')

    rough = s.sub(
        s.remap(grain, 0.2, 0.8, 0.67, 0.82),
        s.mul(damp, 0.35)
    )
    height = s.add(
        s.mul(chips, 0.35),
        s.mul(grain, 0.65)
    )
    return s.finish(base, rough, height, 0.000031, 0.40)


# ------------------------------------------------------------
# Exposed cellulose fibres at the mouth end
# ------------------------------------------------------------

def make_filter_end():
    s = Surface("Cigarette | Compressed cellulose", "D5C6A5")

    pulp = s.noise(2.0, 4.5, 0.68, 0.23, label="Cellulose bundles")
    fibres = s.noise(
        11.0, 2.5, 0.69, 0.42,
        p=s.stretch((1.0, 0.8, 0.53)),
        label="Fine broken fibres"
    )
    pinholes = s.noise(
        19.0, 1.8, 0.57, 0.05, label="Porous cut surface"
    )

    base = s.ramp(pulp, [
        (0.20, "A89877"),
        (0.42, "C8B997"),
        (0.59, "DCCDAE"),
        (0.82, "E9DFC5"),
    ])

    fibre_colour = s.ramp(fibres, [
        (0.22, "958365"),
        (0.45, "C4B392"),
        (0.69, "F0E6CF"),
    ])
    base = s.mix(0.42, base, fibre_colour)

    holes = s.remap(pinholes, 0.25, 0.405, 1.0, 0.0)
    base = s.mix(s.mul(holes, 0.62), base, "746449")

    radius_squared = s.add(s.mul(s.x, s.x), s.mul(s.z, s.z))
    peripheral = s.remap(radius_squared, 10.0, 26.0)
    base = s.mix(
        s.mul(peripheral, 0.47), base, "95714B",
        "Moist outer fibres"
    )

    height = s.add(s.mul(fibres, 0.58), s.mul(pinholes, 0.42))
    rough = s.remap(pulp, 0.25, 0.75, 0.55, 0.82)
    return s.finish(base, rough, height, 0.000075, 0.65)


# ------------------------------------------------------------
# Paper, longitudinal seam, scorching and crumbling ash
# ------------------------------------------------------------

def make_wrapper():
    s = Surface("Cigarette | Paper scorch and ash", "DAD8CE")

    fibre = s.noise(
        12.5, 2.6, 0.62, 0.12,
        p=s.stretch((1.0, 0.49, 1.0)),
        label="Paper fibres"
    )
    wrinkles = s.noise(
        1.75, 3.7, 0.61, 0.47,
        p=s.stretch((0.32, 1.35, 0.32)),
        label="Uneven transverse creases"
    )
    clouds = s.noise(
        0.36, 4.6, 0.63, 0.34, label="Absorbed moisture"
    )
    spotting = s.noise(
        1.4, 3.1, 0.67, 0.55, label="Fine grey spotting"
    )

    paper = s.ramp(fibre, [
        (0.19, "C9C7BC"),
        (0.43, "DBDAD0"),
        (0.65, "E6E5DC"),
        (0.84, "EEEDE6"),
    ], "Unbleached white wrapper")

    wet_field = s.add(
        s.mul(clouds, 0.78), s.mul(spotting, 0.22)
    )
    damp = s.remap(wet_field, 0.555, 0.735)
    paper = s.mix(
        s.mul(damp, 0.65), paper, "94958D",
        "Irregular damp grey patches"
    )

    crease_mask = s.remap(wrinkles, 0.23, 0.46, 1.0, 0.0)
    paper = s.mix(s.mul(crease_mask, 0.14), paper, "A5A298")

    # A narrow overlapping-paper seam on the upper flank.
    seam_wander = s.noise(
        0.29, 2.5, 0.52, 0.18, label="Seam wander"
    )
    seam_x = s.add(
        s.sub(s.x, 1.75),
        s.mul(s.sub(seam_wander, 0.5), 0.38)
    )
    upper_side = s.remap(s.z, 2.5, 3.6)
    seam = s.mul(
        upper_side,
        s.remap(s.absolute(seam_x), 0.018, 0.115, 1.0, 0.0)
    )
    overlap = s.mul(
        upper_side,
        s.mul(
            s.remap(seam_x, -0.85, -0.68),
            s.remap(seam_x, -0.07, 0.06, 1.0, 0.0)
        )
    )
    paper = s.mix(s.mul(overlap, 0.15), paper, "BDBBB1")
    paper = s.mix(s.mul(seam, 0.38), paper, "99978D")

    # The combustion boundary is a continuous material transition.
    burn_noise = s.noise(
        0.88, 4.8, 0.67, 0.50, label="Uneven combustion boundary"
    )
    burn_fine = s.noise(
        4.6, 2.4, 0.62, 0.28, label="Scorched paper fragments"
    )
    burn_d = s.add(
        s.d,
        s.add(
            s.mul(s.sub(burn_noise, 0.5), 2.85),
            s.mul(s.sub(burn_fine, 0.5), 0.73)
        )
    )

    heat = s.remap(burn_d, 79.9, 84.7)
    scorch = s.ramp(heat, [
        (0.00, "DDD8C5"),
        (0.19, "D3C5A8"),
        (0.43, "BA9060"),
        (0.63, "86522D"),
        (0.80, "59331E"),
        (0.92, "39251D"),
        (1.00, "241F1C"),
    ], "Heat yellowing and brown char")

    wrapper = s.mix(
        s.remap(burn_d, 79.8, 82.0), paper, scorch,
        "Scorched ring"
    )

    ash_clumps = s.noise(
        1.28, 4.4, 0.70, 0.67, label="Crumbling ash clumps"
    )
    ash_layers = s.noise(
        3.1, 3.2, 0.64, 0.62,
        p=s.stretch((0.47, 1.38, 0.47)),
        label="Stratified ash flakes"
    )
    ash_dust = s.noise(
        14.0, 2.7, 0.66, 0.27, label="Fine mineral ash"
    )

    ash_field = s.add(
        s.mul(ash_clumps, 0.57),
        s.add(s.mul(ash_layers, 0.29), s.mul(ash_dust, 0.14))
    )
    ash = s.ramp(ash_field, [
        (0.22, "252421"),
        (0.34, "484742"),
        (0.43, "73716A"),
        (0.51, "96958D"),
        (0.60, "B7B6AE"),
        (0.70, "D1CFC4"),
        (0.82, "DFDDD3"),
    ], "Carbon and mineral ash")

    ash_breaks = s.mul(
        s.remap(ash_layers, 0.24, 0.395, 1.0, 0.0),
        s.remap(ash_clumps, 0.32, 0.59, 1.0, 0.0)
    )
    ash = s.mix(s.mul(ash_breaks, 0.85), ash, "292623",
                "Blackened fissures")

    ash_mask = s.remap(burn_d, 84.05, 84.86)
    base = s.mix(ash_mask, wrapper, ash, "Jagged ash boundary")

    paper_height = s.add(
        s.add(s.mul(fibre, 0.18), s.mul(wrinkles, 0.31)),
        s.add(s.mul(seam, 0.19), s.mul(overlap, 0.075))
    )
    ash_height = s.add(
        s.mul(ash_clumps, 0.87),
        s.add(s.mul(ash_layers, 0.55), s.mul(ash_dust, 0.29))
    )
    height = s.add(
        paper_height,
        s.mul(ash_mask, s.sub(ash_height, paper_height))
    )

    paper_rough = s.sub(
        s.remap(fibre, 0.2, 0.8, 0.71, 0.84),
        s.mul(damp, 0.18)
    )
    rough = s.add(
        paper_rough,
        s.mul(ash_mask, s.sub(0.945, paper_rough))
    )
    return s.finish(base, rough, height, 0.000115, 0.48)


# ------------------------------------------------------------
# Burning tobacco with black carbon and residual grey flakes
# ------------------------------------------------------------

def make_ember():
    s = Surface("Cigarette | Burning tobacco", "A93915")

    warp = s.noise(
        1.55, 3.3, 0.64, 0.43,
        label="Broken coal distortion", color=True
    )
    warped = s.vector_math(
        "ADD", s.p,
        s.vector_math("SCALE", warp, 0.78)
    )

    cells = s.node("ShaderNodeTexVoronoi", "Fractured burning tobacco")
    cells.voronoi_dimensions = '3D'
    cells.feature = 'DISTANCE_TO_EDGE'
    s.put(cells, "Vector", warped)
    s.put(cells, "Scale", 0.92)
    s.put(cells, "Randomness", 1.0)
    cracks = s.remap(cells.outputs["Distance"], 0.012, 0.105, 1.0, 0.0)

    heat = s.noise(
        0.74, 4.3, 0.64, 0.64, label="Uneven combustion"
    )
    carbon = s.noise(
        2.85, 3.8, 0.68, 0.52, label="Carbon crust"
    )
    flakes = s.noise(
        5.9, 3.0, 0.62, 0.43, label="Grey tobacco flakes"
    )
    grain = s.noise(
        15.0, 2.0, 0.58, 0.16, label="Coal grain"
    )

    coal = s.ramp(heat, [
        (0.15, "271712"),
        (0.31, "4C1C12"),
        (0.45, "872817"),
        (0.57, "B43A16"),
        (0.70, "D7561C"),
        (0.86, "EB782B"),
    ], "Dark orange-red combustion")

    bright_cracks = s.mul(
        cracks, s.remap(heat, 0.27, 0.60, 0.21, 0.90)
    )
    coal = s.mix(bright_cracks, coal, "E65B1C",
                 "Hot fissures")

    black_mask = s.remap(carbon, 0.49, 0.665)
    black_mask = s.mul(
        black_mask, s.sub(1.0, s.mul(cracks, 0.74))
    )
    black = s.ramp(grain, [
        (0.20, "171513"),
        (0.54, "292521"),
        (0.80, "49423B"),
    ])
    coal = s.mix(black_mask, coal, black, "Carbonised fragments")

    grey_mask = s.mul(
        s.remap(flakes, 0.535, 0.675),
        s.remap(carbon, 0.43, 0.645)
    )
    grey = s.ramp(grain, [
        (0.20, "5E5950"),
        (0.50, "929087"),
        (0.78, "C3BFB2"),
    ])
    base = s.mix(grey_mask, coal, grey, "Adhering ash flakes")

    height = s.add(
        s.sub(s.mul(carbon, 0.65), s.mul(cracks, 0.32)),
        s.add(s.mul(flakes, 0.38), s.mul(grain, 0.20))
    )
    rough = s.remap(carbon, 0.22, 0.78, 0.76, 0.96)
    return s.finish(base, rough, height, 0.000175, 0.68)


filter_mat = make_filter()
end_mat = make_filter_end()
wrapper_mat = make_wrapper()
ember_mat = make_ember()


# ------------------------------------------------------------
# Closed, indexed geometry
# ------------------------------------------------------------

class MeshBuilder:
    def __init__(self):
        self.vertices = []
        self.faces = []
        self.material_indices = []
        self.details = []
        self.smooth = []
        self.normals = []

    def vertex(self, xyz_mm, normal=None):
        index = len(self.vertices)
        self.vertices.append(tuple(v * MM for v in xyz_mm))

        if normal is None:
            self.normals.append((0.0, 0.0, 0.0))
        else:
            self.normals.append(tuple(Vector(normal).normalized()))

        return index

    def face(self, indices, material, detail, smooth=True):
        self.faces.append(tuple(indices))
        self.material_indices.append(material)
        self.details.append(detail)
        self.smooth.append(smooth)

    def bridge(self, a, b, material, detail, triangulate=False):
        assert len(a) == len(b)
        count = len(a)

        for i in range(count):
            j = (i + 1) % count
            v0, v1, v2, v3 = a[i], a[j], b[j], b[i]

            if triangulate:
                p0 = Vector(self.vertices[v0])
                p1 = Vector(self.vertices[v1])
                p2 = Vector(self.vertices[v2])
                p3 = Vector(self.vertices[v3])

                if (p0 - p2).length_squared <= (p1 - p3).length_squared:
                    self.face((v0, v1, v2), material, detail)
                    self.face((v0, v2, v3), material, detail)
                else:
                    self.face((v0, v1, v3), material, detail)
                    self.face((v1, v2, v3), material, detail)
            else:
                self.face((v0, v1, v2, v3), material, detail)

    def front_fan(self, ring, centre, material, detail):
        for i in range(len(ring)):
            j = (i + 1) % len(ring)
            self.face((ring[i], ring[j], centre), material, detail)

    def build(self, name, materials):
        mesh = bpy.data.meshes.new(name + "_Mesh")
        mesh.from_pydata(self.vertices, [], self.faces)
        mesh.update()

        for material in materials:
            mesh.materials.append(material)

        detail_attr = mesh.attributes.new(
            name="detail", type='FLOAT', domain='FACE'
        )

        for i, polygon in enumerate(mesh.polygons):
            polygon.material_index = self.material_indices[i]
            polygon.use_smooth = self.smooth[i]
            detail_attr.data[i].value = self.details[i]

        # Preserve the cylindrical shading and the rounded filter edge.
        loop_normals = [(0.0, 0.0, 0.0)] * len(mesh.loops)

        for polygon in mesh.polygons:
            for li in polygon.loop_indices:
                vi = mesh.loops[li].vertex_index
                if polygon.use_smooth:
                    loop_normals[li] = self.normals[vi]
                else:
                    loop_normals[li] = tuple(polygon.normal)

        mesh.normals_split_custom_set(loop_normals)
        mesh.update()
        mesh.calc_loop_triangles()

        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        return obj


# ------------------------------------------------------------
# Main cigarette
#
# Eight twelve-sided rings and one concealed closing vertex.
# 190 triangles.
# ------------------------------------------------------------

body = MeshBuilder()
N = 12
angles = [TAU * i / N for i in range(N)]


def body_ring(distance, radius, squash=1.0, cx=0.0, cz=0.0,
              compression=0.0, normal_y=0.0, axial_end=False):
    ring = []

    for angle in angles:
        c = math.cos(angle)
        s = math.sin(angle)

        # Slight flattening from lip pressure, fading into the cylinder.
        x = radius * c + compression * 0.13 * s
        z = radius * squash * s
        z *= 1.0 - compression * 0.040 * s * s
        z += compression * 0.055 * math.sin(2.0 * angle + 0.36)

        if axial_end:
            normal = (0.0, 1.0, 0.0)
        else:
            normal = (
                c - compression * 0.018 * s,
                normal_y,
                s / squash
            )

        ring.append(body.vertex(
            (cx + x, -distance, cz + z), normal
        ))

    return ring


# Rounded mouth edge with a genuinely flat cellulose end.
mouth = body_ring(
    0.0, 5.17, squash=0.885, compression=1.0, axial_end=True
)
shoulder = body_ring(
    0.36, 5.50, squash=0.885, compression=1.0, normal_y=0.045
)
pressure_release = body_ring(
    7.65, 5.50, squash=0.971, compression=0.38, normal_y=0.015
)
filter_join = body_ring(25.0, 5.50)

# A barely perceptible bow in the damp paper.
paper_mid = body_ring(
    55.4, 5.50, cx=0.265, cz=-0.185
)

ash_root = []
ash_outer = []
ash_inner = []

# Irregular torn lengths around the burning end, in millimetres.
lip_distances = [
    90.35, 89.49, 90.94, 89.16,
    88.12, 89.52, 88.83, 90.72,
    90.06, 88.43, 89.77, 89.04
]

for i, angle in enumerate(angles):
    c = math.cos(angle)
    s = math.sin(angle)

    root_r = 5.425 + rng.uniform(-0.068, 0.070)
    root_d = 84.24 + rng.uniform(-0.39, 0.38)

    ash_root.append(body.vertex(
        (root_r * c, -root_d, root_r * s),
        (c, -0.035, s)
    ))

    outer_angle = angle + rng.uniform(-0.032, 0.032)
    co = math.cos(outer_angle)
    so = math.sin(outer_angle)

    outer_r = rng.uniform(5.035, 5.405)
    outer_d = lip_distances[i]

    # A small forward tilt rounds the brittle outer ash edge.
    tilt = rng.uniform(0.28, 0.54)
    ash_outer.append(body.vertex(
        (outer_r * co, -outer_d, outer_r * so),
        (co, -tilt, so)
    ))

    # The inward return gives the ash a physical, broken rim.
    # Its inner edge is embedded in the burning tobacco.
    inner_r = rng.uniform(3.57, 3.84)
    inner_d = outer_d - rng.uniform(0.28, 0.54)

    ash_inner.append(body.vertex(
        (inner_r * co, -inner_d, inner_r * so),
        (-0.31 * co, -1.0, -0.31 * so)
    ))

# Material slots: cork tipping, exposed fibres, wrapper and ash.
body.face(tuple(reversed(mouth)), 1, 0.96, smooth=False)

body.bridge(mouth, shoulder, 0, 0.94)
body.bridge(shoulder, pressure_release, 0, 0.92)
body.bridge(pressure_release, filter_join, 0, 0.83)

body.bridge(filter_join, paper_mid, 2, 0.84)
body.bridge(paper_mid, ash_root, 2, 0.94, triangulate=True)
body.bridge(ash_root, ash_outer, 2, 1.0, triangulate=True)
body.bridge(ash_outer, ash_inner, 2, 1.0, triangulate=True)

# A recessed, sealed termination behind the ember.
ash_centre = body.vertex(
    (0.0, -87.08, 0.0), (0.0, -1.0, 0.0)
)
body.front_fan(ash_inner, ash_centre, 2, 0.30)

cigarette = body.build(
    "Cigarette", [filter_mat, end_mat, wrapper_mat]
)
cigarette.location = (0.0, 0.0, 0.0)


# ------------------------------------------------------------
# Moving ember
#
# Local origin is exactly at the requested hinge.
# Three ten-sided rings and one crown vertex.
# 58 triangles.
# ------------------------------------------------------------

ember = MeshBuilder()
E = 10
pivot_distance = 90.0

back_ring = []
coal_ring = []
crown_ring = []

ember_angles = [
    TAU * i / E + 0.111 + rng.uniform(-0.026, 0.026)
    for i in range(E)
]

for i, angle in enumerate(ember_angles):
    c = math.cos(angle)
    s = math.sin(angle)

    # The rear plug overlaps the recessed ash closure.
    back_r = rng.uniform(4.34, 4.46)
    back_ring.append(ember.vertex(
        (back_r * c, pivot_distance - 86.0, back_r * s),
        (c, 0.015, s)
    ))

    coal_r = rng.uniform(4.425, 4.675)
    coal_d = rng.uniform(90.57, 90.99)

    coal_ring.append(ember.vertex(
        (coal_r * c, pivot_distance - coal_d, coal_r * s),
        (c, -rng.uniform(0.17, 0.34), s)
    ))

    crown_angle = angle + rng.uniform(-0.055, 0.055)
    cc = math.cos(crown_angle)
    ss = math.sin(crown_angle)

    crown_r = rng.uniform(3.27, 4.015)
    crown_d = rng.uniform(91.33, 91.88)

    crown_ring.append(ember.vertex(
        (crown_r * cc, pivot_distance - crown_d, crown_r * ss),
        (0.58 * cc, -1.0, 0.58 * ss)
    ))

ember.face(tuple(reversed(back_ring)), 0, 0.30, smooth=False)
ember.bridge(back_ring, coal_ring, 0, 0.96, triangulate=True)
ember.bridge(coal_ring, crown_ring, 0, 1.0, triangulate=True)

ember_tip = ember.vertex(
    (0.0, pivot_distance - 92.0, 0.0),
    (0.0, -1.0, 0.0)
)
ember.front_fan(crown_ring, ember_tip, 0, 1.0)

moving_ember = ember.build("Move_Ember", [ember_mat])
moving_ember.parent = cigarette
moving_ember.location = (0.0, -0.090, 0.0)


# ------------------------------------------------------------
# Geometry verification — no operators or window required
# ------------------------------------------------------------

def verify_closed_mesh(obj):
    mesh = obj.data
    edge_uses = {}

    for polygon in mesh.polygons:
        vertices = list(polygon.vertices)

        for i, a in enumerate(vertices):
            b = vertices[(i + 1) % len(vertices)]
            key = (min(a, b), max(a, b))
            edge_uses.setdefault(key, []).append((a, b))

    for key, uses in edge_uses.items():
        assert len(uses) == 2, (
            f"{obj.name}: non-manifold edge {key}"
        )
        assert uses[0] == tuple(reversed(uses[1])), (
            f"{obj.name}: inconsistent winding at {key}"
        )

    mesh.calc_loop_triangles()
    signed_volume = 0.0

    for triangle in mesh.loop_triangles:
        a, b, c = (
            mesh.vertices[index].co
            for index in triangle.vertices
        )
        assert (b - a).cross(c - a).length_squared > 1.0e-22
        signed_volume += a.dot(b.cross(c)) / 6.0

    assert signed_volume > 0.0, f"{obj.name}: inverted normals"
    assert len(mesh.uv_layers) == 0
    assert len(mesh.materials) > 0

    return len(mesh.loop_triangles)


body_triangles = verify_closed_mesh(cigarette)
ember_triangles = verify_closed_mesh(moving_ember)

assert body_triangles == 190
assert ember_triangles == 58
assert body_triangles + ember_triangles == 248
assert body_triangles + ember_triangles <= 250

assert abs(max(v.co.y for v in cigarette.data.vertices)) < 1.0e-8

ember_y = [
    v.co.y + moving_ember.location.y
    for v in moving_ember.data.vertices
]
assert abs(min(ember_y) + 0.092) < 1.0e-7
assert abs(max(ember_y) + 0.086) < 1.0e-7

bpy.context.view_layer.update()
