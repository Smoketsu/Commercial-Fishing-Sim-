import bpy
import bmesh
import math
import random
from mathutils import Vector

random.seed(341976)

# NorthboundStairs
# Static replacement in the vessel's original coordinate system.
# Metres, Z up, bow along -Y. The origin remains the ship's origin.
#
# The tread dimensions and stations are retained from the supplied model.
# The tread pans are the only geometry inside either stair walking lane.
# Stringers, sockets, cleats and fasteners are carried outside those lanes.

NAME = "NorthboundStairs"
LOWER = -2.850
MAIN = 0.000
TRIANGLE_LIMIT = 12000

FLIGHTS = (
    (0.000, -8.885, -6.660, LOWER, MAIN, 1.120, 13),
    (1.770, -29.790, -27.050, LOWER, MAIN, 1.120, 13),
)

# ----------------------------------------------------------------------
# Surface definitions
#
# All finishes share one material, one Principled surface and one texture
# set. Face attributes carry the substrate and finish information.
# ----------------------------------------------------------------------

PAINT = 0
SIDEWALL = 1
BULKHEAD = 2
FLOOR = 3
DRAINPLATE = 4
CHEQUER = 5
NOSING = 6
HANDRAIL = 7
FASTENER = 8
LENS = 9
ELASTOMER = 10
CABLETRAY = 11
SERVICEPIPE = 12
STRINGER = 13
COAMING = 14
FRAME = 15
COLLAR = 16
TREAD = 17
OUTERPLATE = 18

finishes = []


def finish(color, metal, rough, kind=PAINT, wear=1.0):
    index = len(finishes)
    finishes.append((
        tuple(float(c) for c in color),
        (float(metal), float(rough), float(wear)),
        float(kind)
    ))
    return index


WALL = finish((0.464, 0.492, 0.449), 0.035, 0.545, SIDEWALL, 0.81)
BULK = finish((0.418, 0.455, 0.419), 0.035, 0.550, BULKHEAD, 0.87)
OUTSIDE = finish((0.301, 0.346, 0.335), 0.050, 0.555, OUTERPLATE, 0.94)
RIB = finish((0.308, 0.363, 0.343), 0.045, 0.525, FRAME, 0.94)
DECK = finish((0.092, 0.122, 0.127), 0.080, 0.515, FLOOR, 0.93)
DRAIN = finish((0.148, 0.175, 0.174), 0.570, 0.455, DRAINPLATE, 0.66)
ANGLE = finish((0.174, 0.203, 0.199), 0.570, 0.445, PAINT, 0.72)
BUFF = finish((0.449, 0.158, 0.033), 0.045, 0.490, COAMING, 0.98)
DARK = finish((0.061, 0.099, 0.107), 0.100, 0.510, PAINT, 0.93)
WEB = finish((0.074, 0.111, 0.118), 0.085, 0.510, STRINGER, 0.98)
STAIR = finish((0.093, 0.125, 0.129), 0.300, 0.490, TREAD, 0.88)
CHECK = finish((0.125, 0.156, 0.158), 0.530, 0.465, CHEQUER, 0.75)
NOSE = finish((0.405, 0.441, 0.430), 0.890, 0.315, NOSING, 0.34)
HAND = finish((0.351, 0.386, 0.391), 0.915, 0.290, HANDRAIL, 0.26)
BOLT = finish((0.235, 0.259, 0.249), 0.760, 0.385, FASTENER, 0.53)
PIPE = finish((0.228, 0.283, 0.271), 0.095, 0.475, SERVICEPIPE, 0.85)
CLAMP = finish((0.117, 0.144, 0.139), 0.490, 0.495, COLLAR, 0.96)
TRAY = finish((0.193, 0.217, 0.205), 0.475, 0.455, CABLETRAY, 0.81)
CABLE = finish((0.016, 0.023, 0.025), 0.000, 0.575, ELASTOMER, 0.0)
GASKET = finish((0.011, 0.016, 0.015), 0.000, 0.685, ELASTOMER, 0.0)
LAMP = finish((0.319, 0.363, 0.335), 0.115, 0.505, PAINT, 0.78)
GLASS = finish((0.409, 0.451, 0.407), 0.000, 0.440, LENS, 0.0)
CAGE = finish((0.078, 0.101, 0.098), 0.410, 0.465, PAINT, 0.88)

# ----------------------------------------------------------------------
# Procedural surface
# ----------------------------------------------------------------------


