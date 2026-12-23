# Made by hand: one squid jig, millimetres here. The line's eye is at the origin and the jig hangs along -Z.
import bpy, bmesh, math, random
from mathutils import Vector
rng = random.Random(7)
tau, sin, cos = math.tau, math.sin, math.cos
verts, faces, kind = [], [], []          # kind: 1 steel, else 0
def vert(p, k):
    verts.append(tuple(p)); kind.append(k); return len(verts) - 1
def bridge(a, b):
    n = len(a)
    for i in range(n): faces.append((a[i], a[(i+1) % n], b[(i+1) % n], b[i]))
def lathe(rows, sides, k):
    rings = [[vert((r * cos(tau * i / sides), r * sin(tau * i / sides), z), k) for i in range(sides)] for z, r in rows]
    for a, b in zip(rings, rings[1:]): bridge(a, b)
    faces.append(tuple(rings[0])); faces.append(tuple(reversed(rings[-1])))
def eye(z, r, w, lean):
    rings = []
    for i in range(8):
        a = tau * i / 8; c = Vector((cos(a) * r * cos(lean), cos(a) * r * sin(lean), z + sin(a) * r)); out = (c - Vector((0, 0, z))).normalized()
        side = Vector((-sin(lean), cos(lean), 0))
        rings.append([vert(c + (out * cos(tau * j / 3) + side * sin(tau * j / 3)) * w, 1) for j in range(3)])
    for i in range(8): bridge(rings[i], rings[(i+1) % 8])
def pin(a, z, reach, rise, bend):
    out = Vector((cos(a), sin(a), 0)); side = Vector((-sin(a), cos(a), 0)); up = Vector((0, 0, 1))
    line = [out * 2.6 + up * z, out * (reach - 1.6) + up * (z - 0.9), out * reach + side * bend * 0.4 + up * (z + 1.0)]
    tip = out * (reach + 0.6) + side * bend + up * (z + rise)
    dirs = [(line[1] - line[0]), (line[2] - line[0]), (tip - line[2])]
    rings = []
    for p, d in zip(line, dirs):
        d.normalize(); n = side.cross(d).normalized()
        rings.append([vert(p + (side * cos(tau * j / 3) + n * sin(tau * j / 3)) * 0.5, 1) for j in range(3)])
    bridge(rings[0], rings[1]); bridge(rings[1], rings[2]); t = vert(tip, 1)
    for j in range(3): faces.append((rings[2][j], rings[2][(j+1) % 3], t))

eye(0, 2.3, 0.5, 0.3)
lathe([(-1.9, 0.65), (-8, 0.65)], 5, 1)                                                                  # wire stem
lathe([(-6.5, 1.5), (-9, 2.9), (-15, 3.9), (-28, 4.9), (-42, 5.3), (-55, 4.7), (-66, 3.8), (-73, 4.0), (-75, 2.0)], 10, 0)
lathe([(-74, 1.5), (-92.6, 1.4)], 6, 1)                                                                    # core between and below the pin rings
lathe([(-81.5, 2.0), (-82.5, 3.3), (-86.5, 3.3), (-88, 1.8)], 7, 0)
for ring, (z, n, reach, rise) in enumerate(((-72.0, 11, 11.0, 10.0), (-84.5, 11, 10.2, 9.5))):
    for i in range(n):
        pin(tau * (i + 0.5 * ring + rng.uniform(-0.10, 0.10)) / n, z, reach + rng.uniform(-0.5, 0.5), rise + rng.uniform(-0.8, 0.8), rng.uniform(-0.9, 0.9))
eye(-94.6, 2.1, 0.5, 1.4)

mesh = bpy.data.meshes.new("SquidJig")
mesh.from_pydata([(x / 1000, y / 1000, z / 1000) for x, y, z in verts], [], faces)
data = mesh.color_attributes.new(name="Kind", type='FLOAT_COLOR', domain='POINT').data
for i, k in enumerate(kind): data[i].color = (k, k, k, 1)
bm = bmesh.new(); bm.from_mesh(mesh)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bmesh.ops.triangulate(bm, faces=bm.faces)
for f in bm.faces: f.smooth = True
bm.to_mesh(mesh); bm.free()
print("TRIANGLES", len(mesh.polygons)); assert len(mesh.polygons) <= 700
obj = bpy.data.objects.new("SquidJig", mesh); bpy.context.collection.objects.link(obj)
mat = bpy.data.materials.new("SquidJig"); mat.use_nodes = True; mesh.materials.append(mat)
T = mat.node_tree; T.nodes.clear()
def new(t, **k):
    n = T.nodes.new(t)
    for a, b in k.items(): setattr(n, a, b)
    return n
