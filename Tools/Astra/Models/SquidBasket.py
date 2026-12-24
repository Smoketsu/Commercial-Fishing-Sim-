# Made by hand: round orange plastic fish basket, millimetres here, base at 0, open at the top.
import bpy, bmesh, math, random
from mathutils import Vector, noise
rng = random.Random(23)
tau, sin, cos = math.tau, math.sin, math.cos
N, ROWS, THICK = 30, 6, 3.6              # columns and rows of slots, wall thickness
verts, faces, kind = [], [], []          # kind: (rope, inside, 0)
def vert(p, k):
    verts.append(tuple(p)); kind.append(k); return len(verts) - 1
def bridge(a, b):
    n = len(a)
    for i in range(n): faces.append((a[i], a[(i+1) % n], b[(i+1) % n], b[i]))
def wall(z): return 143.0 + 39.0 * (z / 284.0) ** 0.92
def bent(r, a, z):                       # years of use: slightly out of round, more so at the top
    k = z / 300.0
    r += k * (2.3 * sin(2 * a + 0.7) + 1.3 * sin(3 * a + 2.0)) - 3.4 * k * math.exp(-((a - 2.2) / 0.35) ** 2)
    return (r * cos(a), r * sin(a), z)
angles = []
for i in range(N):
    w = 0.47                             # share of the pitch that is open
    angles += [tau * (i - w / 2) / N, tau * (i + w / 2) / N]
S = len(angles)
def ring(r, z, k): return [vert(bent(r, a, z), k) for a in angles]

lines = [0.0]
for j in range(ROWS): lines += [34.0 + j * 36.0, 34.0 + j * 36.0 + 23.0]
lines += [284.0]
IN, OUT = (0, 1, 0), (0, 0, 0)
outer = [ring(wall(z), z, OUT) for z in lines]
inner = [ring(wall(z) - THICK, max(z, 6.0), IN) for z in lines]
for j in range(len(lines) - 1):
    for i in range(S):
        n = (i + 1) % S
        if j % 2 == 1 and i % 2 == 0:    # an open slot: only its four edges
            o, q = [outer[j][i], outer[j][n], outer[j+1][n], outer[j+1][i]], [inner[j][i], inner[j][n], inner[j+1][n], inner[j+1][i]]
            for m in range(4): faces.append((o[m], o[(m+1) % 4], q[(m+1) % 4], q[m]))
        else:
            faces.append((outer[j][i], outer[j][n], outer[j+1][n], outer[j+1][i]))
            faces.append((inner[j][n], inner[j][i], inner[j+1][i], inner[j+1][n]))
rim = [outer[-1]] + [ring(r, z, OUT) for r, z in ((188.0, 284.5), (190.0, 291.0), (187.0, 298.5))] + [ring(181.0, 299.0, IN), inner[-1]]
for a, b in zip(rim, rim[1:]): bridge(a, b)
c = vert((0, 0, 5.0), IN)                # floor, a little sunken in the middle
for i in range(S): faces.append((c, inner[0][i], inner[0][(i+1) % S]))
foot = ring(136.0, 0.0, OUT); c = vert((0, 0, 2.0), OUT); bridge(foot, outer[0])
for i in range(S): faces.append((c, foot[(i+1) % S], foot[i]))

ROPE = len(verts)
# two rope handles that hang down along the outside, each with a knot inside the wall
def knot(p, r):
    ids = [vert(p + Vector(d) * r * rng.uniform(0.85, 1.15), (1, 1, 0)) for d in ((1,0,0), (0,1,0), (-1,0,0), (0,-1,0), (0,0,1), (0,0,-1))]
    for i in range(4):
        faces.append((ids[i], ids[(i+1) % 4], ids[4])); faces.append((ids[(i+1) % 4], ids[i], ids[5]))