class MarineShader:
    def __init__(self):
        self.material = bpy.data.materials.new("NorthboundStairs_WeatheredSteel")
        self.material.use_nodes = True
        self.tree = self.material.node_tree
        self.nodes = self.tree.nodes
        self.links = self.tree.links
        self.nodes.clear()
        self.counter = 0

        self.output = self.node("ShaderNodeOutputMaterial")
        self.bsdf = self.node("ShaderNodeBsdfPrincipled")
        self.links.new(
            self.bsdf.outputs["BSDF"],
            self.output.inputs["Surface"]
        )

        self.p = self.node("ShaderNodeTexCoord").outputs["Object"]
        self.x, self.y, self.z = self.separate(self.p)

    def node(self, kind):
        n = self.nodes.new(kind)
        n.location = (
            -4400 + (self.counter % 19) * 218,
            2400 - (self.counter // 19) * 218
        )
        self.counter += 1
        return n

    def put(self, socket, value):
        if isinstance(value, (int, float)):
            socket.default_value = float(value)
        elif isinstance(value, (tuple, list)):
            if socket.type == 'RGBA' and len(value) == 3:
                socket.default_value = tuple(value) + (1.0,)
            else:
                socket.default_value = value
        else:
            self.links.new(value, socket)

    def op(self, operation, a, b=None):
        n = self.node("ShaderNodeMath")
        n.operation = operation
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        return n.outputs[0]

    def add(self, a, b):
        return self.op('ADD', a, b)

    def sub(self, a, b):
        return self.op('SUBTRACT', a, b)

    def mul(self, a, b):
        return self.op('MULTIPLY', a, b)

    def div(self, a, b):
        return self.op('DIVIDE', a, b)

    def minimum(self, a, b):
        return self.op('MINIMUM', a, b)

    def maximum(self, a, b):
        return self.op('MAXIMUM', a, b)

    def absolute(self, a):
        return self.op('ABSOLUTE', a)

    def inv(self, a):
        return self.sub(1.0, a)

    def fract(self, a):
        return self.op('FRACT', a)

    def floor(self, a):
        return self.op('FLOOR', a)

    def sine(self, a):
        return self.op('SINE', a)

    def clamp(self, a):
        return self.minimum(1.0, self.maximum(0.0, a))

    def sum(self, *values):
        value = values[0]
        for other in values[1:]:
            value = self.add(value, other)
        return value

    def product(self, *values):
        value = values[0]
        for other in values[1:]:
            value = self.mul(value, other)
        return value

    def smooth(self, a, lo, hi):
        n = self.node("ShaderNodeMapRange")
        n.interpolation_type = 'SMOOTHSTEP'
        n.clamp = True
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], lo)
        self.put(n.inputs[2], hi)
        self.put(n.inputs[3], 0.0)
        self.put(n.inputs[4], 1.0)
        return n.outputs[0]

    def near(self, a, inner, outer):
        return self.inv(self.smooth(a, inner, outer))

    def mix(self, fac, a, b):
        n = self.node("ShaderNodeMixRGB")
        n.blend_type = 'MIX'
        n.use_clamp = False
        self.put(n.inputs[0], fac)
        self.put(n.inputs[1], a)
        self.put(n.inputs[2], b)
        return n.outputs[0]

    def scale_color(self, color, fac):
        n = self.node("ShaderNodeVectorMath")
        n.operation = 'SCALE'
        self.put(n.inputs[0], color)
        self.put(n.inputs["Scale"], fac)
        return n.outputs[0]

    def lerp(self, fac, a, b):
        return self.add(a, self.mul(fac, self.sub(b, a)))

    def vecmul(self, a, b):
        n = self.node("ShaderNodeVectorMath")
        n.operation = 'MULTIPLY'
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        return n.outputs[0]

    def combine(self, x, y, z):
        n = self.node("ShaderNodeCombineXYZ")
        self.put(n.inputs[0], x)
        self.put(n.inputs[1], y)
        self.put(n.inputs[2], z)
        return n.outputs[0]

    def separate(self, vector):
        n = self.node("ShaderNodeSeparateXYZ")
        self.put(n.inputs[0], vector)
        return tuple(n.outputs[i] for i in range(3))

    def attribute(self, name, output="Vector"):
        n = self.node("ShaderNodeAttribute")
        n.attribute_name = name
        return n.outputs[output]

    def noise(self, scale, detail=4.0, rough=0.61, vector=None,
              distortion=0.0):
        n = self.node("ShaderNodeTexNoise")
        n.noise_dimensions = '3D'
        self.put(n.inputs["Vector"], self.p if vector is None else vector)
        self.put(n.inputs["Scale"], scale)
        self.put(n.inputs["Detail"], detail)
        self.put(n.inputs["Roughness"], rough)
        if n.inputs.get("Distortion") is not None:
            self.put(n.inputs["Distortion"], distortion)
        return n.outputs["Fac"]

    def periodic(self, q, period, offset=0.0):
        f = self.fract(self.div(self.add(q, offset), period))
        return self.mul(self.minimum(f, self.inv(f)), period)

    def is_kind(self, kind):
        return self.op(
            'LESS_THAN',
            self.absolute(self.sub(self.kind, float(kind))),
            0.25
        )

    def weld(self, distance, along, roughness):
        # A rolled weld toe, shallow undercut and irregular bead crown.
        ripple = self.sine(
            self.add(self.mul(along, 684.0), self.mul(roughness, 3.8))
        )
        crown_width = self.add(
            0.0040, self.mul(self.sub(roughness, 0.5), 0.0022)
        )
        crown = self.near(distance, 0.0004, crown_width)
        toe = self.near(
            self.absolute(self.sub(distance, 0.0057)),
            0.0003, 0.0021
        )
        h = self.sub(
            self.mul(crown, self.add(0.85, self.mul(ripple, 0.12))),
            self.mul(toe, 0.24)
        )
        return crown, toe, h

    def build(self):
        base = self.attribute("steel_color")
        metal, rough, susceptibility = self.separate(
            self.attribute("steel_response")
        )
        self.kind = self.attribute("steel_kind", "Fac")

        wall = self.is_kind(SIDEWALL)
        outer = self.is_kind(OUTERPLATE)
        bulk = self.is_kind(BULKHEAD)
        deck = self.is_kind(FLOOR)
        drain = self.is_kind(DRAINPLATE)
        check = self.is_kind(CHEQUER)
        nose = self.is_kind(NOSING)
        hand = self.is_kind(HANDRAIL)
        bolt = self.is_kind(FASTENER)
        glass = self.is_kind(LENS)
        rubber = self.is_kind(ELASTOMER)
        tray = self.is_kind(CABLETRAY)
        pipe = self.is_kind(SERVICEPIPE)
        web = self.is_kind(STRINGER)
        coaming = self.is_kind(COAMING)
        frame = self.is_kind(FRAME)
        collar = self.is_kind(COLLAR)
        tread = self.is_kind(TREAD)

        lining = self.add(wall, bulk)
        side_plate = self.add(wall, outer)
        vertical_plate = self.add(side_plate, bulk)
        large_plate = self.add(vertical_plate, deck)
        rubbed_metal = self.add(hand, nose)
        no_oxide = self.clamp(self.sum(glass, rubber, rubbed_metal))

        # Independent physical scales keep long surfaces calm while
        # retaining close-range paint texture and film variation.
        broad = self.noise(0.265, 3.5, 0.58, distortion=0.13)
        fade = self.noise(0.87, 3.7, 0.60, distortion=0.19)
        medium = self.noise(3.9, 4.1, 0.62, distortion=0.17)
        flake = self.noise(32.0, 4.2, 0.68, distortion=0.27)
        grit = self.noise(176.0, 2.7, 0.60)
        roller = self.noise(
            1.0, 3.2, 0.58,
            self.vecmul(self.p, (10.3, 9.7, 1.75)),
            0.13
        )
        vertical_noise = self.noise(
            1.0, 3.8, 0.63,
            self.vecmul(self.p, (21.0, 24.0, 1.55)),
            0.18
        )
        fine_vertical = self.noise(
            1.0, 3.0, 0.61,
            self.vecmul(self.p, (85.0, 94.0, 4.7)),
            0.12
        )

        # Actual local distances to fabricated edges, without UV maps.
        u, v, edge_enable = self.separate(
            self.attribute("plate_position")
        )
        hu, hv, unused = self.separate(
            self.attribute("plate_extent")
        )
        du = self.maximum(0.0, self.sub(hu, self.absolute(u)))
        dv = self.maximum(0.0, self.sub(hv, self.absolute(v)))
        distance = self.minimum(du, dv)

        edge = self.mul(
            edge_enable,
            self.near(distance, 0.0008, 0.0125)
        )
        rim = self.mul(
            edge_enable,
            self.near(distance, 0.0003, 0.0032)
        )
        edge_halo = self.mul(
            edge_enable,
            self.near(distance, 0.003, 0.041)
        )
        corner = self.product(
            edge_enable,
            self.near(du, 0.004, 0.058),
            self.near(dv, 0.004, 0.058)
        )

        chalk = self.sum(
            0.835,
            self.mul(broad, 0.155),
            self.mul(fade, 0.105),
            self.mul(medium, 0.030)
        )
        color = self.scale_color(base, chalk)

        # Sparse maintenance patches with softened, roller-textured edges.
        patch_field = self.sum(
            self.mul(broad, 0.42),
            self.mul(fade, 0.48),
            self.mul(roller, 0.10)
        )
        patch = self.product(
            self.smooth(patch_field, 0.590, 0.635),
            self.inv(no_oxide),
            self.add(0.30, self.mul(large_plate, 0.65))
        )
        fresh = self.scale_color(
            base, self.add(0.872, self.mul(roller, 0.075))
        )
        color = self.mix(patch, color, fresh)

        rough = self.sum(
            rough,
            self.mul(self.sub(fade, 0.5), 0.105),
            self.mul(self.sub(grit, 0.5), 0.060),
            self.mul(patch, -0.036)
        )

        # Height values are expressed in millimetres before the bump node.
        height = self.sum(
            self.mul(self.sub(grit, 0.5), 0.105),
            self.mul(self.sub(flake, 0.5), 0.083),
            self.mul(self.sub(medium, 0.5), 0.033),
            self.mul(patch, 0.053)
        )

        # Lining paint transition is entirely in the finish.
        low_band = self.product(
            lining,
            self.near(self.z, -2.198, -2.187)
        )
        lower_color = self.scale_color((0.090, 0.137, 0.143), chalk)
        color = self.mix(low_band, color, lower_color)

        band_edge = self.product(
            lining,
            self.near(
                self.absolute(self.add(self.z, 2.191)),
                0.0003, 0.0031
            )
        )
        height = self.add(height, self.mul(band_edge, 0.061))

        # Subtle plate deflection between frames and stiffeners.
        side_bay = self.periodic(self.y, 1.09, 10.32)
        end_bay = self.periodic(self.x, 1.10, 0.55)
        deck_bay = self.periodic(self.y, 1.52, 10.27)
        deck_long = self.periodic(self.x, 2.20, 1.10)

        bay = self.sum(
            self.product(
                side_plate,
                self.smooth(side_bay, 0.012, 0.545)
            ),
            self.product(
                bulk,
                self.smooth(end_bay, 0.012, 0.550)
            ),
            self.product(
                deck,
                self.smooth(deck_bay, 0.012, 0.760),
                self.smooth(deck_long, 0.012, 1.10)
            )
        )
        vertical_shape = self.product(
            self.smooth(self.z, -2.84, -2.21),
            self.near(self.z, -0.86, -0.16)
        )
        plate_dish = self.product(
            bay,
            self.add(0.54, self.mul(fade, 0.59)),
            self.add(deck, self.mul(vertical_plate, vertical_shape))
        )
        height = self.sub(height, self.mul(plate_dish, 1.22))

        side_joint = self.periodic(self.y, 2.18, 10.32)
        bulk_joint = self.periodic(self.x, 2.20, 0.55)
        deck_joint = self.minimum(deck_bay, deck_long)

        sheet_joint = self.sum(
            self.mul(side_plate, side_joint),
            self.mul(bulk, bulk_joint),
            self.mul(deck, deck_joint),
            self.mul(self.inv(large_plate), 2.0)
        )

        joint_axis = self.add(
            self.mul(vertical_plate, self.z),
            self.mul(deck, self.add(self.x, self.y))
        )

        crown, toe, weld_height = self.weld(
            sheet_joint, joint_axis, flake
        )

        height = self.add(height, self.mul(weld_height, 0.92))
        color = self.mix(
            self.mul(toe, 0.27), color, (0.043, 0.054, 0.051)
        )
        color = self.mix(
            self.mul(crown, 0.11), color,
            self.scale_color(base, 1.12)
        )

        # Welds joining the side frames to the hull lining.
        frame_toe = self.product(
            side_plate,
            self.near(
                self.absolute(self.sub(side_bay, 0.045)),
                0.0007, 0.0054
            )
        )
        floor_toe = self.mul(
            vertical_plate,
            self.near(
                self.absolute(self.add(self.z, 2.794)),
                0.0007, 0.0062
            )
        )
        height = self.sum(
            height,
            self.mul(frame_toe, 0.51),
            self.mul(floor_toe, 0.79)
        )

        # Runoff coordinates are anchored to real seams, pipe collars,
        # tread bolts and jamb fasteners. Their second component increases
        # downward in vessel coordinates.
        source_u, source_drop, pitch = self.separate(
            self.attribute("runoff_m")
        )
        source_strength, source_rise, source_size = self.separate(
            self.attribute("runoff_control")
        )

        safe_pitch = self.maximum(pitch, 0.001)
        source_index = self.floor(
            self.add(self.div(source_u, safe_pitch), 0.5)
        )
        lateral = self.sub(
            source_u, self.mul(source_index, safe_pitch)
        )
        fall = self.add(
            source_drop, self.mul(source_index, source_rise)
        )
        positive_fall = self.maximum(fall, 0.0)

        # A different catchment size for each fitting. The field used
        # here is constant through the vertical length of each streak.
        source_coordinate = self.combine(
            self.add(source_index, self.mul(self.x, 0.137)),
            self.add(
                self.mul(self.y, 0.173),
                self.mul(source_size, 13.0)
            ),
            self.add(self.mul(self.kind, 1.787), 8.21)
        )
        catchment = self.noise(
            1.97, 2.2, 0.55, source_coordinate, 0.12
        )

        active_source = self.product(
            source_strength,
            self.smooth(catchment, 0.305, 0.645),
            self.smooth(fall, -0.011, 0.004)
        )

        streak_length = self.product(
            source_size,
            self.add(
                0.145,
                self.mul(
                    self.smooth(catchment, 0.27, 0.73), 1.085
                )
            )
        )
        lifetime = self.div(
            positive_fall, self.maximum(streak_length, 0.025)
        )
        taper = self.near(lifetime, 0.10, 1.0)

        creep = self.product(
            self.sub(vertical_noise, 0.5),
            self.add(
                0.005,
                self.mul(self.minimum(positive_fall, 0.8), 0.029)
            )
        )
        drip_axis = self.absolute(self.add(lateral, creep))

        run_width = self.product(
            self.add(0.0036, self.mul(catchment, 0.017)),
            self.add(0.21, self.mul(taper, 0.79)),
            self.add(0.74, self.mul(fine_vertical, 0.55))
        )
        relative_width = self.div(
            drip_axis, self.maximum(run_width, 0.0005)
        )

        drip_core = self.product(
            active_source,
            taper,
            self.near(relative_width, 0.18, 0.97),
            self.add(0.55, self.mul(fine_vertical, 0.45))
        )
        drip_bleed = self.product(
            active_source,
            taper,
            self.near(relative_width, 0.65, 3.35),
            self.add(0.23, self.mul(vertical_noise, 0.49))
        )
        source_bloom = self.product(
            source_strength,
            self.near(self.absolute(fall), 0.001, 0.036),
            self.near(self.absolute(lateral), 0.004, 0.039),
            self.smooth(catchment, 0.29, 0.63)
        )

        color = self.mix(
            self.mul(drip_bleed, 0.55), color,
            (0.208, 0.102, 0.039)
        )
        color = self.mix(
            self.mul(drip_core, 0.73), color,
            (0.128, 0.044, 0.012)
        )

        # Distress is confined to fabrication features and rub zones.
        # Broad undamaged areas remain painted.
        seam_source = self.product(
            large_plate,
            self.near(sheet_joint, 0.002, 0.024)
        )
        structural_source = self.clamp(self.sum(
            self.mul(edge, 0.82),
            self.mul(corner, 0.39),
            self.mul(seam_source, 0.79),
            self.mul(frame_toe, 0.84),
            self.mul(floor_toe, 0.88),
            self.mul(source_bloom, 0.82),
            self.mul(collar, 0.16),
            self.mul(bolt, 0.18)
        ))

        rust_field = self.sum(
            self.mul(fade, 0.37),
            self.mul(medium, 0.32),
            self.mul(flake, 0.24),
            self.mul(grit, 0.07)
        )
        local_failure = self.product(
            structural_source,
            susceptibility,
            self.inv(no_oxide),
            self.inv(self.mul(patch, 0.76))
        )
        failed_paint = self.product(
            local_failure,
            self.smooth(rust_field, 0.454, 0.608)
        )

        heavy_oxide = self.product(
            failed_paint,
            self.smooth(
                self.add(
                    self.mul(flake, 0.56),
                    self.mul(medium, 0.44)
                ),
                0.39, 0.66
            )
        )

        primer = self.mix(
            medium, (0.092, 0.038, 0.022), (0.216, 0.083, 0.037)
        )
        oxide_color = self.mix(
            self.smooth(flake, 0.24, 0.76),
            (0.047, 0.015, 0.006),
            (0.258, 0.076, 0.015)
        )
        color = self.mix(failed_paint, color, primer)
        color = self.mix(heavy_oxide, color, oxide_color)

        metal = self.mul(metal, self.inv(failed_paint))
        rough = self.sum(
            rough,
            self.mul(failed_paint, 0.085),
            self.mul(heavy_oxide, 0.118),
            self.mul(drip_core, 0.047)
        )
        height = self.sum(
            height,
            self.mul(failed_paint, -0.204),
            self.mul(heavy_oxide, 0.265),
            self.mul(rim, -0.075)
        )

        # Dirt accumulates along the actual deck, wall heels, drains,
        # partition feet and lower faces of the frames.
        low = self.near(self.z, -2.826, -2.445)
        abs_x = self.absolute(self.x)
        wall_proximity = self.smooth(abs_x, 2.91, 3.307)
        drain_proximity = self.near(
            self.absolute(self.sub(abs_x, 0.88)),
            0.045, 0.209
        )
        door_distance = self.minimum(
            self.absolute(self.add(self.y, 15.75)),
            self.absolute(self.add(self.y, 20.05))
        )
        partition_foot = self.product(
            self.near(door_distance, 0.045, 0.194),
            self.smooth(abs_x, 0.55, 0.74)
        )
        floor_corner = self.maximum(
            wall_proximity,
            self.maximum(self.mul(drain_proximity, 0.82), partition_foot)
        )

        grime_site = self.maximum(
            self.product(deck, floor_corner),
            self.product(
                low,
                self.clamp(self.sum(
                    vertical_plate, frame, coaming, web,
                    self.mul(edge_halo, 0.46)
                ))
            )
        )
        grime = self.product(
            grime_site,
            self.add(0.21, self.mul(medium, 0.68)),
            self.add(0.56, self.mul(vertical_noise, 0.44))
        )
        color = self.mix(grime, color, (0.021, 0.029, 0.026))
        rough = self.add(rough, self.mul(grime, 0.07))

        salt_site = self.clamp(self.sum(
            self.mul(low, 0.70),
            self.mul(corner, 0.51),
            self.mul(edge_halo, 0.21),
            self.mul(drip_bleed, 0.26),
            self.mul(floor_corner, deck)
        ))
        salt = self.product(
            self.inv(glass),
            salt_site,
            self.smooth(
                self.add(
                    self.mul(flake, 0.64),
                    self.mul(medium, 0.36)
                ),
                0.535, 0.696
            )
        )
        color = self.mix(
            self.mul(salt, 0.33), color,
            (0.494, 0.495, 0.425)
        )
        rough = self.add(rough, self.mul(salt, 0.115))
        height = self.add(height, self.mul(salt, 0.103))

        # Boot-polished passage and intermittent wet contamination.
        lane = self.near(abs_x, 0.25, 0.77)
        traffic = self.product(
            deck, lane, self.smooth(medium, 0.26, 0.64)
        )
        color = self.mix(
            self.mul(traffic, 0.27), color,
            (0.171, 0.193, 0.190)
        )

        wet_field = self.sum(
            self.mul(broad, 0.51),
            self.mul(fade, 0.32),
            self.mul(medium, 0.17)
        )
        wet = self.product(
            self.clamp(self.sum(deck, drain, check)),
            self.smooth(wet_field, 0.514, 0.641)
        )
        color = self.mix(
            self.mul(wet, 0.46), color,
            (0.029, 0.042, 0.039)
        )
        rough = self.sum(
            rough,
            self.mul(wet, -0.177),
            self.mul(traffic, -0.084)
        )
        height = self.add(
            height,
            self.product(deck, self.sub(grit, 0.5), 0.49)
        )

        # Alternating raised chequer, baked entirely into the finish.
        cu = self.mul(self.x, 1.0 / 0.038)
        cv = self.mul(self.y, 1.0 / 0.038)
        a = self.sub(self.fract(cu), 0.5)
        b = self.sub(self.fract(cv), 0.5)
        parity = self.fract(
            self.mul(self.add(self.floor(cu), self.floor(cv)), 0.5)
        )
        orientation = self.sub(1.0, self.mul(parity, 4.0))
        b_rot = self.mul(b, orientation)

        diamond = self.add(
            self.mul(self.absolute(self.add(a, b_rot)), 1.54),
            self.mul(self.absolute(self.sub(a, b_rot)), 6.76)
        )
        raised = self.product(
            check, self.near(diamond, 0.68, 1.03)
        )
        worn_chequer = self.product(
            raised,
            self.add(0.42, self.mul(medium, 0.58))
        )
        height = self.add(height, self.mul(raised, 1.42))
        color = self.mix(
            self.mul(worn_chequer, 0.57), color,
            (0.337, 0.351, 0.342)
        )
        metal = self.add(metal, self.mul(worn_chequer, 0.31))
        rough = self.sub(rough, self.mul(worn_chequer, 0.139))

        # Drain cover slots retain solid margins and closed backing.
        sx = self.absolute(self.sub(abs_x, 0.88))
        sy = self.periodic(self.y, 0.031, 10.90)
        slot_shape = self.add(
            self.mul(sy, 1.0 / 0.0062),
            self.mul(self.smooth(sx, 0.048, 0.061), 1.63)
        )
        slot = self.product(
            drain,
            self.near(slot_shape, 0.65, 1.09),
            self.smooth(distance, 0.006, 0.016)
        )
        height = self.sub(height, self.mul(slot, 1.45))
        color = self.mix(slot, color, (0.006, 0.010, 0.011))
        rough = self.add(rough, self.mul(slot, 0.18))
        metal = self.mul(metal, self.inv(self.mul(slot, 0.87)))

        # Pressed cable tray ventilation.
        tray_y = self.periodic(self.y, 0.057, 0.015)
        tray_z = self.absolute(self.add(self.z, 0.332))
        punch = self.product(
            tray,
            self.near(
                self.maximum(
                    self.mul(tray_y, 1.0 / 0.015),
                    self.mul(tray_z, 1.0 / 0.008)
                ),
                0.63, 1.05
            )
        )
        color = self.mix(
            self.mul(punch, 0.81), color,
            (0.017, 0.024, 0.023)
        )
        height = self.sub(height, self.mul(punch, 0.79))

        # Brushed steel occurs at the actual contact surfaces.
        grain = self.noise(
            1.0, 3.0, 0.58,
            self.vecmul(self.p, (8.0, 151.0, 109.0)),
            0.11
        )
        polishing = self.product(
            rubbed_metal,
            self.smooth(
                self.add(self.mul(grain, 0.48), self.mul(fade, 0.52)),
                0.28, 0.70
            )
        )
        steel_color = self.scale_color(
            base,
            self.sum(
                0.72, self.mul(grain, 0.29), self.mul(fade, 0.23)
            )
        )
        color = self.mix(
            self.mul(rubbed_metal, 0.87), color, steel_color
        )
        rough = self.sub(rough, self.mul(polishing, 0.082))

        fine_groove = self.product(
            nose,
            self.near(
                self.periodic(self.x, 0.008, 0.003),
                0.0004, 0.0015
            )
        )
        color = self.mix(
            self.mul(fine_groove, 0.24), color,
            (0.093, 0.111, 0.112)
        )
        height = self.sum(
            height,
            self.mul(fine_groove, -0.27),
            self.product(rubbed_metal, self.sub(grain, 0.5), 0.057)
        )

        scratch_field = self.noise(
            1.0, 2.6, 0.56,
            self.vecmul(self.p, (105.0, 6.0, 69.0)),
            0.20
        )
        scratches = self.product(
            self.clamp(self.sum(
                self.mul(traffic, 0.74), check, nose,
                self.mul(coaming, 0.43), self.mul(tread, 0.24)
            )),
            self.smooth(scratch_field, 0.665, 0.788),
            self.smooth(flake, 0.35, 0.61)
        )
        color = self.mix(
            self.mul(scratches, 0.38), color,
            (0.272, 0.291, 0.283)
        )
        metal = self.add(metal, self.mul(scratches, 0.27))
        height = self.sub(height, self.mul(scratches, 0.127))

        # Opaque frosted glass and aged cable insulation.
        frost = self.smooth(medium, 0.25, 0.76)
        glass_color = self.mix(
            frost, (0.283, 0.327, 0.309),
            (0.527, 0.550, 0.481)
        )
        glass_color = self.mix(
            self.mul(edge_halo, 0.23),
            glass_color, (0.129, 0.161, 0.146)
        )
        color = self.mix(glass, color, glass_color)
        rough = self.lerp(glass, rough, self.add(0.34, self.mul(grit, 0.18)))
        height = self.lerp(glass, height, self.mul(grit, 0.034))

        insulation = self.scale_color(
            base, self.add(0.70, self.mul(medium, 0.56))
        )
        color = self.mix(rubber, color, insulation)
        height = self.lerp(rubber, height, self.mul(grit, 0.046))

        metal = self.product(
            self.clamp(metal),
            self.inv(glass),
            self.inv(rubber)
        )
        rough = self.minimum(0.94, self.maximum(0.17, rough))

        self.put(self.bsdf.inputs["Base Color"], color)
        self.put(self.bsdf.inputs["Metallic"], metal)
        self.put(self.bsdf.inputs["Roughness"], rough)

        bump = self.node("ShaderNodeBump")
        self.put(bump.inputs["Height"], height)
        self.put(bump.inputs["Strength"], 0.67)
        self.put(bump.inputs["Distance"], 0.001)
        self.links.new(bump.outputs["Normal"], self.bsdf.inputs["Normal"])

        bump.location = (130, 50)
        self.bsdf.location = (410, 300)
        self.output.location = (720, 300)

        self.material.diffuse_color = (0.271, 0.314, 0.305, 1.0)
        return self.material