def put(s, v):
    if hasattr(v, "links"): T.links.new(v, s)
    elif isinstance(v, tuple) and len(v) == 3 and s.type == 'RGBA': s.default_value = (*v, 1)
    else: s.default_value = v
def M_(op, a, b=0.0, clamp=False):
    n = new("ShaderNodeMath", operation=op, use_clamp=clamp); put(n.inputs[0], a); put(n.inputs[1], b); return n.outputs[0]
def mix(a, b, f):
    n = new("ShaderNodeMixRGB"); put(n.inputs[0], f); put(n.inputs[1], a); put(n.inputs[2], b); return n.outputs[0]
def ramp(v, stops):
    n = new("ShaderNodeValToRGB"); r = n.color_ramp; r.elements.remove(r.elements[1])
    for i, (p, c) in enumerate(stops):
        e = r.elements[0] if i == 0 else r.elements.new(p); e.position = p
        e.color = (*(c if isinstance(c, tuple) else (c,) * 3), 1)
    put(n.inputs[0], v); return n.outputs[0]
def cloud(scale, detail=3.5):
    n = new("ShaderNodeTexNoise"); put(n.inputs["Vector"], mm); n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail; n.inputs["Roughness"].default_value = 0.62; return n.outputs[0]
co = new("ShaderNodeTexCoord").outputs["Object"]
s = new("ShaderNodeVectorMath", operation='SCALE'); put(s.inputs[0], co); s.inputs["Scale"].default_value = 1000; mm = s.outputs[0]
xyz = new("ShaderNodeSeparateXYZ"); put(xyz.inputs[0], mm)
steel = M_('GREATER_THAN', new("ShaderNodeAttribute", attribute_type='GEOMETRY', attribute_name="Kind").outputs["Fac"], 0.5)
broad, middle, fine = cloud(0.07), cloud(0.25), cloud(0.9)
down = M_('DIVIDE', M_('MULTIPLY', M_('ADD', xyz.outputs[2], M_('MULTIPLY', M_('SUBTRACT', middle, 0.5), 2.2)), -1.0), 100.0)      # 0 at the eye, 1 at the lower end
glow, pink = (0.60, 0.80, 0.42), (0.80, 0.055, 0.16)
body = ramp(down, [(0.0, pink), (0.150, pink), (0.158, glow), (0.500, (0.66, 0.82, 0.50)), (0.512, pink), (0.655, (0.72, 0.045, 0.13)), (0.668, (0.62, 0.10, 0.10))])
body = mix(body, (0.40, 0.42, 0.25), M_('MULTIPLY', ramp(broad, [(0.45, 0.0), (0.70, 1.0)]), 0.45))                      # handled, yellowed plastic
body = mix(body, (0.72, 0.72, 0.62), M_('MULTIPLY', ramp(fine, [(0.60, 0.0), (0.72, 1.0)]), 0.35))                       # scuffs
body = mix(body, (0.030, 0.018, 0.016), M_('MULTIPLY', ramp(middle, [(0.66, 0.0), (0.76, 1.0)]), 0.65))                  # dried ink
wire = mix((0.42, 0.42, 0.41), (0.24, 0.235, 0.225), middle)
wire = mix(wire, (0.23, 0.085, 0.028), M_('MULTIPLY', ramp(fine, [(0.56, 0.0), (0.68, 1.0)]), 0.7))
out = new("ShaderNodeOutputMaterial"); bs = new("ShaderNodeBsdfPrincipled"); T.links.new(bs.outputs[0], out.inputs[0])
put(bs.inputs["Base Color"], mix(body, wire, steel)); put(bs.inputs["Metallic"], M_('MULTIPLY', steel, 0.85))
put(bs.inputs["Roughness"], M_('ADD', 0.30, M_('MULTIPLY', middle, 0.35)))
bump = new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.4; bump.inputs["Distance"].default_value = 0.0003
put(bump.inputs["Height"], M_('ADD', fine, middle)); put(bs.inputs["Normal"], bump.outputs[0])
bpy.context.view_layer.objects.active = obj; obj.select_set(True)
