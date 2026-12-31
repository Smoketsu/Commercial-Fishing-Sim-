"""Clears the Northbound's stairs and her hold ladder: takes out what stood across them, and parts rails that ran through each other.

    python Tools/Astra/northbound_clear_stairs.py Assets/Minnow/Art/Astra      needs bpy; overwrites four FBX files
    python Tools/Quay/far_minnow.py NorthboundHouse NorthboundEngine NorthboundRails NorthboundStairs      their -Far versions

It has run. Run it again only on new files from Astra; on files it already changed it stops at the first part it can't find.
Points and sizes are ship axes: starboard, up and forward of the transom's middle, metres.
"""
import sys
import bpy
import bmesh                                                  # exists only after bpy
import numpy as np
from mathutils import Vector
from signs import EXPORT

SIDES = [(-1.11, 1), (-2.21, -1)]                             # rails beside them, and which way is away from the stairs
OUT, IN = .048, .04                                           # how far the guard round the opening moves out, and the handrails move in
DECKS = (0, 3.15)                                             # main deck and bridge
TREAD = (-1.68, -.71, 7.07)                                   # middle of the engine stair's highest step
HATCH = 11.62                                                 # the hold's pipes start here, forward of the ladder's hatch, which ends at 11.41


class Model:
    """One FBX, as loose pieces that can be taken out, moved and copied."""

    def __init__(self, folder, name):
        self.path = f"{folder}/{name}/{name}.fbx"
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=self.path)
        self.thing = next(o for o in bpy.data.objects if o.type == "MESH")
        self.thing.data.transform(self.thing.matrix_world)
        self.thing.matrix_world.identity()                    # now ship axes are (-x, z, -y) of a point
        self.shape = bmesh.new()
        self.shape.from_mesh(self.thing.data)
        self.pieces, seen = [], set()
        for start in self.shape.verts:
            if start in seen:
                continue
            piece = [start]
            seen.add(start)
            for v in piece:                                   # grows while it is read
                for e in v.link_edges:
                    w = e.other_vert(v)
                    if w not in seen:
                        seen.add(w)
                        piece.append(w)
            self.pieces.append(piece)
        self.boxes = [(s.min(0), s.max(0)) for s in (np.array([ship(v) for v in p]) for p in self.pieces)]

    def inside(self, low, high):
        """The pieces wholly inside a box."""
        return [p for p, (a, b) in zip(self.pieces, self.boxes) if (a >= low).all() and (b <= high).all()]

    def one(self, middle, size):
        """The only piece with this middle and size, within a centimetre."""
        near = [p for p, (a, b) in zip(self.pieces, self.boxes)
                if np.abs((a + b) / 2 - middle).max() < .01 and np.abs(b - a - size).max() < .012]
        if len(near) != 1:
            raise SystemExit(f"{self.path}: {len(near)} pieces at {middle}, size {size}")
        return near[0]

    def remove(self, pieces, count):
        """count: how many there must be, so that a new model is not cut in the wrong place."""
        if len(pieces) != count:
            raise SystemExit(f"{self.path}: {len(pieces)} pieces to take out, expected {count}")
        bmesh.ops.delete(self.shape, geom=[v for p in pieces for v in p], context="VERTS")

    def copy(self, piece, change):
        """A second one, changed. The first stays as it is."""
        faces = list({f for v in piece for f in v.link_faces})
        new = bmesh.ops.duplicate(self.shape, geom=faces + list({e for f in faces for e in f.edges}) + piece)["geom"]
        move([v for v in new if isinstance(v, bmesh.types.BMVert)], change)

    def save(self):
        self.shape.to_mesh(self.thing.data)
        bpy.context.view_layer.objects.active = self.thing
        self.thing.select_set(True)
        bpy.ops.export_scene.fbx(filepath=self.path, use_selection=True, **EXPORT)
        self.thing.data.calc_loop_triangles()
        print(self.path, len(self.thing.data.loop_triangles), "triangles")


def ship(v):
    return -v.co.x, v.co.z, -v.co.y


def move(piece, change):
    """change: from a point's three numbers to its new ones."""
    for v in piece:
        x, y, z = change(*ship(v))
        v.co = Vector((-x, -z, y))


def shift(x=0, y=0, z=0):
    return lambda a, b, c: (a + x, b + y, c + z)


