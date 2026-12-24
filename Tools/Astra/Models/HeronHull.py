import bpy
import bmesh
import math
import random
from mathutils import Vector

# BLUE HERON | welded steel hull
# Ship coordinates are retained. The deck datum is Z = 0.
# Longitudinal construction distances run forward from the transom.

random.seed(186057)

PI = math.pi
TAU = math.tau
sin = math.sin
cos = math.cos
sqrt = math.sqrt
V = Vector

TRI_LIMIT = 30000


# ---------------------------------------------------------------------------
# Material construction
# ---------------------------------------------------------------------------

def make_material(name, interior):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (
        (0.105, 0.173, 0.145, 1.0) if interior
        else (0.015, 0.052, 0.122, 1.0)
    )

    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    columns = {}

    def node(kind, column=0, label=""):
        n = nodes.new(kind)
        row = columns.get(column, 0)
        columns[column] = row + 1
        n.location = (column * 225, -row * 185)
        if label:
            n.label = label
        return n

    def put(socket, value):
        if isinstance(value, (int, float)):
            socket.default_value = float(value)
        elif isinstance(value, (tuple, list)):
            vals = tuple(value)
            if len(socket.default_value) == 4 and len(vals) == 3:
                vals = vals + (1.0,)
            socket.default_value = vals
        else:
            links.new(value, socket)

    def math_node(operation, a, b=None, c=None, column=4):
        n = node("ShaderNodeMath", column)
        n.operation = operation
        put(n.inputs[0], a)
        if b is not None:
            put(n.inputs[1], b)
        if c is not None:
            put(n.inputs[2], c)
        return n.outputs[0]

    def add(a, b):
        return math_node("ADD", a, b)

    def sub(a, b):
        return math_node("SUBTRACT", a, b)

    def mul(a, b):
        return math_node("MULTIPLY", a, b)

    def minimum(a, b):
        return math_node("MINIMUM", a, b)

    def maximum(a, b):
        return math_node("MAXIMUM", a, b)

    def absolute(a):
        return math_node("ABSOLUTE", a)

    def clamp(a):
        return minimum(maximum(a, 0.0), 1.0)

    def inv(a):
        return sub(1.0, a)

    def ramp(a, lo, hi):
        return clamp(mul(sub(a, lo), 1.0 / (hi - lo)))

    def near(a, center, width, feather):
        return inv(ramp(absolute(sub(a, center)), width, width + feather))

    def mix(fac, color_a, color_b, column=7):
        n = node("ShaderNodeMixRGB", column)
        n.blend_type = "MIX"
        put(n.inputs[0], fac)
        put(n.inputs[1], color_a)
        put(n.inputs[2], color_b)
        return n.outputs[0]

    def color_scale(color, factor):
        n = node("ShaderNodeVectorMath", 8)
        n.operation = "SCALE"
        put(n.inputs[0], color)
        put(n.inputs["Scale"], factor)
        return n.outputs[0]

    def scale_xyz(coord, xyz):
        n = node("ShaderNodeVectorMath", 1)
        n.operation = "MULTIPLY"
        put(n.inputs[0], coord)
        put(n.inputs[1], xyz)
        return n.outputs[0]

    def noise(coord, scale, detail, roughness, distortion=0.0, label=""):
        n = node("ShaderNodeTexNoise", 2, label)
        n.noise_dimensions = "3D"
        put(n.inputs["Vector"], coord)
        put(n.inputs["Scale"], scale)
        put(n.inputs["Detail"], detail)
        put(n.inputs["Roughness"], roughness)
        if n.inputs.get("Distortion") is not None:
            put(n.inputs["Distortion"], distortion)
        return n.outputs["Fac"]

    def attribute(attr_name):
        n = node("ShaderNodeAttribute", 0, attr_name)
        n.attribute_type = "GEOMETRY"
        n.attribute_name = attr_name
        return n.outputs["Fac"]

    def periodic_distance(a, period):
        phase = math_node("FRACT", add(mul(a, 1.0 / period), 0.5))
        return mul(absolute(sub(phase, 0.5)), period)

    def line(a, period, half_width, feather):
        return inv(ramp(periodic_distance(a, period),
                        half_width, half_width + feather))

    tex = node("ShaderNodeTexCoord", 0)
    p = tex.outputs["Object"]
    sep = node("ShaderNodeSeparateXYZ", 1)
    put(sep.inputs[0], p)

    x, y, z = sep.outputs[0], sep.outputs[1], sep.outputs[2]
    ax = absolute(x)
    s = mul(y, -1.0)

    finish = attribute("finish")
    abrasion = attribute("abrasion")

    def role(index):
        return math_node("COMPARE", finish, float(index), 0.1)

    broad = noise(p, 0.72, 4.0, 0.64, 0.18, "Old coats and chalking")
    patches = noise(p, 3.8, 5.0, 0.68, 0.22, "Touch-up boundaries")
    medium = noise(p, 16.0, 4.0, 0.71, 0.15, "Pitting and salt")
    chips = noise(p, 63.0, 3.0, 0.67, 0.08, "Paint chips")
    micro = noise(p, 275.0, 2.2, 0.64, 0.0, "Fine surface grain")

    streak_coord = scale_xyz(p, (15.0, 15.0, 0.82))
    streak = noise(streak_coord, 2.4, 4.5, 0.68, 0.38,
                   "Vertical oxide and drainage")
    hairline_coord = scale_xyz(p, (3.2, 0.28, 12.0))
    hairline = noise(hairline_coord, 32.0, 2.0, 0.68, 0.12,
                     "Directional scoring")

    uneven = add(mul(sub(broad, 0.5), 0.32),
                 mul(sub(medium, 0.5), 0.15))
    touchup = ramp(patches, 0.53, 0.565)
    exposed = clamp(abrasion)

    seam = 0.0
    weld = 0.0
    dish = 0.5
    salt = 0.0
    staining = 0.0
    wet = 0.0
    clean = 0.0
    nonslip = 0.0
    walking = 0.0

    if not interior:
        # The longitudinal coordinate bends around the shoulder of the bow.
        shoulder = mul(ramp(s, 14.9, 17.8), maximum(sub(3.12, ax), 0.0))
        long_coord = add(s, mul(shoulder, 0.64))
        transom = inv(ramp(s, 0.035, 0.30))
        u = add(mul(long_coord, inv(transom)), mul(x, transom))

        # Keep the three decal areas uninterrupted and relatively clean.
        bow_field = mul(near(s, 15.50, 0.90, 0.22),
                        near(z, 0.60, 0.27, 0.11))
        stern_field = mul(
            mul(inv(ramp(s, 0.10, 0.24)), near(x, 0.32, 1.23, 0.23)),
            near(z, 0.53, 0.235, 0.10)
        )
        clean = mul(maximum(bow_field, stern_field), role(0))

        water_z = add(z, add(mul(sub(broad, 0.5), 0.048),
                             mul(sub(medium, 0.5), 0.020)))
        boot_bottom = ramp(water_z, -1.313, -1.298)
        boot_top = ramp(water_z, -0.768, -0.753)

        blue = mix(touchup, (0.010, 0.035, 0.092),
                   (0.014, 0.053, 0.130))
        red = mix(broad, (0.094, 0.018, 0.010),
                  (0.223, 0.049, 0.024))
        boot = mix(patches, (0.005, 0.012, 0.012),
                   (0.013, 0.033, 0.029))

        paint = mix(boot_bottom, red, boot)
        paint = mix(boot_top, paint, blue)

        scum_band = near(water_z, -0.995, 0.065, 0.172)
        weed = mul(scum_band, ramp(add(medium, mul(streak, 0.32)),
                                   0.52, 0.79))
        paint = mix(mul(weed, 0.77), paint, (0.064, 0.088, 0.030))

        scum = mul(near(water_z, -0.952, 0.014, 0.073),
                   ramp(chips, 0.405, 0.655))
        paint = mix(mul(scum, 0.43), paint, (0.184, 0.166, 0.081))
        wet = inv(ramp(water_z, -0.98, -0.54))

        rise = mul(ramp(s, 14.5, 18.5), 0.135)
        strake_z = sub(z, rise)
        plate_z = add(strake_z, 0.425)

        horizontal = line(plate_z, 0.665, 0.0035, 0.0060)
        horizontal = mul(horizontal, inv(ramp(z, 0.18, 0.29)))

        band_index = math_node("FLOOR", mul(plate_z, 1.0 / 0.665))
        stagger = mul(band_index, 1.29)
        vertical = line(add(u, stagger), 3.26, 0.0028, 0.0052)
        vertical = mul(vertical, inv(ramp(z, 0.02, 0.19)))

        seam = mul(maximum(horizontal, vertical), inv(clean))
        weld = mul(seam, add(0.58, mul(micro, 0.42)))

        frame_phase = mul(u, TAU / 0.548)
        frame_wave = math_node("COSINE", frame_phase)
        dish = add(0.5, mul(frame_wave, 0.5))
        dish = mul(dish, mul(role(0), inv(clean)))

        # Localised rust curtains below the actual freeing ports.
        drain_coord = add(s, mul(sub(streak, 0.5), 0.085))
        port_axis = periodic_distance(sub(drain_coord, 1.0), 1.65)
        regular = mul(inv(ramp(port_axis, 0.115, 0.284)),
                      mul(ramp(s, 0.55, 0.82), inv(ramp(s, 11.12, 11.44))))
        extra = maximum(near(drain_coord, 12.55, 0.15, 0.14),
                        near(drain_coord, 15.25, 0.15, 0.14))
        ports = maximum(regular, extra)

        below = mul(inv(ramp(z, 0.045, 0.21)),
                    ramp(add(z, mul(sub(broad, 0.5), 0.40)), -0.91, -0.055))
        port_runs = mul(ports, below)

        hawse_runs = mul(near(drain_coord, 17.555, 0.17, 0.29),
                         mul(inv(ramp(z, 0.51, 0.89)), ramp(z, -0.80, 0.24)))
        towing_runs = mul(maximum(near(s, 3.02, 0.06, 0.16),
                                  near(s, 3.91, 0.06, 0.16)),
                          mul(inv(ramp(z, 0.67, 0.77)), ramp(z, -0.73, 0.0)))

        staining = maximum(port_runs, maximum(hawse_runs, towing_runs))
        staining = mul(staining, ramp(streak, 0.37, 0.71))
        staining = mul(staining, inv(clean))

        salt = mul(ramp(add(medium, mul(streak, 0.20)), 0.65, 0.81),
                   mul(ramp(z, -1.16, -0.64), inv(clean)))

        paint = mix(mul(seam, 0.21), paint, (0.022, 0.027, 0.029))
        paint = mix(mul(clean, 0.84), paint, (0.0125, 0.044, 0.109))

        rail_mask = role(3)
        rubbing = role(4)
        forged = role(5)
        bright = role(6)
        throat = role(7)
        flange = role(9)
        doubled = role(10)

        paint = mix(rail_mask, paint, (0.012, 0.043, 0.090))
        paint = mix(rubbing, paint, (0.014, 0.028, 0.038))
        paint = mix(forged, paint, (0.025, 0.035, 0.039))
        paint = mix(bright, paint, (0.205, 0.228, 0.235))
        paint = mix(throat, paint, (0.010, 0.015, 0.015))
        paint = mix(flange, paint, (0.019, 0.043, 0.063))
        paint = mix(doubled, paint, (0.018, 0.057, 0.113))

        base_metal = maximum(bright, mul(forged, 0.52))
        base_rough = sub(0.56, mul(wet, 0.225))
        base_rough = sub(base_rough, mul(rail_mask, 0.095))

    else:
        floor_mask = role(1)
        inner_mask = role(2)
        cap_mask = role(3)
        black = role(5)
        bright = role(6)
        gasket = role(7)
        lid = role(8)
        flange = role(9)
        stay_mask = role(11)

        floor_paint = mix(touchup, (0.073, 0.126, 0.107),
                          (0.105, 0.166, 0.137))
        paint = mix(broad, (0.109, 0.171, 0.148),
                    (0.171, 0.237, 0.197))
        paint = mix(floor_mask, paint, floor_paint)
        paint = mix(inner_mask, paint, (0.132, 0.205, 0.180))
        paint = mix(stay_mask, paint, (0.096, 0.155, 0.136))
        paint = mix(cap_mask, paint, (0.019, 0.053, 0.081))
        paint = mix(black, paint, (0.025, 0.035, 0.034))
        paint = mix(bright, paint, (0.212, 0.234, 0.229))
        paint = mix(gasket, paint, (0.008, 0.012, 0.011))
        paint = mix(lid, paint, (0.081, 0.145, 0.128))
        paint = mix(flange, paint, (0.051, 0.084, 0.078))

        deck_x = line(x, 1.0, 0.0027, 0.0055)
        deck_y = line(s, 1.0, 0.0027, 0.0055)
        seam = mul(maximum(deck_x, deck_y), floor_mask)
        weld = mul(seam, add(0.61, mul(chips, 0.39)))
        paint = mix(mul(seam, 0.36), paint, (0.021, 0.034, 0.030))

        # Foot traffic and gear handling leave broad, irregular polished paths.
        wavering_x = add(ax, mul(sub(broad, 0.5), 0.37))
        side_walk = near(wavering_x, 2.47, 0.14, 0.44)
        cross_walk = mul(near(add(s, mul(sub(patches, 0.5), 0.38)),
                              2.22, 0.16, 0.56),
                         inv(ramp(ax, 2.57, 3.15)))
        fore_walk = mul(near(wavering_x, 1.12, 0.12, 0.53),
                        ramp(s, 9.9, 13.2))
        walking = mul(maximum(side_walk, maximum(cross_walk, fore_walk)),
                      floor_mask)
        walking = mul(walking, add(0.40, mul(patches, 0.60)))

        paint = mix(mul(walking, 0.48), paint, (0.163, 0.185, 0.154))

        edge_grime = maximum(ramp(ax, 2.87, 3.34), inv(ramp(s, 0.10, 0.53)))
        edge_grime = maximum(edge_grime, ramp(s, 16.8, 18.4))
        edge_grime = mul(edge_grime, floor_mask)

        wall_grime = mul(maximum(inner_mask, stay_mask),
                         inv(ramp(z, 0.025, 0.39)))

        grime = mul(maximum(edge_grime, wall_grime),
                    ramp(add(patches, mul(medium, 0.5)), 0.48, 0.92))
        paint = mix(mul(grime, 0.66), paint, (0.021, 0.037, 0.029))

        oil = mul(floor_mask, mul(ramp(patches, 0.60, 0.73),
                                  ramp(broad, 0.39, 0.62)))
        paint = mix(mul(oil, 0.57), paint, (0.026, 0.037, 0.030))
        wet = maximum(mul(oil, 0.9), mul(grime, 0.61))

        nonslip = mul(maximum(floor_mask, lid), inv(mul(walking, 0.69)))
        staining = mul(wall_grime, ramp(streak, 0.47, 0.73))
        salt = mul(ramp(medium, 0.625, 0.749),
                   maximum(mul(floor_mask, 0.48), inner_mask))

        base_metal = maximum(bright, mul(black, 0.42))
        base_rough = add(0.535, mul(nonslip, 0.205))
        base_rough = sub(base_rough, mul(walking, 0.135))
        base_rough = sub(base_rough, mul(wet, 0.175))

    # All wear is evaluated in ship space. Opposite sides sample different
    # regions of the same continuous noise field.
    paint = color_scale(paint, add(1.0, mul(uneven, inv(mul(clean, 0.85)))))

    edge_break = add(mul(exposed, 0.71), mul(chips, 0.45))
    edge_break = add(edge_break, mul(sub(medium, 0.5), 0.42))
    edge_break = add(edge_break, mul(sub(hairline, 0.5), 0.22))

    raw = ramp(edge_break, 0.677, 0.829)
    primer = ramp(edge_break, 0.565, 0.704)
    raw = mul(raw, inv(clean))
    primer = mul(primer, inv(clean))

    speckling = mul(ramp(chips, 0.69, 0.795),
                    ramp(medium, 0.48, 0.66))
    speckling = mul(speckling, inv(clean))

    oxide = maximum(mul(staining, 0.85),
                    mul(primer, ramp(patches, 0.44, 0.67)))
    oxide = maximum(oxide, mul(speckling, 0.64))

    primer_color = (0.124, 0.056, 0.032)
    steel_color = mix(medium, (0.092, 0.111, 0.119),
                      (0.331, 0.365, 0.371))
    rust_color = mix(chips, (0.055, 0.012, 0.004),
                     (0.263, 0.075, 0.022))

    paint = mix(mul(primer, 0.75), paint, primer_color)
    paint = mix(raw, paint, steel_color)
    paint = mix(mul(oxide, 0.81), paint, rust_color)
    paint = mix(mul(salt, 0.33), paint, (0.354, 0.377, 0.325))

    metallic = maximum(base_metal, mul(raw, 0.94))
    metallic = mul(metallic, inv(mul(oxide, 0.94)))

    roughness = add(base_rough, mul(sub(micro, 0.5), 0.145))
    roughness = add(roughness, mul(sub(patches, 0.5), 0.13))
    roughness = add(roughness, mul(oxide, 0.23))
    roughness = sub(roughness, mul(raw, 0.240))
    roughness = maximum(0.19, minimum(roughness, 0.91))

    # Height values are expressed in metres before the normal conversion.
    height = mul(sub(micro, 0.5), 0.00033)
    height = add(height, mul(sub(chips, 0.5), 0.00026))
    height = add(height, mul(sub(medium, 0.5), 0.00029))
    height = add(height, mul(weld, 0.00155))
    height = add(height, mul(dish, 0.00165))
    height = add(height, mul(mul(nonslip, sub(micro, 0.5)), 0.0011))
    height = sub(height, mul(primer, 0.00027))
    height = sub(height, mul(speckling, 0.00036))

    bump = node("ShaderNodeBump", 11, "Rolled plate, seams and coating")
    put(bump.inputs["Strength"], 0.79)
    put(bump.inputs["Distance"], 1.0)
    put(bump.inputs["Height"], height)

    bsdf = node("ShaderNodeBsdfPrincipled", 12, "Marine coating")
    put(bsdf.inputs["Base Color"], paint)
    put(bsdf.inputs["Metallic"], metallic)
    put(bsdf.inputs["Roughness"], roughness)
    put(bsdf.inputs["Normal"], bump.outputs["Normal"])

    output = node("ShaderNodeOutputMaterial", 13)
    links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])

    return mat