# ----------------------------------------------------------------------
# Closed solid mesh construction
# ----------------------------------------------------------------------

vertices = []
faces = []
face_finishes = []
face_details = []
face_smooth = []

plate_positions = []
plate_extents = []
runoff_positions = []
runoff_controls = []

triangle_count = 0
walking_faces = set()

# Runoff definition:
# horizontal coordinate axis, first source coordinate, source elevation,
# source pitch, elevation change per station, strength, maximum run length.


def runoff(axis, origin, z, pitch=50.0, rise=0.0,
           strength=1.0, length=0.75):
    return (
        0 if axis == 'X' else 1,
        float(origin), float(z), float(pitch),
        float(rise), float(strength), float(length)
    )


def vertex(co):
    vertices.append(tuple(float(c) for c in co))
    return len(vertices) - 1


def face(indices, mat, detail=0.5, smooth=False, source=None,
         edges=True, walking=False):
    global triangle_count

    ids = tuple(indices)
    if len(ids) < 3:
        raise ValueError("Invalid polygon")

    if walking:
        walking_faces.add(len(faces))

    faces.append(ids)
    face_finishes.append(mat)
    face_details.append(float(detail))
    face_smooth.append(bool(smooth))
    triangle_count += len(ids) - 2

    # Physical face coordinates for small-scale edge damage.
    # Cylindrical facets never acquire artificial longitudinal rust seams.
    if len(ids) == 4 and not smooth and edges:
        p = [Vector(vertices[i]) for i in ids]
        u = 0.25 * ((p[1] - p[0]).length + (p[2] - p[3]).length)
        v = 0.25 * ((p[3] - p[0]).length + (p[2] - p[1]).length)
        u = max(u, 0.00001)
        v = max(v, 0.00001)

        plate_positions.extend((
            (-u, -v, 1.0),
            ( u, -v, 1.0),
            ( u,  v, 1.0),
            (-u,  v, 1.0),
        ))
        plate_extents.extend([(u, v, 0.0)] * 4)
    else:
        plate_positions.extend([(0.0, 0.0, 0.0)] * len(ids))
        plate_extents.extend([(1.0, 1.0, 0.0)] * len(ids))

    if source is None:
        runoff_positions.extend([(0.0, 0.0, 1.0)] * len(ids))
        runoff_controls.extend([(0.0, 0.0, 0.1)] * len(ids))
    else:
        axis, origin, z0, pitch, rise, strength, length = source
        for idx in ids:
            co = vertices[idx]
            runoff_positions.append((
                co[axis] - origin,
                z0 - co[2],
                pitch
            ))
            runoff_controls.append((strength, rise, length))


