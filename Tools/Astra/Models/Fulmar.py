import bpy
import bmesh
import mathutils
import math
import random

# Fulmarus glacialis
# Anatomical dimensions are expressed in millimetres throughout this
# dictionary. Mesh coordinates and object transforms are stored in metres.

SPECIES = {
    "name": "Fulmar",
    "seed": 46871,
    "scale": 0.001,
    "shoulder": (50.0, -55.0, 22.0),
    "sitting_origin": (0.0, 0.0, -0.5),
    "sitting_head_offset": (0.0, 84.0, 105.0),

    "colors": {
        "ivory": (229, 228, 222),
        "white_shadow": (207, 211, 208),
        "white_warm": (224, 221, 210),
        "mantle": (153, 163, 173),
        "mantle_light": (179, 186, 190),
        "mantle_dark": (128, 141, 152),
        "rump": (165, 175, 182),
        "tail": (174, 182, 188),
        "tail_end": (205, 208, 206),
        "primary": (76, 85, 96),
        "primary_light": (108, 118, 129),
        "primary_patch": (203, 207, 205),
        "underwing": (225, 225, 220),
        "underwing_edge": (153, 161, 166),
        "under_primary": (139, 149, 159),
        "weathered_feather": (150, 143, 133),
        "feather_light": (206, 207, 199),
        "smudge": (74, 77, 79),
        "smudge_outer": (143, 146, 144),
        "eye": (30, 28, 27),
        "iris": (55, 44, 34),
        "horn": (165, 169, 130),
        "horn_light": (201, 194, 140),
        "horn_lower": (175, 167, 126),
        "hook": (215, 190, 108),
        "hook_light": (229, 207, 140),
        "tube": (156, 161, 131),
        "tube_light": (188, 184, 141),
        "nostril": (42, 47, 46),
        "plate_seam": (77, 77, 61),
        "gape": (62, 57, 46),
        "foot": (151, 165, 174),
        "foot_dark": (117, 135, 148),
        "foot_light": (176, 185, 184),
    },

    # y, half-width, crown/back, chin/belly
    "flight_profile": [
        (-195.5,  9.8, 39.6, 17.1),
        (-192.0, 17.2, 47.5, 10.8),
        (-187.0, 23.4, 53.6,  5.4),
        (-181.0, 27.3, 57.4,  1.3),
        (-175.0, 29.3, 59.4, -1.4),
        (-168.0, 30.7, 60.0, -4.3),
        (-160.0, 32.0, 59.6, -8.3),
        (-152.0, 33.8, 58.5,-13.3),
        (-144.0, 36.0, 57.0,-19.0),
        (-136.0, 38.7, 55.5,-25.5),
        (-128.0, 41.9, 54.2,-32.0),
        (-120.0, 45.3, 53.4,-38.1),
        (-112.0, 48.8, 53.0,-43.5),
        (-104.0, 52.0, 53.2,-48.0),
        ( -96.0, 54.7, 53.7,-51.7),
        ( -88.0, 56.9, 54.6,-54.7),
        ( -80.0, 58.3, 55.7,-56.5),
        ( -72.0, 59.3, 56.6,-57.5),
        ( -64.0, 60.0, 57.3,-58.1),
        ( -55.0, 60.4, 57.8,-58.4),
        ( -38.0, 60.3, 58.0,-58.0),
        ( -17.0, 59.0, 57.5,-56.4),
        (   5.0, 56.9, 56.0,-53.3),
        (  28.0, 53.9, 53.4,-48.0),
        (  50.0, 50.7, 50.0,-41.0),
        (  70.0, 47.4, 46.0,-32.4),
        (  88.0, 44.4, 41.5,-23.3),
        ( 104.0, 41.8, 37.0,-14.3),
        ( 118.0, 39.5, 32.9, -5.6),
        ( 130.0, 38.0, 28.7,  1.4),
        ( 141.0, 37.4, 25.2,  6.0),
        ( 151.0, 38.1, 22.9,  9.8),
        ( 162.0, 40.0, 21.3, 12.3),
    ],
    "front_pole": (-197.0, 28.0),
    "shoulder_swelling": (4.3, -48.0, 45.0, 22.0, 23.0),

    # Resting sections sweep from the face around the folded neck
    # and continue over the buoyant breast and rump.
    # Dorsal y,z, ventral y,z, half-width, feather-tract boundary angle.
    "sitting_profile": [
        (-111.5,144.6,-111.5,122.1, 9.8,-1.00),
        (-108.0,152.5,-108.0,115.8,17.2,-1.00),
        (-103.0,158.6,-103.0,110.4,23.4,-1.00),
        ( -97.0,162.4, -97.0,106.3,27.5,-1.00),
        ( -91.0,164.4, -92.0,103.3,29.8,-1.00),
        ( -84.0,165.0, -89.5,100.4,31.7,-1.00),
        ( -76.0,164.6, -88.7, 97.4,33.4,-1.00),
        ( -68.0,163.0, -88.6, 94.2,35.0,-1.00),
        ( -60.0,160.1, -89.0, 90.9,36.7,-1.00),
        ( -53.0,155.5, -90.0, 87.1,38.7,-1.00),
        ( -47.0,150.0, -91.9, 82.9,41.0,-1.00),
        ( -42.0,143.5, -94.6, 78.3,43.8,-1.00),
        ( -37.0,136.7, -97.9, 73.3,46.7,-1.00),
        ( -33.0,130.0,-101.7, 67.6,49.6,-0.94),
        ( -29.0,123.4,-105.5, 61.3,52.6,-0.72),
        ( -25.0,117.2,-108.8, 54.4,55.5,-0.43),
        ( -20.0,111.5,-111.3, 47.0,58.3,-0.13),
        ( -14.0,106.1,-112.9, 39.0,60.9, 0.42),
        (  -7.0,101.0,-113.5, 30.5,63.0, 1.03),
        (   2.0, 96.0,-112.5, 21.0,64.6, 1.41),
        (  13.0, 91.7,-108.0, 10.5,65.8, 1.62),
        (  27.0, 88.5, -98.0, -1.0,66.5, 1.52),
        (  43.0, 86.0, -82.0,-13.5,66.6, 1.59),
        (  60.0, 83.8, -61.0,-25.5,65.1, 1.64),
        (  77.0, 81.4, -34.0,-33.0,62.4, 1.66),
        (  94.0, 78.6,  -2.0,-35.0,58.8, 1.67),
        ( 108.0, 75.8,  31.0,-30.0,54.3, 1.69),
        ( 120.0, 72.9,  63.0,-20.0,49.8, 1.71),
        ( 130.0, 70.0,  92.0, -6.0,45.1, 1.75),
        ( 139.0, 67.6, 116.0, 11.5,41.0, 2.15),
        ( 147.0, 65.6, 134.0, 28.0,38.5, 2.36),
        ( 155.0, 63.5, 150.0, 41.0,37.3, 2.77),
        ( 164.0, 61.7, 164.0, 50.0,37.5, 3.40),
    ],
    "folded_relief": (4.6, 1.18, 0.75),

    "tail_flight": {
        "middle": (193.0, 44.6, 16.6, 2.75, 3.8),
        "end": (235.0, 49.8, 14.5, 0.92, 19.0),
        "arch": 3.0,
        "notches": (1.35,1.75,1.95,1.55,1.80,1.55,1.75,1.90,1.50,1.20),
    },
    "tail_sitting": {
        "middle": (187.0, 40.2, 57.7, 2.6, 3.4),
        "end": (221.0, 42.5, 63.8, 0.96, 16.0),
        "arch": 2.5,
        "notches": (1.35,1.70,1.85,1.45,1.75,1.55,1.65,1.90,1.55,1.25),
    },

    "eye": {
        "y": -175.1,
        "z": 32.8,
        "radius_y": 4.30,
        "radius_z": 4.06,
        "dome": 0.78,
        "rim_depth": 0.105,
        "segments": 12,
        "smudge": (8.4, 6.2, 13.6, 6.4),
        "face_region": (19.0, 13.0),
    },

    # y, half-width, upper surface, gape, lower surface
    "bill_profile": [
        (-235.0, 1.15, 15.5, 13.7, 12.8),
        (-234.1, 3.10, 20.6, 14.5, 11.8),
        (-232.5, 4.75, 24.7, 16.1, 12.4),
        (-230.0, 5.95, 27.9, 18.4, 13.9),
        (-226.7, 6.75, 29.4, 20.1, 14.9),
        (-223.0, 7.20, 29.5, 20.7, 15.4),
        (-219.0, 7.70, 29.4, 21.0, 15.6),
        (-213.5, 8.40, 30.2, 21.4, 15.6),
        (-207.0, 9.05, 31.6, 21.8, 15.7),
        (-200.0, 9.80, 33.4, 22.5, 16.1),
        (-191.0,10.35, 35.3, 23.8, 17.3),
    ],
    "tube_profile": [
        (-210.8, 3.30, 32.5, 27.5),
        (-209.4, 4.30, 33.4, 27.2),
        (-205.5, 4.75, 34.7, 27.8),
        (-199.5, 5.20, 36.2, 28.8),
        (-192.0, 5.60, 37.3, 30.0),
    ],
    "nostril": (1.65, -210.50, 31.75, 1.05, 0.80),
    "bill_seams": (-222.0, -204.0, 0.60),

    "foot_sections": [
        (104.0,  7.0, 4.0, -6.0),
        (127.0,  8.8, 3.5,  0.6),
        (145.0, 10.0, 1.9,  7.6),
    ],
    "foot_lateral": 13.0,
    "foot_toes": (148.0, 153.5, 150.8, 155.5, 151.8),

    # Leading x,y, trailing x,y and sectional thickness.
    # The arm is nearly parallel-sided. The outer stations follow
    # the diverging primary shafts into a broad, rounded hand.
    "wing_outline": [
        ( 20.0,-53.0, 20.0,-25.0,0.28),
        ( 25.0,-75.0, 27.0,  5.0,0.69),
        ( 37.0,-83.5, 41.0, 19.0,0.97),
        ( 55.0,-85.7, 58.0, 24.3,1.05),
        ( 71.0,-85.6, 74.0, 24.3,1.07),
        ( 87.0,-85.2, 90.0, 24.1,1.06),
        (103.0,-84.7,106.0, 23.9,1.05),
        (119.0,-84.2,122.0, 23.9,1.03),
        (135.0,-83.9,138.0, 24.1,1.01),
        (151.0,-83.8,154.0, 24.2,1.00),
        (167.0,-84.0,170.0, 23.8,0.98),
        (182.0,-84.8,186.0, 22.5,0.97),
        (196.0,-86.0,202.0, 19.9,0.96),
        (210.0,-87.7,218.0, 16.4,0.95),
        (224.0,-89.2,234.0, 12.4,0.94),
        (238.0,-90.2,250.0,  8.4,0.93),
        (252.0,-90.5,266.0,  7.8,0.92),
        (266.0,-90.3,282.0,  7.8,0.91),
        (280.0,-89.8,299.0,  8.3,0.90),
        (296.0,-89.0,318.0,  9.1,0.89),
        (313.0,-88.0,339.0, 10.0,0.87),
        (331.0,-86.8,362.0, 11.1,0.85),
        (350.0,-85.4,386.0, 12.0,0.82),
        (371.0,-83.9,411.0, 12.3,0.79),
        (394.0,-82.0,436.0, 11.8,0.74),
        (420.0,-79.6,460.0,  9.4,0.68),
        (449.0,-76.0,483.0,  4.7,0.60),
        (480.0,-70.7,505.0, -3.3,0.51),
        (513.0,-59.1,524.0,-15.5,0.37),
        (534.2,-37.0,535.0,-29.0,0.19),
    ],
    "wing_section": [
        (0.000,-0.8,-0.8),
        (0.026, 4.4,-5.2),
        (0.135, 9.1,-5.1),
        (0.350, 9.0,-1.3),
        (0.720, 4.0, 0.55),
        (1.000,-0.8,-2.8),
    ],
    "wing_tip_lengths": (2.7, 4.0, 6.0, 8.0, 8.8, 7.0, 3.1),
    "wing_scallops": (0.90,1.20,1.05,1.45,1.00,1.22,1.34,1.04),
    "wing_camber_drop": 1.7,

    # Folded primary bundle sections.
    # y, inner x, outer x, inner z, outer z, arch, half-depth.
    # The forward sections are submerged in the integrated mantle.
    "folded_primaries": [
        ( 66.0, 13.0, 43.0, 75.0, 55.0, 4.5, 5.2),
        ( 94.0, 10.0, 45.0, 73.5, 46.0, 6.0, 5.8),
        (115.0,  8.0, 44.0, 69.8, 44.0, 6.1, 5.7),
        (134.0,  6.0, 41.0, 65.8, 46.7, 5.9, 5.4),
        (151.0,  4.0, 37.0, 62.2, 51.9, 5.4, 4.7),
        (168.0,  1.0, 31.0, 61.8, 55.7, 4.4, 4.0),
        (187.0, -2.5, 24.0, 63.5, 59.7, 3.3, 3.4),
        (204.0, -5.7, 15.4, 66.0, 63.4, 2.1, 2.7),
        (217.0, -5.3,  5.6, 68.2, 67.2, 1.1, 1.5),
    ],
    "fold_overlap": 2.5,

    "feathers": {
        "head_width": 5.0,
        "head_length": 7.3,
        "body_width": 10.7,
        "body_length": 15.4,
        "tail_width": 9.7,
        "coverts_width": 0.80,
        "coverts_length": 0.150,
        "body_bump": 0.00017,
        "wing_bump": 0.00023,
        "bill_bump": 0.000070,
        "primary_start": 17.0,
        "primary_full": 24.3,
        "patch_start": 16.9,
        "patch_end": 24.5,
    },
}

