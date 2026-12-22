import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(731946)

PI = math.pi
TAU = 2.0 * PI

# Construction coordinates are millimetres.
# The final mesh is stored in metres.
vertices = []
faces = []
face_materials = []
face_smoothing = []
materials = []


# ---------------------------------------------------------------------------
# Procedural materials
# ---------------------------------------------------------------------------

def rgb(r, g, b):
    return (r, g, b, 1.0)


class Surface:
    def __init__(self, name):
        self.material = bpy.data.materials.new(name)
        self.material.use_nodes = True
        self.nodes = self.material.node_tree.nodes
        self.links = self.material.node_tree.links
        self.nodes.clear()
        self.rows = {}

        self.output = self.node("ShaderNodeOutputMaterial", 26)
        self.bsdf = self.node("ShaderNodeBsdfPrincipled", 24)
        self.links.new(
            self.bsdf.outputs["BSDF"],
            self.output.inputs["Surface"]
        )

        coord = self.node("ShaderNodeTexCoord", 0)
        self.p = self.scale(coord.outputs["Object"], 1000.0, 1)

        separate = self.node("ShaderNodeSeparateXYZ", 2)
        self.link(self.p, separate.inputs[0])
        self.x = separate.outputs[0]
        self.y = separate.outputs[1]
        self.z = separate.outputs[2]

    def node(self, kind, column=5):
        n = self.nodes.new(kind)
        row = self.rows.get(column, 0)
        n.location = (-4500 + 255 * column, 1100 - 255 * row)
        self.rows[column] = row + 1
        return n

    def link(self, source, socket):
        if isinstance(source, (float, int, tuple, list)):
            socket.default_value = source
        else:
            self.links.new(source, socket)

    def op(self, operation, a, b=None, c=7):
        n = self.node("ShaderNodeMath", c)
        n.operation = operation
        self.link(a, n.inputs[0])
        if b is not None:
            self.link(b, n.inputs[1])
        return n.outputs[0]

    def add(self, a, b, c=7):
        return self.op("ADD", a, b, c)

    def sub(self, a, b, c=7):
        return self.op("SUBTRACT", a, b, c)

    def mul(self, a, b, c=7):
        return self.op("MULTIPLY", a, b, c)

    def div(self, a, b, c=7):
        return self.op("DIVIDE", a, b, c)

    def maximum(self, a, b, c=7):
        return self.op("MAXIMUM", a, b, c)

    def minimum(self, a, b, c=7):
        return self.op("MINIMUM", a, b, c)

    def absolute(self, a, c=5):
        return self.op("ABSOLUTE", a, None, c)

    def inverse(self, a, c=7):
        return self.sub(1.0, a, c)

    def hypot(self, x, y, c=7):
        return self.op(
            "SQRT",
            self.add(self.mul(x, x, c), self.mul(y, y, c), c),
            None, c + 1
        )

    def ramp(self, source, low, high, c=8):
        n = self.node("ShaderNodeMapRange", c)
        n.clamp = True
        n.interpolation_type = "SMOOTHSTEP"
        self.link(source, n.inputs["Value"])
        n.inputs["From Min"].default_value = low
        n.inputs["From Max"].default_value = high
        n.inputs["To Min"].default_value = 0.0
        n.inputs["To Max"].default_value = 1.0
        return n.outputs[0]

    def near(self, source, center, inner, outer, c=7):
        d = self.absolute(self.sub(source, center, c), c + 1)
        return self.inverse(self.ramp(d, inner, outer, c + 2), c + 3)

    def scale(self, vector, factor, c=3):
        n = self.node("ShaderNodeVectorMath", c)
        n.operation = "SCALE"
        self.link(vector, n.inputs[0])
        self.link(factor, n.inputs["Scale"])
        return n.outputs[0]

    def stretch(self, vector, factors, c=3):
        n = self.node("ShaderNodeVectorMath", c)
        n.operation = "MULTIPLY"
        self.link(vector, n.inputs[0])
        self.link(factors, n.inputs[1])
        return n.outputs[0]

    def offset(self, vector, amount, c=3):
        n = self.node("ShaderNodeVectorMath", c)
        n.operation = "ADD"
        self.link(vector, n.inputs[0])
        self.link(amount, n.inputs[1])
        return n.outputs[0]

    def combine(self, x, y, z, c=5):
        n = self.node("ShaderNodeCombineXYZ", c)
        self.link(x, n.inputs[0])
        self.link(y, n.inputs[1])
        self.link(z, n.inputs[2])
        return n.outputs[0]

    def noise(self, vector, scale=1.0, detail=3.0,
              rough=0.55, distortion=0.0, c=4):
        n = self.node("ShaderNodeTexNoise", c)
        n.noise_dimensions = "3D"
        self.link(vector, n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    def cells(self, vector, scale, c=5, dimensions="3D"):
        n = self.node("ShaderNodeTexVoronoi", c)
        n.voronoi_dimensions = dimensions
        n.feature = "F1"
        n.distance = "EUCLIDEAN"
        self.link(vector, n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Randomness"].default_value = 1.0
        return n

    def channels(self, color, c=6):
        n = self.node("ShaderNodeSeparateColor", c)
        n.mode = "RGB"
        self.link(color, n.inputs[0])
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def mix(self, factor, a, b, c=12):
        n = self.node("ShaderNodeMix", c)
        n.data_type = "RGBA"
        n.clamp_factor = True
        self.link(factor, n.inputs[0])
        self.link(a, n.inputs[6])
        self.link(b, n.inputs[7])
        return n.outputs[2]

    def lerp(self, factor, a, b, c=13):
        return self.add(
            a,
            self.mul(factor, self.sub(b, a, c), c),
            c
        )

    def finish(self, color, metallic, roughness, height, strength):
        bump = self.node("ShaderNodeBump", 23)
        bump.inputs["Strength"].default_value = strength
        bump.inputs["Distance"].default_value = 0.001
        self.link(height, bump.inputs["Height"])

        self.link(color, self.bsdf.inputs["Base Color"])
        self.link(metallic, self.bsdf.inputs["Metallic"])
        self.link(roughness, self.bsdf.inputs["Roughness"])
        self.links.new(
            bump.outputs["Normal"],
            self.bsdf.inputs["Normal"]
        )

        materials.append(self.material)
        return len(materials) - 1


def make_material(name, kind, dark, light, metallic,
                  roughness, grain_direction, seed):
    s = Surface(name)

    q = s.offset(
        s.p,
        (seed * 17.317, seed * 11.741, seed * 29.873),
        2
    )

    steel = kind in {
        "post", "deck", "fabrication", "machined",
        "weld", "conduit"
    }
    polymer = kind in {"red", "teal"}
    rubber = kind in {"rubber", "socket"}

    broad = s.noise(q, 0.016, 2.5, 0.51, 0.12, 3)
    medium = s.noise(q, 0.135, 3.0, 0.57, 0.10, 4)
    fine = s.noise(q, 1.65, 2.0, 0.52, 0.0, 4)

    grain_vector = s.stretch(q, grain_direction, 3)
    grain = s.noise(grain_vector, 1.0, 2.3, 0.54, 0.045, 4)

    if steel:
        # Long, coherent sanding bands carry most of the steel variation.
        if kind in {"post", "conduit"}:
            band_vector = s.stretch(q, (0.29, 0.29, 0.0035), 3)
        else:
            band_vector = s.stretch(q, (0.006, 0.31, 0.29), 3)

        bands = s.noise(band_vector, 1.0, 2.1, 0.51, 0.03, 4)
        tone = s.add(
            s.mul(bands, 0.59, 5),
            s.add(
                s.mul(grain, 0.27, 5),
                s.mul(broad, 0.14, 5),
                6
            ),
            7
        )
        tone = s.ramp(tone, 0.24, 0.76, 8)
        color = s.mix(tone, dark, light, 9)

        rough = s.add(
            roughness,
            s.add(
                s.mul(s.sub(grain, 0.5, 5), 0.115, 6),
                s.mul(s.sub(bands, 0.5, 5), 0.105, 6),
                7
            ),
            8
        )

        height = s.add(
            s.mul(grain, 0.008, 6),
            s.mul(fine, 0.0025, 6),
            7
        )
    else:
        tone = s.add(
            s.mul(broad, 0.68, 5),
            s.mul(medium, 0.32, 5),
            6
        )
        color = s.mix(tone, dark, light, 8)
        rough = s.add(
            roughness,
            s.mul(s.sub(medium, 0.5, 5), 0.092, 6),
            7
        )

        amplitude = 0.012 if kind == "yellow" else 0.005
        height = s.add(
            s.mul(fine, amplitude, 6),
            s.mul(grain, 0.003, 6),
            7
        )

    metal = metallic

    # Subtle broad dents and shallow pressed-in damage.
    if kind in {"post", "deck", "fabrication", "yellow", "teal"}:
        dent_vector = s.stretch(q, (0.061, 0.061, 0.042), 3)
        dent_noise = s.noise(
            dent_vector, 1.0, 1.4, 0.42, 0.08, 4
        )
        dents = s.ramp(dent_noise, 0.723, 0.864, 6)
        depth = 0.33 if steel else 0.085

        height = s.sub(
            height, s.mul(dents, depth, 7), 8
        )
        rough = s.add(
            rough, s.mul(dents, 0.037, 8), 9
        )

    # Occasional elongated handling scratches.
    if not rubber:
        if kind in {"post", "conduit"}:
            scratch_vector = s.stretch(q, (2.15, 2.15, 0.022), 3)
        else:
            scratch_vector = s.stretch(q, (0.025, 2.05, 2.2), 3)

        scratch_noise = s.noise(
            scratch_vector, 1.0, 1.9, 0.47, 0.065, 4
        )
        scratches = s.ramp(scratch_noise, 0.734, 0.789, 6)
        scratch_gate = s.ramp(medium, 0.475, 0.635, 6)
        scratches = s.mul(scratches, scratch_gate, 7)

        if steel:
            scratch_color = rgb(0.64, 0.675, 0.682)
            scratch_amount = 0.25
        elif kind == "red":
            scratch_color = rgb(0.735, 0.115, 0.068)
            scratch_amount = 0.48
        elif kind == "teal":
            scratch_color = rgb(0.135, 0.355, 0.315)
            scratch_amount = 0.59
        else:
            scratch_color = rgb(0.96, 0.653, 0.139)
            scratch_amount = 0.37

        color = s.mix(
            s.mul(scratches, scratch_amount, 8),
            color, scratch_color, 10
        )
        rough = s.add(
            rough, s.mul(scratches, 0.086, 9), 10
        )
        height = s.sub(
            height, s.mul(scratches, 0.018, 8), 9
        )

    # Abrasive-pad arcs with discontinuous polishing tracks.
    if steel:
        radial = s.cells(q, 0.023, 5).outputs["Distance"]
        radial_coordinate = s.mul(radial, 108.0, 6)
        swirl_noise = s.noise(
            radial_coordinate, 1.0, 1.45, 0.45, 0.0, 7
        )
        swirl = s.ramp(swirl_noise, 0.689, 0.765, 8)
        swirl_gate = s.ramp(
            s.noise(q, 0.078, 2.0, 0.58, 0.08, 5),
            0.51, 0.675, 7
        )
        swirl = s.mul(swirl, swirl_gate, 9)

        amount = 0.32 if kind == "weld" else 0.13
        color = s.mix(
            s.mul(swirl, amount, 10),
            color, rgb(0.63, 0.653, 0.66), 11
        )
        height = s.sub(
            height, s.mul(swirl, 0.011, 10), 11
        )
        rough = s.add(
            rough, s.mul(swirl, 0.075, 10), 11
        )

    # Ground welds with restrained heat tint.
    if kind == "weld":
        tint = s.ramp(broad, 0.48, 0.72, 8)
        color = s.mix(
            s.mul(tint, 0.27, 9),
            color, rgb(0.354, 0.298, 0.224), 12
        )
        height = s.add(
            height, s.mul(medium, 0.055, 10), 12
        )

    # Vertical washdown marks on stainless tubing.
    if kind in {"post", "conduit"}:
        streak_vector = s.stretch(q, (0.195, 0.195, 0.009), 3)
        streaks = s.noise(
            streak_vector, 1.0, 2.5, 0.58, 0.14, 4
        )
        streaks = s.ramp(streaks, 0.62, 0.775, 6)

        bottom_zone = s.inverse(s.ramp(s.z, 22.0, 250.0, 5), 6)
        top_zone = s.ramp(s.z, 745.0, 918.0, 5)
        end_zone = s.maximum(bottom_zone, top_zone, 7)
        streaks = s.mul(
            streaks,
            s.add(0.26, s.mul(end_zone, 0.74, 8), 9),
            10
        )

        color = s.mix(
            s.mul(streaks, 0.22, 11),
            color, rgb(0.23, 0.265, 0.26), 12
        )
        rough = s.add(
            rough, s.mul(streaks, 0.077, 11), 12
        )

    # Localized contact wear on the yellow casting.
    if kind == "yellow":
        ax = s.absolute(s.x, 3)
        z_local = s.sub(s.z, 1014.5, 3)
        az = s.absolute(z_local, 4)
        depth = s.mul(s.y, -1.0, 4)

        edge_x = s.ramp(ax, 64.5, 68.8, 5)
        edge_z = s.ramp(az, 80.6, 85.2, 5)
        edge_y = s.maximum(
            s.ramp(depth, 38.0, 42.9, 5),
            s.ramp(s.y, 48.5, 54.6, 5),
            6
        )

        edge = s.maximum(
            s.minimum(s.maximum(edge_x, edge_z, 6), edge_y, 7),
            s.minimum(edge_x, edge_z, 7),
            8
        )

        seam = s.near(depth, 28.5, 1.25, 4.25, 5)
        edge = s.maximum(edge, s.mul(seam, 0.77, 8), 9)

        radius = s.hypot(s.x, z_local, 5)
        boss_edge = s.mul(
            s.near(radius, 52.5, 0.45, 2.3, 7),
            s.ramp(depth, 42.8, 44.8, 8),
            10
        )
        edge = s.maximum(edge, boss_edge, 11)

        screw_distance = s.hypot(
            s.sub(ax, 53.0, 5),
            s.sub(az, 69.5, 5),
            6
        )
        screw_wear = s.mul(
            s.near(screw_distance, 6.3, 0.6, 3.8, 8),
            s.ramp(depth, 41.0, 42.9, 8),
            11
        )

        chipped_noise = s.noise(q, 0.63, 3.3, 0.62, 0.18, 5)
        chip_pattern = s.add(
            s.mul(chipped_noise, 0.77, 7),
            s.mul(medium, 0.23, 7),
            8
        )
        wear_mask = s.maximum(
            edge, s.mul(screw_wear, 0.79, 11), 12
        )
        chipped = s.mul(
            wear_mask,
            s.ramp(chip_pattern, 0.596, 0.709, 10),
            13
        )

        primer = s.ramp(chipped, 0.16, 0.40, 14)
        exposed = s.ramp(chipped, 0.38, 0.69, 14)

        color = s.mix(
            s.mul(primer, 0.75, 14),
            color, rgb(0.245, 0.165, 0.054), 15
        )
        color = s.mix(
            exposed, color, rgb(0.345, 0.375, 0.373), 16
        )
        metal = s.lerp(exposed, metal, 0.78, 16)
        height = s.sub(
            height, s.mul(primer, 0.052, 14), 15
        )
        rough = s.add(
            rough, s.mul(primer, 0.10, 14), 15
        )

        # Grime retained along the joint and underneath the actuator.
        pivot_stain = s.mul(
            s.near(radius, 30.8, 0.4, 6.0, 8),
            s.ramp(depth, 43.5, 45.8, 8),
            11
        )
        crevice = s.maximum(
            s.maximum(seam, pivot_stain, 12),
            screw_wear, 13
        )
        grime = s.mul(
            crevice,
            s.add(0.25, s.mul(medium, 0.65, 10), 11),
            14
        )
        color = s.mix(
            s.mul(grime, 0.33, 15),
            color, rgb(0.145, 0.088, 0.017), 17
        )
        rough = s.add(
            rough, s.mul(grime, 0.096, 15), 16
        )

    # Handling polish and fine bleached abrasions on moulded plastics.
    if polymer:
        worn = s.ramp(
            s.noise(q, 0.082, 2.6, 0.59, 0.15, 5),
            0.58, 0.75, 7
        )

        if kind == "red":
            front = s.ramp(s.mul(s.y, -1.0, 4), 94.0, 104.0, 6)
            polished = s.mul(
                front, s.add(0.48, s.mul(broad, 0.48, 7), 8), 9
            )
            rough = s.sub(
                rough, s.mul(polished, 0.058, 10), 11
            )
            color = s.mix(
                s.mul(polished, 0.085, 10),
                color, rgb(0.82, 0.04, 0.015), 12
            )
            stain_color = rgb(0.19, 0.009, 0.004)
            stain_amount = 0.21
        else:
            stain_color = rgb(0.009, 0.045, 0.041)
            stain_amount = 0.41

        color = s.mix(
            s.mul(worn, stain_amount, 10),
            color, stain_color, 13
        )
        rough = s.add(
            rough, s.mul(worn, 0.092, 10), 13
        )

    # Deck contact grime and trapped fish-scale fragments.
    if kind == "deck":
        ax = s.absolute(s.x, 3)
        ay = s.absolute(s.y, 3)
        post_y = s.absolute(s.sub(s.y, 8.0, 4), 5)

        post_distance = s.maximum(
            s.sub(ax, 34.5, 5),
            s.sub(post_y, 34.5, 5),
            6
        )
        post_zone = s.near(post_distance, 0.0, 1.5, 13.0, 6)

        bolt_distance = s.hypot(
            s.sub(ax, 67.0, 4),
            s.sub(ay, 79.0, 4),
            5
        )
        bolt_zone = s.near(bolt_distance, 14.0, 1.0, 8.5, 7)

        gusset_zone = s.mul(
            s.near(ax, 5.0, 1.4, 8.0, 5),
            s.inverse(s.ramp(post_y, 82.0, 98.0, 6), 7),
            8
        )
        corner_zone = s.maximum(
            s.maximum(post_zone, bolt_zone, 10),
            gusset_zone, 11
        )
        top = s.near(s.z, 15.0, 0.15, 0.75, 5)
        corner_zone = s.mul(corner_zone, top, 12)

        contact = s.mul(
            corner_zone,
            s.add(0.28, s.mul(medium, 0.68, 8), 9),
            13
        )
        color = s.mix(
            s.mul(contact, 0.43, 13),
            color, rgb(0.115, 0.139, 0.128), 14
        )
        rough = s.add(
            rough, s.mul(contact, 0.105, 13), 14
        )

        # Thin oval fragments with individually varied nacre and rims.
        flake_xy = s.combine(
            s.add(s.x, s.mul(s.y, 0.31, 4), 5),
            s.mul(s.y, 1.46, 5),
            0.0, 6
        )
        flakes = s.cells(flake_xy, 0.123, 7, "2D")
        d = flakes.outputs["Distance"]
        red, green, blue = s.channels(flakes.outputs["Color"], 8)

        chosen = s.ramp(red, 0.585, 0.615, 9)
        flake_size = s.add(0.165, s.mul(blue, 0.13, 9), 10)
        normalized = s.div(d, flake_size, 11)

        flake = s.inverse(s.ramp(normalized, 0.80, 1.0, 12), 13)
        flake = s.mul(s.mul(flake, chosen, 13), corner_zone, 14)
        rim = s.mul(
            flake, s.ramp(normalized, 0.62, 0.91, 12), 14
        )

        pearl = s.mix(
            green,
            rgb(0.365, 0.505, 0.487),
            rgb(0.665, 0.609, 0.515), 13
        )
        color = s.mix(flake, color, pearl, 15)
        color = s.mix(
            s.mul(rim, 0.51, 15),
            color, rgb(0.75, 0.76, 0.68), 16
        )
        metal = s.lerp(flake, metal, 0.31, 16)
        rough = s.lerp(flake, rough, 0.285, 16)
        height = s.add(
            height,
            s.add(
                s.mul(flake, 0.052, 15),
                s.mul(rim, 0.023, 15), 16
            ), 17
        )

    # Salt deposits form preferentially at joints and low points.
    if kind != "socket":
        lower = s.inverse(s.ramp(s.z, 16.0, 102.0, 5), 6)
        upper = s.near(s.z, 923.0, 2.5, 18.0, 5)
        accumulation = s.maximum(lower, upper, 9)

        if kind == "yellow":
            joint = s.near(s.y, -28.5, 0.9, 6.8, 5)
            accumulation = s.maximum(accumulation, joint, 10)
        elif kind == "deck":
            accumulation = s.add(
                0.08, s.mul(corner_zone, 0.92, 12), 13
            )
        elif kind == "red":
            accumulation = s.mul(accumulation, 0.15, 10)

        crystal_field = s.add(
            s.mul(medium, 0.63, 7),
            s.mul(fine, 0.37, 7),
            8
        )
        crystals = s.ramp(crystal_field, 0.628, 0.738, 10)
        deposit = s.mul(
            crystals,
            s.add(0.055, s.mul(accumulation, 0.945, 13), 14),
            15
        )

        color = s.mix(
            s.mul(deposit, 0.42, 16),
            color, rgb(0.68, 0.679, 0.592), 18
        )
        metal = s.lerp(
            s.mul(deposit, 0.64, 16), metal, 0.035, 18
        )
        rough = s.lerp(deposit, rough, 0.63, 18)
        height = s.add(
            height, s.mul(deposit, 0.026, 16), 18
        )

    # Sparse convex water beads with softened menisci.
    if kind not in {"socket", "rubber"}:
        drop_vector = s.stretch(q, (1.0, 1.0, 0.84), 3)
        drops = s.cells(drop_vector, 0.171, 5)
        distance = drops.outputs["Distance"]
        red, green, blue = s.channels(drops.outputs["Color"], 6)

        gate_threshold = 0.76 if kind == "deck" else 0.69
        selected = s.ramp(
            red, gate_threshold, gate_threshold + 0.062, 7
        )
        radius = s.add(0.052, s.mul(green, 0.126, 7), 8)
        normalized = s.div(distance, radius, 9)

        footprint = s.inverse(
            s.ramp(normalized, 0.76, 1.03, 10), 11
        )
        footprint = s.mul(footprint, selected, 12)

        profile = s.maximum(
            0.0,
            s.sub(1.0, s.mul(normalized, normalized, 10), 11),
            12
        )
        profile = s.mul(profile, profile, 13)
        profile = s.mul(profile, selected, 14)

        bead_height = s.mul(
            profile, s.add(0.043, s.mul(blue, 0.064, 13), 14), 15
        )
        height = s.add(height, bead_height, 20)

        wet_roughness = 0.205 if kind == "deck" else 0.145
        rough = s.lerp(footprint, rough, wet_roughness, 20)
        metal = s.lerp(
            s.mul(footprint, 0.58, 16),
            metal, 0.02, 20
        )
        color = s.mix(
            s.mul(footprint, 0.075, 16),
            color, rgb(0.052, 0.079, 0.074), 20
        )

    rough = s.maximum(rough, 0.125, 21)
    rough = s.minimum(rough, 0.84, 22)

    return s.finish(
        color, metal, rough, height,
        0.60 if steel else 0.56
    )


POST = make_material(
    "StopPost | Brushed 316L upright",
    "post",
    rgb(0.385, 0.423, 0.435),
    rgb(0.535, 0.576, 0.588),
    0.955, 0.335,
    (1.85, 1.85, 0.018), 1
)

DECK = make_material(
    "StopPost | Abraded stainless foot",
    "deck",
    rgb(0.305, 0.339, 0.345),
    rgb(0.443, 0.477, 0.482),
    0.895, 0.465,
    (0.024, 1.85, 1.95), 2
)

STEEL = make_material(
    "StopPost | Satin stainless fabrication",
    "fabrication",
    rgb(0.36, 0.395, 0.407),
    rgb(0.515, 0.55, 0.558),
    0.945, 0.355,
    (0.035, 1.75, 1.9), 3
)

TURNED = make_material(
    "StopPost | Machined stainless hardware",
    "machined",
    rgb(0.415, 0.453, 0.462),
    rgb(0.595, 0.624, 0.63),
    0.965, 0.285,
    (1.35, 1.35, 0.185), 4
)

WELD = make_material(
    "StopPost | Ground stainless fillets",
    "weld",
    rgb(0.295, 0.322, 0.328),
    rgb(0.455, 0.479, 0.481),
    0.925, 0.415,
    (0.38, 1.4, 1.65), 5
)

CONDUIT = make_material(
    "StopPost | Drawn stainless conduit",
    "conduit",
    rgb(0.355, 0.402, 0.415),
    rgb(0.535, 0.579, 0.588),
    0.955, 0.305,
    (2.15, 2.15, 0.024), 6
)

YELLOW = make_material(
    "StopPost | Safety yellow powder coat",
    "yellow",
    rgb(0.825, 0.404, 0.008),
    rgb(0.985, 0.569, 0.019),
    0.012, 0.325,
    (1.42, 1.42, 1.42), 7
)

RED = make_material(
    "StopPost | Red moulded actuator",
    "red",
    rgb(0.495, 0.0065, 0.0035),
    rgb(0.756, 0.022, 0.009),
    0.0, 0.295,
    (1.4, 1.4, 1.4), 8
)

TEAL = make_material(
    "StopPost | Blue-green washdown polyamide",
    "teal",
    rgb(0.0075, 0.091, 0.092),
    rgb(0.026, 0.215, 0.196),
    0.0, 0.38,
    (1.4, 1.4, 1.4), 9
)

RUBBER = make_material(
    "StopPost | Graphite EPDM seals",
    "rubber",
    rgb(0.007, 0.009, 0.010),
    rgb(0.025, 0.032, 0.033),
    0.0, 0.555,
    (1.8, 1.8, 1.8), 10
)

SOCKET = make_material(
    "StopPost | Recessed hardware",
    "socket",
    rgb(0.015, 0.019, 0.020),
    rgb(0.061, 0.073, 0.076),
    0.71, 0.485,
    (1.55, 1.55, 1.55), 11
)


# ---------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------

def vertex(position):
    index = len(vertices)
    vertices.append(tuple(position))
    return index


def polygon(indices, material, smooth=False):
    faces.append(tuple(indices))
    face_materials.append(material)
    face_smoothing.append(smooth)


def circle(radius, count, phase=0.0):
    return [
        (
            radius * math.cos(phase + TAU * i / count),
            radius * math.sin(phase + TAU * i / count)
        )
        for i in range(count)
    ]


def rounded_rectangle(width, height, radius, segments):
    hx = width * 0.5
    hy = height * 0.5
    radius = min(radius, hx, hy)

    centers = (
        (hx - radius, hy - radius),
        (-hx + radius, hy - radius),
        (-hx + radius, -hy + radius),
        (hx - radius, -hy + radius)
    )

    result = []
    for corner, (cx, cy) in enumerate(centers):
        for i in range(segments + 1):
            a = (corner + i / segments) * PI * 0.5
            result.append((
                cx + radius * math.cos(a),
                cy + radius * math.sin(a)
            ))
    return result


def hex_outline(radius, phase, circular=False):
    result = []
    for i in range(12):
        a = phase + i * PI / 6.0
        r = radius
        if i % 2 and not circular:
            r *= math.cos(PI / 6.0)
        result.append((r * math.cos(a), r * math.sin(a)))
    return result


def vertical(x=0.0, y=0.0, z=0.0):
    return lambda u, v, w: (x + u, y + v, z + w)


def downward(x, y, z):
    return lambda u, v, w: (x + u, y - v, z - w)


def front(x=0.0, y=0.0, z=0.0):
    return lambda u, v, w: (x + u, y - w, z + v)


def rear(x=0.0, y=0.0, z=0.0):
    return lambda u, v, w: (x - u, y + w, z + v)


def right(x=0.0, y=0.0, z=0.0):
    return lambda u, v, w: (x + w, y + u, z + v)


def loft(frame, sections, material, smooth=True,
         band_materials=None, flat_bands=None,
         start_material=None, end_material=None):
    rings = []

    for w, outline in sections:
        ring = [vertex(frame(u, v, w)) for u, v in outline]
        rings.append(ring)

    polygon(
        reversed(rings[0]),
        material if start_material is None else start_material,
        False
    )

    for band in range(len(rings) - 1):
        a = rings[band]
        b = rings[band + 1]
        na = len(a)
        nb = len(b)

        mat = (
            band_materials.get(band, material)
            if band_materials else material
        )
        shading = smooth and (
            flat_bands is None or band not in flat_bands
        )

        if na == nb:
            for i in range(na):
                j = (i + 1) % na
                polygon((a[i], a[j], b[j], b[i]), mat, shading)

        elif na == nb * 2:
            for i in range(nb):
                j = (i + 1) % nb
                a0 = a[2 * i]
                a1 = a[2 * i + 1]
                a2 = a[(2 * i + 2) % na]

                polygon((a0, a1, b[i]), mat, shading)
                polygon((a1, b[j], b[i]), mat, shading)
                polygon((a1, a2, b[j]), mat, shading)
        else:
            raise ValueError("Incompatible profile rings")

    polygon(
        rings[-1],
        material if end_material is None else end_material,
        False
    )


def turned(frame, profile, count, material,
           phase=0.0, smooth=True,
           band_materials=None, flat_bands=None):
    loft(
        frame,
        [(w, circle(radius, count, phase)) for w, radius in profile],
        material,
        smooth=smooth,
        band_materials=band_materials,
        flat_bands=flat_bands
    )


def rounded_box(frame, profile, segments, material):
    loft(
        frame,
        [
            (w, rounded_rectangle(width, height, radius, segments))
            for w, width, height, radius in profile
        ],
        material,
        smooth=True
    )


def hex_fitting(frame, start, end, radius, material, phase):
    bevel = min(1.2, (end - start) * 0.23)

    loft(
        frame,
        [
            (start, hex_outline(radius * 0.85, phase, True)),
            (start + bevel, hex_outline(radius, phase)),
            (end - bevel, hex_outline(radius, phase)),
            (end, hex_outline(radius * 0.85, phase, True))
        ],
        material,
        smooth=False
    )


def socket_head(frame, start, radius, height, phase):
    top = start + height
    recess = radius * 0.47

    loft(
        frame,
        [
            (start, circle(radius * 0.985, 12, phase)),
            (top - 0.62, circle(radius, 12, phase)),
            (top, circle(radius * 0.855, 12, phase)),
            (top, circle(recess, 6, phase)),
            (top - height * 0.54, circle(recess, 6, phase))
        ],
        TURNED,
        smooth=True,
        flat_bands={2, 3},
        band_materials={3: SOCKET},
        end_material=SOCKET
    )


# ---------------------------------------------------------------------------
# Deck foot
# ---------------------------------------------------------------------------

rounded_box(
    vertical(),
    [
        (0.0, 175.0, 205.0, 10.0),
        (3.25, 175.0, 205.0, 10.0)
    ],
    2, RUBBER
)

rounded_box(
    vertical(),
    [
        (3.0, 177.2, 207.2, 11.6),
        (4.4, 180.0, 210.0, 13.0),
        (13.5, 180.0, 210.0, 13.0),
        (15.0, 177.0, 207.0, 11.5)
    ],
    4, DECK
)

# Rolled square stainless upright.
rounded_box(
    vertical(0.0, 8.0),
    [
        (14.6, 58.0, 58.0, 4.6),
        (918.45, 58.0, 58.0, 4.6)
    ],
    3, POST
)

# Continuous ground weld at both ends of the upright.
rounded_box(
    vertical(0.0, 8.0),
    [
        (14.75, 70.4, 70.4, 10.2),
        (15.85, 68.0, 68.0, 9.0),
        (18.65, 61.4, 61.4, 6.0),
        (21.4, 57.8, 57.8, 4.5)
    ],
    3, WELD
)

rounded_box(
    vertical(0.0, 8.0),
    [
        (911.6, 57.8, 57.8, 4.5),
        (914.5, 61.0, 61.0, 5.8),
        (917.1, 67.0, 67.0, 8.5),
        (918.3, 69.4, 69.4, 9.7)
    ],
    3, WELD
)

# Front and rear reinforcing webs.
for side in (-1.0, 1.0):
    wall_y = 8.0 + side * 29.0

    def gusset_frame(u, v, w, side=side, wall_y=wall_y):
        return (side * w, wall_y + side * u, 15.0 + v)

    full_profile = [
        (-0.35, -0.30),
        (55.5, -0.30),
        (55.5, 5.0),
        (6.3, 82.0),
        (-0.35, 82.0)
    ]

    bevel_profile = [
        (0.60, 0.65),
        (54.55, 0.65),
        (54.55, 4.72),
        (5.78, 81.05),
        (0.60, 81.05)
    ]

    loft(
        gusset_frame,
        [
            (-3.6, bevel_profile),
            (-2.65, full_profile),
            (2.65, full_profile),
            (3.6, bevel_profile)
        ],
        STEEL,
        smooth=False
    )

    rounded_box(
        vertical(0.0, wall_y + side * 27.0),
        [
            (14.8, 15.0, 59.0, 3.0),
            (16.0, 12.8, 57.4, 2.8),
            (19.0, 7.0, 54.8, 1.8)
        ],
        1, WELD
    )

    weld_frame = (
        front(0.0, wall_y, 55.4)
        if side < 0.0
        else rear(0.0, wall_y, 55.4)
    )

    rounded_box(
        weld_frame,
        [
            (-0.2, 14.5, 84.0, 3.0),
            (1.2, 12.4, 82.5, 2.8),
            (4.15, 7.0, 79.5, 1.6)
        ],
        1, WELD
    )

# Four deck anchors with stainless washers, nuts and stud ends.
for x in (-67.0, 67.0):
    for y in (-79.0, 79.0):
        fitting = vertical(x, y)
        phase = random.uniform(0.0, PI / 3.0)

        turned(
            fitting,
            [
                (14.82, 14.1),
                (17.15, 14.1),
                (17.65, 13.55)
            ],
            12, STEEL, PI / 12.0
        )

        hex_fitting(
            fitting, 17.48, 27.75, 11.15, TURNED, phase
        )

        turned(
            fitting,
            [
                (27.52, 5.95),
                (30.85, 5.95),
                (31.65, 5.15)
            ],
            10, TURNED, phase,
            band_materials={0: STEEL}
        )


# ---------------------------------------------------------------------------
# Enclosure support and sealed conduit
# ---------------------------------------------------------------------------

rounded_box(
    vertical(0.0, 11.0),
    [
        (918.0, 129.8, 75.8, 6.4),
        (919.1, 132.0, 78.0, 7.5),
        (924.9, 132.0, 78.0, 7.5),
        (926.0, 129.8, 75.8, 6.4)
    ],
    2, STEEL
)

rounded_box(
    vertical(0.0, 11.0),
    [
        (925.75, 116.0, 64.0, 6.0),
        (929.35, 116.0, 64.0, 6.0)
    ],
    2, RUBBER
)

# The conduit runs forward of the upright centreline.
conduit_x = 49.8
conduit_y = -10.5

turned(
    vertical(conduit_x, conduit_y),
    [
        (15.0, 8.5),
        (918.0, 8.5)
    ],
    14, CONDUIT, PI / 14.0
)

# Matched compression glands at the plate and head.
for fitting in (
    vertical(conduit_x, conduit_y, 15.0),
    downward(conduit_x, conduit_y, 918.0)
):
    turned(
        fitting,
        [
            (-0.18, 13.8),
            (1.65, 13.8),
            (2.3, 13.0)
        ],
        12, RUBBER
    )

    hex_fitting(
        fitting, 2.05, 12.3, 14.0,
        TURNED, random.uniform(0.0, PI / 3.0)
    )

    turned(
        fitting,
        [
            (12.05, 11.5),
            (13.15, 12.9),
            (21.2, 12.9),
            (24.25, 11.25),
            (25.1, 10.2)
        ],
        12, TEAL, PI / 12.0
    )

    turned(
        fitting,
        [
            (24.85, 9.65),
            (27.4, 9.0)
        ],
        12, RUBBER
    )

# Two mechanically supported split conduit saddles.
for elevation in (294.0, 686.0):
    # Stainless mounting lug buried into the side of the post.
    rounded_box(
        right(0.0, -8.5, elevation),
        [
            (28.45, 26.0, 32.0, 3.5),
            (31.65, 26.0, 32.0, 3.5)
        ],
        1, STEEL
    )

    # Front and rear mouldings close around the conduit.
    rounded_box(
        front(45.45, conduit_y, elevation),
        [
            (0.18, 30.0, 24.0, 4.0),
            (13.65, 30.0, 24.0, 4.0),
            (15.0, 27.3, 21.3, 2.85)
        ],
        1, TEAL
    )

    rounded_box(
        rear(45.45, conduit_y, elevation),
        [
            (0.18, 30.0, 24.0, 4.0),
            (13.65, 30.0, 24.0, 4.0),
            (15.0, 27.3, 21.3, 2.85)
        ],
        1, TEAL
    )

    # Stainless through-fastener and retained rear end.
    socket_head(
        front(36.45, conduit_y, elevation),
        14.62, 4.55, 4.45,
        random.uniform(0.0, PI / 3.0)
    )

    turned(
        rear(36.45, conduit_y, elevation),
        [
            (14.7, 4.6),
            (17.15, 4.6),
            (17.85, 3.85)
        ],
        10, TURNED, PI / 10.0
    )


# ---------------------------------------------------------------------------
# Cast enclosure
# ---------------------------------------------------------------------------

head_z = 1014.5
head = front(0.0, 0.0, head_z)

rounded_box(
    head,
    [
        (-55.0, 125.0, 158.0, 10.0),
        (-53.0, 131.0, 164.0, 12.0),
        (-49.2, 135.0, 168.0, 13.5),
        (24.5, 138.0, 171.0, 15.0),
        (27.0, 136.0, 169.0, 14.0)
    ],
    4, YELLOW
)

# Continuous dark gasket visible in the cover joint.
rounded_box(
    head,
    [
        (26.78, 133.6, 166.6, 13.3),
        (30.28, 133.6, 166.6, 13.3)
    ],
    4, RUBBER
)

rounded_box(
    head,
    [
        (30.0, 135.8, 168.8, 13.9),
        (31.2, 138.0, 171.0, 15.0),
        (40.1, 138.0, 171.0, 15.0),
        (43.0, 132.2, 165.2, 12.1)
    ],
    4, YELLOW
)

# Captive stainless socket screws and sealing washers.
for x in (-53.0, 53.0):
    for z_offset in (-69.5, 69.5):
        screw = front(x, 0.0, head_z + z_offset)

        turned(
            screw,
            [
                (42.72, 6.3),
                (43.72, 6.3)
            ],
            12, RUBBER
        )

        socket_head(
            screw, 43.48, 5.35, 3.85,
            random.uniform(0.0, PI / 3.0)
        )


# ---------------------------------------------------------------------------
# Mushroom actuator
# ---------------------------------------------------------------------------

# Raised mounting boss with rounded shoulder.
turned(
    head,
    [
        (42.75, 54.0),
        (43.85, 54.0),
        (45.35, 52.7),
        (46.0, 50.7)
    ],
    32, YELLOW, PI / 32.0
)

turned(
    head,
    [
        (45.78, 30.8),
        (47.8, 30.8),
        (49.05, 29.5)
    ],
    24, RUBBER
)

# Machined actuator collar.
turned(
    head,
    [
        (48.8, 28.7),
        (50.15, 29.1),
        (54.9, 27.7),
        (56.65, 24.6)
    ],
    32, TURNED, PI / 32.0
)

# Flexible shaft bellows.
turned(
    head,
    [
        (56.4, 22.45),
        (58.3, 22.45),
        (60.5, 19.25),
        (62.8, 21.35),
        (65.1, 21.15),
        (67.1, 18.0),
        (69.4, 19.55),
        (72.0, 18.55),
        (76.4, 16.85)
    ],
    24, RUBBER
)

# Broad mushroom skirt and subtly convex strike surface.
turned(
    head,
    [
        (74.0, 18.6),
        (75.15, 27.8),
        (76.65, 32.8),
        (79.0, 35.3),
        (82.4, 36.25),
        (93.1, 36.1),
        (97.0, 34.95),
        (100.3, 32.5),
        (102.45, 28.9),
        (103.75, 23.2),
        (104.65, 15.3),
        (105.0, 7.0)
    ],
    40, RED, PI / 40.0
)


# ---------------------------------------------------------------------------
# Assemble and validate the single finished mesh
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new("StopPost")
mesh.from_pydata(vertices, [], faces)

for mat in materials:
    mesh.materials.append(mat)

for i, poly in enumerate(mesh.polygons):
    poly.material_index = face_materials[i]
    poly.use_smooth = face_smoothing[i]

mesh.update()

bm = bmesh.new()
bm.from_mesh(mesh)
bm.normal_update()

# Process each assembled solid independently.
remaining = set(bm.faces)

while remaining:
    first = remaining.pop()
    component = [first]
    pending = [first]

    while pending:
        current = pending.pop()
        for edge in current.edges:
            for neighbor in edge.link_faces:
                if neighbor in remaining:
                    remaining.remove(neighbor)
                    component.append(neighbor)
                    pending.append(neighbor)

    bmesh.ops.recalc_face_normals(bm, faces=component)
    bm.normal_update()

    reference = component[0].verts[0].co.copy()
    signed_volume = 0.0

    for face in component:
        coordinates = [v.co - reference for v in face.verts]
        a = coordinates[0]

        for j in range(1, len(coordinates) - 1):
            signed_volume += a.dot(
                coordinates[j].cross(coordinates[j + 1])
            )

    if signed_volume < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)

    if abs(signed_volume) < 1.0e-6:
        raise RuntimeError("Degenerate closed component detected")

bm.normal_update()

# Sharp machining transitions and smooth rolled silhouettes.
for edge in bm.edges:
    if not edge.is_manifold:
        raise RuntimeError("Open or non-manifold edge detected")

    a, b = edge.link_faces

    if not a.smooth or not b.smooth:
        edge.smooth = False
        continue

    if a.material_index != b.material_index:
        edge.smooth = False
        continue

    angle = edge.calc_face_angle(0.0)
    delta = edge.verts[1].co - edge.verts[0].co

    if delta.length > 1.0e-9:
        delta.normalize()

    aligned = max(abs(delta.x), abs(delta.y), abs(delta.z)) > 0.995
    threshold = math.radians(49.0 if aligned else 38.0)
    edge.smooth = angle < threshold

# Apply true-world metric dimensions directly to vertex positions.
for v in bm.verts:
    v.co *= 0.001

bm.normal_update()
bm.to_mesh(mesh)
bm.free()

mesh.update()
mesh.calc_loop_triangles()

triangle_count = len(mesh.loop_triangles)

if triangle_count > 6000:
    raise RuntimeError(
        "StopPost exceeds the triangle budget: " + str(triangle_count)
    )

minimum = Vector((
    min(v.co.x for v in mesh.vertices),
    min(v.co.y for v in mesh.vertices),
    min(v.co.z for v in mesh.vertices)
))

maximum = Vector((
    max(v.co.x for v in mesh.vertices),
    max(v.co.y for v in mesh.vertices),
    max(v.co.z for v in mesh.vertices)
))

expected_minimum = Vector((-0.09, -0.105, 0.0))
expected_maximum = Vector((0.09, 0.105, 1.1))

if (
    (minimum - expected_minimum).length > 0.00001 or
    (maximum - expected_maximum).length > 0.00001
):
    raise RuntimeError("StopPost dimensional validation failed")

stop_post = bpy.data.objects.new("StopPost", mesh)
bpy.context.scene.collection.objects.link(stop_post)

stop_post.location = (0.0, 0.0, 0.0)
stop_post.rotation_euler = (0.0, 0.0, 0.0)
stop_post.scale = (1.0, 1.0, 1.0)