def section_point(axis, distance, point):
    u, v = point
    if axis == 'X':
        return (distance, u, v)
    if axis == 'Y':
        return (u, distance, v)
    return (u, v, distance)


def prism(axis, low, high, profile, mat, detail=0.5,
          edge_mats=None, edge_details=None, cap_mat=None,
          cap_detail=None, smooth_edges=None, source=None,
          walking=False):
    if high <= low:
        raise ValueError("Invalid extrusion interval")

    n = len(profile)
    area = sum(
        profile[i][0] * profile[(i + 1) % n][1]
        - profile[(i + 1) % n][0] * profile[i][1]
        for i in range(n)
    )

    if abs(area) < 1.0e-12:
        raise ValueError("Zero area section")

    direction = area * (-1.0 if axis == 'Y' else 1.0)

    a = [vertex(section_point(axis, low, p)) for p in profile]
    b = [vertex(section_point(axis, high, p)) for p in profile]

    cm = mat if cap_mat is None else cap_mat
    cd = detail if cap_detail is None else cap_detail

    if direction > 0.0:
        face(reversed(a), cm, cd, source=source, walking=walking)
        face(b, cm, cd, source=source, walking=walking)
    else:
        face(a, cm, cd, source=source, walking=walking)
        face(reversed(b), cm, cd, source=source, walking=walking)

    for i in range(n):
        j = (i + 1) % n
        ids = [a[i], a[j], b[j], b[i]]
        if direction < 0.0:
            ids.reverse()

        fm = mat if edge_mats is None else edge_mats.get(i, mat)
        fd = detail if edge_details is None else edge_details.get(i, detail)
        sm = smooth_edges is not None and i in smooth_edges

        face(ids, fm, fd, sm, source=source, walking=walking)