for mid, slack in ((0.10, 1.0), (math.pi - 0.06, 0.86)):
    path = []
    for i in range(12):
        t = i / 11; a = mid + 0.36 * (2 * t - 1) + 0.03 * sin(5 * t); hang = sin(math.pi * t) ** 0.62
        z = 262.0 - 58.0 * slack * hang
        r = wall(z) - 6.0 if i in (0, 11) else wall(z) + 5.6 + 2.2 * hang
        path.append(Vector(bent(r, a, z)))
    knot(path[0] - path[0].normalized() * 4, 8.5); knot(path[-1] - path[-1].normalized() * 4, 8.0)
    rings = []
    for i, p in enumerate(path):
        d = (path[min(i+1, 11)] - path[max(i-1, 0)]).normalized(); u = d.cross(Vector((p.x, p.y, 0)).normalized()).normalized(); v = d.cross(u)
        rings.append([vert(p + (u * cos(tau * j / 5) + v * sin(tau * j / 5)) * 4.6, (1, 0, 0)) for j in range(5)])
    for a, b in zip(rings, rings[1:]): bridge(a, b)
    faces.append(tuple(rings[0])); faces.append(tuple(reversed(rings[-1])))

mesh = bpy.data.meshes.new("SquidBasket")
mesh.from_pydata([(x / 1000, y / 1000, z / 1000) for x, y, z in verts], [], faces)
data = mesh.color_attributes.new(name="Kind", type='FLOAT_COLOR', domain='POINT').data
for i, k in enumerate(kind): data[i].color = (*k, 1)
bm = bmesh.new(); bm.from_mesh(mesh)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bmesh.ops.triangulate(bm, faces=bm.faces)
for f in bm.faces: f.smooth = True
bm.verts.index_update()
for e in bm.edges: e.smooth = e.verts[0].index >= ROPE or len(e.link_faces) != 2 or e.calc_face_angle(0) < 0.8
bm.to_mesh(mesh); bm.free()
print("TRIANGLES", len(mesh.polygons)); assert len(mesh.polygons) <= 5000
obj = bpy.data.objects.new("SquidBasket", mesh); bpy.context.collection.objects.link(obj)
mat = bpy.data.materials.new("SquidBasket"); mat.use_nodes = True; mesh.materials.append(mat)
T = mat.node_tree; T.nodes.clear()
def new(t, **k):
    n = T.nodes.new(t)
    for a, b in k.items(): setattr(n, a, b)
    return n
def put(s, v):
    if hasattr(v, "links"): T.links.new(v, s)
    elif isinstance(v, tuple) and len(v) == 3 and s.type == 'RGBA': s.default_value = (*v, 1)
    elif s.type == 'RGBA': s.default_value = (v, v, v, 1)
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
sp = new("ShaderNodeSeparateXYZ"); put(sp.inputs[0], new("ShaderNodeAttribute", attribute_type='GEOMETRY', attribute_name="Kind").outputs["Color"])
rope, inside = M_('GREATER_THAN', sp.outputs[0], 0.5), sp.outputs[1]
broad, middle, fine, grain = cloud(0.012), cloud(0.040), cloud(0.16), cloud(0.8, 2)
def stretched(sx, sy, sz, detail=3.0):   # noise pulled along one direction: scrapes and runs
    v = new("ShaderNodeVectorMath", operation='MULTIPLY'); put(v.inputs[0], mm); v.inputs[1].default_value = (sx, sy, sz)
    n = new("ShaderNodeTexNoise"); put(n.inputs["Vector"], v.outputs[0]); n.inputs["Scale"].default_value = 1.0; n.inputs["Detail"].default_value = detail; return n.outputs[0]