shell_material = make_material("Shell", False)
deck_material = make_material("Deck", True)


# ---------------------------------------------------------------------------
# Mesh assembly
# ---------------------------------------------------------------------------

verts = []
faces = []
face_data = []
wear_data = []
triangles = 0

SHELL = 0
DECK = 1


def vertex(co, wear=0.0):
    verts.append(tuple(co))
    wear_data.append(float(max(0.0, min(1.0, wear))))
    return len(verts) - 1


def face(indices, material=SHELL, finish=0, detail=0.5, smooth=True):
    global triangles
    loop = []
    for index in indices:
        if not loop or index != loop[-1]:
            loop.append(index)
    if len(loop) > 1 and loop[0] == loop[-1]:
        loop.pop()
    if len(loop) < 3:
        return
    if len(set(loop)) != len(loop):
        raise RuntimeError("Repeated vertex in polygon")
    faces.append(tuple(loop))
    face_data.append((material, float(finish), float(detail), bool(smooth)))
    triangles += len(loop) - 2


def bridge(a, b, material=SHELL, finish=0, detail=0.5,
           smooth=True, closed=True):
    if len(a) != len(b):
        raise RuntimeError("Mismatched loft rings")
    n = len(a)
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        face((a[i], a[j], b[j], b[i]),
             material, finish, detail, smooth)