def box(center, size, mat, detail=0.5, surface=None,
        source=None, surface_sources=None):
    x, y, z = center
    dx, dy, dz = (c * 0.5 for c in size)

    if min(dx, dy, dz) <= 0.0:
        raise ValueError("Invalid box dimensions")

    ids = [
        vertex((x - dx, y - dy, z - dz)),
        vertex((x + dx, y - dy, z - dz)),
        vertex((x + dx, y + dy, z - dz)),
        vertex((x - dx, y + dy, z - dz)),
        vertex((x - dx, y - dy, z + dz)),
        vertex((x + dx, y - dy, z + dz)),
        vertex((x + dx, y + dy, z + dz)),
        vertex((x - dx, y + dy, z + dz)),
    ]

    planes = (
        ('bottom', (0, 3, 2, 1)),
        ('top',    (4, 5, 6, 7)),
        ('front',  (0, 1, 5, 4)),
        ('right',  (1, 2, 6, 5)),
        ('back',   (2, 3, 7, 6)),
        ('left',   (3, 0, 4, 7)),
    )

    for key, order in planes:
        fm, fd = mat, detail
        if surface and key in surface:
            fm, fd = surface[key]

        fs = source
        if surface_sources and key in surface_sources:
            fs = surface_sources[key]

        face([ids[i] for i in order], fm, fd, source=fs)


def sweep(points, radius, sides, mat, detail=0.5,
          basis=None, smooth=True, phase=0.0,
          cap_mat=None, cap_detail=None, source=None):
    path = [Vector(p) for p in points]

    if len(path) < 2:
        raise ValueError("A tube requires at least two path stations")

    tangents = []
    for i in range(len(path)):
        if i == 0:
            t = (path[1] - path[0]).normalized()
        elif i == len(path) - 1:
            t = (path[-1] - path[-2]).normalized()
        else:
            before = (path[i] - path[i - 1]).normalized()
            after = (path[i + 1] - path[i]).normalized()
            t = (before + after).normalized()

        if t.length_squared < 0.9:
            raise ValueError("Invalid tube tangent")
        tangents.append(t)

    if basis is None:
        t = tangents[0]
        basis = (1.0, 0.0, 0.0) if abs(t.x) < 0.85 else (0.0, 1.0, 0.0)

    reference = Vector(basis)
    rings = []

    for i, (p, t) in enumerate(zip(path, tangents)):
        u = (reference - t * reference.dot(t)).normalized()
        if u.length_squared < 0.5:
            raise ValueError("Invalid tube reference direction")

        v = t.cross(u).normalized()
        r = radius[i] if isinstance(radius, (tuple, list)) else radius

        ring = []
        for j in range(sides):
            angle = 2.0 * math.pi * j / sides + phase
            ring.append(vertex(
                p + u * (r * math.cos(angle)) + v * (r * math.sin(angle))
            ))
        rings.append(ring)
        reference = u

    cm = mat if cap_mat is None else cap_mat
    cd = detail if cap_detail is None else cap_detail

    face(reversed(rings[0]), cm, cd, source=source)
    face(rings[-1], cm, cd, source=source)

    for a, b in zip(rings[:-1], rings[1:]):
        for i in range(sides):
            j = (i + 1) % sides
            face(
                (a[i], a[j], b[j], b[i]),
                mat, detail, smooth, source=source,
                edges=not smooth
            )


def tube(a, b, radius, mat, detail=0.5, sides=8,
         smooth=True, phase=0.0, cap_mat=None, source=None):
    sweep(
        (a, b), radius, sides, mat, detail,
        smooth=smooth, phase=phase,
        cap_mat=cap_mat, source=source
    )


def bolt(a, b, radius=0.018, detail=1.0):
    tube(
        a, b, radius, BOLT, detail, 6, False,
        random.uniform(0.0, math.pi / 3.0)
    )


def bevelled_rectangle(cx, cy, sx, sy, bevel):
    x0, x1 = cx - sx * 0.5, cx + sx * 0.5
    y0, y1 = cy - sy * 0.5, cy + sy * 0.5
    b = min(bevel, sx * 0.4, sy * 0.4)

    return (
        (x0 + b, y0),
        (x1 - b, y0),
        (x1, y0 + b),
        (x1, y1 - b),
        (x1 - b, y1),
        (x0 + b, y1),
        (x0, y1 - b),
        (x0, y0 + b),
    )


# ----------------------------------------------------------------------
# Lower passage shell
# ----------------------------------------------------------------------

box(
    (0.0, -20.38, -2.91),
    (6.68, 20.68, 0.12),
    DARK, 0.20,
    {
        "top": (DECK, 1.0),
        "bottom": (DARK, 0.15)
    }
)

for sign in (-1, 1):
    inside = "right" if sign < 0 else "left"
    outside = "left" if sign < 0 else "right"

    wall_source = runoff(
        'Y', -10.32 + sign * 0.049, -0.258,
        1.09, 0.0, 0.92, 1.35
    )
    exterior_source = runoff(
        'Y', -10.32 - sign * 0.043, -0.043,
        1.09, 0.0, 0.89, 1.66
    )

    box(
        (sign * 3.36, -20.39, -1.43),
        (0.09, 20.72, 2.85),
        WALL, 0.25,
        {
            inside: (WALL, 0.5),
            outside: (OUTSIDE, 0.20),
            "top": (RIB, 0.20),
            "bottom": (DARK, 0.15),
        },
        surface_sources={
            inside: wall_source,
            outside: exterior_source
        }
    )

box(
    (0.0, -30.72, -1.42),
    (6.65, 0.11, 2.83),
    BULK, 0.25,
    {
        "back": (BULK, 0.5),
        "front": (OUTSIDE, 0.20),
        "top": (RIB, 0.20)
    },
    source=runoff('X', -2.75, -0.162, 1.10, 0.0, 0.78, 1.08)
)

box(
    (0.0, -10.12, -1.44),
    (6.635, 0.04, 2.68),
    BULK, 0.30,
    {"front": (BULK, 0.5)},
    source=runoff('X', -2.38, -0.16, 0.89, 0.0, 0.69, 0.92)
)

# Close the original narrow gap beneath the end lining.
box(
    (0.0, -10.122, -2.814),
    (6.636, 0.043, 0.078),
    DARK, 0.5
)

frame_stations = tuple(-10.32 - 1.09 * i for i in range(19))

for sign in (-1, 1):
    for index, y in enumerate(frame_stations):
        frame_source = runoff(
            'Y', y + sign * 0.033, -0.222,
            50.0, 0.0,
            random.uniform(0.45, 0.94),
            random.uniform(0.43, 1.17)
        )

        # Overlapping web and cap avoid gaps at the welded junction.
        box(
            (sign * 3.26, y, -1.43),
            (0.14, 0.09, 2.72),
            RIB, 0.5,
            {
                "top": (RIB, 0.20),
                "bottom": (DARK, 0.20)
            },
            source=frame_source
        )
        box(
            (sign * 3.18, y, -1.4305),
            (0.03, 0.18, 2.717),
            RIB, 0.5,
            source=frame_source
        )

    box(
        (sign * 3.247, -20.39, -2.815),
        (0.163, 20.55, 0.078),
        DARK, 0.5,
        source=runoff(
            'Y', -10.32, -2.778, 1.09, 0.0, 0.89, 0.105
        )
    )