S = SPECIES
C = S["colors"]
F = S["feathers"]
MM = S["scale"]
PI = math.pi
TAU = 2.0 * PI
V = mathutils.Vector

random.seed(S["seed"])


def clamp(x, low=0.0, high=1.0):
    return max(low, min(high, x))


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def color(value):
    if isinstance(value, str):
        value = C[value]

    def linear(c):
        v = c / 255.0
        if v <= 0.04045:
            return v / 12.92
        return ((v + 0.055) / 1.055) ** 2.4

    return tuple(linear(c) for c in value) + (1.0,)


# ---------------------------------------------------------------------------
# Closed, explicitly triangulated surfaces.
# ---------------------------------------------------------------------------

class MeshBuilder:
    def __init__(self, name, origin=(0.0, 0.0, 0.0)):
        self.name = name
        self.origin = V(origin)
        self.vertices = []
        self.faces = []
        self.feather = []
        self.anatomy = []
        self.pattern = []
        self.materials = []
        self.material_indices = []
        self.details = []
        self.sharp = set()

    def vert(self, position, feather=(0, 0, 0), anatomy=None,
             pattern=(0, 0, 0)):
        p = V(position)
        self.vertices.append(tuple((p - self.origin) * MM))
        self.feather.append(tuple(feather))
        self.anatomy.append(tuple(p if anatomy is None else anatomy))
        self.pattern.append(tuple(pattern))
        return len(self.vertices) - 1

    def material_index(self, material):
        if material not in self.materials:
            self.materials.append(material)
        return self.materials.index(material)

    def tri(self, a, b, c, material, detail=0.2):
        if a == b or b == c or a == c:
            return
        pa, pb, pc = (V(self.vertices[i]) for i in (a, b, c))
        if (pb - pa).cross(pc - pa).length_squared < 1.0e-27:
            raise ValueError("Degenerate face in " + self.name)
        self.faces.append((a, b, c))
        self.material_indices.append(self.material_index(material))
        self.details.append(float(detail))

    def quad(self, a, b, c, d, material, detail=0.2):
        va, vb, vc, vd = (V(self.vertices[i]) for i in (a, b, c, d))
        if (va - vc).length_squared <= (vb - vd).length_squared:
            self.tri(a, b, c, material, detail)
            self.tri(a, c, d, material, detail)
        else:
            self.tri(a, b, d, material, detail)
            self.tri(b, c, d, material, detail)

    def sharp_edge(self, a, b):
        self.sharp.add(tuple(sorted((a, b))))

    def sharp_loop(self, ring):
        for i, a in enumerate(ring):
            self.sharp_edge(a, ring[(i + 1) % len(ring)])

    def fan(self, center, ring, material, detail=0.2):
        for i, a in enumerate(ring):
            self.tri(center, a, ring[(i + 1) % len(ring)], material, detail)

    def join_rows(self, a, ta, b, tb, material, detail=0.2):
        i = j = 0

        def priority(ids):
            return detail(ids) if callable(detail) else detail

        while i < len(a) - 1 or j < len(b) - 1:
            na = ta[i + 1] if i + 1 < len(a) else float("inf")
            nb = tb[j + 1] if j + 1 < len(b) else float("inf")

            if abs(na - nb) < 1.0e-8:
                ids = (a[i], a[i + 1], b[j + 1], b[j])
                self.quad(*ids, material, priority(ids))
                i += 1
                j += 1
            elif na < nb:
                ids = (a[i], a[i + 1], b[j])
                self.tri(*ids, material, priority(ids))
                i += 1
            else:
                ids = (a[i], b[j + 1], b[j])
                self.tri(*ids, material, priority(ids))
                j += 1

    def join_rings(self, first, second, material, detail=0.2):
        n, m = len(first), len(second)
        if n == m:
            for i in range(n):
                ids = (first[i], first[(i + 1) % n],
                       second[(i + 1) % m], second[i])
                value = detail(ids) if callable(detail) else detail
                self.quad(*ids, material, value)
        else:
            a = first + [first[0]]
            b = second + [second[0]]
            self.join_rows(a, [i / n for i in range(n + 1)],
                           b, [i / m for i in range(m + 1)],
                           material, detail)

    def orient(self):
        edge_faces = {}
        for fi, face in enumerate(self.faces):
            for i in range(3):
                a, b = face[i], face[(i + 1) % 3]
                key = (min(a, b), max(a, b))
                edge_faces.setdefault(key, []).append((fi, a < b))

        adjacency = [[] for face in self.faces]
        for edge, incident in edge_faces.items():
            if len(incident) != 2:
                raise ValueError(
                    "%s has an open or non-manifold edge %s" %
                    (self.name, str(edge))
                )
            (f0, d0), (f1, d1) = incident
            flip = d0 == d1
            adjacency[f0].append((f1, flip))
            adjacency[f1].append((f0, flip))

        parity = [None] * len(self.faces)
        for start in range(len(self.faces)):
            if parity[start] is not None:
                continue

            stack = [start]
            component = []
            parity[start] = False

            while stack:
                face = stack.pop()
                component.append(face)
                for other, flip in adjacency[face]:
                    wanted = parity[face] ^ flip
                    if parity[other] is None:
                        parity[other] = wanted
                        stack.append(other)
                    elif parity[other] != wanted:
                        raise ValueError("Inconsistent mesh orientation")

            origin = V(self.vertices[self.faces[component[0]][0]])
            volume = 0.0
            for fi in component:
                a, b, c = self.faces[fi]
                pa = V(self.vertices[a]) - origin
                pb = V(self.vertices[b]) - origin
                pc = V(self.vertices[c]) - origin
                signed = pa.dot(pb.cross(pc))
                volume += -signed if parity[fi] else signed

            if abs(volume) < 1.0e-17:
                raise ValueError("Zero-volume surface in " + self.name)

            for fi in component:
                if parity[fi] ^ (volume < 0.0):
                    a, b, c = self.faces[fi]
                    self.faces[fi] = (a, c, b)

    def finish(self, location=None):
        self.orient()
        mesh = bpy.data.meshes.new(self.name + "_Mesh")
        mesh.from_pydata(self.vertices, [], self.faces)
        mesh.update()

        for mat in self.materials:
            mesh.materials.append(mat)

        for polygon, mi in zip(mesh.polygons, self.material_indices):
            polygon.material_index = mi
            polygon.use_smooth = True

        for edge in mesh.edges:
            if tuple(sorted(edge.vertices)) in self.sharp:
                edge.use_edge_sharp = True

        for name, values in (
            ("feather", self.feather),
            ("anatomy", self.anatomy),
            ("pattern", self.pattern),
        ):
            attr = mesh.attributes.new(name=name, type='FLOAT_VECTOR',
                                       domain='POINT')
            attr.data.foreach_set("vector", [v for row in values for v in row])

        detail = mesh.attributes.new(name="detail", type='FLOAT', domain='FACE')
        detail.data.foreach_set("value", self.details)

        mesh.update()
        mesh.calc_loop_triangles()

        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = tuple(self.origin * MM) if location is None else location
        return obj