def house(m):
    """Rails of the flights to the bridge and to the engine room. Both flights are under each other, and share a guard on each deck."""
    m.remove([m.one((-1.65, .93, 8.66), (1.1, .06, .058))], 1)          # across the foot of the flight to the bridge
    wide = (1.1 + 2 * OUT) / 1.1                                        # the same bar on the bridge still reaches both corners
    move(m.one((-1.65, 4.08, 8.66), (1.1, .06, .058)), lambda x, y, z: (-1.65 + (x + 1.65) * wide, y, z))
    for side, away in SIDES:
        out, into = shift(away * OUT), -away * IN
        # Guard round the opening: it went through the flights' sides and handrails, and its feet hung over the edge.
        for deck in DECKS:
            for h in (.48, .93):
                move(m.one((side, deck + h, 7.51), (.058, .06, 2.28)), out)
            for z in (6.37, 7.13, 7.89) + ((8.65,) if deck else ()):
                for part in ((side, deck + .47, z), (.06, .93, .06)), ((side, deck + .0235, z), (.088, .041, .088)):
                    piece = m.one(*part)
                    if not deck and z == 7.89:                          # its last post on the main deck was the handrail's
                        m.copy(piece, shift(away * OUT, 0, .76))
                    move(piece, out)
        # Handrails: both slopes, then the middle of each post, how far its foot comes up to stand on a step, its top, and how far it goes aft.
        for y in (-.515, 2.485):
            move(m.one((side, y, 7.485), (.06, 2.9 if y < 0 else 3.174, 2.377)), shift(into))
        for y, z, foot, top, aft in ((-2.4, 8.65, .245, 0, 0), (-.97, 7.49, .11, 0, 0), (.46, 6.32, 0, 0, 0),
                                     (.46, 8.65, .215, .03, .04), (2.03, 7.49, 0, 0, 0), (3.6, 6.32, 0, 0, 0)):
            move(m.one((side, y, z), (.05, .91, .05)),
                 lambda a, b, c: (a + into, b + (foot if b < y else top), c - aft))
            low = y - .455
            move(m.one((side, low + .0205, z), (.07, .041, .07)), shift(into, foot, -aft))


def engine(m):
    """Flight to the engine room."""
    m.remove(m.inside((-1.9, -.6, 6.5), (-1.63, -.2, 8.21)), 14)        # a stub of cable tray, at head height
    m.remove(m.inside((-1.64, -.43, 5.88), (-1.22, -.22, 9.34)), 12)    # two ceiling lamps, hanging in the opening
    move(m.one((-1.8765, -.2175, 5.105), (.045, .031, 7.54)), lambda x, y, z: (x, y, min(z, 6.3)))   # the strip they hung from ends at the opening
    for side in (-1.14, -2.22):                                         # its own short handrails, inside the longer ones of the house
        rails = m.inside((side - .045, -2.785, 7.38), (side + .045, -.39, 8.74))
        m.remove([p for p in rails if np.ptp([ship(v)[1] for v in p]) > .05], 5)
        # The sides go on up to the deck, for the three steps below.
        move(m.one((side, -1.718, 7.8365), (.064, 2.19, 1.743)), lambda x, y, z: (x, y + .592, z - .46) if y > -1.5 else (x, y, z))
    # The three highest steps were missing. The game had plain grey blocks there.
    x, y, z = TREAD
    step = [(m.one((x, y, z), (1.13, .07, .23)), True), (m.one((x, y + .004, z + .1165), (1.12, .042, .023)), False)]
    step += [(m.one((side, y + .0395, z + .044), (.026, .017, .03)), False) for side in (-1.145, -2.215)]
    for piece, tread in step:
        m.copy(piece, shift(0, .215, -.167))
        m.copy(piece, shift(0, .43, -.334))
        # The last one is level with the deck and reaches it: .33 deep, from 6.355 to 6.685.
        m.copy(piece, lambda a, b, c: (a, b + .675, 6.52 + (c - z) * .33 / .23 if tread else c - .5))


def rails(m):
    """A seam of the deck, drawn as a strip from side to side. It went on through the air over the opening."""
    seam = m.one((0, .0075, 8.1), (9, .015, .02))
    m.copy(seam, lambda x, y, z: (min(x, -2.23), y, z))
    move(seam, lambda x, y, z: (max(x, -1.08), y, z))


def stairs(m):
    """Pipe, conduit and cable tray under the deck. They crossed the hatch of the hold ladder, just forward of the house."""
    for middle, size in (((3.13, -.171, 20.39), (.142, .132, 20.5)), ((2.76, -.49, 20.33), (.15, .146, 20.42)), ((2.76, -.251, 20.34), (.078, .086, 20.42))):
        move(m.one(middle, size), lambda x, y, z: (x, y, z + HATCH - middle[2] + size[2] / 2) if z < 11 else (x, y, z))
    m.remove([m.one((2.76, -.434, 10.41), (.198, .312, .06))], 1)       # their clamp behind the ladder
    move(m.one((2.76, -.434, 11.57), (.198, .312, .06)), shift(0, 0, .12))


if __name__ == "__main__":
    for change in (house, engine, rails, stairs):
        model = Model(sys.argv[1], "Northbound" + change.__name__.title())
        change(model)
        model.save()