# ----------------------------------------------------------------------
# Overhead framing with the original stairwell cut-out
# ----------------------------------------------------------------------

beam_stations = (
    -10.27, -11.79, -13.31, -14.83, -16.35,
    -17.87, -19.39, -20.91, -22.43, -25.47
)

for y in beam_stations:
    depth = 0.10 if y in (-11.79, -20.91) else 0.11

    box(
        (-0.03, y, -0.21),
        (6.47, depth, 0.16),
        RIB, 0.25,
        {
            "bottom": (RIB, 0.30),
            "top": (RIB, 0.15)
        },
        source=runoff('X', -2.76, -0.136, 1.38, 0.0, 0.50, 0.15)
    )

short_beams = (-23.95, -26.99, -28.51, -30.03)

for y in short_beams:
    # The starboard end stops at x=0.80. No transverse steel is allowed
    # to continue over the open stair treads.
    box(
        (-1.14, y, -0.20),
        (3.88, 0.11, 0.13),
        RIB, 0.25,
        {"bottom": (RIB, 0.30)},
        source=runoff('X', -2.76, -0.139, 1.38, 0.0, 0.50, 0.14)
    )

for x, width in ((-3.130, 0.143), (0.754, 0.108), (3.147, 0.124)):
    box(
        (x, -20.39, -0.171),
        (width, 20.50, 0.132),
        RIB, 0.23,
        source=runoff('Y', -10.27, -0.111, 1.52, 0.0, 0.53, 0.14)
    )

# ----------------------------------------------------------------------
# Removable walkway covers and retaining angles
# ----------------------------------------------------------------------

for sign, count in ((1, 14), (-1, 18)):
    for i in range(count):
        y = -10.90 - 1.14 * i

        box(
            (sign * 0.88, y, -2.841),
            (0.16, 1.02, 0.022),
            ANGLE, 0.5,
            {
                "top": (DRAIN, 1.0),
                "bottom": (DARK, 0.15)
            }
        )

        box(
            (sign * 0.68, y, -2.841),
            (0.05, 1.06, 0.022),
            ANGLE, 0.5,
            {
                "top": (ANGLE, 1.0),
                "bottom": (DARK, 0.15)
            }
        )

# ----------------------------------------------------------------------
# Transverse partitions and unobstructed door coamings
# ----------------------------------------------------------------------

door_stations = (-15.75, -20.05)

for y in door_stations:
    for sign in (-1, 1):
        box(
            (sign * 2.02, y, -1.43),
            (2.64, 0.12, 2.72),
            BULK, 0.5,
            source=runoff(
                'X', sign * 0.745, -0.181,
                1.10, 0.0, 0.83, 1.26
            )
        )

        # Welded heel plates terminate at the doorway edges.
        box(
            (sign * 2.02, y, -2.819),
            (2.638, 0.127, 0.072),
            DARK, 0.5,
            source=runoff(
                'X', sign * 0.745, -2.785,
                1.10, 0.0, 0.77, 0.073
            )
        )

    box(
        (0.0, y, -0.35),
        (1.40, 0.14, 0.52),
        RIB, 0.5,
        source=runoff('X', -0.61, -0.103, 1.22, 0.0, 0.71, 0.45)
    )

    # Continuous flush faces for the game's applied decals.
    box(
        (0.0, y, -0.42),
        (1.34, 0.224, 0.26),
        RIB, 0.5,
        {
            "front": (RIB, 0.5),
            "back": (RIB, 0.5),
            "bottom": (DARK, 0.5)
        }
    )

    for sign in (-1, 1):
        x = sign * 0.70

        jamb_source = runoff(
            'X', x - sign * 0.004, -1.448,
            50.0, 0.0, 0.93, 0.67
        )

        # Genuine clipped corners on the frequently handled jambs.
        prism(
            'Z', -2.850, -0.610,
            bevelled_rectangle(x, y, 0.09, 0.15, 0.011),
            BUFF, 1.0,
            cap_detail=0.30,
            source=jamb_source
        )

        box(
            (sign * 0.663, y, -1.735),
            (0.014, 0.158, 2.218),
            GASKET, 1.0
        )

        box(
            (x, y, -1.77),
            (0.11, 0.18, 0.85),
            ANGLE, 1.0,
            source=jamb_source
        )

        for side in (-1, 1):
            for bolt_z in (-1.448, -2.092):
                bolt(
                    (x, y + side * 0.086, bolt_z),
                    (x, y + side * 0.101, bolt_z),
                    0.016, 1.0
                )

# ----------------------------------------------------------------------
# Service pipes with rolled collars and integral hanger necks
# ----------------------------------------------------------------------

clamp_stations = tuple(-10.41 - 1.16 * i for i in range(18))

for sign in (-1, 1):
    x = sign * 2.76

    tube(
        (x, -30.54, -0.49),
        (x, -10.12, -0.49),
        0.075, PIPE, 0.30, 14,
        source=runoff(
            'Y', -10.41 + sign * 0.027, -0.423,
            1.16, 0.0, 0.93, 0.174
        )
    )

    box(
        (x, -20.34, -0.251),
        (0.077, 20.42, 0.086),
        RIB, 0.20,
        source=runoff('Y', -10.41, -0.214, 1.16, 0.0, 0.61, 0.122)
    )

    for y in clamp_stations:
        # An integral extruded collar and neck joins the service pipe
        # to the overhead mounting channel without a floating bracket.
        profile = []

        first_angle = math.radians(76.5)
        sweep_angle = math.radians(333.0)

        for i in range(11):
            angle = first_angle - sweep_angle * i / 10.0
            profile.append((
                x + 0.100 * math.cos(angle),
                -0.49 + 0.100 * math.sin(angle)
            ))

        profile.extend((
            (x - 0.0215, -0.278),
            (x + 0.0215, -0.278),
        ))

        prism(
            'Y', y - 0.030, y + 0.030,
            profile, CLAMP, 0.30,
            smooth_edges=set(range(10)),
            cap_detail=0.30,
            source=runoff(
                'X', x + sign * 0.019, -0.388,
                50.0, 0.0,
                random.uniform(0.64, 1.0),
                random.uniform(0.11, 0.23)
            )
        )

# ----------------------------------------------------------------------
# Folded overhead cable trays and armoured cables
# ----------------------------------------------------------------------

for sign in (-1, 1):
    x = sign * 1.145
    start = -30.49 if sign < 0 else -25.58
    end = -10.17

    # The port tray terminates ahead of the stair opening.
    tray_section = (
        (x - 0.115, -0.394),
        (x - 0.115, -0.245),
        (x + 0.115, -0.245),
        (x + 0.115, -0.394),
        (x + 0.101, -0.394),
        (x + 0.101, -0.259),
        (x - 0.101, -0.259),
        (x - 0.101, -0.394),
    )

    prism(
        'Y', start, end,
        tray_section, TRAY, 0.25,
        source=runoff(
            'Y', -10.27, -0.258,
            1.52, 0.0, 0.54, 0.143
        )
    )

    for offset, radius in (
        (-0.063, 0.026),
        (0.000, 0.031),
        (0.063, 0.026)
    ):
        tube(
            (x + offset, start - 0.008, -0.348),
            (x + offset, end + 0.008, -0.348),
            radius, CABLE, 0.30, 6
        )

    for i in range(12):
        t = (i + 0.25) / 11.50
        y = start + (end - start) * t

        box(
            (x, y, -0.376),
            (0.231, 0.027, 0.019),
            CLAMP, 0.30
        )

# ----------------------------------------------------------------------
# Companion ladder and rounded grab returns
# ----------------------------------------------------------------------

ladder_x = (-2.38, -3.27)
ladder_y = -10.47

for x in ladder_x:
    tube(
        (x, ladder_y, -2.85),
        (x, ladder_y, 0.908),
        0.045, BUFF, 1.0, 12,
        source=runoff(
            'X', x + 0.012, 0.105,
            50.0, 0.0, 0.63, 0.60
        )
    )

    for z in (-2.66, -0.16):
        tube(
            (x, -10.475, z),
            (x, -10.137, z),
            0.040, CLAMP, 0.5, 8
        )

        box(
            (x, -10.150, z),
            (0.128, 0.034, 0.144),
            RIB, 0.5,
            source=runoff(
                'X', x, z + 0.026,
                50.0, 0.0, 0.91, 0.155
            )
        )

    # Two true bent tube returns with circular cross sections.
    return_path = [
        (x, -10.47000, 0.85500),
        (x, -10.47000, 0.88000),
        (x, -10.47804, 0.91000),
        (x, -10.50000, 0.93196),
        (x, -10.53000, 0.94000),
        (x, -11.30000, 0.94000),
        (x, -11.34243, 0.92243),
        (x, -11.36000, 0.88000),
        (x, -11.36000, 0.00000),
    ]

    sweep(
        return_path, 0.030, 10, HAND, 1.0,
        basis=(1.0, 0.0, 0.0)
    )