def cap_ring(ring, material, finish, detail):
    face(ring, material, finish, detail, False)


def solid_loft(rings, material, finish, detail, smooth=True,
               end_finish=None):
    for a, b in zip(rings, rings[1:]):
        bridge(a, b, material, finish, detail, smooth)
    cap_ring(rings[0][::-1], material, finish, detail)
    cap_ring(rings[-1], material,
             finish if end_finish is None else end_finish, detail)


def prism_xyz(bottom, top, material, finish, detail, wear=0.4):
    a = [vertex(q, wear * 0.35) for q in bottom]
    b = [vertex(q, wear) for q in top]
    solid_loft([a, b], material, finish, detail, False)


def oriented_box(center, axis_x, axis_y, axis_z,
                 size, material, finish, detail, wear=0.35):
    c = V(center)
    a = V(axis_x) * (size[0] * 0.5)
    b = V(axis_y) * (size[1] * 0.5)
    d = V(axis_z) * (size[2] * 0.5)
    planar = [-a-b, a-b, a+b, -a+b]
    prism_xyz([c + q - d for q in planar],
              [c + q + d for q in planar],
              material, finish, detail, wear)


def box(center, size, material=DECK, finish=11,
        detail=1.0, wear=0.35):
    oriented_box(center, (1, 0, 0), (0, 1, 0), (0, 0, 1),
                 size, material, finish, detail, wear)


def rounded_rect(w, h, radius, samples=3):
    radius = min(radius, w * 0.499, h * 0.499)
    result = []
    for i, (cx, cy) in enumerate((
        (-w * 0.5 + radius, -h * 0.5 + radius),
        ( w * 0.5 - radius, -h * 0.5 + radius),
        ( w * 0.5 - radius,  h * 0.5 - radius),
        (-w * 0.5 + radius,  h * 0.5 - radius)
    )):
        for j in range(samples):
            angle = PI + i * PI * 0.5 + j * PI * 0.5 / (samples - 1)
            result.append((cx + radius * cos(angle),
                           cy + radius * sin(angle)))
    return result


def bevel_plate(cx, cy, width, length, z_bottom, z_top,
                radius, bevel, material, finish, detail,
                samples=3, wear=0.68):
    b = min(bevel, (z_top - z_bottom) * 0.45,
            width * 0.12, length * 0.12)
    rings = []
    for inset, z0, edge_wear in (
        (0.0, z_bottom, 0.16),
        (0.0, z_top - b, wear),
        (b, z_top, wear * 0.82)
    ):
        outline = rounded_rect(width - 2.0 * inset,
                               length - 2.0 * inset,
                               max(0.001, radius - inset), samples)
        rings.append([vertex((cx + a, cy + b0, z0), edge_wear)
                      for a, b0 in outline])
    solid_loft(rings, material, finish, detail, True)


def lathe(origin, axis, profile, segments, material, finish,
          detail, end_finish=None, phase=0.0):
    origin = V(origin)
    direction = V(axis).normalized()
    ref = V((0.0, 0.0, 1.0))
    if abs(direction.dot(ref)) > 0.94:
        ref = V((1.0, 0.0, 0.0))
    e1 = direction.cross(ref).normalized()
    e2 = direction.cross(e1).normalized()
    dirs = [e1 * cos(TAU * i / segments + phase) +
            e2 * sin(TAU * i / segments + phase)
            for i in range(segments)]
    rings = []
    for distance, radius, wear in profile:
        c = origin + direction * distance
        rings.append([vertex(c + d * radius, wear) for d in dirs])
    solid_loft(rings, material, finish, detail, True, end_finish)


def cylinder_between(a, b, radius, segments, material, finish,
                     detail, wear=0.55):
    axis = V(b) - V(a)
    lathe(a, axis, [(0.0, radius, wear),
                    (axis.length, radius, wear)],
          segments, material, finish, detail)


