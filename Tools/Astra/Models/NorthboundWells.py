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

# Ship coordinates. The lower deck is at -2.85 m.
WELLS = [
    (-16.91, -17.74, -16.08, 1),
    (-18.83, -19.66, -17.99, -1),
]

MATERIALS = []


# ---------------------------------------------------------------------------
# Bakeable object-space material construction
# ---------------------------------------------------------------------------

def rgba(rgb, scale=1.0):
    return tuple(max(0.0, min(1.0, c * scale)) for c in rgb) + (1.0,)


class Surface:
    def __init__(self, name, colour):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.mat.diffuse_color = rgba(colour)
        self.tree = self.mat.node_tree
        self.nodes = self.tree.nodes
        self.nodes.clear()
        self.rows = {}

        output = self.node("ShaderNodeOutputMaterial", 20)
        self.bsdf = self.node("ShaderNodeBsdfPrincipled", 19)
        self.link(self.bsdf.outputs["BSDF"], output.inputs["Surface"])

        self.coord = self.node("ShaderNodeTexCoord", -8).outputs["Object"]
        sep = self.node("ShaderNodeSeparateXYZ", -7)
        self.link(self.coord, sep.inputs[0])
        self.x, self.y, self.z = sep.outputs[0:3]

        geo = self.node("ShaderNodeNewGeometry", -8)
        ns = self.node("ShaderNodeSeparateXYZ", -7)
        self.link(geo.outputs["True Normal"], ns.inputs[0])
        self.nx, self.ny, self.nz = ns.outputs[0:3]

    def node(self, kind, col=0):
        node = self.nodes.new(kind)
        row = self.rows.get(col, 0)
        node.location = (col * 210, -row * 185)
        self.rows[col] = row + 1
        return node

    def link(self, value, socket):
        if isinstance(value, (float, int, tuple, list)):
            socket.default_value = value
        else:
            self.tree.links.new(value, socket)

    def op(self, kind, a, b=None, clamp=False, col=2):
        n = self.node("ShaderNodeMath", col)
        n.operation = kind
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

    def div(self, a, b):
        return self.op("DIVIDE", a, b, col=3)

    def abs(self, a):
        return self.op("ABSOLUTE", a, col=1)

    def minimum(self, *args):
        r = args[0]
        for a in args[1:]:
            r = self.op("MINIMUM", r, a, col=4)
        return r

    def maximum(self, *args):
        r = args[0]
        for a in args[1:]:
            r = self.op("MAXIMUM", r, a, col=4)
        return r

    def sum(self, *args):
        r = args[0]
        for a in args[1:]:
            r = self.add(r, a)
        return r

    def product(self, *args):
        r = args[0]
        for a in args[1:]:
            r = self.mul(r, a)
        return r

    def inv(self, a):
        return self.sub(1.0, a)

    def sat(self, a):
        return self.op("ADD", a, 0.0, clamp=True, col=6)

    def square(self, a):
        return self.mul(a, a)

    def length(self, a, b):
        return self.op("SQRT", self.add(self.square(a), self.square(b)))

    def smooth(self, a, lo, hi):
        n = self.node("ShaderNodeMapRange", 5)
        n.interpolation_type = "SMOOTHSTEP"
        n.clamp = True
        self.link(a, n.inputs["Value"])
        self.link(lo, n.inputs["From Min"])
        self.link(hi, n.inputs["From Max"])
        n.inputs["To Min"].default_value = 0.0
        n.inputs["To Max"].default_value = 1.0
        return n.outputs["Result"]

    def fade(self, a, lo, hi):
        return self.inv(self.smooth(a, lo, hi))

    def band(self, a, centre, half_width, feather):
        return self.fade(
            self.abs(self.sub(a, centre)),
            half_width, half_width + feather
        )

    def scale_coord(self, values):
        n = self.node("ShaderNodeVectorMath", -6)
        n.operation = "MULTIPLY"
        self.link(self.coord, n.inputs[0])
        n.inputs[1].default_value = values
        return n.outputs[0]

    def noise(self, scale, detail=3.0, rough=0.58,
              stretch=None, distortion=0.0):
        n = self.node("ShaderNodeTexNoise", -5)
        n.noise_dimensions = "3D"
        self.link(self.coord if stretch is None else self.scale_coord(stretch),
                  n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = distortion
        return n.outputs["Fac"]

    def mix(self, a, b, fac, col=12):
        n = self.node("ShaderNodeMix", col)
        n.data_type = "RGBA"
        n.clamp_factor = True
        self.link(fac, n.inputs[0])
        self.link(a, n.inputs[6])
        self.link(b, n.inputs[7])
        return n.outputs[2]

    def finish(self, colour, metallic, roughness, height,
               strength=0.48, distance=0.001):
        bump = self.node("ShaderNodeBump", 18)
        bump.inputs["Strength"].default_value = strength
        bump.inputs["Distance"].default_value = distance
        self.link(height, bump.inputs["Height"])

        self.link(colour, self.bsdf.inputs["Base Color"])
        self.link(metallic, self.bsdf.inputs["Metallic"])
        self.link(roughness, self.bsdf.inputs["Roughness"])
        self.link(bump.outputs["Normal"], self.bsdf.inputs["Normal"])

        MATERIALS.append(self.mat)
        return len(MATERIALS) - 1


def marine_finish(name, rgb, metal, rough, kind):
    s = Surface(name, rgb)

    # The different noise fields represent different physical processes.
    # Their coordinates remain continuous across the complete vessel.
    broad = s.noise(1.65, 3.5, 0.56, distortion=0.16)
    faded = s.noise(4.6, 3.0, 0.59, distortion=0.10)
    grain = s.noise(19.0, 3.5, 0.64)
    flake = s.noise(74.0, 3.0, 0.66)
    grit = s.noise(330.0, 2.0, 0.64)

    drainage = s.noise(
        15.0, 3.0, 0.57, (1.0, 1.0, 0.052), 0.12
    )
    fine_runs = s.noise(
        64.0, 3.0, 0.61, (1.0, 1.0, 0.092), 0.13
    )
    columns = s.noise(
        5.8, 2.8, 0.58, (1.0, 1.0, 0.022), 0.24
    )

    ax = s.abs(s.x)
    local_x = s.sub(ax, 2.14)
    dx = s.abs(local_x)
    yc = s.add(s.y, 17.87)
    local_y = s.sub(yc, s.mul(0.96, s.op("SIGN", yc)))
    dy = s.abs(local_y)

    up = s.smooth(s.nz, 0.30, 0.88)
    vertical = s.fade(s.abs(s.nz), 0.18, 0.80)

    # Most of the painted area stays quiet. Oxidation is confined to
    # physical failure sites defined separately for each fabrication.
    edge = 0.0
    source = 0.0
    runoff = 0.0
    wash = 0.0
    salt = 0.0
    slime = 0.0
    dirt = 0.0
    polish = 0.0
    scoring = 0.0
    wet = 0.0
    weld = 0.0
    hollow = 0.0
    seal = 0.0
    contact = 0.0
    repair = 0.0
    chalk = 0.0
    dark_joint = 0.0

    def offset(noise, amount):
        return s.mul(s.sub(noise, 0.5), amount)

    def bead(distance, width=0.0036):
        # Narrow raised weld crown and a shallow heat-affected trough.
        rippled = s.add(
            distance,
            s.add(offset(flake, 0.0021), offset(grit, 0.0008))
        )
        crown = s.fade(s.abs(rippled), 0.0004, width)
        toe = s.band(s.abs(rippled), width + 0.0007, 0.0004, 0.0023)
        return s.sub(
            s.mul(crown, s.add(1.30, s.mul(grit, 0.80))),
            s.mul(toe, 0.32)
        )

    def drip(horizontal_distance, start_z, length, width):
        # Pigment comes from the fitting above. Gravity draws it into a
        # broken, diminishing trail, with a broader translucent wet margin.
        down = s.sub(start_z, s.z)
        reach = s.mul(length, s.add(0.24, s.mul(columns, 1.34)))
        t = s.sat(s.div(s.maximum(down, 0.0), reach))

        bend = s.mul(
            t, s.add(offset(drainage, 0.015), offset(fine_runs, 0.006))
        )
        d = s.abs(s.add(horizontal_distance, bend))
        w = s.mul(width, s.sub(1.05, s.mul(t, 0.83)))
        active = s.product(
            s.smooth(down, -0.009, 0.010),
            s.fade(t, 0.60, 1.0)
        )
        core = s.fade(d, s.mul(w, 0.12), w)
        halo = s.fade(d, s.mul(w, 0.45), s.mul(w, 2.65))
        broken = s.smooth(
            s.sum(s.mul(drainage, 0.68), s.mul(fine_runs, 0.32)),
            0.315, 0.615
        )
        gate = s.smooth(columns, 0.305, 0.610)
        return (
            s.product(active, core, broken, gate),
            s.product(active, halo, s.add(0.28, s.mul(gate, 0.72)))
        )

    def roller_patch(u, v, cx, cy, hx, hy, seed):
        # Slightly uneven edges of a local maintenance repaint.
        a = s.sub(s.abs(s.sub(u, cx)), hx)
        b = s.sub(s.abs(s.sub(v, cy)), hy)
        d = s.maximum(a, b)
        d = s.sum(d, offset(grain, 0.032), offset(flake, 0.009))
        return s.mul(s.fade(d, -0.010, 0.015),
                     s.smooth(seed, 0.34, 0.61))

    if kind in ("wall", "end"):
        lateral = dy if kind == "wall" else dx
        if kind == "wall":
            full = s.abs(s.sub(lateral, 0.607))
            short = s.abs(s.sub(lateral, 0.285))
            short_gate = s.fade(s.z, -2.255, -2.220)
            ribs = s.minimum(
                full, s.add(short, s.mul(s.inv(short_gate), 2.0))
            )
            half = 0.034

            port_z = s.abs(s.add(s.z, 2.120))
            port_distance = s.maximum(
                s.sub(dy, 0.445), s.sub(port_z, 0.125)
            )
            port_seam = s.band(port_distance, 0.002, 0.001, 0.004)
            port_grime = s.band(port_distance, 0.005, 0.010, 0.035)

            weld = s.mul(bead(s.sub(port_distance, 0.002)), 0.92)
            dirt = s.mul(port_grime, 0.78)
            source = s.mul(port_seam, 0.85)

            for p, length, width in (
                (0.411, 0.48, 0.019),
                (0.351, 0.29, 0.009),
                (0.018, 0.34, 0.012)
            ):
                a, b = drip(s.sub(dy, p), -2.239, length, width)
                runoff = s.maximum(runoff, a)
                wash = s.maximum(wash, b)

            across = s.minimum(
                s.div(s.abs(s.sub(dy, 0.445)), 0.161),
                s.div(s.abs(s.sub(dy, 0.607)), 0.232)
            )
            panel = s.smooth(across, 0.02, 0.88)
            repair = s.maximum(
                roller_patch(local_y, s.z, -0.30, -2.535,
                             0.235, 0.090, broad),
                roller_patch(local_y, s.z, 0.655, -2.040,
                             0.074, 0.161, faded)
            )
        else:
            ribs = s.minimum(s.abs(s.sub(dx, 0.625)), dx)
            half = 0.037
            panel = s.smooth(ribs, 0.032, 0.303)
            repair = s.maximum(
                roller_patch(local_x, s.z, 0.310, -2.285,
                             0.200, 0.145, broad),
                roller_patch(local_x, s.z, -0.670, -2.503,
                             0.145, 0.110, faded)
            )

        rib_d = s.sub(ribs, half + 0.002)
        rib_seam = s.band(rib_d, 0.0, 0.0015, 0.0042)
        rib_shadow = s.band(rib_d, 0.0, 0.007, 0.026)
        base_seam = s.band(s.z, -2.752, 0.002, 0.005)
        lip_seam = s.band(s.z, -1.809, 0.002, 0.005)
        under_lip = s.band(s.z, -1.832, 0.014, 0.066)

        weld = s.sum(
            weld,
            bead(rib_d),
            bead(s.add(s.z, 2.752)),
            bead(s.add(s.z, 1.809))
        )

        # The plate pulls inward between the welded stiffeners.
        height_gate = s.product(
            s.smooth(s.z, -2.758, -2.432),
            s.fade(s.z, -2.170, -1.813)
        )
        hollow = s.product(
            -6.8, panel, height_gate,
            s.add(0.74, s.mul(broad, 0.54))
        )

        foot_z = s.sum(
            s.z, offset(broad, 0.079), offset(grain, 0.022)
        )
        foot = s.fade(foot_z, -2.843, -2.656)
        foot_wet = s.fade(foot_z, -2.804, -2.560)

        dirt = s.maximum(
            dirt, s.mul(foot, 0.94),
            s.mul(rib_shadow, 0.65),
            s.mul(under_lip, 0.63)
        )
        edge = s.maximum(rib_seam, base_seam, lip_seam)
        source = s.maximum(
            source, s.mul(rib_seam, 0.83),
            s.mul(base_seam, 0.93), s.mul(lip_seam, 0.80),
            s.mul(s.product(under_lip, s.smooth(columns, 0.55, 0.69)), 0.57)
        )

        a, b = drip(rib_d, -1.809, 0.63, 0.020)
        runoff = s.maximum(runoff, s.mul(a, 0.87))
        wash = s.maximum(wash, b)

        overflow = s.sum(
            s.z, offset(broad, 0.062),
            offset(grain, 0.019), offset(flake, 0.004)
        )
        high_tide = s.band(overflow, -1.918, 0.002, 0.014)
        lower_tide = s.band(overflow, -1.954, 0.001, 0.009)
        bloom = s.smooth(
            s.add(s.mul(grain, 0.66), s.mul(faded, 0.34)),
            0.365, 0.637
        )

        salt = s.maximum(
            s.product(high_tide, bloom, 0.79),
            s.product(lower_tide, bloom, 0.41),
            s.product(under_lip, s.smooth(fine_runs, 0.48, 0.67), 0.58),
            s.product(s.band(foot_z, -2.707, 0.009, 0.058),
                      bloom, 0.52)
        )
        slime = s.maximum(
            s.product(foot, s.smooth(
                s.add(grain, s.mul(broad, 0.36)), 0.51, 0.79
            )),
            s.product(s.band(overflow, -1.951, 0.008, 0.038),
                      s.smooth(faded, 0.50, 0.675), 0.43)
        )
        wash = s.maximum(
            wash,
            s.product(
                s.fade(s.z, -1.867, -1.806),
                s.smooth(s.z, -2.51, -1.93),
                s.smooth(drainage, 0.44, 0.625), 0.65
            )
        )
        wet = s.maximum(
            s.mul(foot_wet, 0.85), s.mul(wash, 0.83),
            s.mul(under_lip, 0.48)
        )
        chalk = s.mul(s.smooth(s.z, -2.69, -1.85), 0.65)

        if kind == "end":
            top = s.band(s.z, -1.607, 0.005, 0.016)
            x_edge = s.band(dx, 0.950, 0.002, 0.012)
            upper_roll = s.maximum(
                s.product(top, vertical),
                s.product(up, s.band(dy, 0.872, 0.005, 0.013))
            )
            chafe = s.smooth(
                s.add(s.mul(broad, 0.74), s.mul(grain, 0.26)),
                0.46, 0.64
            )
            scoring_n = s.noise(215.0, 2.0, 0.55, (0.045, 1.0, 0.9))
            scoring = s.product(
                s.maximum(top, up), chafe,
                s.smooth(scoring_n, 0.635, 0.745)
            )
            polish = s.product(
                s.maximum(s.mul(up, 0.82), upper_roll),
                chafe, 0.89
            )
            edge = s.maximum(edge, s.mul(upper_roll, 0.77), x_edge)
            source = s.maximum(
                source,
                s.product(upper_roll, s.inv(chafe), 0.81),
                s.product(x_edge, s.smooth(faded, 0.42, 0.67), 0.59)
            )
            wet = s.maximum(wet, s.product(up, faded, 0.87))

    elif kind == "rail":
        # Crate skids remove paint in long intermittent tracks across the
        # horizontal crown. The vertical faces collect the runoff.
        x_edge = s.minimum(
            s.abs(s.sub(dx, 0.960)), s.abs(s.sub(dx, 0.860))
        )
        lip = s.band(s.z, -1.610, 0.004, 0.017)
        corner = s.fade(x_edge, 0.0015, 0.013)
        arris = s.maximum(
            s.product(lip, corner),
            s.product(lip, vertical, 0.87)
        )
        lower = s.band(s.z, -1.805, 0.004, 0.018)
        end_joint = s.band(dy, 0.785, 0.003, 0.014)

        crate_zone = s.smooth(
            s.sum(s.mul(broad, 0.59), s.mul(faded, 0.28),
                  s.mul(grain, 0.13)),
            0.435, 0.626
        )
        skid = s.noise(138.0, 2.5, 0.59, (1.0, 0.062, 0.55), 0.08)
        scrape = s.noise(325.0, 2.0, 0.54, (1.0, 0.035, 0.60))

        rub_zone = s.maximum(
            s.mul(up, 0.88), s.mul(arris, 0.98)
        )
        polish = s.product(
            rub_zone, crate_zone,
            s.add(0.47, s.mul(s.smooth(skid, 0.34, 0.66), 0.53))
        )
        scoring = s.product(
            rub_zone, crate_zone,
            s.maximum(
                s.smooth(scrape, 0.662, 0.765),
                s.mul(s.smooth(skid, 0.645, 0.73), 0.79)
            )
        )

        edge = s.maximum(arris, lower, end_joint)
        source = s.maximum(
            s.product(arris, s.inv(crate_zone), 0.89),
            s.product(lower, s.smooth(columns, 0.35, 0.62), 0.84),
            s.product(end_joint, s.smooth(faded, 0.35, 0.63), 0.77)
        )

        water_source = s.smooth(
            s.add(s.mul(drainage, 0.69), s.mul(fine_runs, 0.31)),
            0.46, 0.635
        )
        falling = s.product(
            s.smooth(s.z, -1.828, -1.691), vertical
        )
        wash = s.product(water_source, falling, 0.92)
        runoff = s.product(
            falling, s.smooth(fine_runs, 0.52, 0.674),
            s.smooth(columns, 0.51, 0.65), 0.67
        )

        corner_wet = s.maximum(
            s.band(s.z, -1.766, 0.010, 0.045),
            s.mul(end_joint, 0.92)
        )
        dirt = s.maximum(
            s.mul(corner_wet, 0.73),
            s.product(lower, vertical, 0.68)
        )

        salt = s.product(
            corner_wet,
            s.smooth(s.add(grain, s.mul(faded, 0.29)), 0.54, 0.79),
            0.82
        )
        slime = s.product(
            corner_wet, s.smooth(broad, 0.49, 0.65),
            s.smooth(grain, 0.34, 0.59), 0.44
        )
        wet = s.maximum(
            s.product(up, s.add(0.35, s.mul(faded, 0.61))),
            s.mul(wash, 0.92), s.mul(corner_wet, 0.82)
        )
        weld = s.sum(
            bead(s.add(s.z, 1.805)),
            s.mul(bead(s.sub(dy, 0.785)), 0.72)
        )
        repair = roller_patch(
            local_y, s.z, -0.195, -1.697, 0.250, 0.062, broad
        )
        chalk = 0.36

    elif kind == "rib":
        # Vertical webs, welded foundations and edge reinforcement.
        x_face = s.smooth(s.abs(s.nx), 0.45, 0.90)
        y_face = s.smooth(s.abs(s.ny), 0.45, 0.90)
        rib_y = s.minimum(
            s.abs(s.sub(dy, 0.607)), s.abs(s.sub(dy, 0.285))
        )
        rib_x = s.minimum(dx, s.abs(s.sub(dx, 0.625)))
        d = s.minimum(
            s.add(s.abs(s.sub(rib_y, 0.034)), s.mul(y_face, 0.080)),
            s.add(s.abs(s.sub(rib_x, 0.037)), s.mul(x_face, 0.080))
        )

        rib_edge = s.fade(d, 0.0015, 0.010)
        toe = s.band(s.z, -2.755, 0.003, 0.012)
        head = s.maximum(
            s.band(s.z, -1.807, 0.003, 0.019),
            s.band(s.z, -1.674, 0.003, 0.016)
        )
        base_z = s.sum(s.z, offset(broad, 0.077), offset(grain, 0.016))
        foot = s.fade(base_z, -2.844, -2.650)

        edge = s.maximum(rib_edge, toe, head)
        source = s.maximum(
            s.mul(toe, 0.89), s.mul(head, 0.67),
            s.product(rib_edge, s.smooth(columns, 0.39, 0.66), 0.81)
        )
        dirt = s.maximum(
            s.mul(foot, 0.90), s.mul(head, 0.50),
            s.product(rib_edge, drainage, 0.51)
        )
        wash = s.product(
            s.smooth(drainage, 0.43, 0.66),
            s.smooth(s.z, -2.77, -1.87), 0.65
        )
        runoff = s.product(wash, s.smooth(fine_runs, 0.5, 0.68), 0.76)
        slime = s.product(
            foot, s.smooth(
                s.add(grain, s.mul(broad, 0.31)), 0.484, 0.785
            )
        )
        salt = s.product(
            s.band(base_z, -2.710, 0.006, 0.061),
            s.smooth(grain, 0.37, 0.62), 0.60
        )
        weld = s.sum(
            bead(s.add(s.z, 2.755)),
            s.mul(bead(s.add(s.z, 1.807)), 0.68)
        )
        wet = s.maximum(s.mul(foot, 0.87), s.mul(wash, 0.70))
        chalk = 0.42

    elif kind == "cover":
        border = s.minimum(
            s.abs(s.sub(dx, 0.845)), s.abs(s.sub(dy, 0.768))
        )
        rim = s.fade(border, 0.003, 0.020)
        gutter = s.fade(border, 0.018, 0.105)

        bx = s.minimum(
            s.abs(s.sub(dx, 0.760)),
            s.abs(s.sub(dx, 0.280))
        )
        end_bolts = s.length(bx, s.sub(dy, 0.704))
        side_bolts = s.length(s.sub(dx, 0.760), s.sub(dy, 0.225))
        bolts = s.minimum(end_bolts, side_bolts)

        head_shadow = s.fade(bolts, 0.021, 0.057)
        washer = s.band(bolts, 0.026, 0.0015, 0.0034)

        saddle_d = s.maximum(
            s.sub(s.abs(s.sub(dx, 0.50)), 0.049),
            s.sub(s.abs(s.sub(dy, 0.62)), 0.044)
        )
        saddle_grime = s.fade(saddle_d, 0.002, 0.055)
        saddle_weld = s.band(saddle_d, 0.002, 0.0015, 0.004)

        # Warm corrosion is restricted to the bolt seats and weld toes.
        edge = s.maximum(rim, washer, saddle_weld)
        source = s.maximum(
            s.product(head_shadow, s.smooth(faded, 0.32, 0.61), 0.94),
            s.product(saddle_grime, s.smooth(grain, 0.37, 0.62), 0.78),
            s.product(rim, s.smooth(broad, 0.44, 0.65), 0.64)
        )
        dirt = s.maximum(
            s.mul(gutter, 0.71), s.mul(head_shadow, 0.80),
            s.mul(saddle_grime, 0.90)
        )
        salt = s.maximum(
            s.product(gutter, s.smooth(
                s.sum(s.mul(grain, 0.71), s.mul(faded, 0.29)),
                0.44, 0.65), 0.84),
            s.product(saddle_grime, s.smooth(flake, 0.46, 0.66), 0.55)
        )
        slime = s.product(
            gutter, s.smooth(broad, 0.52, 0.66),
            s.smooth(grain, 0.37, 0.66), 0.44
        )
        weld = s.sum(
            s.mul(bead(s.sub(saddle_d, 0.002)), 0.80),
            s.mul(washer, 0.70)
        )

        # Broad, shallow oil-canning of the plate and local depressions
        # at the clamping points.
        panel = s.product(
            s.fade(dx, 0.16, 0.835),
            s.fade(dy, 0.15, 0.760)
        )
        hollow = s.sum(
            s.product(-4.7, panel, s.add(0.75, s.mul(broad, 0.46))),
            s.mul(head_shadow, -0.65),
            offset(faded, 0.53)
        )

        walking = s.product(
            s.fade(dx, 0.30, 0.69), s.fade(dy, 0.32, 0.68),
            s.smooth(broad, 0.37, 0.65)
        )
        drag = s.noise(185.0, 2.5, 0.55, (0.070, 1.0, 0.8), 0.09)
        crossing = s.noise(245.0, 2.0, 0.57, (1.0, 0.085, 0.7))
        scoring = s.product(
            s.maximum(walking, s.mul(gutter, 0.25)),
            s.maximum(
                s.smooth(drag, 0.66, 0.76),
                s.mul(s.smooth(crossing, 0.68, 0.78), 0.58)
            )
        )
        polish = s.product(walking, s.smooth(faded, 0.37, 0.67), 0.42)

        # Uneven retained water over a slightly dished lid.
        pool = s.smooth(
            s.sum(s.mul(broad, 0.55), s.mul(faded, 0.23),
                  s.mul(panel, 0.22)),
            0.425, 0.615
        )
        wet = s.maximum(s.mul(pool, 0.86), s.mul(gutter, 0.85),
                        s.mul(head_shadow, 0.81))
        repair = s.maximum(
            roller_patch(local_x, local_y, -0.473, 0.209,
                         0.158, 0.235, faded),
            roller_patch(local_x, local_y, 0.203, -0.426,
                         0.241, 0.089, broad)
        )
        chalk = 0.58

    elif kind == "frame":
        dz = s.abs(s.add(s.z, 2.120))
        outer = s.abs(s.maximum(s.sub(dy, 0.445), s.sub(dz, 0.125)))
        inner = s.abs(s.maximum(s.sub(dy, 0.384), s.sub(dz, 0.084)))
        edge = s.fade(s.minimum(outer, inner), 0.0015, 0.012)
        lower = s.fade(s.z, -2.232, -2.166)

        corner_bolts = s.length(s.sub(dy, 0.411), s.sub(dz, 0.061))
        centre_bolts = s.length(dy, s.sub(dz, 0.103))
        fastener = s.fade(s.minimum(corner_bolts, centre_bolts),
                          0.013, 0.040)

        source = s.maximum(
            s.mul(fastener, 0.96),
            s.product(edge, s.smooth(faded, 0.43, 0.65), 0.72)
        )
        dirt = s.maximum(s.mul(lower, 0.73), s.mul(fastener, 0.76))
        salt = s.product(
            s.maximum(lower, s.mul(edge, 0.65)),
            s.smooth(s.add(grain, s.mul(faded, 0.23)), 0.50, 0.75),
            0.82
        )
        slime = s.product(lower, s.smooth(broad, 0.44, 0.65), 0.58)
        a, b = drip(s.sub(dy, 0.411), -2.060, 0.185, 0.013)
        runoff = a
        wash = b
        wet = s.maximum(s.mul(lower, 0.78), s.mul(wash, 0.72))
        contact = s.mul(s.band(ax, 1.156, 0.003, 0.008), 0.28)
        polish = s.product(contact, edge, s.smooth(grain, 0.48, 0.62))
        dark_joint = s.product(
            s.smooth(ax, 1.176, 1.193),
            s.fade(inner, 0.001, 0.015)
        )

    elif kind == "pipe":
        # The long header, risers and branch stubs have separate failure
        # sites shared in the same object-space finish.
        header = s.smooth(s.z, -0.700, -0.630)
        branch = s.product(
            s.band(s.z, -1.390, 0.098, 0.014),
            s.fade(ax, 2.877, 2.969)
        )
        riser = s.product(s.inv(header), s.inv(branch))
        collar = s.maximum(
            s.band(s.z, -1.182, 0.0016, 0.012),
            s.band(s.z, -1.126, 0.0016, 0.012),
            s.band(s.z, -0.794, 0.0016, 0.012),
            s.band(s.z, -0.738, 0.0016, 0.012)
        )
        root = s.band(s.z, -1.569, 0.003, 0.019)
        neck = s.band(s.z, -0.645, 0.002, 0.013)
        stub = s.band(ax, 2.510, 0.002, 0.019)
        tee = s.band(ax, 2.913, 0.003, 0.025)
        header_join = s.maximum(
            s.band(s.abs(s.add(s.y, 17.850)), 0.048, 0.002, 0.013),
            s.band(s.abs(s.add(s.y, 17.850)), 1.686, 0.002, 0.016)
        )
        underside = s.fade(s.nz, -0.89, -0.18)

        edge = s.maximum(
            s.mul(riser, s.maximum(collar, root)),
            s.mul(branch, s.maximum(stub, tee)),
            s.mul(header, header_join), neck
        )
        source = s.maximum(
            s.product(edge, s.smooth(faded, 0.34, 0.60), 0.92),
            s.product(underside, s.maximum(header, branch),
                      s.smooth(columns, 0.52, 0.67), 0.56)
        )
        dirt = s.maximum(
            s.mul(edge, 0.62),
            s.product(underside, s.maximum(header, branch), 0.74),
            s.product(riser, s.band(s.z, -1.526, 0.021, 0.087), 0.58)
        )

        flange_drip = s.maximum(
            s.product(s.smooth(s.z, -1.555, -1.274),
                      s.fade(s.z, -1.185, -1.173)),
            s.product(s.smooth(s.z, -1.121, -0.914),
                      s.fade(s.z, -0.796, -0.785))
        )
        wash = s.product(
            riser, flange_drip, s.smooth(drainage, 0.40, 0.64)
        )
        runoff = s.product(
            wash, s.smooth(columns, 0.43, 0.65),
            s.smooth(fine_runs, 0.39, 0.66), 0.94
        )
        salt = s.product(
            s.maximum(s.mul(edge, 0.76), s.mul(underside, 0.49)),
            s.smooth(s.add(grain, s.mul(faded, 0.23)), 0.515, 0.786)
        )
        weld = s.sum(
            s.product(riser, bead(s.add(s.z, 1.569))),
            s.product(branch, bead(s.sub(ax, 2.513))),
            s.product(header, bead(s.add(s.z, 0.643)), 0.62)
        )
        wet = s.maximum(s.mul(underside, 0.73), s.mul(wash, 0.77),
                        s.mul(edge, 0.54))
        chalk = s.mul(up, 0.75)
        repair = s.product(
            header, s.band(s.y, -18.423, 0.233, 0.016),
            s.smooth(faded, 0.29, 0.61)
        )

    elif kind == "wheel":
        radius = s.length(local_y, s.add(s.z, 0.960))
        rim = s.smooth(radius, 0.151, 0.178)
        hub = s.fade(radius, 0.034, 0.067)
        grip = s.smooth(
            s.sum(s.mul(broad, 0.49), s.mul(grain, 0.31),
                  s.mul(flake, 0.20)), 0.422, 0.629
        )
        edge = s.maximum(s.mul(rim, 0.76), s.mul(hub, 0.46))
        polish = s.product(rim, grip, 0.94)
        source = s.maximum(
            s.product(hub, s.smooth(faded, 0.34, 0.64), 0.88),
            s.product(rim, s.inv(grip), s.smooth(grain, 0.5, 0.67), 0.67)
        )
        dirt = s.maximum(s.mul(hub, 0.78),
                         s.product(rim, s.inv(grip), 0.29))
        wet = s.maximum(s.mul(hub, 0.50), s.mul(rim, 0.31))
        scoring = s.product(rim, grip, s.smooth(grit, 0.66, 0.78), 0.45)

    elif kind == "cast":
        # Compressed seals are represented on the uninterrupted cylindrical
        # surfaces of the flange pairs and central header coupling.
        lower_seal = s.product(
            s.band(s.z, -1.1545, 0.0030, 0.0015),
            s.smooth(ax, 2.865, 2.893)
        )
        upper_seal = s.product(
            s.band(s.z, -0.7655, 0.0030, 0.0015),
            s.smooth(ax, 2.865, 2.893)
        )
        branch_seal = s.product(
            s.band(ax, 2.4835, 0.0030, 0.0014),
            s.band(s.z, -1.390, 0.120, 0.008)
        )
        central_seal = s.product(
            s.band(s.y, -17.850, 0.0036, 0.0013),
            s.band(s.z, -0.560, 0.114, 0.008)
        )
        seal = s.maximum(lower_seal, upper_seal, branch_seal, central_seal)

        flange_edges = s.maximum(
            s.band(s.z, -1.182, 0.002, 0.009),
            s.band(s.z, -1.126, 0.002, 0.009),
            s.band(s.z, -0.794, 0.002, 0.009),
            s.band(s.z, -0.738, 0.002, 0.009),
            s.band(ax, 2.450, 0.002, 0.009),
            s.band(ax, 2.510, 0.002, 0.009)
        )
        foot = s.band(s.z, -1.594, 0.013, 0.043)
        edge = s.maximum(flange_edges, s.mul(foot, 0.75))
        source = s.maximum(
            s.product(edge, s.smooth(faded, 0.34, 0.65), 0.88),
            s.product(foot, s.smooth(grain, 0.44, 0.64), 0.79)
        )
        dirt = s.maximum(
            s.mul(foot, 0.80), s.mul(seal, 0.94),
            s.mul(s.fade(s.nz, -0.81, 0.05), 0.41)
        )
        salt = s.product(
            s.maximum(edge, s.mul(foot, 0.8)),
            s.smooth(grain, 0.45, 0.67), 0.61
        )
        wet = s.maximum(s.mul(foot, 0.81), s.mul(seal, 0.75),
                        s.mul(faded, 0.64))
        dark_joint = s.mul(seal, 0.94)

    elif kind == "hand":
        foot = s.band(dx, 0.500, 0.040, 0.075)
        grip = s.product(
            s.fade(dx, 0.310, 0.500),
            s.smooth(faded, 0.28, 0.56)
        )
        brushed = s.noise(265.0, 2.0, 0.53, (0.046, 1.0, 1.0))
        scoring = s.product(grip, s.smooth(brushed, 0.645, 0.76), 0.79)
        polish = s.maximum(s.mul(grip, 0.91), s.mul(up, 0.34))
        dirt = s.mul(foot, 0.81)
        edge = s.mul(foot, 0.48)
        source = s.product(foot, s.smooth(grain, 0.48, 0.68), 0.77)
        salt = s.product(foot, s.smooth(flake, 0.46, 0.65), 0.39)
        wet = s.maximum(s.mul(foot, 0.69), s.mul(faded, 0.55))

    elif kind in ("bolt", "brass"):
        face_top = s.maximum(up, s.smooth(s.abs(s.nx), 0.82, 0.99))
        contact = s.smooth(faded, 0.37, 0.64)
        polish = s.product(face_top, contact, 0.37)
        edge = s.mul(s.inv(face_top), 0.50)
        source = s.product(
            s.inv(s.mul(face_top, 0.73)),
            s.smooth(grain, 0.40, 0.65),
            0.78 if kind == "bolt" else 0.12
        )
        dirt = s.product(s.inv(s.mul(face_top, 0.70)), 0.54)
        wet = s.mul(faded, 0.68)

    # Maintenance coats and chalking change hue gently over the large plates.
    base = s.mix(rgba(rgb, 0.81), rgba(rgb, 1.17), broad, 8)
    weathered = tuple(
        min(1.0, v * f + 0.012)
        for v, f in zip(rgb, (1.105, 1.095, 1.055))
    ) + (1.0,)
    base = s.mix(
        base, weathered,
        s.product(s.maximum(chalk, 0.20), s.smooth(faded, 0.26, 0.67)),
        8
    )
    repair_colour = tuple(
        min(1.0, v * f)
        for v, f in zip(rgb, (0.90, 0.965, 1.015))
    ) + (1.0,)
    base = s.mix(base, repair_colour, s.mul(repair, 0.85), 9)

    # Failure of coating adhesion requires a physical source. There is no
    # unrestricted rust-speckle layer over the panels.
    failure_noise = s.sum(
        s.mul(faded, 0.35), s.mul(grain, 0.39),
        s.mul(flake, 0.21), s.mul(grit, 0.05)
    )
    vulnerable = s.maximum(source, s.mul(edge, 0.61))
    failure = s.add(failure_noise, s.mul(vulnerable, 0.255))

    primer = s.product(
        vulnerable, s.smooth(failure, 0.560, 0.685),
        s.inv(s.mul(polish, 0.83))
    )
    broken = s.product(
        vulnerable, s.smooth(failure, 0.637, 0.752),
        s.inv(s.mul(polish, 0.88))
    )
    rust = s.product(
        broken, s.smooth(
            s.add(s.mul(grain, 0.60), s.mul(faded, 0.40)),
            0.32, 0.59
        )
    )

    if kind in ("hand", "bolt", "brass"):
        primer = 0.0
        rust = s.mul(rust, 0.52 if kind != "brass" else 0.09)

    hand_metal = s.maximum(
        s.product(polish, s.smooth(flake, 0.29, 0.64)),
        s.mul(scoring, 0.94)
    )
    bare = s.maximum(hand_metal, s.product(broken, s.inv(rust), 0.35))

    rust_colour = s.mix(
        (0.041, 0.014, 0.006, 1.0),
        (0.246, 0.069, 0.018, 1.0),
        s.smooth(s.add(s.mul(grain, 0.70), s.mul(flake, 0.30)),
                 0.29, 0.70), 9
    )
    wet_rust = s.mix(
        rust_colour, (0.066, 0.024, 0.009, 1.0),
        s.mul(wet, 0.54), 10
    )
    steel = s.mix(
        (0.161, 0.190, 0.196, 1.0),
        (0.492, 0.522, 0.526, 1.0),
        s.add(s.mul(grain, 0.58), s.mul(polish, 0.42)), 9
    )
    if kind == "brass":
        steel = s.mix(
            (0.167, 0.088, 0.027, 1.0),
            (0.494, 0.303, 0.092, 1.0), grain, 9
        )

    base = s.mix(base, (0.128, 0.054, 0.031, 1.0), primer, 10)
    base = s.mix(base, steel, bare, 10)
    base = s.mix(base, wet_rust, rust, 11)

    # Water stains remain much less opaque than deposits at their source.
    base = s.mix(base, (0.039, 0.048, 0.042, 1.0),
                 s.mul(wash, 0.24), 11)
    base = s.mix(base, (0.127, 0.049, 0.019, 1.0),
                 s.mul(runoff, 0.72), 12)
    base = s.mix(base, (0.019, 0.025, 0.022, 1.0),
                 s.mul(dirt, 0.51), 12)

    algae_colour = s.mix(
        (0.014, 0.026, 0.011, 1.0),
        (0.053, 0.080, 0.029, 1.0), grain, 12
    )
    base = s.mix(base, algae_colour, s.mul(slime, 0.90), 13)

    mineral = s.mix(
        (0.292, 0.321, 0.288, 1.0),
        (0.714, 0.726, 0.651, 1.0),
        s.add(s.mul(grain, 0.67), s.mul(grit, 0.33)), 12
    )
    base = s.mix(base, mineral, s.mul(salt, 0.82), 13)

    # Wet enamel deepens in colour, particularly in standing water.
    wet_colour = s.mix(base, (0.008, 0.014, 0.014, 1.0),
                       s.mul(wet, 0.145), 14)
    seal_colour = s.mix(
        (0.006, 0.008, 0.007, 1.0),
        (0.030, 0.034, 0.030, 1.0), grain, 14
    )
    base = s.mix(wet_colour, seal_colour, dark_joint, 15)
    base = s.mix(base, seal_colour, seal, 16)

    contamination = s.maximum(
        rust, s.mul(runoff, 0.83), salt, slime,
        s.mul(dirt, 0.65), dark_joint, seal
    )
    metallic = s.product(
        s.maximum(metal, s.mul(bare, 0.95)),
        s.sub(1.0, s.mul(contamination, 0.96))
    )

    roughness = s.sum(
        rough,
        offset(grain, 0.135),
        offset(grit, 0.069),
        s.mul(s.maximum(rust, salt), 0.225),
        s.mul(chalk, 0.047),
        s.mul(repair, -0.045),
        s.mul(wet, -0.240),
        s.mul(polish, -0.130),
        s.mul(slime, -0.075)
    )
    roughness = s.maximum(0.135, s.minimum(0.92, roughness))
    roughness = s.add(s.mul(roughness, s.inv(seal)),
                      s.mul(seal, 0.47))

    # Heights are approximately millimetres. Broad elastic plate deflection
    # is kept separate from the much smaller paint and corrosion relief.
    relief = s.sum(
        hollow, weld,
        offset(grit, 0.095),
        offset(flake, 0.115),
        offset(grain, 0.080),
        s.mul(primer, -0.13),
        s.mul(broken, -0.32),
        s.product(rust, flake, 0.56),
        s.mul(salt, 0.32),
        s.mul(scoring, -0.20),
        s.mul(repair, 0.085),
        s.mul(seal, -0.55)
    )
    return s.finish(base, metallic, roughness, relief, 0.56, 0.001)


def dark_finish(name, rgb, recess=False):
    s = Surface(name, rgb)
    broad = s.noise(4.2, 3.5, 0.61)
    grain = s.noise(46.0, 3.0, 0.64)
    grit = s.noise(280.0, 2.0, 0.66)

    col = s.mix(rgba(rgb, 0.68), rgba(rgb, 1.38), broad)
    roughness = s.add(0.48, s.mul(grain, 0.17))
    relief = s.add(s.mul(grain, 0.15), s.mul(grit, 0.072))

    if recess:
        # Opaque, wet internal backing behind the open inspection throat.
        streak = s.noise(36.0, 3.0, 0.62, (1.0, 1.0, 0.105))
        water_z = s.sum(
            s.z, s.mul(s.sub(broad, 0.5), 0.018),
            s.mul(s.sub(grain, 0.5), 0.004)
        )
        tide = s.band(water_z, -2.109, 0.0018, 0.0055)
        below = s.fade(water_z, -2.114, -2.104)
        weed = s.product(below, s.smooth(streak, 0.39, 0.66))
        col = s.mix(col, (0.009, 0.026, 0.020, 1.0), below)
        col = s.mix(col, (0.038, 0.057, 0.019, 1.0),
                    s.mul(weed, 0.72))
        col = s.mix(col, (0.225, 0.242, 0.185, 1.0),
                    s.mul(tide, s.smooth(grain, 0.35, 0.61)))
        roughness = s.sub(0.405, s.mul(below, 0.21))
        relief = s.add(relief, s.mul(tide, 0.36))
    else:
        # Old compressed rubber, edged with trapped brine and fine checking.
        cracks = s.noise(
            180.0, 2.5, 0.60, (1.0, 1.0, 0.18), 0.20
        )
        checking = s.product(
            s.smooth(cracks, 0.665, 0.755),
            s.smooth(broad, 0.39, 0.65)
        )
        brine = s.product(
            s.smooth(grain, 0.50, 0.69),
            s.smooth(broad, 0.40, 0.66)
        )
        col = s.mix(col, (0.003, 0.005, 0.004, 1.0), checking)
        col = s.mix(col, (0.167, 0.180, 0.150, 1.0),
                    s.mul(brine, 0.46))
        roughness = s.sub(roughness, s.mul(broad, 0.19))
        relief = s.sum(relief, s.mul(checking, -0.32),
                       s.mul(brine, 0.15))

    return s.finish(col, 0.025, roughness, relief, 0.46, 0.001)


WALL = marine_finish(
    "Well | weathered welded side plating",
    (0.106, 0.157, 0.163), 0.075, 0.545, "wall"
)
END = marine_finish(
    "Well | transverse bulkheads",
    (0.119, 0.172, 0.173), 0.080, 0.545, "end"
)
RIB = marine_finish(
    "Well | reinforcement and foundations",
    (0.091, 0.139, 0.143), 0.095, 0.535, "rib"
)
RAIL = marine_finish(
    "Well | wet crate-worn coaming",
    (0.112, 0.165, 0.166), 0.095, 0.490, "rail"
)
COVER = marine_finish(
    "Well | worn grey hatch enamel",
    (0.238, 0.277, 0.267), 0.090, 0.510, "cover"
)
FRAME = marine_finish(
    "Well | inspection port casting",
    (0.136, 0.172, 0.166), 0.245, 0.490, "frame"
)
PIPE = marine_finish(
    "Circulation | aged orange buff enamel",
    (0.452, 0.190, 0.053), 0.085, 0.500, "pipe"
)
CAST = marine_finish(
    "Circulation | weathered iron and flange seals",
    (0.054, 0.073, 0.076), 0.430, 0.490, "cast"
)
WHEEL = marine_finish(
    "Circulation | hand-worn oxide red",
    (0.285, 0.042, 0.019), 0.100, 0.475, "wheel"
)
HAND = marine_finish(
    "Well | rubbed galvanised lifting bars",
    (0.251, 0.283, 0.279), 0.830, 0.390, "hand"
)
BOLT = marine_finish(
    "Fasteners | aged zinc and steel",
    (0.183, 0.210, 0.201), 0.760, 0.445, "bolt"
)
BRASS = marine_finish(
    "Circulation | tarnished valve spindle",
    (0.292, 0.167, 0.054), 0.770, 0.425, "brass"
)
GASKET = dark_finish(
    "Well | checked compressed rubber",
    (0.012, 0.016, 0.014)
)
RECESS = dark_finish(
    "Well | wet inspection recess",
    (0.006, 0.012, 0.011), True
)


# ---------------------------------------------------------------------------
# Closed-solid mesh construction
# ---------------------------------------------------------------------------

vertices = []
faces = []
face_materials = []
face_details = []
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
    face_materials.append(mat)
    face_details.append(float(detail))
    face_normals.append(normals)


def xyz(axis, t, u, v):
    if axis == 0:
        return (t, u, v)
    if axis == 1:
        return (v, t, u)
    return (u, v, t)


def section_area(points):
    return sum(
        points[i][0] * points[(i + 1) % len(points)][1]
        - points[(i + 1) % len(points)][0] * points[i][1]
        for i in range(len(points))
    )


def prism(axis, lo, hi, outline, mat, detail=0.5,
          cap_low=None, cap_high=None):
    if lo > hi:
        lo, hi = hi, lo
    outline = list(outline)
    if section_area(outline) < 0.0:
        outline.reverse()

    n = len(outline)
    lower = [vertex(xyz(axis, lo, u, v)) for u, v in outline]
    upper = [vertex(xyz(axis, hi, u, v)) for u, v in outline]

    face(reversed(lower), mat, detail if cap_low is None else cap_low)
    face(upper, mat, detail if cap_high is None else cap_high)

    for i in range(n):
        j = (i + 1) % n
        face((lower[i], lower[j], upper[j], upper[i]), mat, detail)


def box(x0, x1, y0, y1, z0, z1, mat, detail=0.5,
        top=None, bottom=None):
    prism(
        2, z0, z1,
        [(x0, y0), (x1, y0), (x1, y1), (x0, y1)],
        mat, detail, bottom, top
    )


def path_solid(axis, profiles, mat, detail=0.5,
               bands=None, closed=False, end_details=None):
    rings = []
    for t, outline in profiles:
        assert section_area(outline) > 0.0
        rings.append([vertex(xyz(axis, t, u, v)) for u, v in outline])

    n = len(rings[0])
    assert all(len(r) == n for r in rings)

    if not closed:
        d0, d1 = end_details if end_details else (detail, detail)
        face(reversed(rings[0]), mat, d0)
        face(rings[-1], mat, d1)

    count = len(rings) if closed else len(rings) - 1
    for k in range(count):
        a = rings[k]
        b = rings[(k + 1) % len(rings)]
        material = bands[k] if bands is not None else mat
        for i in range(n):
            j = (i + 1) % n
            face((a[i], a[j], b[j], b[i]), material, detail)


def rect8(cx, cy, hx, hy, bevel):
    return [
        (cx - hx + bevel, cy - hy),
        (cx + hx - bevel, cy - hy),
        (cx + hx, cy - hy + bevel),
        (cx + hx, cy + hy - bevel),
        (cx + hx - bevel, cy + hy),
        (cx - hx + bevel, cy + hy),
        (cx - hx, cy + hy - bevel),
        (cx - hx, cy - hy + bevel)
    ]


def round_rect(cx, cy, hx, hy, radius, steps=3):
    result = []
    for sx, sy, a0 in (
        (1, 1, 0.0),
        (-1, 1, PI * 0.5),
        (-1, -1, PI),
        (1, -1, PI * 1.5)
    ):
        for j in range(steps + 1):
            a = a0 + 0.5 * PI * j / steps
            result.append((
                cx + sx * (hx - radius) + radius * cos(a),
                cy + sy * (hy - radius) + radius * sin(a)
            ))
    return result


def normalise2(a, b):
    length = math.hypot(a, b)
    return (a / length, b / length)


def turned(axis, u, v, profile, n, mat, detail=0.5,
           bands=None, cap_mats=None, phase=0.0,
           smooth=True, end_details=None, blend_rings=()):
    # Axial cross-sections may contain real shoulders. The analytical
    # normals smooth each cylinder independently from its flat end faces.
    circles = [
        (cos(phase + TAU * i / n), sin(phase + TAU * i / n))
        for i in range(n)
    ]
    rings = [
        [vertex(xyz(axis, t, u + r * c, v + r * sn))
         for c, sn in circles]
        for t, r in profile
    ]

    cap0, cap1 = cap_mats if cap_mats else (mat, mat)
    d0, d1 = end_details if end_details else (detail, detail)
    face(reversed(rings[0]), cap0, d0)
    face(rings[-1], cap1, d1)

    slopes = []
    for k in range(len(profile) - 1):
        t0, r0 = profile[k]
        t1, r1 = profile[k + 1]
        assert t1 >= t0
        slopes.append(normalise2(-(r1 - r0), t1 - t0))

    def slope_for(k, ring_index):
        result = slopes[k]
        if (ring_index in blend_rings and
                0 < ring_index < len(profile) - 1):
            a = slopes[ring_index - 1]
            b = slopes[ring_index]
            if a[1] > 0.0 and b[1] > 0.0:
                result = normalise2(a[0] + b[0], a[1] + b[1])
        return result

    for k in range(len(profile) - 1):
        material = bands[k] if bands is not None else mat
        dt = profile[k + 1][0] - profile[k][0]
        bottom_normals = None
        top_normals = None

        if smooth and dt > 1.0e-9:
            a0, r0 = slope_for(k, k)
            a1, r1 = slope_for(k, k + 1)
            bottom_normals = [
                xyz(axis, a0, c * r0, sn * r0) for c, sn in circles
            ]
            top_normals = [
                xyz(axis, a1, c * r1, sn * r1) for c, sn in circles
            ]

        for i in range(n):
            j = (i + 1) % n
            normals = None
            if bottom_normals is not None:
                normals = (
                    bottom_normals[i], bottom_normals[j],
                    top_normals[j], top_normals[i]
                )
            face(
                (rings[k][i], rings[k][j],
                 rings[k + 1][j], rings[k + 1][i]),
                material, detail, normals
            )


def hex_head(axis, u, v, lo, hi, radius, mat=BOLT, detail=1.0):
    turned(
        axis, u, v, [(lo, radius), (hi, radius)],
        6, mat, detail, phase=random.uniform(0.0, PI / 3.0),
        smooth=False
    )


def wheel_rim(x, y, z, major, minor, sections=28, sides=6):
    rings = []
    normals = []

    for i in range(sections):
        a = TAU * i / sections
        ca, sa = cos(a), sin(a)
        ring = []
        ring_normals = []
        for j in range(sides):
            b = TAU * j / sides + PI / 6.0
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
            face(
                (rings[i][j], rings[ni][j],
                 rings[ni][nj], rings[i][nj]),
                WHEEL, 1.0,
                (normals[i][j], normals[ni][j],
                 normals[ni][nj], normals[i][nj])
            )


# ---------------------------------------------------------------------------
# Tank fabrication
# ---------------------------------------------------------------------------

def tank_shell(ylo, yhi, exposed_end):
    # The tank shell penetrates the end plates and supporting bars.
    box(
        1.210, 3.070, ylo + 0.020, yhi - 0.020,
        -2.835, -1.765, WALL, 0.78, top=0.48, bottom=0.15
    )

    # Transverse closure plates with broken upper corners.
    for yc in (ylo, yhi):
        prism(0, 1.190, 3.090, [
            (yc - 0.050, -2.850),
            (yc + 0.050, -2.850),
            (yc + 0.050, -1.617),
            (yc + 0.040, -1.607),
            (yc - 0.040, -1.607),
            (yc - 0.050, -1.617)
        ], END, 0.66, 0.95, 0.30)

    # The longitudinal coamings terminate inside the transverse plates.
    for x0, x1, d in (
        (1.180, 1.280, 1.0),
        (3.000, 3.100, 0.62)
    ):
        cross = [
            (-1.810, x0),
            (-1.810, x1),
            (-1.620, x1),
            (-1.610, x1 - 0.010),
            (-1.610, x0 + 0.010),
            (-1.620, x0)
        ]
        prism(1, ylo + 0.032, yhi - 0.032, cross, RAIL, d)

    # Continuous foundation bars.
    box(
        1.185, 1.228, ylo + 0.035, yhi - 0.035,
        -2.829, -2.755, RIB, 0.90, bottom=0.20
    )
    box(
        3.052, 3.095, ylo + 0.035, yhi - 0.035,
        -2.829, -2.755, RIB, 0.30, bottom=0.15
    )

    for yc, direction in ((ylo, -1), (yhi, 1)):
        a = yc + direction * 0.038
        b = yc + direction * 0.072
        box(
            1.218, 3.062, min(a, b), max(a, b),
            -2.839, -2.755, RIB, 0.48, bottom=0.15
        )
        a = yc + direction * 0.041
        b = yc + direction * 0.070
        box(
            1.216, 3.064, min(a, b), max(a, b),
            -1.674, -1.621, RAIL, 0.68, top=0.88
        )

    # Aisle-side stiffeners with true bevels on the exposed vertical edges.
    for y, top in (
        (-0.607, -1.791), (0.607, -1.791),
        (-0.285, -2.232), (0.285, -2.232)
    ):
        section = [
            (1.186, y - 0.027),
            (1.193, y - 0.034),
            (1.222, y - 0.034),
            (1.222, y + 0.034),
            (1.193, y + 0.034),
            (1.186, y + 0.027)
        ]
        prism(2, -2.769, top, section, RIB, 1.0, 0.27, 0.72)

    # Less exposed outboard webs.
    for y in (-0.607, 0.607):
        box(
            3.058, 3.092, y - 0.034, y + 0.034,
            -2.768, -1.791, RIB, 0.30
        )

    # Vertical transverse stiffeners with eased working edges.
    yc = yhi if exposed_end > 0 else ylo
    direction = exposed_end
    for x in (1.515, 2.140, 2.765):
        inner = yc + direction * 0.037
        outer = yc + direction * 0.072
        bevel = yc + direction * 0.065
        section = [
            (x - 0.037, inner),
            (x - 0.037, bevel),
            (x - 0.030, outer),
            (x + 0.030, outer),
            (x + 0.037, bevel),
            (x + 0.037, inner)
        ]
        prism(
            2, -2.769, -1.660, section, RIB,
            0.81 if exposed_end < 0 else 0.57, 0.23, 0.61
        )


def sight_port():
    z = -2.120

    # Solid annular frame. Every band is closed around the inspection
    # throat, with independent outer and inner bevels.
    profile = [
        (1.156, rect8(0.0, z, 0.437, 0.117, 0.028)),
        (1.163, rect8(0.0, z, 0.445, 0.125, 0.031)),
        (1.218, rect8(0.0, z, 0.445, 0.125, 0.031)),
        (1.218, rect8(0.0, z, 0.377, 0.077, 0.019)),
        (1.167, rect8(0.0, z, 0.377, 0.077, 0.019)),
        (1.156, rect8(0.0, z, 0.387, 0.087, 0.023))
    ]
    path_solid(
        0, profile, FRAME, 1.0,
        bands=[FRAME, FRAME, FRAME, CAST, FRAME, FRAME],
        closed=True
    )

    # A recessed opaque interior leaves the throat visibly open.
    box(
        1.191, 1.216, -0.405, 0.405,
        z - 0.099, z + 0.099, RECESS, 1.0
    )

    for y in (-0.411, 0.411):
        for dz in (-0.061, 0.061):
            hex_head(0, y, z + dz, 1.141, 1.164, 0.0145)
    for dz in (-0.103, 0.103):
        hex_head(0, 0.0, z + dz, 1.143, 1.164, 0.0130)


def hatch():
    # The projecting rubber edge remains visible below the plate.
    prism(
        2, -1.773, -1.754,
        rect8(2.14, 0.0, 0.851, 0.774, 0.065),
        GASKET, 0.82, 0.16, 0.67
    )

    # Rolled rectangular lift-out manhole cover.
    path_solid(2, [
        (-1.758, round_rect(2.14, 0.0, 0.845, 0.768, 0.066)),
        (-1.743, round_rect(2.14, 0.0, 0.845, 0.768, 0.066)),
        (-1.737, round_rect(2.14, 0.0, 0.839, 0.762, 0.060))
    ], COVER, 1.0, end_details=(0.20, 1.0))

    # The slightly varied bolt clocking is intentional.
    for sx in (-1, 1):
        for y in (-0.704, -0.225, 0.225, 0.704):
            hex_head(
                2, 2.14 + sx * 0.760, y,
                -1.742, -1.715, 0.0225
            )
        for y in (-0.704, 0.704):
            hex_head(
                2, 2.14 + sx * 0.280, y,
                -1.742, -1.715, 0.0225
            )

    # Welded saddles lift the round bars clear of the cover. The feet
    # penetrate the bars and lid sufficiently to close every joint.
    for y in (-0.620, 0.620):
        for x in (1.640, 2.640):
            box(
                x - 0.049, x + 0.049,
                y - 0.044, y + 0.044,
                -1.744, -1.683, CAST, 0.96,
                top=0.90, bottom=0.20
            )

        turned(
            0, y, -1.678,
            [
                (1.560, 0.0275),
                (1.5675, 0.035),
                (2.7125, 0.035),
                (2.720, 0.0275)
            ],
            12, HAND, 1.0, phase=PI / 12.0,
            blend_rings=(1, 2)
        )


# ---------------------------------------------------------------------------
# Circulation and flooding manifolds
# ---------------------------------------------------------------------------

def manifold():
    global station
    station = 0.0

    centre = -17.850
    ends = (centre - 1.750, centre + 1.750)

    # Continuous 180 mm header with smoothly shaded cylindrical walls.
    turned(
        1, -0.560, 3.010,
        [(ends[0] + 0.030, 0.090),
         (ends[1] - 0.030, 0.090)],
        20, PIPE, 0.53, phase=PI / 20.0,
        end_details=(0.20, 0.20)
    )

    # Closed end sockets with a genuine relieved outer edge.
    for end, direction in ((ends[0], -1), (ends[1], 1)):
        section = [
            (end - direction * 0.064, 0.107),
            (end - direction * 0.010, 0.107),
            (end, 0.095)
        ]
        if direction < 0:
            section.reverse()
        turned(
            1, -0.560, 3.010, section,
            18, CAST, 0.55, phase=PI / 18.0,
            blend_rings=(1,)
        )

    # The compression seam is baked into the middle of this coupling.
    turned(
        1, -0.560, 3.010,
        [(centre - 0.048, 0.114), (centre + 0.048, 0.114)],
        16, CAST, 0.60, phase=PI / 16.0
    )


def riser():
    x = 3.010

    # A fabricated tapered mounting shoe carries the entire valve foot.
    # Its lower portion is welded through the outboard tank coaming.
    prism(
        1, -0.122, 0.122,
        [
            (-1.701, 3.004),
            (-1.637, 2.889),
            (-1.597, 2.889),
            (-1.597, 3.126),
            (-1.632, 3.126),
            (-1.686, 3.084)
        ],
        CAST, 0.68, 0.51, 0.51
    )

    # The casting and flange shoulders are one continuous turned solid.
    # Gasket seams share the cast material's object-space coordinates.
    profile = [
        (-1.617, 0.116),
        (-1.570, 0.116),
        (-1.570, 0.103),
        (-1.182, 0.103),
        (-1.182, 0.128),
        (-1.126, 0.128),
        (-1.126, 0.104),
        (-1.054, 0.104),
        (-0.999, 0.124),
        (-0.921, 0.124),
        (-0.866, 0.104),
        (-0.794, 0.104),
        (-0.794, 0.128),
        (-0.738, 0.128),
        (-0.738, 0.103),
        (-0.683, 0.085),
        (-0.560, 0.085)
    ]

    bands = [
        CAST, CAST, PIPE,
        CAST, CAST, CAST,
        PIPE, PIPE, PIPE, PIPE, PIPE,
        CAST, CAST, CAST,
        PIPE, PIPE
    ]

    turned(
        2, x, 0.0, profile, 16, PIPE, 0.71,
        bands=bands, cap_mats=(CAST, PIPE),
        phase=PI / 16.0, end_details=(0.20, 0.20),
        blend_rings=(7, 8, 9, 10, 15)
    )

    # Hexagonal flange fasteners embedded in the upper flange faces.
    for z0, z1, phase in (
        (-1.130, -1.110, PI / 6.0),
        (-0.742, -0.722, 0.0)
    ):
        for i in range(6):
            a = phase + TAU * i / 6.0
            hex_head(
                2, x + 0.1145 * cos(a), 0.1145 * sin(a),
                z0, z1, 0.0095, BOLT, 0.78
            )

    # Blind-flanged service connection. The stub terminates inside the
    # riser bore envelope and the cap has a physical front chamfer.
    turned(
        0, 0.0, -1.390,
        [
            (2.450, 0.113),
            (2.457, 0.120),
            (2.510, 0.120),
            (2.510, 0.095),
            (3.010, 0.095)
        ],
        16, PIPE, 0.82,
        bands=[CAST, CAST, CAST, PIPE],
        cap_mats=(CAST, PIPE), phase=PI / 16.0,
        end_details=(0.94, 0.20), blend_rings=(1,)
    )

    for i in range(6):
        a = TAU * i / 6.0 + PI / 6.0
        hex_head(
            0, 0.092 * cos(a), -1.390 + 0.092 * sin(a),
            2.431, 2.455, 0.014, BOLT, 0.90
        )


def handwheel():
    z = -0.960

    # Cast gland, spindle, wheel boss and flared bonnet.
    turned(
        0, 0.0, z,
        [
            (2.767, 0.043),
            (2.812, 0.043),
            (2.812, 0.021),
            (2.846, 0.021),
            (2.846, 0.050),
            (2.863, 0.050),
            (2.904, 0.073),
            (2.953, 0.073)
        ],
        12, CAST, 0.94,
        bands=[WHEEL, WHEEL, BRASS, BRASS, CAST, CAST, CAST],
        cap_mats=(WHEEL, CAST), phase=PI / 12.0,
        end_details=(1.0, 0.20), blend_rings=(5, 6)
    )

    hex_head(0, 0.0, z, 2.751, 2.775, 0.026, BRASS, 1.0)

    wheel_rim(2.790, 0.0, z, 0.180, 0.0195, 28, 6)

    # Tapered spokes overlap the hub and the inner half of the rolled rim.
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
# Assemble both banks in the vessel's original coordinate system.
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
# Single static mesh and face-domain texture allocation.
# ---------------------------------------------------------------------------

triangle_count = sum(len(f) - 2 for f in faces)
assert triangle_count <= 12000, (
    "NorthboundWells triangle budget exceeded: %d" % triangle_count
)

mesh = bpy.data.meshes.new("NorthboundWells")
mesh.from_pydata(vertices, [], faces)
mesh.update(calc_edges=True)

for material in MATERIALS:
    mesh.materials.append(material)

detail = mesh.attributes.new(name="detail", type="FLOAT", domain="FACE")

weights = []
custom_normals = [(0.0, 0.0, 0.0)] * len(mesh.loops)

for index, poly in enumerate(mesh.polygons):
    mat_index = face_materials[index]
    poly.material_index = mat_index

    normals = face_normals[index]
    poly.use_smooth = normals is not None

    if normals is not None:
        for loop_index, normal in zip(poly.loop_indices, normals):
            custom_normals[loop_index] = normal

    value = face_details[index]
    centre = poly.center
    normal = poly.normal
    ax = abs(centre.x)

    # The outer faces, undersides and narrow inter-tank spaces receive
    # fewer texels than the aisle, covers, controls and lifting bars.
    if normal.z < -0.90:
        value = min(value, 0.25)

    if centre.z < -2.81 and normal.z < -0.10:
        value = min(value, 0.15)

    if ax > 3.065 and normal.x * centre.x > 0.0:
        value = min(value, 0.30)

    if -18.03 < centre.y < -17.69 and abs(normal.y) > 0.80:
        value = min(value, 0.28)

    if (ax < 1.235 and normal.x * centre.x < -0.40
            and normal.z > -0.65):
        value = 1.0

    if (mat_index in (COVER, HAND, WHEEL, FRAME, RECESS)
            and normal.z > -0.65):
        value = 1.0

    if (mat_index == RAIL and normal.z > 0.45
            and ax < 2.95):
        value = 1.0

    if (mat_index == BOLT and centre.z > -1.76
            and ax < 2.94 and normal.z > -0.65):
        value = 1.0

    if mat_index == PIPE and centre.z > -0.69:
        value = min(value, 0.50)

    weights.append(max(0.15, min(1.0, value)))

detail.data.foreach_set("value", weights)
mesh.normals_split_custom_set(custom_normals)
mesh.update()
mesh.calc_loop_triangles()

assert len(mesh.loop_triangles) <= 12000
assert len(mesh.uv_layers) == 0
assert min(abs(v.co.x) for v in mesh.vertices) > 0.95
assert abs(min(v.co.z for v in mesh.vertices) + 2.85) < 0.00001
assert all(0 <= p.material_index < len(MATERIALS) for p in mesh.polygons)

obj = bpy.data.objects.new("NorthboundWells", mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

# Where people look at this section from: low corner, high corner, how closely (1 is near). build.py leaves out what nobody can see.
EYES = [
    ((-2.9, -19.7, -2.3), (2.9, -15.8, -0.6), 1),    # wells
    ((-2.7, -15.4, -2.3), (2.7, -10.4, -0.6), 1),    # hold
    ((-2.9, -30.5, -2.3), (2.9, -20.3, -0.6), 1),    # sort
]