rung_heights = (
    -2.64, -2.37, -2.09, -1.81, -1.54, -1.27,
    -0.99, -0.72, -0.44, -0.17, 0.11
)

for z in rung_heights:
    tube(
        (-3.275, ladder_y, z),
        (-2.385, ladder_y, z),
        0.040, HAND, 1.0, 10
    )

# ----------------------------------------------------------------------
# Opaque work lamps and captive steel guards
# ----------------------------------------------------------------------

central_lamps = (
    -11.53, -14.21, -16.95, -19.04,
    -21.54, -24.16, -26.16, -29.14
)
port_lamps = (
    -11.53, -14.21, -16.95, -19.04, -21.54, -24.16
)
starboard_lamps = (
    -11.53, -14.21, -16.95, -19.04,
    -21.54, -26.16, -29.14
)

# Cable channels overlap the fixture bodies and cross frames.
# There is no channel above the port stair walking surface.
for x, y0, y1, ztop, zbottom in (
    (0.0, -30.08, -20.158, -0.237, -0.373),
    (0.0, -19.942, -15.858, -0.237, -0.373),
    (0.0, -15.642, -10.220, -0.237, -0.373),
    (1.77, -25.50, -10.220, -0.237, -0.338),
    (-1.77, -30.08, -10.220, -0.237, -0.338),
):
    box(
        (x, (y0 + y1) * 0.5, (ztop + zbottom) * 0.5),
        (0.046, y1 - y0, ztop - zbottom),
        RIB, 0.23
    )


def work_light(x, y, central):
    length = 1.12 if central else 0.74
    top = -0.370 if central else -0.335
    housing_bottom = -0.447 if central else -0.402
    low = -0.475 if central else -0.425

    profile = (
        (x - 0.090, top),
        (x + 0.090, top),
        (x + 0.090, housing_bottom),
        (x + 0.065, housing_bottom),
        (x + 0.052, low),
        (x - 0.052, low),
        (x - 0.065, housing_bottom),
        (x - 0.090, housing_bottom),
    )

    prism(
        'Y', y - length * 0.5, y + length * 0.5,
        profile, LAMP, 0.25,
        edge_mats={
            2: CAGE,
            3: GLASS,
            4: GLASS,
            5: GLASS,
            6: CAGE
        },
        edge_details={
            3: 0.30, 4: 0.30, 5: 0.30
        },
        cap_mat=LAMP, cap_detail=0.25,
        source=runoff(
            'Y', y - length * 0.5 + 0.024, top - 0.008,
            length - 0.048, 0.0, 0.55, 0.085
        )
    )

    guard_count = 4 if central else 3

    for i in range(guard_count):
        t = i / (guard_count - 1)
        gy = y + (t - 0.5) * (length - 0.036)
        end_guard = i == 0 or i == guard_count - 1

        # Deeper end straps close the lens-to-housing junction.
        gz = low + (0.007 if end_guard else -0.001)
        gh = 0.030 if end_guard else 0.013
        gd = 0.030 if end_guard else 0.013

        box(
            (x, gy, gz),
            (0.144, gd, gh),
            CAGE, 0.30
        )

    box(
        (x, y, low - 0.006),
        (0.011, length - 0.016, 0.011),
        CAGE, 0.30
    )


for y in central_lamps:
    work_light(0.0, y, True)

for y in port_lamps:
    work_light(1.77, y, False)

for y in starboard_lamps:
    work_light(-1.77, y, False)

# ----------------------------------------------------------------------
# Open steel stair flights
# ----------------------------------------------------------------------


def quadratic(a, control, b, t):
    t1 = 1.0 - t
    return (
        t1 * t1 * a[0] + 2.0 * t1 * t * control[0] + t * t * b[0],
        t1 * t1 * a[1] + 2.0 * t1 * t * control[1] + t * t * b[1]
    )


def stair_flight(cx, foot, head, base, landing, width, count):
    run = head - foot
    rise = (landing - base) / count
    going = run / count
    slope = (landing - base) / run
    half = width * 0.5

    def datum(y):
        return base + (y - foot) * slope

    # Each pan occupies only its own exact tread interval.
    # Its folded returns are entirely below the walking plane.
    # There are no cross braces, attachment strips or intermediate
    # surfaces above the tread tops inside the clear width.
    for i in range(count):
        y0 = foot + run * i / count
        y1 = foot + run * (i + 1) / count
        z = base + (landing - base) * (i + 1) / count

        pan = (
            (y0,          z - 0.052),
            (y0,          z - 0.020),
            (y0 + 0.001,  z - 0.006),
            (y0 + 0.006,  z),
            (y0 + 0.042,  z),
            (y1 - 0.005,  z),
            (y1,          z - 0.005),
            (y1,          z - 0.036),
            (y1 - 0.006,  z - 0.036),
            (y1 - 0.006,  z - 0.008),
            (y0 + 0.009,  z - 0.008),
            (y0 + 0.009,  z - 0.052),
        )

        if max(p[1] for p in pan) > z + 1.0e-8:
            raise RuntimeError("Tread projection above the walking plane")

        prism(
            'X', cx - half, cx + half,
            pan, STAIR, 0.5,
            edge_mats={
                0: STAIR,
                1: NOSE,
                2: NOSE,
                3: NOSE,
                4: CHECK,
                5: ANGLE,
                6: STAIR,
                7: STAIR,
                8: STAIR,
                9: STAIR,
                10: STAIR,
                11: STAIR,
            },
            edge_details={
                0: 1.0, 1: 1.0, 2: 1.0, 3: 1.0,
                4: 1.0, 5: 1.0, 6: 0.5,
                7: 0.25, 8: 0.25, 9: 0.25,
                10: 0.5, 11: 0.5
            },
            cap_mat=STAIR, cap_detail=0.5,
            walking=True
        )

        # The continuous outside webs receive the folded pan ends.
        # No separate cleat projects into the tread width.
        for sign in (-1, 1):
            x = cx + sign * half
            by = y0 + going * 0.53

            bolt(
                (x + sign * 0.006, by, z - 0.031),
                (x + sign * 0.024, by, z - 0.031),
                0.019, 1.0
            )

    for sign in (-1, 1):
        x = cx + sign * half
        inner = x - sign * 0.002
        outer = x + sign * 0.013
        xlo, xhi = sorted((inner, outer))

        clip = foot + 0.146 / slope

        # The horizontal heel cut bears directly on the welded shoe.
        web = (
            (foot, base + 0.006),
            (clip, base + 0.006),
            (head, landing - 0.140),
            (head, landing + 0.151),
            (foot, base + 0.151),
        )

        bolt_runoff = runoff(
            'Y',
            foot + going * 0.53,
            base + rise - 0.031,
            going, rise, 0.96, 0.208
        )

        prism(
            'X', xlo, xhi, web, WEB, 0.5,
            edge_mats={3: BUFF},
            cap_detail=0.5,
            source=bolt_runoff
        )

        fl0, fl1 = sorted((
            x + sign * 0.003,
            x + sign * 0.064
        ))

        # Both flanges face away from the climbing envelope.
        fy0 = foot + 0.0015
        fy1 = head - 0.0015

        top_flange = (
            (fy0, datum(fy0) + 0.137),
            (fy1, datum(fy1) + 0.137),
            (fy1, datum(fy1) + 0.154),
            (fy0, datum(fy0) + 0.154),
        )
        prism(
            'X', fl0, fl1, top_flange, BUFF, 0.5,
            edge_details={2: 1.0},
            source=bolt_runoff
        )

        bottom_flange = (
            (clip, base + 0.003),
            (fy1, datum(fy1) - 0.143),
            (fy1, datum(fy1) - 0.126),
            (clip, base + 0.020),
        )
        prism(
            'X', fl0, fl1, bottom_flange, DARK, 0.5,
            source=bolt_runoff
        )

        # Deck shoes and landing brackets are fixed outside the lane.
        # Their inner edges remain below or flush with the adjacent tread.
        box(
            (x + sign * 0.026, foot + 0.086, base + 0.009),
            (0.105, 0.172, 0.018),
            DARK, 0.5,
            source=runoff(
                'Y', foot + 0.057, base + 0.017,
                50.0, 0.0, 0.87, 0.055
            )
        )

        box(
            (x + sign * 0.025, head - 0.052, landing - 0.018),
            (0.101, 0.104, 0.032),
            DARK, 0.5
        )

        bolt(
            (x + sign * 0.055, foot + 0.052, base + 0.014),
            (x + sign * 0.055, foot + 0.052, base + 0.031),
            0.0175, 1.0
        )
        bolt(
            (x + sign * 0.050, head - 0.045, landing - 0.009),
            (x + sign * 0.050, head - 0.045, landing + 0.009),
            0.0170, 1.0
        )

        rail_x = x + sign * 0.036
        start = foot + 0.081
        end = head - 0.064
        rail_height = 1.050
        top_level = landing + 0.975

        def rail_z(y):
            return datum(y) + rail_height

        def post_base(y):
            return datum(y) + 0.108

        # Continuous circular hand tube with blended lower and upper
        # returns. Intermediate stations follow the original incline.
        b0 = start + 0.068
        b1 = end - 0.181
        b2 = end - 0.082

        lower_a = (start, rail_z(start) - 0.086)
        lower_c = (start, rail_z(start))
        lower_b = (b0, rail_z(b0))

        upper_a = (b1, rail_z(b1))
        upper_c = (b1 + 0.055, top_level)
        upper_b = (b2, top_level)

        rail_profile = [
            (start, post_base(start)),
            lower_a,
            quadratic(lower_a, lower_c, lower_b, 0.50),
            lower_b,
            upper_a,
            quadratic(upper_a, upper_c, upper_b, 0.50),
            upper_b,
        ]

        bend_radius = end - b2
        bend_cz = top_level - bend_radius

        for angle in (60.0, 30.0, 0.0):
            a = math.radians(angle)
            rail_profile.append((
                b2 + bend_radius * math.cos(a),
                bend_cz + bend_radius * math.sin(a)
            ))

        rail_profile.append((end, post_base(end)))

        sweep(
            [(rail_x, y, z) for y, z in rail_profile],
            0.025, 10, HAND, 1.0,
            basis=(1.0, 0.0, 0.0),
            cap_mat=CLAMP, cap_detail=0.5
        )

        post_stations = (
            start,
            start + (end - start) / 3.0,
            start + (end - start) * 2.0 / 3.0,
            end
        )

        for j, y in enumerate(post_stations):
            if j in (1, 2):
                tube(
                    (rail_x, y, post_base(y)),
                    (rail_x, y, rail_z(y) + 0.006),
                    0.0215, HAND, 1.0, 8
                )

            tube(
                (rail_x, y, datum(y) + 0.127),
                (rail_x, y, datum(y) + 0.204),
                0.033, CLAMP, 0.5, 8,
                source=runoff(
                    'Y', y, datum(y) + 0.194,
                    50.0, 0.0, 0.89, 0.077
                )
            )

        tube(
            (rail_x, start, datum(start) + 0.564),
            (rail_x, end, datum(end) + 0.564),
            0.0175, HAND, 0.5, 8
        )