# ---------------------------------------------------------------------------
# Single-Principled material graphs.
# ---------------------------------------------------------------------------

class Shader:
    def __init__(self, name, base="ivory", roughness=0.78):
        self.material = bpy.data.materials.new(name)
        self.material.use_nodes = True
        self.material.diffuse_color = color(base)
        tree = self.material.node_tree
        tree.nodes.clear()
        self.nodes = tree.nodes
        self.links = tree.links
        self.count = 0
        self.attributes = {}

        self.output = self.new("ShaderNodeOutputMaterial")
        self.bsdf = self.new("ShaderNodeBsdfPrincipled")
        self.bsdf.inputs["Base Color"].default_value = color(base)
        self.bsdf.inputs["Metallic"].default_value = 0.0
        self.bsdf.inputs["Roughness"].default_value = roughness
        self.links.new(self.bsdf.outputs["BSDF"],
                       self.output.inputs["Surface"])
        self.output.location = (920, 0)
        self.bsdf.location = (560, 0)

    def new(self, node_type):
        node = self.nodes.new(node_type)
        self.count += 1
        node.location = (-2400 + (self.count % 12) * 210,
                         1000 - (self.count // 12) * 195)
        return node

    def set(self, socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.links.new(value, socket)
        else:
            socket.default_value = value

    def attr(self, name):
        if name not in self.attributes:
            node = self.new("ShaderNodeAttribute")
            node.attribute_name = name
            self.attributes[name] = node.outputs["Vector"]
        return self.attributes[name]

    def separate(self, vector):
        node = self.new("ShaderNodeSeparateXYZ")
        self.set(node.inputs[0], vector)
        return tuple(node.outputs[i] for i in range(3))

    def xyz(self, x, y, z=0.0):
        node = self.new("ShaderNodeCombineXYZ")
        for socket, value in zip(node.inputs, (x, y, z)):
            self.set(socket, value)
        return node.outputs[0]

    def math(self, operation, a, b=None, c=None):
        node = self.new("ShaderNodeMath")
        node.operation = operation
        self.set(node.inputs[0], a)
        if b is not None:
            self.set(node.inputs[1], b)
        if c is not None:
            self.set(node.inputs[2], c)
        return node.outputs[0]

    def add(self, a, b):
        return self.math('ADD', a, b)

    def sub(self, a, b):
        return self.math('SUBTRACT', a, b)

    def mul(self, a, b):
        return self.math('MULTIPLY', a, b)

    def div(self, a, b):
        return self.math('DIVIDE', a, b)

    def mad(self, a, b, c):
        return self.math('MULTIPLY_ADD', a, b, c)

    def absolute(self, a):
        return self.math('ABSOLUTE', a)

    def maximum(self, a, b):
        return self.math('MAXIMUM', a, b)

    def minimum(self, a, b):
        return self.math('MINIMUM', a, b)

    def floor(self, a):
        return self.math('FLOOR', a)

    def fract(self, a):
        return self.math('FRACT', a)

    def square(self, a):
        return self.mul(a, a)

    def invert(self, a):
        return self.sub(1.0, a)

    def ramp(self, value, low, high):
        node = self.new("ShaderNodeMapRange")
        node.data_type = 'FLOAT'
        node.interpolation_type = 'SMOOTHSTEP'
        node.clamp = True
        for i, v in enumerate((value, low, high, 0.0, 1.0)):
            self.set(node.inputs[i], v)
        return node.outputs[0]

    def mix(self, fac, a, b):
        node = self.new("ShaderNodeMixRGB")
        node.blend_type = 'MIX'
        self.set(node.inputs[0], fac)
        self.set(node.inputs[1], color(a) if isinstance(a, str) else a)
        self.set(node.inputs[2], color(b) if isinstance(b, str) else b)
        return node.outputs[0]

    def tint(self, source, factor):
        node = self.new("ShaderNodeMixRGB")
        node.blend_type = 'MULTIPLY'
        node.inputs[0].default_value = 1.0
        self.set(node.inputs[1], source)
        self.set(node.inputs[2], self.xyz(factor, factor, factor))
        return node.outputs[0]

    def noise(self, x, y, z=0.0, scale=1.0, detail=2.0,
              roughness=0.53, distortion=0.0):
        node = self.new("ShaderNodeTexNoise")
        node.noise_dimensions = '3D'
        self.set(node.inputs["Vector"], self.xyz(x, y, z))
        self.set(node.inputs["Scale"], scale)
        self.set(node.inputs["Detail"], detail)
        self.set(node.inputs["Roughness"], roughness)
        self.set(node.inputs["Distortion"], distortion)
        return node.outputs["Fac"]

    def hash(self, x, y, z=0.0):
        node = self.new("ShaderNodeTexWhiteNoise")
        node.noise_dimensions = '3D'
        self.set(node.inputs["Vector"], self.xyz(x, y, z))
        return node.outputs["Value"]

    def ellipse(self, x, y, rx, ry):
        return self.add(self.square(self.div(x, rx)),
                        self.square(self.div(y, ry)))

    def band(self, x, center, inner, outer):
        return self.invert(
            self.ramp(self.absolute(self.sub(x, center)), inner, outer)
        )

    def finish(self, base, roughness, height=None,
               distance=0.0001, strength=0.35):
        self.set(self.bsdf.inputs["Base Color"], base)
        self.set(self.bsdf.inputs["Roughness"], roughness)
        if height is not None:
            bump = self.new("ShaderNodeBump")
            bump.location = (280, -270)
            self.set(bump.inputs["Strength"], strength)
            self.set(bump.inputs["Distance"], distance)
            self.set(bump.inputs["Height"], height)
            self.set(self.bsdf.inputs["Normal"], bump.outputs["Normal"])
        return self.material


def shingled_feathers(g, transverse, longitudinal, seed):
    # Longitudinally staggered feather tracts with individually varied
    # widths, rounded terminal edges and a soft shadow beyond each tip.
    broad = g.noise(g.mul(transverse, 0.31),
                    g.mul(longitudinal, 0.39), seed, detail=2.2)
    fine = g.noise(g.mul(transverse, 0.82),
                   g.mul(longitudinal, 0.70), seed + 8.3, detail=2.0)

    along = g.add(longitudinal, g.mad(broad, 0.85, -0.425))
    along = g.add(along, g.mad(fine, 0.26, -0.13))
    row = g.floor(along)
    rf = g.fract(along)

    stagger = g.hash(row, seed, 9.3)
    across = g.add(transverse, g.mul(stagger, 0.82))
    across = g.add(across, g.mul(row, 0.46))
    across = g.add(across, g.mad(fine, 0.42, -0.21))

    column = g.floor(across)
    tone = g.hash(column, row, seed)
    length = g.hash(column, row, seed + 5.3)
    x = g.mad(g.fract(across), 2.0, -1.0)
    square_x = g.square(x)

    tip = g.mad(length, 0.24, 0.53)
    tip = g.sub(tip, g.mul(square_x, 0.265))
    tip = g.add(tip, g.mad(fine, 0.16, -0.08))
    d = g.sub(rf, tip)

    shadow = g.mul(g.ramp(d, -0.025, 0.074),
                   g.invert(g.ramp(d, 0.059, 0.240)))
    light = g.mul(g.ramp(d, -0.170, -0.066),
                  g.invert(g.ramp(d, -0.061, 0.049)))

    lateral = g.invert(g.ramp(g.absolute(x), 0.62, 1.0))
    longitudinal_fade = g.mul(
        g.ramp(rf, 0.0, 0.13),
        g.invert(g.ramp(rf, 0.84, 1.0))
    )
    fade = g.mul(longitudinal_fade, g.mad(lateral, 0.72, 0.28))
    shadow = g.mul(shadow, fade)
    light = g.mul(light, fade)

    tonal = g.mul(g.sub(tone, 0.5), g.mul(lateral, longitudinal_fade))
    convex = g.mul(g.invert(square_x), fade)
    convex = g.mul(convex, g.invert(g.ramp(d, -0.09, 0.18)))
    height = g.add(g.mul(convex, 0.36),
                   g.sub(g.mul(light, 0.47), g.mul(shadow, 0.64)))

    return tonal, light, shadow, height, broad, fine


def long_feathers(g, coordinate, length, seed):
    drift = g.noise(g.mul(coordinate, 0.41),
                    g.mul(length, 1.65), seed, detail=2.0)
    s = g.add(coordinate, g.mad(drift, 0.145, -0.0725))
    index = g.floor(s)
    local = g.fract(s)
    variation = g.hash(index, seed, 13.0)

    bend = g.mad(variation, 0.14, -0.07)
    shaft_pos = g.add(0.47, g.mul(bend, length))
    shaft_distance = g.absolute(g.sub(local, shaft_pos))
    shaft = g.invert(g.ramp(shaft_distance, 0.017, 0.069))
    shaft = g.mul(shaft, g.invert(g.ramp(length, 0.83, 1.04)))

    overlap = g.invert(g.ramp(local, 0.008, 0.157))
    overlap = g.mul(overlap, g.mad(drift, 0.38, 0.62))
    lip = g.ramp(local, 0.851, 0.997)

    barb_coordinate = g.add(length, g.mul(shaft_distance, 0.19))
    barbs = g.noise(g.mul(s, 6.8), g.mul(barb_coordinate, 25.0),
                    seed + 3.7, detail=1.4, roughness=0.47)
    height = g.add(g.mul(shaft, 0.57), g.mul(lip, 0.23))
    height = g.sub(height, g.mul(overlap, 0.53))
    height = g.add(height, g.mad(barbs, 0.22, -0.11))

    return g.sub(variation, 0.5), shaft, overlap, lip, barbs, height


def feather_material(resting=False):
    name = "Resting plumage" if resting else "Flight plumage"
    g = Shader("Fulmar | " + name)

    transverse, longitudinal, angle = g.separate(g.attr("feather"))
    x, y, z = g.separate(g.attr("anatomy"))
    mantle_value, tail_value, head = g.separate(g.attr("pattern"))

    tone, lip, shadow, height, broad, fine = shingled_feathers(
        g, transverse, longitudinal, 3.15
    )

    irregular = g.add(g.mad(broad, 0.235, -0.1175),
                      g.mad(fine, 0.125, -0.0625))
    mantle = g.ramp(g.add(mantle_value, irregular), 0.055, 0.945)
    tail_mask = g.ramp(tail_value, 0.025, 0.96)

    white = g.mix(g.mul(broad, 0.31), "ivory", "white_warm")
    white = g.mix(g.mul(g.invert(fine), 0.15), white, "white_shadow")

    grey = g.mix(g.ramp(broad, 0.11, 0.89), "mantle_dark", "mantle_light")
    grey = g.mix(0.51, grey, "mantle")
    grey = g.mix(g.mul(tail_mask, 0.52), grey, "rump")

    warm = g.mul(g.ramp(tone, 0.17, 0.43), 0.22)
    grey = g.mix(warm, grey, "weathered_feather")

    base = g.mix(mantle, white, grey)

    visibility = g.add(0.34, g.mul(mantle, 0.61))
    visibility = g.mul(visibility, g.sub(1.0, g.mul(head, 0.56)))

    modulation = g.add(g.mul(tone, 0.123), g.mul(lip, 0.084))
    modulation = g.sub(modulation, g.mul(shadow, 0.145))
    modulation = g.add(modulation, g.mad(fine, 0.056, -0.028))
    base = g.tint(base, g.add(1.0, g.mul(visibility, modulation)))

    strand = g.noise(g.mul(transverse, 4.4),
                     g.add(g.mul(longitudinal, 1.02),
                           g.mul(transverse, 0.21)),
                     19.6, detail=1.45, roughness=0.49)
    base = g.tint(base, g.mad(strand, 0.043, 0.9785))

    if resting:
        # The folded coverts are part of the torso surface. Their shafts
        # follow the swept body sections towards the tucked primaries.
        folded_across = g.add(g.mul(angle, 4.9), g.mul(y, 0.0085))
        folded_along = g.div(g.add(y, 73.0), 213.0)
        folded_across = g.add(
            folded_across, g.mul(g.square(folded_along), 0.62)
        )
        variation, shaft, overlap, edge, barb, folded_height = long_feathers(
            g, folded_across, folded_along, 30.5
        )
        rear = g.ramp(g.add(y, g.mul(angle, 17.0)), 33.0, 137.0)
        flank = g.ramp(angle, 0.23, 0.82)
        folded = g.mul(mantle, g.mul(rear, flank))
        folded = g.mul(folded, g.invert(tail_mask))

        folded_grey = g.mix(
            g.ramp(variation, -0.5, 0.5), "mantle_dark", "mantle"
        )
        folded_grey = g.mix(
            g.mul(g.ramp(y, 85.0, 155.0), 0.48),
            folded_grey, "primary_light"
        )
        factor = g.mad(variation, 0.074, 1.0)
        factor = g.add(factor, g.mul(shaft, 0.071))
        factor = g.sub(factor, g.mul(overlap, 0.123))
        factor = g.add(factor, g.mul(edge, 0.054))
        factor = g.add(factor, g.mad(barb, 0.048, -0.024))
        folded_grey = g.tint(folded_grey, factor)
        base = g.mix(folded, base, folded_grey)
        height = g.add(g.mul(height, g.invert(folded)),
                       g.mul(folded_height, folded))

    tail_data = S["tail_sitting"] if resting else S["tail_flight"]
    end_y, end_width, _, _, sweep = tail_data["end"]
    start_y = tail_data["middle"][0] - 28.0
    q = g.div(x, end_width)
    tail_s = g.mad(q, 5.0, 5.0)
    tail_v = g.div(g.sub(y, start_y), end_y - start_y)
    tail_v = g.add(tail_v, g.mul(g.square(q), sweep / (end_y - start_y)))

    tv, shaft, overlap, edge, barb, tail_height = long_feathers(
        g, tail_s, tail_v, 26.1
    )
    tail_factor = g.mad(tv, 0.080, 1.0)
    tail_factor = g.add(tail_factor, g.mul(shaft, 0.059))
    tail_factor = g.sub(tail_factor, g.mul(overlap, 0.118))
    tail_factor = g.add(tail_factor, g.mul(edge, 0.050))

    pale = g.ramp(g.add(tail_v, g.mad(barb, 0.052, -0.026)),
                  0.64, 1.035)
    tail_color = g.tint(g.mix(pale, "tail", "tail_end"), tail_factor)
    base = g.mix(tail_mask, base, tail_color)

    eye = S["eye"]
    offset = S["sitting_head_offset"] if resting else (0.0, 0.0, 0.0)
    dy = g.sub(y, eye["y"] + offset[1])
    dz = g.sub(z, eye["z"] + offset[2])
    sm = eye["smudge"]

    orbital = g.ellipse(dy, dz, sm[0], sm[1])
    forward_z = g.sub(dz, g.mul(dy, 0.115))
    forward = g.ellipse(g.add(dy, 4.8), forward_z, sm[2], sm[3])
    pigment_noise = g.mad(fine, 0.165, -0.0825)

    surround = g.invert(
        g.ramp(g.add(forward, pigment_noise), -0.05, 1.75)
    )
    orbit = g.invert(
        g.ramp(g.add(orbital, pigment_noise), 0.02, 1.45)
    )
    side = g.ramp(g.absolute(x), 15.0, 23.0)
    surround = g.mul(surround, side)
    orbit = g.mul(orbit, side)

    base = g.mix(g.mul(surround, 0.76), base, "smudge_outer")
    base = g.mix(g.mul(orbit, 0.84), base, "smudge")

    height = g.mul(height, g.sub(1.0, g.mul(head, 0.63)))
    height = g.add(height, g.mad(strand, 0.29, -0.145))
    height = g.add(g.mul(height, g.invert(tail_mask)),
                   g.mul(tail_height, tail_mask))

    rough = g.add(0.745, g.mul(broad, 0.112))
    rough = g.add(rough, g.mul(shadow, 0.023))
    return g.finish(base, rough, height, F["body_bump"], 0.38)


def wing_material():
    g = Shader("Fulmar | Flight feathers", "mantle", 0.79)
    span, chord, side = g.separate(g.attr("feather"))
    x, y, z = g.separate(g.attr("anatomy"))

    tract_x = g.div(span, F["coverts_width"])
    tract_y = g.div(chord, F["coverts_length"])
    tone, lip, shadow, covert_height, broad, fine = shingled_feathers(
        g, tract_x, tract_y, 8.85
    )

    shaft_coordinate = g.add(span, g.mul(g.invert(chord), 0.115))
    variation, shaft, overlap, edge, barb, remex_height = long_feathers(
        g, shaft_coordinate, chord, 14.3
    )

    hand = g.ramp(span, F["primary_start"], F["primary_full"])
    outer_hand = g.ramp(span, 23.0, 28.6)

    covert_end = g.add(0.535, g.mad(broad, 0.15, -0.075))
    covert_end = g.sub(covert_end, g.mul(hand, 0.105))
    covert_end = g.sub(covert_end, g.mul(outer_hand, 0.23))
    covert_end = g.add(covert_end, g.mad(fine, 0.056, -0.028))
    remex_mask = g.ramp(g.sub(chord, covert_end), -0.056, 0.078)

    upper_grey = g.mix(g.ramp(broad, 0.12, 0.88),
                       "mantle_dark", "mantle_light")
    upper_grey = g.mix(0.55, upper_grey, "mantle")
    warm = g.mul(g.ramp(tone, 0.20, 0.43), 0.205)
    upper_grey = g.mix(warm, upper_grey, "weathered_feather")
    upper_grey = g.mix(g.mul(outer_hand, 0.67),
                       upper_grey, "primary_light")

    covert_factor = g.mad(tone, 0.105, 1.0)
    covert_factor = g.add(covert_factor, g.mul(lip, 0.086))
    covert_factor = g.sub(covert_factor, g.mul(shadow, 0.132))
    covert_factor = g.add(covert_factor, g.mad(fine, 0.055, -0.0275))
    coverts = g.tint(upper_grey, covert_factor)

    primary = g.mix(g.ramp(variation, -0.53, 0.53),
                    "primary", "primary_light")
    secondary = g.mix(g.ramp(variation, -0.63, 0.63),
                      "mantle_dark", "mantle")
    secondary = g.mix(0.47, secondary, "mantle")
    remiges = g.mix(hand, secondary, primary)

    remiges = g.mix(
        g.mul(g.ramp(variation, 0.28, 0.49), 0.16),
        remiges, "weathered_feather"
    )

    # Pale inner-primary panel with a feather-dependent distal boundary.
    patch_span = g.mul(
        g.ramp(span, F["patch_start"], F["patch_start"] + 2.25),
        g.invert(g.ramp(span, F["patch_end"] - 2.2, F["patch_end"]))
    )
    patch_v = g.add(chord, g.mad(variation, 0.126, -0.015))
    patch_v = g.add(patch_v, g.mad(fine, 0.054, -0.027))
    patch_v = g.add(patch_v, g.mul(g.sub(span, 20.0), 0.009))
    patch_chord = g.mul(g.ramp(patch_v, 0.22, 0.43),
                        g.invert(g.ramp(patch_v, 0.645, 0.88)))
    patch = g.mul(patch_span, patch_chord)

    remiges = g.mix(g.mul(patch, 0.96), remiges, "primary_patch")
    coverts = g.mix(g.mul(patch, 0.63), coverts, "primary_patch")

    feather_factor = g.mad(variation, 0.074, 1.0)
    feather_factor = g.add(feather_factor, g.mul(shaft, 0.119))
    feather_factor = g.sub(feather_factor, g.mul(overlap, 0.165))
    feather_factor = g.add(feather_factor, g.mul(edge, 0.077))
    feather_factor = g.add(feather_factor, g.mad(barb, 0.078, -0.039))
    remiges = g.tint(remiges, feather_factor)

    upper = g.mix(remex_mask, coverts, remiges)

    leading = g.invert(
        g.ramp(g.add(chord, g.mad(fine, 0.026, -0.013)), 0.008, 0.106)
    )
    trailing = g.ramp(g.add(chord, g.mul(variation, 0.035)), 0.897, 0.998)
    outer = g.ramp(span, 26.2, 29.0)
    root = g.invert(g.ramp(span, 0.2, 1.65))

    border = g.maximum(g.maximum(leading, trailing), g.maximum(outer, root))
    lower = g.mix(g.mul(border, 0.89), "underwing", "underwing_edge")
    grey_primary = g.mul(hand, g.ramp(chord, 0.135, 0.60))
    grey_primary = g.maximum(grey_primary, g.mul(outer, 0.85))
    lower = g.mix(grey_primary, lower, "under_primary")
    lower = g.mix(g.mul(patch, 0.24), lower, "underwing")

    lower_factor = g.add(1.0, g.mul(g.sub(feather_factor, 1.0), 0.53))
    lower_factor = g.sub(lower_factor, g.mul(shadow, 0.049))
    lower = g.tint(lower, lower_factor)

    under = g.invert(g.ramp(side, -0.60, 0.60))
    base = g.mix(under, upper, lower)

    height = g.add(g.mul(covert_height, g.invert(remex_mask)),
                   g.mul(remex_height, remex_mask))
    rough = g.add(0.723, g.mul(broad, 0.130))
    rough = g.add(rough, g.mul(overlap, 0.020))
    return g.finish(base, rough, height, F["wing_bump"], 0.41)


def folded_primary_material():
    g = Shader("Fulmar | Folded primary vanes", "mantle_dark", 0.78)
    across, along, surface = g.separate(g.attr("feather"))
    x, y, z = g.separate(g.attr("anatomy"))

    s = g.add(g.mul(across, 5.6), g.mul(along, 0.96))
    s = g.add(s, g.mul(g.square(along), 0.34))
    variation, shaft, overlap, edge, barb, height = long_feathers(
        g, s, along, 22.5
    )

    transition = g.ramp(g.add(y, g.mul(across, 12.0)), 95.0, 181.0)
    primary = g.mix(g.ramp(variation, -0.55, 0.55),
                    "primary", "primary_light")
    base = g.mix(transition, "mantle_dark", primary)

    window = g.mul(g.ramp(y, 96.0, 125.0),
                   g.invert(g.ramp(y, 128.0, 165.0)))
    window = g.mul(window, g.invert(g.ramp(across, 0.25, 0.83)))
    base = g.mix(g.mul(window, 0.42), base, "primary_patch")

    factor = g.mad(variation, 0.081, 1.0)
    factor = g.add(factor, g.mul(shaft, 0.110))
    factor = g.sub(factor, g.mul(overlap, 0.153))
    factor = g.add(factor, g.mul(edge, 0.075))
    factor = g.add(factor, g.mad(barb, 0.066, -0.033))

    base = g.tint(base, factor)
    return g.finish(base, g.mad(barb, 0.077, 0.740),
                    height, F["wing_bump"], 0.38)


def eye_material():
    g = Shader("Fulmar | Dark brown eye", "eye", 0.17)
    x, y, z = g.separate(g.attr("feather"))
    radial = g.add(g.square(x), g.square(y))
    iris = g.mul(g.ramp(radial, 0.19, 0.54),
                 g.invert(g.ramp(radial, 0.72, 1.04)))
    base = g.mix(g.mul(iris, 0.71), "eye", "iris")
    roughness = g.add(0.145, g.mul(g.ramp(radial, 0.58, 1.0), 0.112))
    return g.finish(base, roughness)


def bill_material(tube=False):
    g = Shader("Fulmar | " + ("Nasal sheath" if tube else "Horn plates"),
               "tube" if tube else "horn", 0.39)

    x, y, z = g.separate(g.attr("anatomy"))
    gape_distance, flank, vertical = g.separate(g.attr("pattern"))
    ax = g.absolute(x)

    grain = g.noise(g.mul(x, 0.48), g.mul(y, 0.145),
                    g.mul(z, 0.58), detail=2.0)
    broad = g.noise(g.mul(x, 0.086), g.mul(y, 0.091),
                    g.mul(z, 0.12), detail=2.0)

    if tube:
        base = g.mix(g.ramp(broad, 0.12, 0.88), "tube", "tube_light")

        groove = g.invert(g.ramp(ax, 0.10, 1.12))
        groove = g.mul(groove, g.ramp(z, 32.4, 34.6))
        base = g.mix(g.mul(groove, 0.42), base, "plate_seam")

        nx, ny, nz, rx, rz = S["nostril"]
        aperture = g.ellipse(g.sub(ax, nx), g.sub(z, nz), rx, rz)
        opening = g.invert(g.ramp(aperture, 0.32, 1.17))
        opening = g.mul(opening, g.invert(g.ramp(y, ny, ny + 1.65)))

        base = g.mix(opening, base, "nostril")
        base = g.tint(base, g.mad(grain, 0.062, 0.969))
        height = g.sub(g.mul(grain, 0.20), g.mul(opening, 0.54))
        height = g.sub(height, g.mul(groove, 0.13))
        rough = g.add(0.358, g.mul(broad, 0.112))
    else:
        hook_boundary, cheek_boundary, seam_width = S["bill_seams"]
        lower = g.invert(g.ramp(gape_distance, -0.76, 0.61))
        horn = g.mix(g.ramp(broad, 0.09, 0.91), "horn", "horn_light")
        horn = g.mix(g.mul(lower, 0.82), horn, "horn_lower")

        hook_y = g.add(y, g.mul(g.sub(z, 23.0), 0.22))
        hook_y = g.add(hook_y, g.mul(ax, 0.15))
        hook = g.invert(g.ramp(hook_y, hook_boundary - 1.0,
                               hook_boundary + 0.85))
        hook_color = g.mix(g.ramp(broad, 0.13, 0.83),
                           "hook", "hook_light")
        base = g.mix(hook, horn, hook_color)

        first = g.band(hook_y, hook_boundary, 0.095, seam_width + 0.32)
        cheek_y = g.sub(y, g.mul(g.sub(z, 22.0), 0.48))
        second = g.band(cheek_y, cheek_boundary, 0.085, seam_width + 0.06)
        second = g.mul(second, g.ramp(flank, 0.33, 0.82))

        seam = g.maximum(first, g.mul(second, 0.72))
        seam = g.mul(seam, g.ramp(gape_distance, -1.1, 1.15))
        base = g.mix(g.mul(seam, 0.74), base, "plate_seam")

        mouth = g.invert(g.ramp(g.absolute(gape_distance), 0.12, 0.69))
        mouth = g.mul(mouth, g.ramp(flank, 0.43, 0.88))
        mouth = g.mul(mouth, g.ramp(y, -234.3, -231.0))
        base = g.mix(g.mul(mouth, 0.92), base, "gape")
        base = g.tint(base, g.mad(grain, 0.073, 0.9635))

        height = g.sub(g.mul(grain, 0.23), g.mul(seam, 0.24))
        rough = g.add(0.304, g.mul(broad, 0.126))

    return g.finish(base, rough, height, F["bill_bump"], 0.26)


def foot_material():
    g = Shader("Fulmar | Blue grey webbed feet", "foot", 0.63)
    x, y, z = g.separate(g.attr("feather"))
    grain = g.noise(g.mul(x, 0.31), g.mul(y, 0.23), 6.0, detail=1.8)
    broad = g.noise(g.mul(x, 0.125), g.mul(y, 0.085), 3.0)
    base = g.mix(g.ramp(broad, 0.16, 0.83), "foot_dark", "foot_light")
    base = g.mix(0.56, base, "foot")
    base = g.tint(base, g.mad(grain, 0.086, 0.957))
    return g.finish(base, 0.635, grain, 0.000080, 0.27)


MATERIALS = {}


def create_materials():
    MATERIALS["body"] = feather_material(False)
    MATERIALS["sitting"] = feather_material(True)
    MATERIALS["wing"] = wing_material()
    MATERIALS["fold"] = folded_primary_material()
    MATERIALS["eye"] = eye_material()
    MATERIALS["bill"] = bill_material(False)
    MATERIALS["tube"] = bill_material(True)
    MATERIALS["foot"] = foot_material()


# ---------------------------------------------------------------------------
# Continuous body, integrated folded mantle and rectrices.
# ---------------------------------------------------------------------------

def head_offset(resting):
    return V(S["sitting_head_offset"]) if resting else V((0.0, 0.0, 0.0))


def body_sections(resting):
    if resting:
        return S["sitting_profile"]
    return [(y, top, y, bottom, width, 0.0)
            for y, width, top, bottom in S["flight_profile"]]


def body_pattern(p, theta, resting, boundary, section_index):
    x, y, z = p
    angle = abs(math.atan2(math.sin(theta), math.cos(theta)))

    if resting:
        mantle = smooth(-0.185, 0.205, boundary - angle)
        rump = smooth(103.0, 163.0, y)
        tail_mask = smooth(140.0, 182.0, y)
        head = 1.0 - smooth(6.0, 15.5, section_index)
        return max(mantle, rump), tail_mask, head

    nape = smooth(-100.0, -37.0, y)
    side_limit = 1.17 + 0.19 * smooth(-75.0, 45.0, y)
    dorsal = 1.0 - smooth(side_limit - 0.26, side_limit + 0.29, angle)
    rump = smooth(86.0, 158.0, y)
    tail_mask = smooth(127.0, 179.0, y)
    head = 1.0 - smooth(-171.0, -110.0, y)
    return max(nape * dorsal, rump), tail_mask, head


def make_trunk(builder, resting):
    mat = MATERIALS["sitting" if resting else "body"]
    sections = body_sections(resting)
    off = head_offset(resting)
    rings = []
    length = 0.0
    previous = None
    eye = S["eye"]

    def face_priority(ids):
        center = sum((V(builder.anatomy[i]) for i in ids),
                     V((0.0, 0.0, 0.0))) / len(ids)
        center -= off
        ry, rz = eye["face_region"]
        d = ((center.y - eye["y"]) / ry) ** 2
        d += ((center.z - eye["z"]) / rz) ** 2
        return 0.45 if d < 1.4 and abs(center.x) > 11.5 else 0.2

    for k, section in enumerate(sections):
        yt, zt, yb, zb, width, boundary = section
        center_y = 0.5 * (yt + yb)
        center_z = 0.5 * (zt + zb)
        depth = 0.5 * (zt - zb)

        head_factor = (
            1.0 - smooth(6.0, 15.5, k) if resting
            else 1.0 - smooth(-172.0, -105.0, center_y)
        )
        feather_length = lerp(F["body_length"], F["head_length"], head_factor)
        feather_width = lerp(F["body_width"], F["head_width"], head_factor)

        if previous is not None:
            pyt, pzt, pyb, pzb, pw, unused = previous
            dorsal_step = math.hypot(yt - pyt, zt - pzt)
            ventral_step = math.hypot(yb - pyb, zb - pzb)
            step = 0.5 * (dorsal_step + ventral_step)
            length += math.hypot(step, (width - pw) * 0.48) / feather_length
        previous = section

        if resting:
            n = 16 if k < 6 else (20 if k < 16 else 24)
        else:
            n = 16

        ring = []

        for j in range(n):
            theta = -PI * 0.5 + TAU * j / n
            sn, cs = math.sin(theta), math.cos(theta)
            angle = abs(math.atan2(sn, cs))
            y = center_y + 0.5 * (yt - yb) * cs
            z = center_z + depth * cs

            if resting:
                fullness = smooth(5.0, 17.0, k) * (1.0 - smooth(27.0, 32.0, k))
            else:
                fullness = smooth(-156.0, -75.0, center_y)
                fullness *= 1.0 - smooth(92.0, 164.0, y)

            x = width * sn * (1.0 + 0.055 * fullness * cs * cs)

            if resting:
                # The folded mantle shares the actual body topology.
                # A broad feather cushion rounds into the white flanks.
                amount, peak, spread = S["folded_relief"]
                tract = smooth(-0.09, 0.40, boundary - angle)
                tract *= smooth(16.0, 21.0, k)
                tract *= 1.0 - smooth(28.0, 32.0, k)
                cushion = math.exp(-((angle - peak) / spread) ** 2)
                relief = amount * tract * cushion
                x += relief * sn
                z += relief * 0.62 * cs

                # Plump feathering fills the transition under the chin.
                throat = math.exp(-((k - 12.8) / 4.55) ** 2)
                y -= 2.8 * throat * (max(0.0, -cs) ** 2)
            else:
                amount, sy, ly, sz, lz = S["shoulder_swelling"]
                shoulder = math.exp(-((y - sy) / ly) ** 2
                                    - ((z - sz) / lz) ** 2)
                x += amount * shoulder * sn * abs(sn)
                z += 0.95 * shoulder * sn * sn * max(0.0, cs)

            p = V((x, y, z))
            radius = 0.55 * width + 0.45 * depth
            transverse = angle * radius / feather_width
            transverse += x * 0.0038
            longitudinal = length + 0.068 * math.sin(theta)
            coords = (transverse, longitudinal, angle)
            pattern = body_pattern(p, theta, resting, boundary, k)
            ring.append(builder.vert(p, coords, p, pattern))

        if rings:
            builder.join_rings(rings[-1], ring, mat, face_priority)
        rings.append(ring)

    py, pz = S["front_pole"]
    pole = V((0.0, py, pz)) + off
    pole_id = builder.vert(pole, (0.0, -0.5, 0.0), pole, (0.0, 0.0, 1.0))
    builder.fan(pole_id, rings[0], mat, 0.45)
    return rings, length


def tail(builder, root, length, resting):
    data = S["tail_sitting" if resting else "tail_flight"]
    mat = MATERIALS["sitting" if resting else "body"]
    root_y = body_sections(resting)[-1][0]

    def tail_ring(section, intervals, final=False):
        center_y, width, center_z, half_thickness, sweep = section
        top, bottom = [], []

        for j in range(intervals + 1):
            t = j / intervals
            q = 2.0 * t - 1.0
            x = width * q
            y = center_y - sweep * q * q

            if final:
                index = min(9, j // 3)
                phase = j % 3
                if phase == 0:
                    y -= data["notches"][index]
                elif phase == 1:
                    y -= 0.14 + 0.10 * (index % 3)
                else:
                    y -= 0.045 + 0.075 * (index % 2)
                if j == intervals:
                    y -= 0.55
                if j in (intervals // 2 - 1, intervals // 2 + 1):
                    y = center_y

            z = center_z - data["arch"] * q * q
            thickness = half_thickness * (1.0 - 0.43 * q * q)
            along = length + (y - root_y) / F["body_length"]

            for sign, target in ((1.0, top), (-1.0, bottom)):
                p = V((x, y, z + sign * thickness))
                angle = math.asin(clamp(abs(q)))
                if sign < 0.0:
                    angle = PI - angle
                target.append(builder.vert(
                    p,
                    (abs(q) * width / F["tail_width"], along, angle),
                    p,
                    (1.0, 1.0 if final else 0.94, 0.0)
                ))

        return top + list(reversed(bottom)), top, bottom

    middle, _, _ = tail_ring(data["middle"], 10)
    end, upper, lower = tail_ring(data["end"], 30, True)

    builder.join_rings(root, middle, mat)
    builder.join_rings(middle, end, mat)

    for i in range(len(upper) - 1):
        builder.quad(upper[i], upper[i + 1], lower[i + 1], lower[i], mat)
        builder.sharp_edge(upper[i], upper[i + 1])
        builder.sharp_edge(lower[i], lower[i + 1])


# ---------------------------------------------------------------------------
# Flush orbital domes and the compound fulmar bill.
# ---------------------------------------------------------------------------

def head_surface_x(builder, head_faces, y, z, sign):
    result = None

    for face in head_faces:
        a, b, c = (V(builder.vertices[i]) / MM + builder.origin for i in face)

        if max(sign * a.x, sign * b.x, sign * c.x) < 0.0:
            continue

        det = (b.y - a.y) * (c.z - a.z) - (c.y - a.y) * (b.z - a.z)
        if abs(det) < 1.0e-10:
            continue

        u = ((y - a.y) * (c.z - a.z) -
             (z - a.z) * (c.y - a.y)) / det
        v = ((b.y - a.y) * (z - a.z) -
             (b.z - a.z) * (y - a.y)) / det

        if u >= -1.0e-5 and v >= -1.0e-5 and u + v <= 1.00001:
            x = a.x + u * (b.x - a.x) + v * (c.x - a.x)
            if sign * x > 0.0:
                if result is None or sign * x > sign * result:
                    result = x

    if result is None:
        raise ValueError("Eye seat does not intersect the head surface")
    return result


def eyes(builder, head_faces, resting):
    eye = S["eye"]
    off = head_offset(resting)
    cy = eye["y"] + off.y
    cz = eye["z"] + off.z
    mat = MATERIALS["eye"]

    for sign in (-1, 1):
        def point(u, v, lift):
            y = cy + u * eye["radius_y"]
            z = cz + v * eye["radius_z"]
            x = head_surface_x(builder, head_faces, y, z, sign)
            p = V((x + sign * lift, y, z))
            return builder.vert(p, (u, v, 0.0), p - off)

        center = point(0.0, 0.0, eye["dome"])
        rings = []

        for radius, lift in ((0.62, eye["dome"] * 0.67),
                             (1.00, -eye["rim_depth"])):
            ring = []
            for i in range(eye["segments"]):
                angle = TAU * i / eye["segments"]
                ring.append(point(radius * math.cos(angle),
                                  radius * math.sin(angle), lift))
            rings.append(ring)

        back = point(0.0, 0.0, -1.50)
        builder.fan(center, rings[0], mat, 1.0)
        builder.join_rings(rings[0], rings[1], mat, 1.0)
        builder.fan(back, rings[1], mat, 1.0)
        builder.sharp_loop(rings[1])


def bill(builder, resting):
    off = head_offset(resting)
    mat = MATERIALS["bill"]
    profile = S["bill_profile"]
    rings = []

    for y, width, top, gape, bottom in profile:
        ring = []
        for j in range(12):
            theta = -PI * 0.5 + TAU * j / 12
            sn, cs = math.sin(theta), math.cos(theta)

            if cs >= 0.0:
                z = gape + (top - gape) * cs
                x = width * sn * (1.0 + 0.075 * cs)
            else:
                z = gape + (gape - bottom) * cs
                x = width * sn * (1.0 + 0.15 * cs)

            p = V((x, y, z))
            ring.append(builder.vert(p + off, (sn, y, cs), p,
                                     (z - gape, abs(sn), cs)))

        if rings:
            builder.join_rings(rings[-1], ring, mat, 0.45)
        rings.append(ring)

    for ring, row in ((rings[0], profile[0]), (rings[-1], profile[-1])):
        y, width, top, gape, bottom = row
        z = (top + bottom) * 0.5
        p = V((0.0, y, z))
        center = builder.vert(p + off, (0.0, y, 0.0), p,
                              (z - gape, 0.0, 0.0))
        builder.fan(center, ring, mat, 0.45)

    mat = MATERIALS["tube"]
    rings = []

    # Joined low nasal tubes, including a shallow central saddle.
    for y, width, top, bottom in S["tube_profile"]:
        ring = []
        for j in range(10):
            theta = -PI * 0.5 + TAU * j / 10
            sn, cs = math.sin(theta), math.cos(theta)
            x = width * sn
            z = 0.5 * (top + bottom) + 0.5 * (top - bottom) * cs
            if cs > 0.0:
                z -= 0.53 * math.exp(-((x / 1.27) ** 2))
            p = V((x, y, z))
            ring.append(builder.vert(p + off, (sn, y, cs), p,
                                     (0.0, abs(sn), cs)))

        if rings:
            builder.join_rings(rings[-1], ring, mat, 0.45)
        rings.append(ring)

    for index, row in ((0, S["tube_profile"][0]),
                       (-1, S["tube_profile"][-1])):
        y, width, top, bottom = row
        p = V((0.0, y, (top + bottom) * 0.5))
        center = builder.vert(p + off, (0.0, y, 0.0), p)
        builder.fan(center, rings[index], mat, 0.45)

    builder.sharp_loop(rings[0])


def feet(builder):
    mat = MATERIALS["foot"]

    for sign in (-1, 1):
        rings = []
        for y, width, depth, zc in S["foot_sections"][:2]:
            ring = []
            for j in range(8):
                theta = -PI * 0.5 + TAU * j / 8
                xx = width * math.sin(theta)
                x = sign * (S["foot_lateral"] + xx)
                z = zc + depth * math.cos(theta)
                p = (x, y, z)
                ring.append(builder.vert(p, (xx, y, z), p))

            if rings:
                builder.join_rings(rings[-1], ring, mat)
            rings.append(ring)

        first = S["foot_sections"][0]
        p = (sign * S["foot_lateral"], first[0], first[3])
        root = builder.vert(p, (0.0, first[0], first[3]), p)
        builder.fan(root, rings[0], mat)

        y_end, width, depth, zc = S["foot_sections"][2]
        upper, lower = [], []

        for j, y in enumerate(S["foot_toes"]):
            q = 2.0 * j / (len(S["foot_toes"]) - 1) - 1.0
            xx = q * width
            x = sign * (S["foot_lateral"] + xx)
            zbase = zc + (y - y_end) * 0.19

            for dz, row in ((depth * 0.64, upper), (-depth * 0.64, lower)):
                p = (x, y, zbase + dz)
                row.append(builder.vert(p, (xx, y, dz), p))

        end = upper + list(reversed(lower))
        builder.join_rings(rings[-1], end, mat)

        for j in range(len(upper) - 1):
            builder.quad(upper[j], upper[j + 1],
                         lower[j + 1], lower[j], mat)


def body():
    builder = MeshBuilder(S["name"])
    rings, length = make_trunk(builder, False)
    head_faces = list(builder.faces[:320])

    tail(builder, rings[-1], length, False)
    eyes(builder, head_faces, False)
    bill(builder, False)
    feet(builder)

    return builder.finish()


# ---------------------------------------------------------------------------
# Level, stiff flight wings with continuous closed cambered sections.
# ---------------------------------------------------------------------------

def wing_station(s):
    rows = S["wing_outline"]
    s = clamp(s, 0.0, len(rows) - 1.0)
    i = min(int(math.floor(s)), len(rows) - 2)
    t = s - i
    return tuple(lerp(a, b, t) for a, b in zip(rows[i], rows[i + 1]))


def wing(side):
    sign = 1 if side > 0 else -1
    shoulder = S["shoulder"]
    origin = (sign * shoulder[0], shoulder[1], shoulder[2])
    name = "Move_LeftWing" if sign > 0 else "Move_RightWing"
    builder = MeshBuilder(name, origin)
    mat = MATERIALS["wing"]
    count = len(S["wing_outline"])
    last = count - 1

    leading_stations = [float(i) for i in range(count) if i not in (5, 11)]
    full_stations = [float(i) for i in range(count)]

    trailing_stations = [0.0, 1.0, 2.0]
    extensions = [0.0, 0.0, 0.0]

    for i in range(2, last):
        if i < 22:
            amount = S["wing_scallops"][(i - 2) % len(S["wing_scallops"])]
            phases = ((0.34, 0.82), (0.69, 1.0), (1.0, 0.0))
        else:
            amount = S["wing_tip_lengths"][i - 22]
            phases = ((0.24, 0.66), (0.58, 1.0),
                      (0.84, 0.77), (1.0, 0.0))

        for t, multiplier in phases:
            trailing_stations.append(i + t)
            extensions.append(amount * multiplier)

    def sample(s, v, upper, section_height, extension=0.0):
        lx, ly, tx, ty, thickness = wing_station(s)
        dx, dy = tx - lx, ty - ly
        chord = math.hypot(dx, dy)
        nx, ny = dx / chord, dy / chord

        x = lerp(lx, tx, v) + extension * nx
        y = lerp(ly, ty, v) + extension * ny
        if x > 534.8 and s < last:
            x = 534.8

        drop = S["wing_camber_drop"] * math.sin(PI * x / 535.0) ** 2
        z = shoulder[2] + section_height * thickness - drop

        if v == 1.0:
            mid = -1.8 * thickness
            half = max(0.43, thickness)
            z = shoulder[2] + mid + (half if upper else -half) - drop
            z -= extension * 0.034

        p = (sign * x, y, z)
        surface = 0.0 if v == 0.0 else (1.0 if upper else -1.0)
        return builder.vert(p, (s, v, surface), (x, y, z),
                            (thickness, extension, float(sign)))

    upper_rows = []
    lower_rows = []
    parameters = []

    for k, (v, high, low) in enumerate(S["wing_section"]):
        if k < 4:
            params = leading_stations
        elif k == 4:
            params = full_stations
        else:
            params = trailing_stations

        upper, lower = [], []

        for j, s in enumerate(params):
            extension = extensions[j] if k == 5 else 0.0
            top = sample(s, v, True, high, extension)
            upper.append(top)
            if k == 0:
                lower.append(top)
            else:
                lower.append(sample(s, v, False, low, extension))

        if upper_rows:
            builder.join_rows(upper_rows[-1], parameters[-1],
                              upper, params, mat)
            builder.join_rows(lower_rows[-1], parameters[-1],
                              lower, params, mat)

        upper_rows.append(upper)
        lower_rows.append(lower)
        parameters.append(params)

    upper, lower = upper_rows[-1], lower_rows[-1]

    # A narrow solid rim closes the irregular feather silhouette.
    for j in range(len(upper) - 1):
        builder.quad(upper[j], upper[j + 1],
                     lower[j + 1], lower[j], mat)
        builder.sharp_edge(upper[j], upper[j + 1])
        builder.sharp_edge(lower[j], lower[j + 1])

    # Close both the rounded, deeply embedded root and the outer hand.
    for end in (0, -1):
        top = [row[end] for row in upper_rows]
        bottom = [row[end] for row in lower_rows]
        builder.tri(top[0], top[1], bottom[1], mat)
        for j in range(1, len(top) - 1):
            builder.quad(top[j], top[j + 1],
                         bottom[j + 1], bottom[j], mat)

    return builder.finish()


# ---------------------------------------------------------------------------
# Resting flight feathers emerge from the body's integrated folded mantle.
# Each arched section is a closed lenticular bundle. The two bundles
# converge, overlap and lightly cross above the short tail.
# ---------------------------------------------------------------------------

def folded_wing(builder, side):
    mat = MATERIALS["fold"]
    rows = S["folded_primaries"]
    rings = []

    for k, row in enumerate(rows):
        y, inner_x, outer_x, inner_z, outer_z, arch, half_depth = row
        along = (y - rows[0][0]) / (rows[-1][0] - rows[0][0])
        crossing = smooth(157.0, 206.0, y)
        crossing *= S["fold_overlap"] * (0.52 if side > 0 else -0.48)
        ring = []

        for j in range(12):
            theta = -PI * 0.5 + TAU * j / 12
            sn, cs = math.sin(theta), math.cos(theta)
            t = 0.5 * (sn + 1.0)
            x = lerp(inner_x, outer_x, t)
            baseline = lerp(inner_z, outer_z, t)
            baseline += arch * 4.0 * t * (1.0 - t)
            z = baseline + half_depth * cs + crossing

            # Keep the embedded basal sections comfortably within the
            # body's smoothly inflated mantle.
            if k == 0:
                z -= 3.0
            elif k == 1:
                z -= 1.5

            # Gentle longitudinal rounding at the crossed tips.
            yy = y
            if k == len(rows) - 1:
                yy -= 2.2 * sn * sn

            p = (side * x, yy, z)
            ring.append(builder.vert(
                p, (t, along, cs), (x, yy, z), (half_depth, side, 0.0)
            ))

        if rings:
            builder.join_rings(rings[-1], ring, mat)
        rings.append(ring)

    # Close the curved lens ends by matching upper and lower vertices.
    for k in (0, -1):
        ring = rings[k]
        top = ring[:7]
        bottom = [ring[0], ring[11], ring[10], ring[9],
                  ring[8], ring[7], ring[6]]

        builder.tri(top[0], top[1], bottom[1], mat)
        for j in range(1, 5):
            builder.quad(top[j], top[j + 1],
                         bottom[j + 1], bottom[j], mat)
        builder.tri(top[5], top[6], bottom[5], mat)


def sitting():
    builder = MeshBuilder("Move_Sitting")
    rings, length = make_trunk(builder, True)
    head_faces = list(builder.faces[:320])

    tail(builder, rings[-1], length, True)
    eyes(builder, head_faces, True)
    bill(builder, True)
    folded_wing(builder, 1)
    folded_wing(builder, -1)

    obj = builder.finish(location=S["sitting_origin"])
    obj["place"] = (0.0, 0.0, 0.0)
    return obj


# ---------------------------------------------------------------------------
# Build exactly four meshes without operators, UVs or scene dependencies.
# ---------------------------------------------------------------------------

create_materials()

fulmar = body()
left_wing = wing(1)
right_wing = wing(-1)
resting_fulmar = sitting()

for obj in (left_wing, right_wing, resting_fulmar):
    obj.parent = fulmar
    obj.matrix_parent_inverse = mathutils.Matrix.Identity(4)

objects = (fulmar, left_wing, right_wing, resting_fulmar)

triangle_total = 0

for obj in objects:
    mesh = obj.data
    mesh.calc_loop_triangles()
    triangle_total += len(mesh.loop_triangles)

    assert len(mesh.materials) > 0
    assert mesh.attributes["detail"].domain == 'FACE'
    assert mesh.attributes["detail"].data_type == 'FLOAT'
    assert len(mesh.uv_layers) == 0

assert triangle_total <= 6000, "Fulmar exceeds the 6000-triangle budget"


# Folded wings: a closed shell on each side of the sitting bird that hugs its back, so that the wing has a real edge and tip.
# Colour and feathers carry on from the body below it, as every attribute is taken from the skin there.
def folded_wing_shells(stations, lift, force=None):
    from mathutils.bvhtree import BVHTree
    V = mathutils.Vector
    mesh = bpy.data.objects["Move_Sitting"].data
    mesh.update()
    mesh.calc_loop_triangles()
    points = [v.co.copy() for v in mesh.vertices]
    corners = [tuple(t.vertices) for t in mesh.loop_triangles]
    owner = [t.polygon_index for t in mesh.loop_triangles]
    slots = [p.material_index for p in mesh.polygons]
    body = max(set(slots), key=slots.count)                      # the plumage has the most faces
    chosen = [i for i, p in enumerate(owner) if slots[p] == body]
    corners = [corners[i] for i in chosen]
    skin_tree = BVHTree.FromPolygons(points, corners)
    layers = {a.name: [tuple(d.vector) for d in a.data] for a in mesh.attributes
              if a.data_type == "FLOAT_VECTOR" and a.domain == "POINT" and a.name != "position"}

    def skin(y, degrees, side):
        top = skin_tree.ray_cast(V((0, y, 2)), V((0, 0, -1)))[0]
        bottom = skin_tree.ray_cast(V((0, y, -2)), V((0, 0, 1)))[0]
        middle = V((0, y, (top.z + bottom.z) / 2))
        a = math.radians(degrees)
        out = V((side * math.sin(a), 0, math.cos(a)))
        hit, normal, index, _ = skin_tree.ray_cast(middle + out, -out)
        tri = corners[index]
        p, q, r = (points[i] for i in tri)
        area = (q - p).cross(r - p)
        w = [max(0.0, (b - hit).cross(c - hit).dot(area)) for b, c in ((q, r), (r, p), (p, q))]
        w = [k / sum(w) for k in w]
        if normal.dot(out) < 0:
            normal = -normal
        return hit, normal, {n: tuple(sum(w[k] * table[tri[k]][c] for k in range(3)) for c in range(3)) for n, table in layers.items()}

    new, extra, faces = [], [], []
    for side in (1, -1):
        rings = []
        for y, high, low, height in stations:
            ring = []
            for along, rise in ((0, -.35), (.05, .62), (.24, 1), (.5, 1.06), (.76, 1), (.95, .72), (1, -.1), (.62, -.55), (.28, -.55)):
                p, _, data = skin(y, high + (low - high) * along, side)
                n = sum((skin(y + dy, high + (low - high) * along + da, side)[1] for dy, da in ((0, 0), (0, 6), (0, -6), (.006, 0), (-.006, 0))), V())
                ring.append(len(points) + len(new))
                new.append(p + n.normalized() * height * rise * lift)
                if force:                                        # the whole wing keeps the wing's colour
                    name, channel, value = force
                    data[name] = tuple(value if c == channel else k for c, k in enumerate(data[name]))
                extra.append(data)
            if rings:
                a = rings[-1]
                for i in range(9):
                    j = (i + 1) % 9
                    faces += [(a[i], a[j], ring[j]), (a[i], ring[j], ring[i])]
            rings.append(ring)
        for ring in (rings[0], rings[-1]):
            faces += [(ring[0], ring[i], ring[i + 1]) for i in range(1, 8)]

    first_v, first_l, first_p = len(mesh.vertices), len(mesh.loops), len(mesh.polygons)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    vector = {n: bm.verts.layers.float_vector[n] for n in layers}
    detail = bm.faces.layers.float["detail"]
    made = []
    for co, data in zip(new, extra):
        v = bm.verts.new(co)
        for n, value in data.items():
            v[vector[n]] = value
        made.append(v)
    shell = []
    for tri in faces:
        f = bm.faces.new([made[i - first_v] for i in tri])
        f.material_index, f.smooth, f[detail] = body, True, .2
        shell.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=shell[:len(shell) // 2])
    bmesh.ops.recalc_face_normals(bm, faces=shell[len(shell) // 2:])
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


folded_wing_shells([(-0.052, 92, 102, 0.25), (-0.0457, 78, 106, 0.6), (-0.0358, 60, 108, 0.85), (-0.0214, 42, 107, 1), (-0.0034, 29, 105, 1.05), (0.0164, 21, 103, 1.05), (0.0362, 17, 99, 1), (0.056, 16, 93, 0.95), (0.0758, 15, 84, 0.88), (0.0938, 14, 72, 0.8), (0.11, 13, 58, 0.7), (0.1208, 12, 42, 0.6), (0.128, 11, 26, 0.5)], .0052, ('pattern', 0, 1.0))