def smoothstep(a, b, value):
    t = max(0.0, min(1.0, (value - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


# ---------------------------------------------------------------------------
# Fair waterlines and longitudinal sections
# ---------------------------------------------------------------------------

station_s = (
    0.0, 1.04, 9.04, 11.04, 12.54,
    14.04, 15.04, 16.04, 17.04, 17.84, 18.34
)

deck_widths = (
    3.350, 3.388, 3.388, 3.386, 3.365,
    3.282, 3.171, 2.965, 2.355, 1.365, 0.480
)


def slopes_for(xs, ys):
    delta = [(ys[i + 1] - ys[i]) / (xs[i + 1] - xs[i])
             for i in range(len(xs) - 1)]
    m = [delta[0]]
    for i in range(1, len(xs) - 1):
        left = delta[i - 1]
        right = delta[i]
        if left * right <= 0.0:
            m.append(0.0)
        else:
            h0 = xs[i] - xs[i - 1]
            h1 = xs[i + 1] - xs[i]
            w0 = 2.0 * h1 + h0
            w1 = h1 + 2.0 * h0
            m.append((w0 + w1) / (w0 / left + w1 / right))
    m.append(delta[-1])
    return m


def hermite(xs, ys, slopes, t):
    if t <= xs[0]:
        return ys[0]
    if t >= xs[-1]:
        return ys[-1]
    for i in range(len(xs) - 1):
        if t <= xs[i + 1]:
            h = xs[i + 1] - xs[i]
            q = (t - xs[i]) / h
            q2 = q * q
            q3 = q2 * q
            return ((2*q3 - 3*q2 + 1) * ys[i] +
                    (q3 - 2*q2 + q) * h * slopes[i] +
                    (-2*q3 + 3*q2) * ys[i + 1] +
                    (q3 - q2) * h * slopes[i + 1])
    return ys[-1]


deck_slopes = slopes_for(station_s, deck_widths)
deck_slopes[-1] = -2.0

TIP = 18.46
AFT_RADIUS = 0.265
AFT_Y = 0.009
AFT_TANGENT = AFT_Y + AFT_RADIUS
AFT_X = 3.360 - AFT_RADIUS

# z, forward limit, transom retreat, breadths through station 17.04,
# remaining breadth fractions at the two forward construction stations.
waterlines = [
    (-0.130, 18.361, 0.000,
     (3.341, 3.380, 3.380, 3.377, 3.357, 3.266, 3.163, 2.934, 2.222),
     0.548, 0.167),
    (-0.400, 18.223, 0.000,
     (3.330, 3.370, 3.370, 3.360, 3.350, 3.250, 3.150, 2.880, 2.040),
     0.538, 0.159),
    (-0.800, 18.099, 0.010,
     (3.310, 3.350, 3.350, 3.350, 3.330, 3.240, 3.130, 2.860, 1.980),
     0.507, 0.147),
    (-1.200, 17.990, 0.195,
     (3.270, 3.320, 3.320, 3.320, 3.310, 3.220, 3.110, 2.810, 1.870),
     0.479, 0.137),
    (-1.600, 17.847, 0.408,
     (3.125, 3.210, 3.210, 3.210, 3.200, 3.110, 3.000, 2.690, 1.690),
     0.456, 0.125),
    (-2.000, 17.733, 0.612,
     (2.973, 3.070, 3.070, 3.060, 3.050, 2.960, 2.860, 2.540, 1.540),
     0.440, 0.116),
    (-2.245, 17.635, 0.742,
     (2.882, 2.986, 2.986, 2.979, 2.966, 2.876, 2.778, 2.458, 1.454),
     0.423, 0.111),
    (-2.400, 17.552, 0.827,
     (2.805, 2.920, 2.920, 2.920, 2.900, 2.820, 2.720, 2.400, 1.390),
     0.409, 0.104),
    (-2.473, 17.494, 0.865,
     (2.701, 2.822, 2.822, 2.813, 2.796, 2.715, 2.621, 2.289, 1.293),
     0.394, 0.098),
    (-2.526, 17.446, 0.897,
     (2.538, 2.650, 2.650, 2.642, 2.621, 2.547, 2.448, 2.119, 1.157),
     0.381, 0.093),
    (-2.563, 17.401, 0.924,
     (2.305, 2.411, 2.411, 2.405, 2.382, 2.301, 2.210, 1.894, 0.991),
     0.367, 0.087),
    (-2.591, 17.359, 0.945,
     (1.976, 2.076, 2.076, 2.067, 2.049, 1.975, 1.878, 1.591, 0.792),
     0.348, 0.080),
    (-2.611, 17.323, 0.958,
     (1.565, 1.645, 1.645, 1.636, 1.623, 1.554, 1.469, 1.224, 0.592),
     0.326, 0.075),
    (-2.626, 17.291, 0.967,
     (1.054, 1.121, 1.121, 1.114, 1.103, 1.048, 0.976, 0.795, 0.369),
     0.304, 0.070),
    (-2.634, 17.266, 0.973,
     (0.454, 0.491, 0.491, 0.486, 0.480, 0.450, 0.416, 0.334, 0.149),
     0.285, 0.063),
]

line_parameters = []
for z0, end, retreat, widths, f1, f2 in waterlines:
    xs = station_s + (TIP,)
    widths_all = widths + (widths[-1] * f1, widths[-1] * f2, 0.0)
    ms = slopes_for(xs, widths_all)
    line_parameters.append((z0, end, retreat, xs, widths_all, ms))


def deck_half(s):
    if s >= TIP:
        return 0.0
    if s > 18.34:
        return 0.480 * sqrt(max(0.0, (TIP - s) / 0.12))
    return hermite(station_s, deck_widths, deck_slopes, s)


def plan_point(side, s):
    if s <= AFT_TANGENT:
        t = max(0.0, min(1.0, (s - AFT_Y) / AFT_RADIUS))
        a = math.acos(max(-1.0, min(1.0, 1.0 - t)))
        x = AFT_X + AFT_RADIUS * sin(a)
        return V((side * x, -s, 0.0)), V((side * sin(a), cos(a), 0.0))
    if s >= TIP - 1e-7:
        return V((0.0, -TIP, 0.0)), V((0.0, -1.0, 0.0))
    ds = min(0.001, (TIP - s) * 0.25)
    derivative = (deck_half(s + ds) - deck_half(s - ds)) / (2.0 * ds)
    normal = V((side, derivative, 0.0)).normalized()
    return V((side * deck_half(s), -s, 0.0)), normal


def nominal_height(s):
    return 0.940 + 0.490 * smoothstep(10.90, 16.94, s)


bitt_sites = [
    (1.80, 3.26, 0.765, 0.935),
    (5.60, 3.26, 0.765, 0.935),
    (10.20, 3.26, 0.765, 0.935),
    (14.30, 3.03, 1.145, 1.315),
    (16.90, 2.03, 1.255, 1.425)
]


def cap_height(s):
    h = nominal_height(s)
    for station, bx, base, top in bitt_sites:
        d = abs(s - station)
        if d <= 0.2181:
            return base + 0.012
        if d < 0.335:
            return (base + 0.012) + (h - base - 0.012) * (
                (d - 0.218) / (0.335 - 0.218))
    return h


def wall_point(key, z, offset=0.0):
    p, n = key["p"], key["n"]
    s = key["s"]
    flare = 0.082 * smoothstep(16.08, 18.46, s) * z / 1.43
    tumble = -0.004 * min(1.0, max(0.0, z / 0.65))
    return p + n * (offset + flare + tumble) + V((0.0, 0.0, z))


def lower_point(key, params):
    z, end, retreat, xs, widths, ms = params
    s = key["s"]
    p = key["p"]
    side = key["side"]

    if side == 0:
        x = p.x * widths[0] / 3.360
        return V((x, -AFT_Y - retreat, z))

    if s <= AFT_TANGENT:
        x = p.x * widths[0] / 3.360
    else:
        x = side * hermite(xs, widths, ms, s)

    ls = s + retreat * (1.0 - smoothstep(AFT_Y, 2.60, s))
    if s > 17.04:
        ls = 17.04 + (s - 17.04) * (end - 17.04) / (TIP - 17.04)
    return V((x, -ls, z))


def surface_at(key, z):
    if z >= 0.0:
        return wall_point(key, z)
    last_z = 0.0
    last_p = key["p"].copy()
    for params in line_parameters:
        current_z = params[0]
        current_p = lower_point(key, params)
        if z >= current_z:
            t = (z - last_z) / (current_z - last_z)
            return last_p.lerp(current_p, t)
        last_z, last_p = current_z, current_p
    return last_p


# ---------------------------------------------------------------------------
# Openings in the shell
# ---------------------------------------------------------------------------

drain_stations = [1.00 + 1.65 * i for i in range(7)] + [12.55, 15.25]

side_openings = []
for station in drain_stations:
    side_openings.append((round(station - 0.245, 5),
                          round(station + 0.245, 5), "drain"))
side_openings.extend([
    (0.322, 0.721, "fairlead"),
    (17.260, 17.875, "bowpipe")
])

stern_openings = [
    (-1.860, -1.235, "sternpipe"),
    (2.094, 2.782, "sternpipe")
]

station_set = {
    AFT_Y, 0.025, 0.071, 0.142, 0.218, AFT_TANGENT,
    2.303, 3.330, 3.823, 4.924, 6.702, 8.341,
    9.219, 11.690, 13.254, 13.741, 14.810,
    15.655, 16.040, 16.365, 17.220,
    18.040, 18.205, 18.340, 18.407, 18.447, TIP
}
for a, b, kind in side_openings:
    station_set.update((a, b))
for station, bx, base, top in bitt_sites:
    for d in (-0.335, -0.218, 0.218, 0.335):
        station_set.add(round(station + d, 5))

# No longitudinal vertex is allowed in the middle of a single aperture panel.
stations = sorted(
    s for s in station_set
    if not any(a + 1e-6 < s < b - 1e-6 for a, b, kind in side_openings)
)

stern_xs = [-1.980, -1.860, -1.235, 0.0, 1.525, 2.094, 2.782, AFT_X]


def side_key(side, s):
    p, n = plan_point(side, s)
    return {"p": p, "n": n, "side": side, "s": s,
            "h": cap_height(s), "kind": "side"}


def stern_key(x):
    return {"p": V((x, -AFT_Y, 0.0)), "n": V((0.0, 1.0, 0.0)),
            "side": 0, "s": AFT_Y, "h": 0.94, "kind": "stern"}


def opening_kind(a, b):
    if a["kind"] == "stern" and b["kind"] == "stern":
        lo, hi = sorted((a["p"].x, b["p"].x))
        for start, end, kind in stern_openings:
            if abs(lo - start) < 1e-5 and abs(hi - end) < 1e-5:
                return kind
    if a["side"] == b["side"] and a["side"] != 0:
        lo, hi = sorted((a["s"], b["s"]))
        for start, end, kind in side_openings:
            if abs(lo - start) < 1e-5 and abs(hi - end) < 1e-5:
                if kind == "bowpipe" and a["side"] < 0:
                    return "anchor"
                return kind
    return None


def opening_fan(corners, ring, samples, material, finish, detail):
    count = len(ring)
    for corner in range(4):
        c0 = corners[corner]
        c1 = corners[(corner + 1) % 4]
        first = corner * samples
        for j in range(samples - 1):
            face((c0, ring[first + j], ring[first + j + 1]),
                 material, finish, detail, True)
        last = first + samples - 1
        face((c0, c1, ring[(last + 1) % count], ring[last]),
             material, finish, detail, True)


def aperture_panel(a, b, outside, inside, kind, pipe_samples):
    chord = b["p"] - a["p"]
    length = chord.length

    is_drain = kind == "drain"
    is_anchor = kind == "anchor"

    if is_drain:
        center_z = 0.153
        samples = 3
        width = min(0.410, length * 0.880)
        height = 0.239
        outside_radius = 0.061
        profiles = [
            (0.000,  0.000, 0.22),
            (0.006,  0.010, 0.65),
            (0.017,  0.012, 0.85),
            (0.026,  0.001, 0.72),
            (0.026, -0.053, 0.39),
            (0.018, -0.071, 0.60),
            (0.000, -0.066, 0.25)
        ]
    else:
        samples = pipe_samples
        if kind == "fairlead":
            center_z = 0.528
            width, height = min(0.352, length * 0.91), 0.258
        elif kind == "sternpipe":
            center_z = 0.508
            width, height = min(0.498, length * 0.86), 0.318
        elif is_anchor:
            center_z = 0.638
            width, height = min(0.733, length * 0.87), 0.896
        else:
            center_z = 0.713
            width, height = min(0.556, length * 0.83), 0.426

        if is_anchor:
            # A dished steel pocket returning to a deep, open chain pipe.
            profiles = [
                (1.000,  0.000, 0.20),
                (0.978,  0.015, 0.59),
                (0.920,  0.023, 0.80),
                (0.865,  0.003, 0.56),
                (0.769, -0.079, 0.32),
                (0.615, -0.151, 0.36),
                (0.466, -0.167, 0.81),
                (0.388, -0.185, 0.86),
                (0.388, -0.231, 0.36),
                (0.470, -0.242, 0.68),
                (0.646, -0.204, 0.46),
                (0.855, -0.123, 0.34),
                (0.986, -0.074, 0.37),
                (1.000, -0.066, 0.23)
            ]
        else:
            profiles = [
                (1.000,  0.000, 0.23),
                (0.966,  0.014, 0.57),
                (0.880,  0.024, 0.83),
                (0.778,  0.023, 0.93),
                (0.688,  0.006, 0.85),
                (0.649, -0.025, 0.55),
                (0.679, -0.059, 0.55),
                (0.763, -0.082, 0.83),
                (0.890, -0.087, 0.62),
                (1.000, -0.066, 0.22)
            ]

    rings = []
    for size, offset, wear in profiles:
        if is_drain:
            coords = rounded_rect(width - 2.0 * size,
                                  height - 2.0 * size,
                                  outside_radius - size, samples)
        else:
            coords = []
            for i in range(4 * samples):
                angle = PI + (i + 0.5) * TAU / (4 * samples)
                coords.append((width * 0.5 * size * cos(angle),
                               height * 0.5 * size * sin(angle)))

        ring = []
        for du, dz in coords:
            t = 0.5 + du / length
            z0 = center_z + dz
            pa = wall_point(a, z0, 0.0)
            pb = wall_point(b, z0, 0.0)
            n = a["n"].lerp(b["n"], t).normalized()
            pt = pa.lerp(pb, t) + n * offset
            ring.append(vertex(pt, wear))
        rings.append(ring)

    opening_fan(outside, rings[0], samples, SHELL, 0, 0.55)
    opening_fan(inside, rings[-1], samples, DECK, 2, 1.0)

    for i in range(len(rings) - 1):
        if is_drain:
            mat, finish = (SHELL, 9) if i < 3 else (DECK, 9)
            if i == 3:
                mat, finish = SHELL, 7
        elif is_anchor:
            if i <= 2:
                mat, finish = SHELL, 9
            elif i <= 5:
                mat, finish = SHELL, 4
            elif i <= 8:
                mat, finish = SHELL, 7 if i == 7 else 5
            else:
                mat, finish = DECK, 9
        else:
            mat, finish = (SHELL, 9) if i < 5 else (DECK, 9)
            if i in (4, 5):
                mat, finish = SHELL, 7
        bridge(rings[i], rings[i + 1], mat, finish,
               0.95 if not is_drain else 0.80, True)


# ---------------------------------------------------------------------------
# Main closed shell, flat deck and bulwarks
# ---------------------------------------------------------------------------

def assemble_keys():
    result = [stern_key(x) for x in stern_xs]
    # The corner tangent is shared by the end plate and the side plating.
    for s in stations:
        if s > AFT_Y + 1e-7:
            result.append(side_key(1, s))

    for s in reversed(stations):
        if AFT_Y + 1e-7 < s < TIP - 1e-7:
            result.append(side_key(-1, s))

    result.append(stern_key(-AFT_X))

    # Preserve the old clear stern passage between the short return and
    # the long transom bulwark.
    result.append(stern_key(-3.085))
    return result


def make_hull(keys, pipe_samples):
    for key in keys:
        top = key["h"] - 0.049
        key["ob"] = vertex(wall_point(key, 0.0, 0.0), 0.16)
        key["ib"] = vertex(wall_point(key, 0.0, -0.066), 0.23)
        key["ot"] = vertex(wall_point(key, top, 0.0), 0.39)
        key["it"] = vertex(wall_point(key, top, -0.066), 0.44)

    # Continuous outer skin descending from the deck edge.
    previous = [key["ob"] for key in keys]
    bottom_rings = []
    for params in line_parameters:
        z0 = params[0]
        current = [vertex(lower_point(key, params), 0.07)
                   for key in keys]
        detail = 0.50 if z0 > -0.60 else (0.28 if z0 > -1.5 else 0.18)
        bridge(previous, current, SHELL, 0, detail, True)
        bottom_rings.append(current)
        previous = current

    # A centreline fan closes the narrow, almost flat garboard.
    last = bottom_rings[-1]
    foot_centre = vertex((0.0, -8.82, -2.634), 0.03)
    for i in range(len(last)):
        face((last[i], last[(i + 1) % len(last)], foot_centre),
             SHELL, 0, 0.15, True)

    # Inner and outer skins of the bulwark. Every opening has a continuous
    # rolled return, so neither side contains a paper-thin cut edge.
    for i in range(len(keys) - 1):
        a, b = keys[i], keys[i + 1]
        outer = [a["ob"], b["ob"], b["ot"], a["ot"]]
        inner = [a["ib"], b["ib"], b["it"], a["it"]]
        kind = opening_kind(a, b)
        if kind:
            aperture_panel(a, b, outer, inner, kind, pipe_samples)
        else:
            face(outer, SHELL, 0, 0.55, True)
            face(inner, DECK, 2, 1.0, True)

        face((a["ot"], b["ot"], b["it"], a["it"]),
             DECK, 3, 1.0, False)

    for key in (keys[0], keys[-1]):
        face((key["ob"], key["ib"], key["it"], key["ot"]),
             SHELL, 9, 1.0, False)

    # Split the deck into transverse strips where possible. All deck
    # vertices, including those at the open stern, lie exactly at z = 0.
    lookup = {}
    for i, key in enumerate(keys):
        if key["side"] != 0:
            lookup[(key["side"], round(key["s"], 6))] = i

    matching = []
    for s in stations:
        k = round(s, 6)
        if (1, k) in lookup and (-1, k) in lookup and s >= 0.322:
            matching.append((lookup[(1, k)], lookup[(-1, k)]))

    i0, j0 = matching[0]
    aft = [keys[i]["ib"] for i in range(i0, -1, -1)]
    aft += [keys[0]["ob"], keys[-1]["ob"]]
    aft += [keys[i]["ib"] for i in range(len(keys) - 1, j0 - 1, -1)]
    face(aft, DECK, 1, 1.0, False)

    for (a, b), (c, d) in zip(matching, matching[1:]):
        face((keys[a]["ib"], keys[c]["ib"],
              keys[d]["ib"], keys[b]["ib"]), DECK, 1, 1.0, False)

    a, b = matching[-1]
    face([keys[i]["ib"] for i in range(a, b + 1)],
         DECK, 1, 1.0, False)


# ---------------------------------------------------------------------------
# Rounded cap, rubbing guards, stem and keel bars
# ---------------------------------------------------------------------------

def make_cap(keys, full_profile):
    if full_profile:
        section = [
            (-0.117, -0.047, 0.34),
            (-0.109, -0.067, 0.40),
            (-0.088, -0.078, 0.32),
            (-0.005, -0.078, 0.32),
            ( 0.016, -0.065, 0.55),
            ( 0.025, -0.044, 0.78),
            ( 0.021, -0.023, 0.88),
            ( 0.007, -0.008, 0.92),
            (-0.013,  0.000, 0.85),
            (-0.077,  0.000, 0.83),
            (-0.100, -0.008, 0.91),
            (-0.114, -0.024, 0.82)
        ]
    else:
        section = [
            (-0.117, -0.045, 0.46),
            (-0.102, -0.071, 0.38),
            (-0.007, -0.077, 0.35),
            ( 0.019, -0.063, 0.57),
            ( 0.025, -0.038, 0.82),
            ( 0.008, -0.009, 0.92),
            (-0.013,  0.000, 0.86),
            (-0.078,  0.000, 0.84),
            (-0.106, -0.012, 0.92)
        ]

    rings = []
    for key in keys:
        h = key["h"]
        ring = [vertex(wall_point(key, h + dz, offset), wear)
                for offset, dz, wear in section]
        rings.append(ring)
    solid_loft(rings, SHELL, 3, 1.0, True)


def guard_keys(keys, upper):
    selected = []
    for key in keys:
        s = key["s"]
        if key["side"] == 0:
            selected.append(key)
            continue
        if s < 0.31 or s > 13.0:
            selected.append(key)
            continue
        if not selected:
            selected.append(key)
            continue
        prev = selected[-1]
        if prev["side"] != key["side"] or abs(s - prev["s"]) >= (
                0.57 if upper else 0.86):
            selected.append(key)
    return selected


def make_guards(keys):
    # Rolled rubbing bar at the deck edge, continuous across the transom.
    section = [
        (-0.017,  0.006, 0.17),
        ( 0.033,  0.013, 0.47),
        ( 0.065,  0.003, 0.78),
        ( 0.085, -0.025, 0.93),
        ( 0.085, -0.084, 0.88),
        ( 0.066, -0.117, 0.77),
        ( 0.026, -0.137, 0.43),
        (-0.022, -0.140, 0.15)
    ]

    rings = []
    chosen = guard_keys(keys, True)
    for key in chosen:
        n = key["n"]
        scale = 1.0 - 0.57 * smoothstep(16.8, 18.46, key["s"])
        if key["side"] == 0:
            scale = 0.35
        ring = []
        for off, z0, wear in section:
            p = surface_at(key, z0)
            delta = off if off < 0 else off * scale
            ring.append(vertex(p + n * delta, wear))
        rings.append(ring)

    for a, b in zip(rings, rings[1:] + rings[:1]):
        bridge(a, b, SHELL, 4, 0.71, True)

    # Lower sacrificial rail, tapered out ahead of the bow shoulder.
    lower_profile = [
        (-0.024,  0.038, 0.14),
        ( 0.027,  0.044, 0.56),
        ( 0.051,  0.023, 0.88),
        ( 0.054, -0.022, 0.86),
        ( 0.027, -0.045, 0.58),
        (-0.024, -0.039, 0.15)
    ]

    # Build one open-ended U with welded end faces.
    path = []
    for side in (-1, 1):
        seq = [key for key in guard_keys(keys, False)
               if key["side"] == side and key["s"] <= 16.40]
        seq.sort(key=lambda k: k["s"], reverse=(side == -1))
        if side == 1:
            path.extend([stern_key(-AFT_X), stern_key(-1.6),
                         stern_key(0.0), stern_key(1.6), stern_key(AFT_X)])
        path.extend(seq)

    rings = []
    for key in path:
        s = key["s"]
        taper = 1.0 - 0.82 * smoothstep(14.88, 16.40, s)
        if key["side"] == 0:
            taper *= 0.50
        zc = -0.544 + 0.113 * smoothstep(12.4, 16.4, s)
        ring = []
        for off, dz, wear in lower_profile:
            z0 = zc + dz * (0.55 + 0.45 * taper)
            p = surface_at(key, z0)
            ring.append(vertex(p + key["n"] * (
                off if off < 0 else off * taper), wear))
        rings.append(ring)
    solid_loft(rings, SHELL, 4, 0.43, True)


def make_keel_and_stem():
    # Each entry defines the exposed and buried edges of the centreline bar.
    profile = [
        (1.025, -2.651, 1.071, -2.568, 0.087),
        (1.150, -2.682, 1.170, -2.562, 0.094),
        (1.475, -2.690, 1.475, -2.561, 0.098),
        (4.800, -2.690, 4.800, -2.560, 0.098),
        (9.300, -2.690, 9.300, -2.560, 0.098),
        (13.44, -2.690, 13.44, -2.560, 0.098),
        (15.95, -2.690, 15.95, -2.560, 0.094),
        (16.84, -2.690, 16.81, -2.551, 0.091),
        (17.19, -2.682, 17.13, -2.535, 0.087),
        (17.34, -2.644, 17.24, -2.507, 0.083),
        (17.46, -2.558, 17.32, -2.456, 0.079),
        (17.595, -2.396, 17.442, -2.329, 0.074),
        (17.733, -2.085, 17.573, -2.031, 0.068),
        (17.886, -1.600, 17.726, -1.555, 0.064),
        (18.024, -1.200, 17.864, -1.154, 0.061),
        (18.135, -0.800, 17.974, -0.752, 0.059),
        (18.259, -0.400, 18.100, -0.348, 0.058),
        (18.402, -0.132, 18.244, -0.078, 0.057),
        (18.496,  0.005, 18.344,  0.062, 0.056),
        (18.520,  0.375, 18.398,  0.385, 0.056),
        (18.548,  0.820, 18.426,  0.828, 0.056),
        (18.574,  1.225, 18.452,  1.231, 0.056),
        (18.586,  1.390, 18.464,  1.390, 0.056)
    ]
    rings = []
    for so, zo, si, zi, width in profile:
        outside = V((0.0, -so, zo))
        inside = V((0.0, -si, zi))
        ring = []
        for across, t, wear in (
            (-0.78, 0.00, 0.86), (0.78, 0.00, 0.86),
            (1.00, 0.12, 0.68), (1.00, 0.83, 0.38),
            (0.80, 1.00, 0.15), (-0.80, 1.00, 0.15),
            (-1.00, 0.83, 0.38), (-1.00, 0.12, 0.68)
        ):
            pt = outside.lerp(inside, t)
            pt.x = width * across
            ring.append(vertex(pt, wear))
        rings.append(ring)
    solid_loft(rings, SHELL, 0, 0.40, True)


# ---------------------------------------------------------------------------
# Internal welded brackets, reinforced towing areas and fairlead fittings
# ---------------------------------------------------------------------------

def bracket_web(key, station, depth, z0, z1, width,
                material=DECK, finish=11, wear=0.53):
    n = key["n"]
    tangent = V((-n.y, n.x, 0.0))
    base = key["p"]
    height = z1 - z0

    coords = [
        (0.050, z0),
        (depth, z0),
        (depth, z0 + 0.075 * height),
        (0.104, z0 + 0.365 * height),
        (0.096, z1 - 0.105 * height),
        (0.117, z1 - 0.033 * height),
        (0.117, z1),
        (0.050, z1)
    ]

    a = []
    b = []
    for inset, z in coords:
        flare = 0.082 * smoothstep(16.08, 18.46, station) * z / 1.43
        c = base + n * (flare - inset) + V((0.0, 0.0, z))
        a.append(c - tangent * (width * 0.5))
        b.append(c + tangent * (width * 0.5))
    prism_xyz(a, b, material, finish, 1.0, wear)


def make_stays():
    for side in (-1, 1):
        for s in drain_stations:
            # Paired short feet keep the drainage slot clear below each web.
            key = side_key(side, s)
            n = key["n"]
            tangent = V((-n.y, n.x, 0.0))
            h = nominal_height(s)
            top = h - 0.058
            lower = 0.280

            bracket_web(key, s, 0.118, lower, top, 0.030)

            # Flat-bar flange on the exposed edge of the web.
            c = wall_point(key, (lower + top) * 0.5, -0.101)
            oriented_box(c, n, tangent, (0, 0, 1),
                         (0.017, 0.073, top - lower + 0.012),
                         DECK, 11, 1.0, 0.65)

            # The two feet land beyond the radiused sides of the port.
            for delta in (-0.222, 0.222):
                foot_key = side_key(side, s + delta)
                nn = foot_key["n"]
                tt = V((-nn.y, nn.x, 0.0))
                c = wall_point(foot_key, 0.139, -0.078)
                oriented_box(c, nn, tt, (0, 0, 1),
                             (0.045, 0.036, 0.286),
                             DECK, 11, 1.0, 0.48)

            c = wall_point(key, 0.279, -0.078)
            oriented_box(c, n, tangent, (0, 0, 1),
                         (0.040, 0.471, 0.031),
                         DECK, 11, 1.0, 0.47)

        for s in (0.802, 13.310, 16.095, 18.022):
            key = side_key(side, s)
            top = cap_height(s) - 0.058
            bracket_web(key, s, 0.119, -0.005, top, 0.027)

    for x in (-0.950, 0.47, 1.695, 2.944):
        key = stern_key(x)
        bracket_web(key, AFT_Y, 0.116, -0.005, 0.879, 0.030)


def side_doubler(side, s0, s1, z0, z1, thickness):
    # Vertical plate edges have small clipped corners to soften the transition.
    cut = min(0.075, (s1 - s0) * 0.14, (z1 - z0) * 0.16)
    path = [
        (s0 + cut, z0), (s1 - cut, z0),
        (s1, z0 + cut), (s1, z1 - cut),
        (s1 - cut, z1), (s0 + cut, z1),
        (s0, z1 - cut), (s0, z0 + cut)
    ]

    rings = []
    for offset, inset, wear in (
        (-0.009, 0.000, 0.16),
        (thickness - 0.004, 0.000, 0.56),
        (thickness, 0.005, 0.67)
    ):
        ring = []
        for s, z in path:
            ss = s + inset * (1.0 if s < (s0 + s1) * 0.5 else -1.0)
            zz = z + inset * (1.0 if z < (z0 + z1) * 0.5 else -1.0)
            key = side_key(side, ss)
            pt = surface_at(key, zz) + key["n"] * offset
            ring.append(vertex(pt, wear))
        rings.append(ring)
    solid_loft(rings, SHELL, 10, 0.72, False)


def make_towing_reinforcement():
    for side in (-1, 1):
        side_doubler(side, 0.786, 1.388, 0.325, 0.731, 0.017)
        side_doubler(side, 2.938, 3.964, 0.037, 0.794, 0.019)
        side_doubler(side, 4.612, 5.135, 0.050, 0.756, 0.016)

        # Deep rubbing knees carry loads from the upper bar into the side.
        for s in (0.865, 3.062, 3.846):
            key = side_key(side, s)
            n = key["n"]
            t = V((-n.y, n.x, 0.0))
            path = [
                (-0.069, -0.485), (0.069, -0.485),
                (0.069, 0.433), (0.045, 0.553),
                (-0.045, 0.553), (-0.069, 0.433)
            ]
            back = []
            front = []
            for u, z in path:
                p = surface_at(key, z) + t * u
                back.append(p - n * 0.012)
                front.append(p + n * (0.024 if z > 0.0 else 0.040))
            # The aft knee remains below the freeing-port sill.
            if s == 0.865:
                back = []
                front = []
                for u, z in ((-0.059, -0.485), (0.059, -0.485),
                             (0.059, -0.090), (-0.059, -0.090)):
                    p = surface_at(key, z) + t * u
                    back.append(p - n * 0.012)
                    front.append(p + n * 0.045)
            prism_xyz(back, front, SHELL, 4, 0.62, 0.81)


def make_bitts(segments):
    for side in (-1, 1):
        for station, bx, base, top in bitt_sites:
            inner = bx - 0.087
            # The inboard post positions reproduce the original fitting axes.
            # The supporting shelf follows the changing width of the bow.
            limits = []
            for s in (station - 0.205, station + 0.205):
                key = side_key(side, s)
                outer = abs(wall_point(key, base, -0.041).x)
                limits.append(max(bx + 0.082, outer))

            outline = [
                (side * inner, -(station - 0.205)),
                (side * limits[0], -(station - 0.205)),
                (side * limits[1], -(station + 0.205)),
                (side * inner, -(station + 0.205))
            ]
            bottom = [(x, y, base - 0.025) for x, y in outline]
            upper = [(x, y, base + 0.018) for x, y in outline]
            prism_xyz(bottom, upper, DECK, 5, 1.0, 0.68)

            # Paired supporting gussets beneath the bearing shelf.
            for ds in (-0.144, 0.144):
                s = station + ds
                key = side_key(side, s)
                wall_x = abs(wall_point(key, base - 0.085, -0.053).x)
                inner_x = bx - 0.050
                outer_x = max(wall_x, bx + 0.043)
                section = [
                    (side * inner_x, base - 0.016),
                    (side * outer_x, base - 0.016),
                    (side * outer_x, base - 0.154),
                    (side * (outer_x - 0.024), base - 0.154)
                ]
                a = [(x, -s - 0.010, z) for x, z in section]
                b = [(x, -s + 0.010, z) for x, z in section]
                prism_xyz(a, b, DECK, 11, 1.0, 0.52)

            for ds in (-0.120, 0.120):
                s = station + ds
                profile = [
                    (base + 0.009, 0.066, 0.27),
                    (base + 0.023, 0.066, 0.58),
                    (base + 0.032, 0.056, 0.72),
                    (top - 0.043, 0.055, 0.78),
                    (top - 0.034, 0.060, 0.87),
                    (top - 0.029, 0.072, 0.88),
                    (top - 0.022, 0.075, 0.91),
                    (top - 0.008, 0.075, 0.94),
                    (top, 0.066, 0.79)
                ]
                lathe((side * bx, -s, 0.0), (0, 0, 1),
                      profile, segments, DECK, 5, 1.0, 5,
                      PI / segments)


# ---------------------------------------------------------------------------
# Flush deck access plates, dogging hardware and welded deck runners
# ---------------------------------------------------------------------------

hatch_layout = [
    (0.00, -4.14, 1.34, 2.54),
    (-1.57, -3.45, 0.78, 1.02),
    (2.02, -5.17, 0.35, 0.35),
    (2.02, -6.67, 0.35, 0.35),
    (2.02, -8.17, 0.35, 0.35),
    (-1.57, -9.60, 0.35, 0.35),
    (-1.57, -10.22, 0.35, 0.35)
]


def hatch_assembly(cx, cy, width, length, samples):
    radius = 0.058 if width > 0.5 else 0.033

    # Raised rim and recessed elastomer edge are a single closed annular
    # profile. The cover overlaps the inside return below the deck datum.
    sections = [
        (0.000, -0.020, 0.14),
        (0.000,  0.006, 0.58),
        (0.005,  0.011, 0.76),
        (0.015,  0.011, 0.67),
        (0.020,  0.005, 0.34),
        (0.020, -0.020, 0.13)
    ]
    rings = []
    for inset, z, wear in sections:
        outline = rounded_rect(width - 2*inset, length - 2*inset,
                               max(0.008, radius - inset), samples)
        rings.append([vertex((cx + x, cy + y, z), wear)
                      for x, y in outline])

    for i in range(len(rings)):
        finish = 7 if i in (3, 4) else 11
        bridge(rings[i], rings[(i + 1) % len(rings)],
               DECK, finish, 1.0, True)

    bevel_plate(cx, cy, width - 0.046, length - 0.046,
                -0.015, 0.010, max(0.014, radius - 0.018),
                0.004, DECK, 8, 1.0, samples, 0.63)

    # A narrow gasket closes the clearance between the coaming and cover.
    outer = rounded_rect(width - 0.038, length - 0.038,
                         max(0.009, radius - 0.019), samples)
    inner = rounded_rect(width - 0.052, length - 0.052,
                         max(0.007, radius - 0.026), samples)
    gasket = []
    for outline, z in ((outer, -0.008), (outer, 0.004),
                       (inner, 0.004), (inner, -0.008)):
        gasket.append([vertex((cx + x, cy + y, z), 0.08)
                       for x, y in outline])
    for i in range(4):
        bridge(gasket[i], gasket[(i + 1) % 4],
               DECK, 7, 1.0, False)


def deck_dog(cx, cy, large, segments):
    width = 0.157 if large else 0.151
    depth = 0.054

    # Short through-spindle and forged low-profile rotating dog.
    lathe((cx, cy, 0.0), (0, 0, 1),
          [(0.004, 0.026, 0.26),
           (0.015, 0.026, 0.71),
           (0.018, 0.021, 0.73)],
          segments, DECK, 5, 1.0)

    bevel_plate(cx, cy, width, depth, 0.013, 0.024,
                0.017, 0.003, DECK, 5, 1.0, 2, 0.85)

    lathe((cx, cy, 0.0), (0, 0, 1),
          [(0.021, 0.015, 0.62),
           (0.028, 0.015, 0.83)],
          6, DECK, 6, 1.0, 6, PI / 6.0)


def hatch_hinge(cx, cy, segments):
    box((cx, cy, 0.009), (0.063, 0.108, 0.016),
        DECK, 11, 1.0, 0.64)
    cylinder_between((cx, cy - 0.048, 0.017),
                     (cx, cy + 0.048, 0.017),
                     0.010, segments, DECK, 5, 1.0, 0.83)


def make_deck_access(samples, hinge_segments):
    for cx, cy, width, length in hatch_layout:
        hatch_assembly(cx, cy, width, length, samples)

        if width > 1.0:
            dog_d = 1.19
        elif width > 0.5:
            dog_d = 0.43
        else:
            dog_d = 0.095

        for direction in (-1, 1):
            deck_dog(cx, cy + direction * dog_d,
                     width > 0.5, max(6, hinge_segments))

        if width > 0.5:
            for direction in (-1, 1):
                hatch_hinge(cx - width * 0.5 + 0.016,
                            cy + direction * length * 0.30,
                            hinge_segments)
        else:
            hatch_hinge(cx - width * 0.5 + 0.018,
                        cy, hinge_segments)

    # Low, interrupted steel runners on the port working deck.
    for x in (-2.02, -3.14):
        for i in range(11):
            y = -1.0 - 0.91 * i
            box((x, y, 0.001), (0.050, 0.680, 0.012),
                DECK, 9, 1.0, 0.79)


# ---------------------------------------------------------------------------
# Build to the triangle budget
# ---------------------------------------------------------------------------

def reset_geometry():
    global triangles
    verts.clear()
    faces.clear()
    face_data.clear()
    wear_data.clear()
    triangles = 0


def build_geometry(config):
    reset_geometry()
    bitt_segments, pipe_samples, hatch_samples, hinge_segments, full_cap = config

    keys = assemble_keys()
    make_hull(keys, pipe_samples)
    make_cap(keys, full_cap)
    make_guards(keys)
    make_keel_and_stem()
    make_stays()
    make_towing_reinforcement()
    make_bitts(bitt_segments)
    make_deck_access(hatch_samples, hinge_segments)


# Resolution is selected from the actual polygon count. No decimation is
# applied to the hull sections or to the deck and opening boundaries.
configurations = [
    (20, 5, 4, 12, True),
    (18, 5, 4, 12, True),
    (16, 5, 4, 10, True),
    (16, 4, 4, 10, True),
    (16, 4, 3, 10, True),
    (15, 4, 3, 10, True),
    (14, 4, 3, 10, True),
    (13, 4, 3, 10, True),
    (12, 4, 3, 10, True),
    (12, 4, 3, 8, True),
    (12, 4, 3, 8, False),
    (11, 4, 3, 8, False),
    (10, 4, 3, 8, False),
    (10, 3, 3, 8, False),
    (10, 3, 2, 8, False),
    (9, 3, 2, 6, False),
    (8, 3, 2, 6, False)
]

selected_config = None
for config in configurations:
    build_geometry(config)
    if triangles <= TRI_LIMIT:
        selected_config = config
        break

if selected_config is None:
    raise RuntimeError("Hull construction exceeded its triangle budget")


# Spend the remaining budget on actual fasteners at reinforced fittings.
def bolt_head(center, axis, radius, height, segments=6):
    lathe(center, axis,
          [(-0.003, radius, 0.38),
           (height - 0.002, radius, 0.74),
           (height, radius * 0.82, 0.87)],
          segments, DECK, 5, 1.0, 6, PI / 6.0)


def bolt_on_doubler(side, s, z):
    key = side_key(side, s)
    p = surface_at(key, z) + key["n"] * 0.016
    lathe(p, key["n"],
          [(-0.004, 0.017, 0.42),
           (0.006, 0.017, 0.78),
           (0.009, 0.014, 0.81)],
          6, SHELL, 5, 0.68, 5, PI / 6.0)


# Each three-ring hexagonal head costs 32 triangles.
for station, bx, base, top in bitt_sites:
    for ds in (-0.172, 0.172):
        if triangles + 64 <= TRI_LIMIT:
            for side in (-1, 1):
                bolt_head((side * (bx - 0.061), -station - ds, base + 0.017),
                          (0, 0, 1), 0.0125, 0.009)

for s, z in (
    (3.012, 0.112), (3.887, 0.112),
    (3.012, 0.711), (3.887, 0.711),
    (4.684, 0.126), (5.065, 0.126),
    (4.684, 0.679), (5.065, 0.679)
):
    if triangles + 64 <= TRI_LIMIT:
        for side in (-1, 1):
            bolt_on_doubler(side, s, z)

for cx, cy, width, length in hatch_layout:
    for dx in (-1, 1):
        for dy in (-1, 1):
            if triangles + 32 <= TRI_LIMIT:
                bolt_head((cx + dx * (width * 0.5 - 0.054),
                           cy + dy * (length * 0.5 - 0.054), 0.008),
                          (0, 0, 1), 0.012, 0.007)

if triangles > TRI_LIMIT:
    raise RuntimeError("Triangle budget exceeded")


# ---------------------------------------------------------------------------
# Final mesh, face attributes and outward normals
# ---------------------------------------------------------------------------

mesh = bpy.data.meshes.new("HeronHull")
mesh.from_pydata(verts, [], faces)
mesh.materials.append(shell_material)
mesh.materials.append(deck_material)
mesh.update(calc_edges=True)

detail_attr = mesh.attributes.new("detail", "FLOAT", "FACE")
finish_attr = mesh.attributes.new("finish", "FLOAT", "FACE")
abrasion_attr = mesh.attributes.new("abrasion", "FLOAT", "POINT")

# Creating an attribute can invalidate cached RNA references.
detail_attr = mesh.attributes["detail"]
finish_attr = mesh.attributes["finish"]
abrasion_attr = mesh.attributes["abrasion"]

detail_attr.data.foreach_set("value", [a[2] for a in face_data])
finish_attr.data.foreach_set("value", [a[1] for a in face_data])
abrasion_attr.data.foreach_set("value", wear_data)

mesh.polygons.foreach_set("material_index", [a[0] for a in face_data])
mesh.polygons.foreach_set("use_smooth", [a[3] for a in face_data])

bm = bmesh.new()
bm.from_mesh(mesh)
bm.verts.ensure_lookup_table()
bm.edges.ensure_lookup_table()
bm.faces.ensure_lookup_table()

# Recalculate each closed welded component independently. The volume check
# also corrects components built with reflected local coordinate systems.
bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.normal_update()

unvisited = set(bm.faces)
components = []

while unvisited:
    seed = unvisited.pop()
    stack = [seed]
    component = [seed]
    while stack:
        f = stack.pop()
        for e in f.edges:
            for adjacent in e.link_faces:
                if adjacent in unvisited:
                    unvisited.remove(adjacent)
                    stack.append(adjacent)
                    component.append(adjacent)
    components.append(component)

for component in components:
    reference = component[0].verts[0].co.copy()
    volume6 = 0.0
    for f in component:
        points = [v.co - reference for v in f.verts]
        a = points[0]
        for i in range(1, len(points) - 1):
            volume6 += a.dot(points[i].cross(points[i + 1]))
    if volume6 < 0.0:
        bmesh.ops.reverse_faces(bm, faces=component)

bm.normal_update()

# Keep rolled sections and the fair hull smooth. Flat sheet edges, dog faces,
# internal corners and welded junctions retain their engineering creases.
finish_layer = bm.faces.layers.float.get("finish")
for e in bm.edges:
    if len(e.link_faces) != 2:
        e.smooth = False
        continue

    a, b = e.link_faces
    if not a.smooth or not b.smooth:
        e.smooth = False
        continue

    angle = e.calc_face_angle(0.0)
    threshold = math.radians(49.0)
    if finish_layer is not None:
        fa = round(a[finish_layer])
        fb = round(b[finish_layer])
        if fa == 0 and fb == 0:
            threshold = math.radians(53.0)
        elif fa in (3, 4, 5, 9) and fb in (3, 4, 5, 9):
            threshold = math.radians(58.0)
        if fa == 1 or fb == 1:
            threshold = math.radians(15.0)

    e.smooth = angle < threshold

# All sheet returns, aperture throats and fittings are closed solids.
bad_edges = [e for e in bm.edges if len(e.link_faces) != 2]
if bad_edges:
    bm.free()
    raise RuntimeError("Unclosed mesh edges in HeronHull: %d" % len(bad_edges))

bm.to_mesh(mesh)
bm.free()
mesh.update(calc_edges=True)
mesh.calc_loop_triangles()

if len(mesh.loop_triangles) > TRI_LIMIT:
    raise RuntimeError("Final triangulation exceeds 30,000 triangles")

obj = bpy.data.objects.new("HeronHull", mesh)
bpy.context.scene.collection.objects.link(obj)
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

# The object stays at the vessel origin. No UVs, auxiliary objects,
# modifiers, cameras, lights or external resources are created.