for flight in FLIGHTS:
    stair_flight(*flight)

# ----------------------------------------------------------------------
# Stair clearance verification
#
# Check the reported obstruction volume independently of the mesh build.
# Each interval is checked against its own tread elevation. The tiny
# station tolerance excludes the shared boundary with the next riser.
# ----------------------------------------------------------------------


def verify_stair_clearance():
    cx, foot, head, base, landing, width, count = FLIGHTS[1]
    run = head - foot
    epsilon = 0.00001

    for i in range(count):
        y0 = max(-29.50, foot + run * i / count + epsilon)
        y1 = min(-27.50, foot + run * (i + 1) / count - epsilon)

        if y1 <= y0:
            continue

        z = base + (landing - base) * (i + 1) / count
        lower_clear = z + 0.060
        upper_clear = z + 0.340

        for fi, polygon in enumerate(faces):
            if fi in walking_faces:
                continue

            coords = [vertices[index] for index in polygon]

            if max(p[0] for p in coords) <= 1.40:
                continue
            if min(p[0] for p in coords) >= 1.90:
                continue
            if max(p[1] for p in coords) <= y0:
                continue
            if min(p[1] for p in coords) >= y1:
                continue
            if max(p[2] for p in coords) <= lower_clear:
                continue
            if min(p[2] for p in coords) >= upper_clear:
                continue

            raise RuntimeError(
                "Stair clearance violation at tread %d, face %d" % (i, fi)
            )


verify_stair_clearance()

# ----------------------------------------------------------------------
# Final static asset
# ----------------------------------------------------------------------

if triangle_count > TRIANGLE_LIMIT:
    raise RuntimeError(
        "NorthboundStairs exceeds triangle budget: %d" % triangle_count
    )

mesh = bpy.data.meshes.new(NAME)
mesh.from_pydata(vertices, [], faces)
mesh.update()

if len(mesh.polygons) != len(face_finishes):
    raise RuntimeError("Unexpected polygon count")

if len(mesh.loops) != len(plate_positions):
    raise RuntimeError("Unexpected corner count")

material = MarineShader().build()
mesh.materials.append(material)

for polygon, smooth in zip(mesh.polygons, face_smooth):
    polygon.material_index = 0
    polygon.use_smooth = smooth


def float_attribute(name, domain, values):
    attribute = mesh.attributes.new(
        name=name, type='FLOAT', domain=domain
    )
    attribute.data.foreach_set("value", values)


def vector_attribute(name, domain, values):
    attribute = mesh.attributes.new(
        name=name, type='FLOAT_VECTOR', domain=domain
    )
    flat = [component for value in values for component in value]
    attribute.data.foreach_set("vector", flat)


float_attribute("detail", 'FACE', face_details)

vector_attribute(
    "steel_color", 'FACE',
    [finishes[index][0] for index in face_finishes]
)
vector_attribute(
    "steel_response", 'FACE',
    [finishes[index][1] for index in face_finishes]
)
float_attribute(
    "steel_kind", 'FACE',
    [finishes[index][2] for index in face_finishes]
)

vector_attribute("plate_position", 'CORNER', plate_positions)
vector_attribute("plate_extent", 'CORNER', plate_extents)
vector_attribute("runoff_m", 'CORNER', runoff_positions)
vector_attribute("runoff_control", 'CORNER', runoff_controls)

mesh.update()
mesh.calc_loop_triangles()

actual_triangles = len(mesh.loop_triangles)

if actual_triangles > TRIANGLE_LIMIT:
    raise RuntimeError(
        "Evaluated triangle budget exceeded: %d" % actual_triangles
    )

# Every fabrication component is a closed solid. Intersections remain
# welded overlaps between plates, brackets and pipes. They are not
# globally merged, which would damage the thin folded sections.
check = bmesh.new()

try:
    check.from_mesh(mesh)
    check.normal_update()

    if any(not edge.is_manifold for edge in check.edges):
        raise RuntimeError("Open or non-manifold fabrication component")

    if any(not edge.is_contiguous for edge in check.edges):
        raise RuntimeError("Inconsistent surface winding")

    if any(f.calc_area() < 1.0e-13 for f in check.faces):
        raise RuntimeError("Degenerate surface detected")

finally:
    check.free()

obj = bpy.data.objects.new(NAME, mesh)
bpy.context.scene.collection.objects.link(obj)

obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (0.0, 0.0, 0.0)
obj.scale = (1.0, 1.0, 1.0)

obj["triangle_count"] = actual_triangles
obj["texture_set_resolution"] = 2048
obj["texture_set_count"] = 1
obj["coordinate_system"] = "Ship local metres, Z up, bow -Y"
obj["lower_deck_z"] = LOWER
obj["main_deck_z"] = MAIN
obj["flight_1_run"] = [-8.885, -6.660]
obj["flight_2_run"] = [-29.790, -27.050]
obj["reconstructed_tread_width"] = 1.120
obj["reconstructed_risers_per_flight"] = 13
obj["stair_clearance_verified"] = True

bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# Where people look at this section from: low corner, high corner, how closely (1 is near). build.py leaves out what nobody can see.
EYES = [
    ((-2.9, -9.8, -2.3), (2.9, -1.5, -0.6), 1),    # engine
    ((-2.7, -15.4, -2.3), (2.7, -10.4, -0.6), 1),    # hold
    ((-2.9, -19.7, -2.3), (2.9, -15.8, -0.6), 1),    # wells
    ((-2.9, -30.5, -2.3), (2.9, -20.3, -0.6), 1),    # sort
    ((-0.45, -8.8, -1.6), (0.45, -5.8, 1.7), 1),    # in the after stairwell
    ((1.3, -29.7, -1.6), (2.2, -26.2, 1.7), 1),    # in the forward stairwell
]
