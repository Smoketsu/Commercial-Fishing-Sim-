import bpy
import bmesh
import mathutils
import math
import random

random.seed(341896)

PI = math.pi
TAU = 2.0 * PI
sin = math.sin
cos = math.cos
Vector = mathutils.Vector

# All dimensions and positions are in the vessel's coordinate system.
WELLS = [
    (-16.91, -17.74, -16.08, 1),
    (-18.83, -19.66, -17.99, -1),
]

MATERIALS = []


# ---------------------------------------------------------------------------
# Object-space, bakeable marine finishes
# ---------------------------------------------------------------------------

class Surface:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.nodes.clear()
        self.columns = {}
        self.out = self.node("ShaderNodeOutputMaterial", 15)
        self.bsdf = self.node("ShaderNodeBsdfPrincipled", 14)
        self.link(self.bsdf.outputs["BSDF"], self.out.inputs["Surface"])
        self.coord = self.node("ShaderNodeTexCoord", -5).outputs["Object"]
        sep = self.node("ShaderNodeSeparateXYZ", -4)
        self.link(self.coord, sep.inputs[0])
        self.x, self.y, self.z = sep.outputs[0], sep.outputs[1], sep.outputs[2]

    def node(self, kind, column=0):
        n = self.nodes.new(kind)
        row = self.columns.get(column, 0)
        n.location = (column * 205, -row * 165)
        self.columns[column] = row + 1
        return n

    def link(self, value, socket):
        if isinstance(value, (int, float, tuple, list)):
            socket.default_value = value
        else:
            self.tree.links.new(value, socket)

    def op(self, operation, a, b=None, clamp=False, col=2):
        n = self.node("ShaderNodeMath", col)
        n.operation = operation
        n.use_clamp = clamp
        self.link(a, n.inputs[0])
        if b is not None:
            self.link(b, n.inputs[1])
        return n.outputs[0]

    def add(self, a, b):
        return self.op("ADD", a, b)

    def sub(self, a, b):
        return self.op("SUBTRACT", a, b)

    def mul(self, a, b):
        return self.op("MULTIPLY", a, b, col=3)

    def absolute(self, a):
        return self.op("ABSOLUTE", a, col=1)

    def minimum(self, a, b):
        return self.op("MINIMUM", a, b, col=3)

    def maximum(self, a, b):
        return self.op("MAXIMUM", a, b, col=3)

    def ramp(self, a, lo, hi):
        n = self.node("ShaderNodeMapRange", 5)
        n.clamp = True
        n.interpolation_type = "SMOOTHSTEP"
        self.link(a, n.inputs["Value"])
        n.inputs["From Min"].default_value = lo
        n.inputs["From Max"].default_value = hi
        n.inputs["To Min"].default_value = 0.0
        n.inputs["To Max"].default_value = 1.0
        return n.outputs["Result"]

    def band(self, a, centre, width, feather):
        d = self.absolute(self.sub(a, centre))
        return self.sub(1.0, self.ramp(d, width, width + feather))

    def scaled(self, scale):
        n = self.node("ShaderNodeVectorMath", -3)
        n.operation = "MULTIPLY"
        self.link(self.coord, n.inputs[0])
        n.inputs[1].default_value = scale
        return n.outputs[0]

    def noise(self, scale, detail, roughness, stretch=None, distortion=0.0):
        n = self.node("ShaderNodeTexNoise", -2)
        n.noise_dimensions = "3D"
        self.link(self.coord if stretch is None else self.scaled(stretch),
                  n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = roughness
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    def mix(self, a, b, fac, col=9):
        n = self.node("ShaderNodeMixRGB", col)
        n.blend_type = "MIX"
        self.link(fac, n.inputs[0])
        self.link(a, n.inputs[1])
        self.link(b, n.inputs[2])
        return n.outputs[0]

    def finish(self, colour, metallic, roughness, height, strength, distance):
        bump = self.node("ShaderNodeBump", 13)
        bump.inputs["Strength"].default_value = strength
        bump.inputs["Distance"].default_value = distance
        self.link(height, bump.inputs["Height"])
        self.link(colour, self.bsdf.inputs["Base Color"])
        self.link(metallic, self.bsdf.inputs["Metallic"])
        self.link(roughness, self.bsdf.inputs["Roughness"])
        self.link(bump.outputs["Normal"], self.bsdf.inputs["Normal"])
        MATERIALS.append(self.mat)
        return len(MATERIALS) - 1


def rgba(rgb, factor=1.0):
    return tuple(min(1.0, max(0.0, v * factor)) for v in rgb) + (1.0,)


def marine_finish(name, rgb, metal, rough, kind):
    s = Surface(name)
    s.mat.diffuse_color = rgba(rgb)

    large = s.noise(2.65, 4.0, 0.62, distortion=0.13)
    grain = s.noise(23.0, 4.0, 0.68)
    chips = s.noise(112.0, 3.0, 0.72)
    grit = s.noise(465.0, 2.0, 0.69)
    runs = s.noise(31.0, 3.5, 0.69, (1.0, 1.0, 0.105), 0.18)

    ax = s.absolute(s.x)
    dx = s.absolute(s.sub(ax, 2.14))
    dy = s.absolute(s.sub(s.absolute(s.add(s.y, 17.87)), 0.96))

    edge = 0.0
    seam = 0.0
    dirt = 0.0
    salt = 0.0
    rust_run = 0.0
    weed = 0.0
    polish = 0.0
    scratch = 0.0
    wet = 0.0

    if kind in ("wall", "end"):
        lateral = dy if kind == "wall" else dx

        if kind == "wall":
            ribs = s.minimum(
                s.absolute(s.sub(lateral, 0.607)),
                s.absolute(s.sub(lateral, 0.285))
            )
            rib_width = 0.034
            frame_d = s.maximum(
                s.sub(dy, 0.445),
                s.sub(s.absolute(s.add(s.z, 2.12)), 0.125)
            )
            frame_weld = s.band(frame_d, 0.002, 0.0018, 0.0038)
            frame_dirt = s.band(frame_d, 0.008, 0.011, 0.035)
            port_drip = s.mul(
                s.maximum(
                    s.band(dy, 0.411, 0.010, 0.043),
                    s.band(dy, 0.340, 0.005, 0.021)
                ),
                s.mul(
                    s.sub(1.0, s.ramp(s.z, -2.255, -2.220)),
                    s.ramp(s.z, -2.765, -2.360)
                )
            )
            rust_run = s.mul(port_drip, s.ramp(runs, 0.37, 0.62))
            seam = frame_weld
            dirt = frame_dirt
        else:
            ribs = s.minimum(
                s.absolute(s.sub(lateral, 0.625)), lateral
            )
            rib_width = 0.037

        weld = s.band(ribs, rib_width + 0.003, 0.0015, 0.0035)
        toe = s.band(s.z, -2.752, 0.0025, 0.004)
        upper = s.band(s.z, -1.806, 0.002, 0.0045)
        seam = s.maximum(seam, s.maximum(weld, s.maximum(toe, upper)))

        rib_dirt = s.band(ribs, rib_width + 0.005, 0.008, 0.035)
        floor_dirt = s.sub(1.0, s.ramp(s.z, -2.825, -2.590))
        under_lip = s.band(s.z, -1.823, 0.012, 0.070)
        dirt = s.maximum(dirt, s.maximum(floor_dirt, s.maximum(rib_dirt, under_lip)))

        drip_source = s.maximum(
            s.band(ribs, rib_width + 0.006, 0.010, 0.030),
            s.mul(0.48, s.ramp(runs, 0.555, 0.68))
        )
        drip_length = s.mul(
            s.ramp(s.z, -2.665, -1.965),
            s.sub(1.0, s.ramp(s.z, -1.835, -1.755))
        )
        rust_run = s.maximum(
            rust_run,
            s.mul(s.mul(drip_source, drip_length), s.ramp(runs, 0.405, 0.655))
        )

        water_z = s.add(
            s.z,
            s.add(s.mul(s.sub(large, 0.5), 0.058),
                  s.mul(s.sub(grain, 0.5), 0.014))
        )
        tide = s.maximum(
            s.band(water_z, -1.914, 0.003, 0.019),
            s.mul(0.52, s.band(water_z, -1.951, 0.002, 0.010))
        )
        salt = s.maximum(
            s.mul(tide, s.ramp(grain, 0.29, 0.59)),
            s.mul(s.mul(under_lip, s.ramp(runs, 0.46, 0.68)), 0.67)
        )
        weed = s.mul(
            s.maximum(s.mul(floor_dirt, 0.9),
                      s.mul(s.band(water_z, -1.946, 0.009, 0.037), 0.6)),
            s.ramp(s.add(grain, s.mul(large, 0.33)), 0.56, 0.83)
        )
        edge = s.maximum(s.mul(seam, 0.8), s.mul(rib_dirt, 0.37))
        wet = s.maximum(s.mul(floor_dirt, 0.70), s.mul(runs, 0.40))

    elif kind == "cover":
        border = s.minimum(
            s.absolute(s.sub(dx, 0.845)),
            s.absolute(s.sub(dy, 0.785))
        )
        edge = s.sub(1.0, s.ramp(border, 0.002, 0.020))
        rim_dirt = s.sub(1.0, s.ramp(border, 0.017, 0.090))
        bx = s.minimum(
            s.absolute(s.sub(dx, 0.760)),
            s.absolute(s.sub(dx, 0.280))
        )
        by = s.absolute(s.sub(dy, 0.704))
        end_bolts = s.maximum(bx, by)
        side_bolts = s.maximum(
            s.absolute(s.sub(dx, 0.760)),
            s.absolute(s.sub(dy, 0.225))
        )
        bolts = s.minimum(end_bolts, side_bolts)
        halo = s.sub(1.0, s.ramp(bolts, 0.022, 0.063))
        washer = s.band(bolts, 0.025, 0.001, 0.003)
        seam = s.mul(washer, 0.48)
        saddles = s.maximum(
            s.absolute(s.sub(dx, 0.50)),
            s.absolute(s.sub(dy, 0.62))
        )
        saddle_dirt = s.sub(1.0, s.ramp(saddles, 0.045, 0.096))
        dirt = s.maximum(s.mul(rim_dirt, 0.62), s.maximum(halo, saddle_dirt))
        rust_run = s.mul(s.maximum(halo, saddle_dirt), s.ramp(grain, 0.35, 0.65))
        salt = s.mul(rim_dirt, s.ramp(s.add(grain, s.mul(large, 0.28)), 0.63, 0.83))
        scoring = s.noise(184.0, 2.5, 0.61, (0.17, 1.0, 0.7), 0.09)
        scratch = s.mul(s.ramp(scoring, 0.704, 0.79), s.ramp(large, 0.32, 0.58))
        polish = s.mul(s.ramp(large, 0.54, 0.70), 0.44)
        wet = s.mul(s.ramp(large, 0.27, 0.64), 0.74)

    elif kind in ("rib", "rail"):
        if kind == "rail":
            lip = s.band(s.z, -1.610, 0.006, 0.020)
            edge_x = s.minimum(
                s.absolute(s.sub(dx, 0.96)),
                s.absolute(s.sub(dx, 0.86))
            )
            edge = s.maximum(lip, s.sub(1.0, s.ramp(edge_x, 0.002, 0.013)))
            polish = s.mul(lip, s.ramp(grain, 0.31, 0.68))
            dirt = s.band(s.z, -1.793, 0.009, 0.035)
            seam = s.band(s.z, -1.805, 0.0015, 0.004)
            salt = s.mul(s.band(s.z, -1.767, 0.007, 0.043), s.ramp(runs, 0.4, 0.67))
        else:
            edge = s.maximum(
                s.band(s.z, -2.755, 0.005, 0.017),
                s.band(s.z, -1.672, 0.006, 0.018)
            )
            edge = s.maximum(edge, s.mul(s.ramp(grain, 0.53, 0.71), 0.76))
            dirt = s.sub(1.0, s.ramp(s.z, -2.835, -2.640))
            weed = s.mul(dirt, s.ramp(grain, 0.49, 0.66))
            seam = s.band(s.z, -2.757, 0.002, 0.004)
        rust_run = s.mul(s.ramp(runs, 0.515, 0.693), 0.72)
        wet = s.mul(runs, 0.72)

    elif kind == "frame":
        dz = s.absolute(s.add(s.z, 2.12))
        outer = s.absolute(s.maximum(s.sub(dy, 0.445), s.sub(dz, 0.125)))
        inner = s.absolute(s.maximum(s.sub(dy, 0.384), s.sub(dz, 0.084)))
        edge = s.sub(1.0, s.ramp(s.minimum(inner, outer), 0.002, 0.013))
        lower = s.sub(1.0, s.ramp(s.z, -2.230, -2.155))
        dirt = s.mul(lower, 0.80)
        salt = s.mul(s.maximum(lower, edge), s.ramp(grain, 0.405, 0.67))
        rust_run = s.mul(s.band(dy, 0.411, 0.012, 0.022), s.ramp(runs, 0.34, 0.65))
        weed = s.mul(lower, s.ramp(large, 0.46, 0.65))
        wet = 0.46

    elif kind == "pipe":
        collars = s.maximum(
            s.band(s.z, -1.154, 0.026, 0.026),
            s.band(s.z, -0.766, 0.026, 0.026)
        )
        branch = s.band(ax, 2.51, 0.008, 0.030)
        edge = s.maximum(collars, s.maximum(branch, s.band(s.z, -1.570, 0.005, 0.022)))
        dirt = s.maximum(
            s.band(s.z, -1.350, 0.027, 0.088),
            s.band(s.z, -0.645, 0.016, 0.039)
        )
        rust_run = s.mul(
            s.ramp(runs, 0.49, 0.68),
            s.maximum(dirt, s.maximum(s.mul(edge, 0.8), 0.30))
        )
        salt = s.mul(dirt, s.ramp(grain, 0.45, 0.68))
        seam = s.maximum(
            s.band(s.z, -0.666, 0.002, 0.004),
            s.band(s.z, -1.568, 0.002, 0.004)
        )
        wet = s.mul(runs, 0.62)

    elif kind == "wheel":
        radial = s.op("SQRT", s.add(
            s.mul(dy, dy),
            s.mul(s.add(s.z, 0.96), s.add(s.z, 0.96))
        ))
        edge = s.ramp(radial, 0.156, 0.193)
        polish = s.mul(edge, s.ramp(grain, 0.25, 0.68))
        dirt = s.sub(1.0, s.ramp(radial, 0.025, 0.092))
        wet = 0.32

    elif kind == "cast":
        edge = s.mul(s.ramp(chips, 0.48, 0.68), 0.85)
        dirt = s.mul(s.ramp(runs, 0.46, 0.69), 0.70)
        rust_run = s.mul(s.ramp(runs, 0.515, 0.690), 0.56)
        salt = s.mul(s.ramp(grain, 0.59, 0.74), 0.43)
        wet = 0.34

    elif kind == "hand":
        edge = 0.40
        polish = s.ramp(large, 0.29, 0.57)
        dirt = s.mul(s.band(dx, 0.50, 0.035, 0.055), 0.83)
        scratch = s.ramp(s.noise(240.0, 2.0, 0.64, (0.08, 1.0, 1.0)), 0.68, 0.80)
        wet = 0.40

    elif kind in ("bolt", "brass"):
        edge = s.mul(s.ramp(grain, 0.4, 0.66), 0.78)
        dirt = s.mul(s.ramp(runs, 0.46, 0.69), 0.67)
        polish = s.mul(s.ramp(chips, 0.37, 0.65), 0.57)
        wet = 0.28

    # Hand-applied repairs and variations in successive coats.
    base = s.mix(rgba(rgb, 0.69), rgba(rgb, 1.29), large, 6)
    patches = s.ramp(s.add(large, s.mul(grain, 0.16)), 0.631, 0.678)
    repair = tuple(min(1.0, v * f) for v, f in zip(rgb, (1.12, 1.07, 0.98))) + (1.0,)
    base = s.mix(base, repair, s.mul(patches, 0.58), 6)
    base = s.mix(base, rgba(rgb, 0.58), s.mul(s.sub(1.0, grain), 0.40), 7)

    exposed_metal = kind in ("hand", "bolt", "brass")
    if exposed_metal:
        broken = s.ramp(s.add(chips, s.mul(grain, 0.28)), 0.785, 0.898)
        primer = 0.0
        rust = s.mul(broken, 0.42 if kind != "brass" else 0.08)
        bare = s.mul(polish, 0.48)
    else:
        damage = s.add(
            s.add(s.mul(chips, 0.64), s.mul(grain, 0.36)),
            s.add(s.mul(edge, 0.205), s.mul(dirt, 0.068))
        )
        primer = s.ramp(damage, 0.647, 0.729)
        broken = s.ramp(damage, 0.715, 0.798)
        oxidised = s.ramp(s.add(large, s.mul(grain, 0.31)), 0.530, 0.790)
        rust = s.mul(broken, oxidised)
        bare = s.maximum(s.mul(broken, s.sub(1.0, oxidised)), scratch)

    primer_col = (0.148, 0.067, 0.037, 1.0)
    rust_col = s.mix((0.060, 0.019, 0.008, 1.0),
                     (0.305, 0.096, 0.025, 1.0), chips, 7)
    steel_col = s.mix((0.105, 0.130, 0.142, 1.0),
                      (0.385, 0.410, 0.408, 1.0), grain, 7)

    base = s.mix(base, primer_col, primer, 8)
    base = s.mix(base, steel_col, bare, 8)
    base = s.mix(base, rust_col, rust, 8)
    base = s.mix(base, (0.023, 0.030, 0.027, 1.0),
                 s.mul(dirt, 0.48), 9)
    base = s.mix(base, rust_col, s.mul(rust_run, 0.77), 9)
    base = s.mix(base, (0.033, 0.053, 0.020, 1.0),
                 s.mul(weed, 0.88), 10)
    mineral = s.mix((0.316, 0.340, 0.305, 1.0),
                    (0.735, 0.742, 0.670, 1.0), grit, 9)
    base = s.mix(base, mineral, s.mul(salt, 0.83), 10)

    contamination = s.maximum(s.maximum(rust, rust_run), s.maximum(salt, weed))
    metallic = s.mul(
        s.maximum(metal, s.mul(bare, 0.94)),
        s.sub(1.0, s.mul(contamination, 0.93))
    )
    roughness = s.add(
        rough,
        s.add(s.mul(s.sub(grain, 0.5), 0.23),
              s.mul(s.sub(grit, 0.5), 0.115))
    )
    roughness = s.add(roughness, s.mul(contamination, 0.23))
    roughness = s.sub(roughness, s.mul(wet, 0.19))
    roughness = s.sub(roughness, s.mul(polish, 0.14))
    roughness = s.maximum(0.145, s.minimum(0.94, roughness))

    bead = s.mul(seam, s.add(0.67, s.mul(chips, 0.62)))
    relief = s.add(
        s.add(s.mul(grit, 0.24), s.mul(chips, 0.24)),
        s.add(s.mul(grain, 0.13), s.mul(bead, 0.83))
    )
    relief = s.add(relief, s.mul(salt, 0.21))
    relief = s.sub(relief, s.add(s.mul(broken, 0.19), s.mul(scratch, 0.26)))
    return s.finish(base, metallic, roughness, relief, 0.38, 0.0028)


def dark_finish(name, rgb, recess=False):
    s = Surface(name)
    s.mat.diffuse_color = rgba(rgb)
    broad = s.noise(5.3, 4.0, 0.69)
    grain = s.noise(63.0, 3.0, 0.65)
    fine = s.noise(385.0, 2.0, 0.71)
    col = s.mix(rgba(rgb, 0.52), rgba(rgb, 1.65), broad)
    rough = s.add(0.51, s.mul(grain, 0.22))
    if recess:
        streak = s.noise(38.0, 3.0, 0.65, (1.0, 1.0, 0.12))
        tide_z = s.add(s.z, s.mul(s.sub(broad, 0.5), 0.026))
        tide = s.band(tide_z, -2.109, 0.0018, 0.006)
        below = s.sub(1.0, s.ramp(tide_z, -2.115, -2.105))
        algae = s.mul(s.ramp(streak, 0.405, 0.65), below)
        col = s.mix(col, (0.012, 0.036, 0.025, 1.0), below)
        col = s.mix(col, (0.042, 0.064, 0.025, 1.0), s.mul(algae, 0.72))
        col = s.mix(col, (0.205, 0.223, 0.169, 1.0),
                    s.mul(tide, s.ramp(grain, 0.33, 0.62)))
        rough = s.sub(0.39, s.mul(below, 0.18))
    height = s.add(s.mul(grain, 0.35), s.mul(fine, 0.65))
    return s.finish(col, 0.035, rough, height, 0.22, 0.0008)


WALL = marine_finish("Well | aged blue-grey plating",
                     (0.102, 0.164, 0.169), 0.12, 0.56, "wall")
END = marine_finish("Well | transverse bulkheads",
                    (0.122, 0.182, 0.185), 0.12, 0.55, "end")
RIB = marine_finish("Well | welded reinforcement",
                    (0.082, 0.133, 0.141), 0.16, 0.54, "rib")
RAIL = marine_finish("Well | rolled coaming",
                     (0.116, 0.178, 0.184), 0.16, 0.49, "rail")
COVER = marine_finish("Well | weathered hatch enamel",
                      (0.245, 0.296, 0.290), 0.13, 0.49, "cover")
FRAME = marine_finish("Well | inspection port iron",
                      (0.145, 0.190, 0.184), 0.32, 0.47, "frame")
PIPE = marine_finish("Circulation | faded orange buff",
                     (0.490, 0.206, 0.054), 0.15, 0.49, "pipe")
CAST = marine_finish("Circulation | blackened cast fittings",
                     (0.064, 0.087, 0.090), 0.48, 0.48, "cast")
WHEEL = marine_finish("Circulation | worn oxide red handwheels",
                      (0.350, 0.053, 0.025), 0.19, 0.47, "wheel")
HAND = marine_finish("Well | rubbed galvanised grips",
                     (0.291, 0.333, 0.331), 0.84, 0.37, "hand")
BOLT = marine_finish("Fasteners | aged zinc and steel",
                     (0.211, 0.244, 0.240), 0.80, 0.43, "bolt")
BRASS = marine_finish("Circulation | tarnished valve stems",
                      (0.335, 0.199, 0.071), 0.78, 0.40, "brass")
GASKET = dark_finish("Seals | compressed black rubber",
                     (0.013, 0.017, 0.016))
RECESS = dark_finish("Well | wet inspection recess",
                     (0.007, 0.014, 0.013), True)


# ---------------------------------------------------------------------------
# Mesh construction
# Each component is an outward-wound closed solid. Local X increases away
# from the aisle. Reflection is handled here, including split normals.
# ---------------------------------------------------------------------------

vertices = []
faces = []
face_material = []
face_detail = []
face_normals = []

side = 1
station = 0.0


def vertex(p):
    vertices.append((side * p[0], station + p[1], p[2]))
    return len(vertices) - 1


def face(ids, mat, detail, normals=None):
    ids = list(ids)
    if normals is not None:
        normals = [(side * n[0], n[1], n[2]) for n in normals]
    if side < 0:
        ids.reverse()
        if normals is not None:
            normals.reverse()
    faces.append(tuple(ids))
    face_material.append(mat)
    face_detail.append(float(detail))
    face_normals.append(normals)


def xyz(axis, t, u, v):
    if axis == 0:
        return (t, u, v)
    if axis == 1:
        return (v, t, u)
    return (u, v, t)


def section_area(section):
    return sum(
        section[i][0] * section[(i + 1) % len(section)][1]
        - section[(i + 1) % len(section)][0] * section[i][1]
        for i in range(len(section))
    )


def prism(axis, lo, hi, section, mat, detail=0.5,
          cap_low=None, cap_high=None):
    if hi < lo:
        lo, hi = hi, lo
    outline = list(section)
    if section_area(outline) < 0.0:
        outline.reverse()
    n = len(outline)
    a = [vertex(xyz(axis, lo, u, v)) for u, v in outline]
    b = [vertex(xyz(axis, hi, u, v)) for u, v in outline]
    face(reversed(a), mat, detail if cap_low is None else cap_low)
    face(b, mat, detail if cap_high is None else cap_high)
    for i in range(n):
        j = (i + 1) % n
        face((a[i], a[j], b[j], b[i]), mat, detail)


def box(x0, x1, y0, y1, z0, z1, mat, detail=0.5, top=None, bottom=None):
    prism(2, z0, z1,
          [(x0, y0), (x1, y0), (x1, y1), (x0, y1)],
          mat, detail, bottom, top)


def path_solid(axis, profiles, mat, detail=0.5,
               bands=None, closed=False, end_details=None):
    rings = []
    for t, outline in profiles:
        rings.append([vertex(xyz(axis, t, u, v)) for u, v in outline])
    n = len(rings[0])
    if not closed:
        d0, d1 = end_details if end_details else (detail, detail)
        face(reversed(rings[0]), mat, d0)
        face(rings[-1], mat, d1)
    count = len(rings) if closed else len(rings) - 1
    for k in range(count):
        a = rings[k]
        b = rings[(k + 1) % len(rings)]
        material = bands[k] if bands else mat
        for i in range(n):
            j = (i + 1) % n
            face((a[i], a[j], b[j], b[i]), material, detail)


def rect8(cx, cy, hx, hy, c):
    return [
        (cx - hx + c, cy - hy),
        (cx + hx - c, cy - hy),
        (cx + hx, cy - hy + c),
        (cx + hx, cy + hy - c),
        (cx + hx - c, cy + hy),
        (cx - hx + c, cy + hy),
        (cx - hx, cy + hy - c),
        (cx - hx, cy - hy + c),
    ]


def round_rect(cx, cy, hx, hy, radius, steps=3):
    points = []
    for sx, sy, start in (
        (1, 1, 0.0),
        (-1, 1, PI * 0.5),
        (-1, -1, PI),
        (1, -1, PI * 1.5)
    ):
        for j in range(steps + 1):
            angle = start + j * PI * 0.5 / steps
            points.append((
                cx + sx * (hx - radius) + radius * cos(angle),
                cy + sy * (hy - radius) + radius * sin(angle)
            ))
    return points


def turned(axis, u, v, profile, n, mat, detail=0.5,
           bands=None, cap_mats=None, phase=0.0,
           smooth=True, end_details=None):
    # Profile is ordered in increasing axial distance. Repeated axial
    # positions form genuine annular shoulders.
    circles = [(cos(phase + TAU * i / n), sin(phase + TAU * i / n))
               for i in range(n)]
    rings = [
        [vertex(xyz(axis, t, u + r * c, v + r * s)) for c, s in circles]
        for t, r in profile
    ]
    cap0, cap1 = cap_mats if cap_mats else (mat, mat)
    d0, d1 = end_details if end_details else (detail, detail)
    face(reversed(rings[0]), cap0, d0)
    face(rings[-1], cap1, d1)
    for k in range(len(profile) - 1):
        t0, r0 = profile[k]
        t1, r1 = profile[k + 1]
        dt = t1 - t0
        dr = r1 - r0
        length = math.hypot(dt, dr)
        material = bands[k] if bands else mat
        ring_normals = None
        if smooth and abs(dt) > 1e-9:
            ring_normals = [
                xyz(axis, -dr / length, c * dt / length, s * dt / length)
                for c, s in circles
            ]
        for i in range(n):
            j = (i + 1) % n
            normals = None
            if ring_normals is not None:
                normals = (ring_normals[i], ring_normals[j],
                           ring_normals[j], ring_normals[i])
            face((rings[k][i], rings[k][j],
                  rings[k + 1][j], rings[k + 1][i]),
                 material, detail, normals)


def hex_head(axis, u, v, lo, hi, radius, mat=BOLT, detail=1.0):
    phase = random.uniform(0.0, PI / 3.0)
    turned(axis, u, v, [(lo, radius), (hi, radius)],
           6, mat, detail, phase=phase, smooth=False)


def wheel_rim(x, y, z, major, minor, sections, sides, mat):
    rings = []
    normals = []
    for i in range(sections):
        a = TAU * i / sections
        ca, sa = cos(a), sin(a)
        ring = []
        ring_normals = []
        for j in range(sides):
            b = TAU * j / sides
            cb, sb = cos(b), sin(b)
            r = major + minor * cb
            ring.append(vertex((x + minor * sb, y + r * ca, z + r * sa)))
            ring_normals.append((sb, cb * ca, cb * sa))
        rings.append(ring)
        normals.append(ring_normals)
    for i in range(sections):
        ni = (i + 1) % sections
        for j in range(sides):
            nj = (j + 1) % sides
            face((rings[i][j], rings[ni][j],
                  rings[ni][nj], rings[i][nj]),
                 mat, 1.0,
                 (normals[i][j], normals[ni][j],
                  normals[ni][nj], normals[i][nj]))


# ---------------------------------------------------------------------------
# Fabricated tanks, shrouded edges, stiffening and foundations
# ---------------------------------------------------------------------------

def tank_shell(ylo, yhi, exposed_end):
    # Main shell and tank top.
    box(1.210, 3.070, -0.875, 0.875, -2.835, -1.765,
        WALL, 0.72, top=0.55, bottom=0.15)

    # Full-depth transverse wings with rolled upper edges.
    for yc in (ylo, yhi):
        prism(0, 1.190, 3.090, [
            (yc - 0.050, -2.850),
            (yc + 0.050, -2.850),
            (yc + 0.050, -1.617),
            (yc + 0.040, -1.607),
            (yc - 0.040, -1.607),
            (yc - 0.050, -1.617)
        ], END, 0.60, 0.85, 0.30)

    # Longitudinal coaming rails, including both turned upper arrises.
    for x0, x1, d in ((1.180, 1.280, 1.0), (3.000, 3.100, 0.55)):
        cross = [
            (-1.810, x0),
            (-1.810, x1),
            (-1.619, x1),
            (-1.610, x1 - 0.009),
            (-1.610, x0 + 0.009),
            (-1.619, x0)
        ]
        prism(1, -0.877, 0.877, cross, RAIL, d)

    # Welded toe bars. They run inside the original wall envelope.
    box(1.185, 1.228, ylo + 0.038, yhi - 0.038,
        -2.829, -2.755, RIB, 0.85, bottom=0.20)
    box(3.052, 3.095, ylo + 0.038, yhi - 0.038,
        -2.829, -2.755, RIB, 0.30, bottom=0.15)

    for yc, direction in ((ylo, -1), (yhi, 1)):
        a = yc + direction * 0.039
        b = yc + direction * 0.072
        box(1.218, 3.062, min(a, b), max(a, b),
            -2.839, -2.755, RIB, 0.46, bottom=0.15)
        a = yc + direction * 0.041
        b = yc + direction * 0.070
        box(1.216, 3.064, min(a, b), max(a, b),
            -1.674, -1.621, RAIL, 0.62, top=0.8)

    # Four aisle-side webs. The short pair land underneath the port frame.
    for y, top in ((-0.607, -1.790), (0.607, -1.790),
                   (-0.285, -2.233), (0.285, -2.233)):
        outline = [
            (-2.768, 1.185),
            (-2.768, 1.220),
            (top, 1.220),
            (top, 1.199),
            (top - 0.037, 1.185)
        ]
        prism(1, y - 0.034, y + 0.034, outline, RIB, 0.96)

    # Outboard stiffening.
    for y in (-0.607, 0.607):
        box(3.058, 3.092, y - 0.034, y + 0.034,
            -2.768, -1.792, RIB, 0.30)

    # Sniped transverse webs on the accessible end of each bank.
    yc = yhi if exposed_end > 0 else ylo
    s = exposed_end
    for x in (1.515, 2.140, 2.765):
        section = [
            (yc + s * 0.039, -2.768),
            (yc + s * 0.072, -2.768),
            (yc + s * 0.072, -1.708),
            (yc + s * 0.057, -1.662),
            (yc + s * 0.039, -1.662)
        ]
        prism(0, x - 0.037, x + 0.037, section,
              RIB, 0.80 if exposed_end < 0 else 0.55)


def sight_port():
    # A continuous annular casting with a chamfered throat. The recessed
    # wet backing closes the pocket without introducing a glass surface.
    z = -2.120
    profile = [
        (1.156, rect8(0.0, z, 0.437, 0.117, 0.028)),
        (1.163, rect8(0.0, z, 0.445, 0.125, 0.031)),
        (1.218, rect8(0.0, z, 0.445, 0.125, 0.031)),
        (1.218, rect8(0.0, z, 0.377, 0.077, 0.019)),
        (1.167, rect8(0.0, z, 0.377, 0.077, 0.019)),
        (1.156, rect8(0.0, z, 0.387, 0.087, 0.023)),
    ]
    path_solid(0, profile, FRAME, 1.0,
               bands=[FRAME, FRAME, FRAME, CAST, FRAME, FRAME],
               closed=True)

    box(1.191, 1.216, -0.405, 0.405,
        z - 0.099, z + 0.099, RECESS, 0.95)

    for y in (-0.411, 0.411):
        for dz in (-0.061, 0.061):
            hex_head(0, y, z + dz, 1.141, 1.164, 0.0145)
    for dz in (-0.103, 0.103):
        hex_head(0, 0.0, z + dz, 1.143, 1.164, 0.0130)


def hatch():
    # Compressed perimeter seal below the lift-out cover.
    prism(2, -1.773, -1.756,
          rect8(2.14, 0.0, 0.836, 0.772, 0.054),
          GASKET, 0.48, 0.16, 0.40)

    # A 21 mm plate with radiused corners and a broken upper edge.
    path_solid(2, [
        (-1.758, round_rect(2.14, 0.0, 0.845, 0.785, 0.066)),
        (-1.743, round_rect(2.14, 0.0, 0.845, 0.785, 0.066)),
        (-1.737, round_rect(2.14, 0.0, 0.839, 0.779, 0.060))
    ], COVER, 1.0, end_details=(0.2, 1.0))

    for sx in (-1, 1):
        for y in (-0.704, -0.225, 0.225, 0.704):
            hex_head(2, 2.14 + sx * 0.760, y,
                     -1.742, -1.715, 0.0225)
        for y in (-0.704, 0.704):
            hex_head(2, 2.14 + sx * 0.280, y,
                     -1.742, -1.715, 0.0225)

    # Transverse round lifting bars with welded saddle feet.
    for y in (-0.620, 0.620):
        for x in (1.640, 2.640):
            box(x - 0.049, x + 0.049, y - 0.044, y + 0.044,
                -1.744, -1.704, CAST, 0.90, top=0.85, bottom=0.2)
        turned(0, y, -1.700, [
            (1.560, 0.028),
            (1.567, 0.035),
            (2.713, 0.035),
            (2.720, 0.028)
        ], 10, HAND, 1.0, phase=PI / 10.0)


# ---------------------------------------------------------------------------
# Flooding and circulation manifold
# ---------------------------------------------------------------------------

def manifold():
    global station
    station = 0.0
    centre = -17.850
    ends = (centre - 1.750, centre + 1.750)

    # The header is continuous through the central coupling and sockets.
    turned(1, -0.560, 3.010, [
        (ends[0] + 0.032, 0.090),
        (ends[1] - 0.032, 0.090)
    ], 16, PIPE, 0.50, phase=PI / 16.0, end_details=(0.2, 0.2))

    for end, direction in ((ends[0], -1), (ends[1], 1)):
        section = [
            (end - direction * 0.064, 0.107),
            (end - direction * 0.012, 0.107),
            (end - direction * 0.004, 0.099),
            (end, 0.078)
        ]
        if direction < 0:
            section.reverse()
        turned(1, -0.560, 3.010, section, 16, CAST, 0.49,
               cap_mats=(CAST, CAST), phase=PI / 16.0)

    turned(1, -0.560, 3.010, [
        (centre - 0.048, 0.114),
        (centre - 0.004, 0.114),
        (centre + 0.004, 0.114),
        (centre + 0.048, 0.114)
    ], 14, CAST, 0.55, bands=[CAST, GASKET, CAST],
           phase=PI / 14.0)


def riser():
    x = 3.010

    # Integral foot, lower union, valve chamber, upper union and neck.
    profile = [
        (-1.626, 0.116),
        (-1.570, 0.116),
        (-1.570, 0.103),
        (-1.182, 0.103),
        (-1.182, 0.128),
        (-1.158, 0.128),
        (-1.151, 0.128),
        (-1.126, 0.128),
        (-1.126, 0.104),
        (-1.054, 0.104),
        (-0.999, 0.124),
        (-0.921, 0.124),
        (-0.866, 0.104),
        (-0.794, 0.104),
        (-0.794, 0.128),
        (-0.769, 0.128),
        (-0.762, 0.128),
        (-0.738, 0.128),
        (-0.738, 0.103),
        (-0.683, 0.085),
        (-0.560, 0.085)
    ]
    bands = [
        CAST, CAST, PIPE, CAST, CAST, GASKET, CAST, CAST,
        PIPE, PIPE, PIPE, PIPE, PIPE, CAST, CAST, GASKET,
        CAST, CAST, PIPE, PIPE
    ]
    turned(2, x, 0.0, profile, 14, PIPE, 0.65,
           bands=bands, phase=PI / 14.0,
           cap_mats=(CAST, PIPE), end_details=(0.22, 0.20))

    # Fasteners on the exposed faces of both flange pairs.
    for z0, z1, phase in (
        (-1.130, -1.110, PI / 6.0),
        (-0.742, -0.722, 0.0)
    ):
        for i in range(6):
            a = phase + TAU * i / 6.0
            hex_head(2, x + 0.1145 * cos(a), 0.1145 * sin(a),
                     z0, z1, 0.0095, BOLT, 0.73)

    # Blind-flanged horizontal service branch.
    turned(0, 0.0, -1.390, [
        (2.450, 0.113),
        (2.457, 0.120),
        (2.480, 0.120),
        (2.487, 0.120),
        (2.510, 0.120),
        (2.510, 0.095),
        (3.010, 0.095)
    ], 14, PIPE, 0.76,
           bands=[CAST, CAST, GASKET, CAST, CAST, PIPE],
           cap_mats=(CAST, PIPE), phase=PI / 14.0,
           end_details=(0.90, 0.20))

    for i in range(6):
        a = TAU * i / 6.0 + PI / 6.0
        hex_head(0, 0.092 * cos(a), -1.390 + 0.092 * sin(a),
                 2.431, 2.455, 0.014, BOLT, 0.85)


def handwheel():
    z = -0.960
    # A flared cast bonnet, gland, exposed spindle and wheel boss.
    turned(0, 0.0, z, [
        (2.767, 0.043),
        (2.812, 0.043),
        (2.812, 0.021),
        (2.846, 0.021),
        (2.846, 0.050),
        (2.863, 0.050),
        (2.904, 0.073),
        (2.953, 0.073)
    ], 12, CAST, 0.90,
           bands=[WHEEL, WHEEL, BRASS, BRASS, CAST, CAST, CAST],
           cap_mats=(WHEEL, CAST), phase=PI / 12.0,
           end_details=(1.0, 0.20))

    hex_head(0, 0.0, z, 2.751, 2.775, 0.026, BRASS, 1.0)

    wheel_rim(2.790, 0.0, z, 0.180, 0.0195, 24, 6, WHEEL)

    # Tapered spokes disappear into the boss and the rolled rim.
    clocking = random.uniform(-0.23, 0.23)
    for i in range(5):
        a = TAU * i / 5.0 + clocking
        ca, sa = cos(a), sin(a)

        def point(r, w):
            return (r * ca - w * sa, z + r * sa + w * ca)

        section = [
            point(0.029, -0.016),
            point(0.181, -0.010),
            point(0.181, 0.010),
            point(0.029, 0.016)
        ]
        prism(0, 2.780, 2.801, section, WHEEL, 1.0)


# ---------------------------------------------------------------------------
# Assembly in ship coordinates
# ---------------------------------------------------------------------------

for bank in (-1, 1):
    side = bank
    manifold()
    for centre_y, wall0, wall1, exposed in WELLS:
        station = centre_y
        tank_shell(wall0 - centre_y, wall1 - centre_y, exposed)
        sight_port()
        hatch()
        riser()
        handwheel()


# ---------------------------------------------------------------------------
# Single static mesh, per-face bake priority and analytical smooth normals.
# No UV layers, live modifiers or auxiliary scene objects are required.
# ---------------------------------------------------------------------------

triangle_count = sum(len(f) - 2 for f in faces)
assert triangle_count <= 12000, "NorthboundWells exceeds its triangle budget"

mesh = bpy.data.meshes.new("NorthboundWells")
mesh.from_pydata(vertices, [], faces)
mesh.update(calc_edges=True)

for material in MATERIALS:
    mesh.materials.append(material)

detail = mesh.attributes.new(name="detail", type="FLOAT", domain="FACE")
weights = []
custom_normals = [(0.0, 0.0, 0.0)] * len(mesh.loops)

for index, poly in enumerate(mesh.polygons):
    poly.material_index = face_material[index]
    normals = face_normals[index]
    poly.use_smooth = normals is not None
    if normals is not None:
        for loop_index, normal in zip(poly.loop_indices, normals):
            custom_normals[loop_index] = normal

    value = face_detail[index]
    centre = poly.center
    normal = poly.normal

    if normal.z < -0.90:
        value = min(value, 0.25)
    if centre.z < -2.81 and normal.z < -0.1:
        value = min(value, 0.15)
    if abs(centre.x) > 3.065 and normal.x * centre.x > 0.0:
        value = min(value, 0.30)
    if -18.03 < centre.y < -17.69 and abs(normal.y) > 0.80:
        value = min(value, 0.30)
    if (abs(centre.x) < 1.235 and normal.x * centre.x < -0.4
            and normal.z > -0.65):
        value = 1.0

    weights.append(value)

detail.data.foreach_set("value", weights)
mesh.normals_split_custom_set(custom_normals)
mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= 12000
assert len(mesh.uv_layers) == 0
assert min(abs(v.co.x) for v in mesh.vertices) > 0.95

obj = bpy.data.objects.new("NorthboundWells", mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)