runs = stretched(0.10, 0.10, 0.012)
patch = ramp(cloud(0.017, 2), [(0.54, 0.0), (0.66, 1.0)])           # scrapes come in a few worn places
scrape = M_('MULTIPLY', patch, stretched(0.045, 0.045, 0.50))
high = M_('DIVIDE', xyz.outputs[2], 300.0)
geo = new("ShaderNodeNewGeometry").outputs["Normal"]
gn = new("ShaderNodeSeparateXYZ"); put(gn.inputs[0], geo)
plastic = mix((0.77, 0.155, 0.010), (0.83, 0.190, 0.017), ramp(broad, [(0.35, 0.0), (0.66, 1.0)]))
plastic = mix(plastic, (0.88, 0.37, 0.115), M_('MULTIPLY', ramp(high, [(0.50, 0.0), (0.98, 1.0)]), ramp(middle, [(0.25, 0.42), (0.75, 0.68)])))      # sun-faded toward the rim
plastic = mix(plastic, (0.83, 0.53, 0.35), M_('MULTIPLY', ramp(scrape, [(0.52, 0.0), (0.66, 1.0)]), 0.42))                                            # chalky scrapes
grime = M_('MULTIPLY', ramp(high, [(0.0, 1.0), (0.22, 0.25), (0.60, 0.0)]), ramp(fine, [(0.35, 0.3), (0.65, 1.0)]))
plastic = mix(plastic, (0.155, 0.075, 0.034), M_('MULTIPLY', grime, 0.62))
flat = ramp(gn.outputs[2], [(0.6, 0.0), (0.9, 1.0)])
floor = M_('MULTIPLY', flat, M_('LESS_THAN', xyz.outputs[2], 12.0))
inkhere = M_('MAXIMUM', M_('MULTIPLY', inside, ramp(M_('ADD', M_('MULTIPLY', runs, 0.7), M_('MULTIPLY', M_('SUBTRACT', 1.0, high), 0.22)), [(0.50, 0.0), (0.60, 1.0)])), M_('MULTIPLY', floor, ramp(middle, [(0.38, 0.0), (0.45, 1.0)])))
drops = M_('MULTIPLY', M_('MULTIPLY', ramp(cloud(0.085, 3.0), [(0.60, 0.0), (0.64, 1.0)]), ramp(cloud(0.0105, 1), [(0.55, 0.0), (0.62, 1.0)])), 0.75)
ink = M_('MAXIMUM', M_('MULTIPLY', inkhere, 0.95), drops)
plastic = mix(plastic, (0.020, 0.018, 0.024), M_('MULTIPLY', ink, ramp(fine, [(0.25, 0.80), (0.50, 1.0)])))
vo = new("ShaderNodeTexVoronoi", voronoi_dimensions='3D', feature='F1'); put(vo.inputs["Vector"], mm); vo.inputs["Scale"].default_value = 0.125
pick = new("ShaderNodeSeparateXYZ"); put(pick.inputs[0], vo.outputs["Color"])
scale = M_('MULTIPLY', M_('MULTIPLY', M_('LESS_THAN', M_('ADD', vo.outputs["Distance"], M_('MULTIPLY', fine, 0.55)), 0.50), M_('GREATER_THAN', M_('ADD', pick.outputs[0], M_('MULTIPLY', middle, 0.9)), 1.28)), M_('MAXIMUM', M_('MULTIPLY', inside, 0.8), 0.12))
plastic = mix(plastic, (0.60, 0.585, 0.53), M_('MULTIPLY', scale, 0.75))
lay = M_('SINE', M_('ADD', M_('MULTIPLY', M_('ADD', xyz.outputs[1], M_('MULTIPLY', xyz.outputs[2], 0.9)), 1.15), M_('MULTIPLY', fine, 1.6)))
cord = mix((0.13, 0.16, 0.17), (0.36, 0.40, 0.38), ramp(lay, [(0.0, 0.0), (0.65, 1.0)]))
cord = mix(cord, (0.50, 0.44, 0.33), M_('MULTIPLY', middle, 0.55))
out = new("ShaderNodeOutputMaterial"); bs = new("ShaderNodeBsdfPrincipled"); T.links.new(bs.outputs[0], out.inputs[0])
bs.inputs["Metallic"].default_value = 0
put(bs.inputs["Base Color"], mix(plastic, cord, rope))
rough = M_('ADD', 0.33, M_('ADD', M_('MULTIPLY', middle, 0.25), M_('MULTIPLY', ink, -0.10)))
put(bs.inputs["Roughness"], mix(rough, 0.86, rope))
bump = new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.7; bump.inputs["Distance"].default_value = 0.0008
smooth = M_('ADD', M_('ADD', M_('MULTIPLY', grain, 0.22), M_('MULTIPLY', middle, 0.6)), M_('ADD', M_('MULTIPLY', scrape, 0.35), M_('MULTIPLY', scale, 0.35)))
put(bump.inputs["Height"], mix(smooth, M_('MULTIPLY', lay, 1.1), rope)); put(bs.inputs["Normal"], bump.outputs[0])
bpy.context.view_layer.objects.active = obj; obj.select_set(True)
