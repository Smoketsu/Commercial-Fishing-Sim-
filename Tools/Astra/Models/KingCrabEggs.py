# Made by hand: egg clutch and broad belly flap of a female red king crab.
# Built in KingCrab's own coordinates (front -Y, millimetres here), so it fits at KingCrab's position and rotation.
import bpy, math, random
from mathutils import Vector, noise
rng = random.Random(41)
tau, sin, cos = math.tau, math.sin, math.cos

# Height of KingCrab's belly, seen from below; rows y -40..80, columns x -60..60, every 10 mm.
BELLY = [[43,40,43,42,40,39,38,39,41,44,42,40,43], [46,42,38,37,35,35,34,34,34,38,38,43,50],
         [45,40,36,35,35,30,30,32,34,35,37,41,45], [42,37,35,35,32,29,29,30,33,35,35,39,43],
         [39,35,35,32,29,29,29,29,31,35,36,36,41], [38,36,35,32,29,29,28,29,31,35,36,36,39],
         [38,36,36,32,29,29,29,29,31,33,36,36,39], [40,37,37,35,32,31,31,31,32,35,36,36,40],
         [42,38,37,37,33,31,31,31,33,37,37,38,43], [45,41,39,37,37,37,37,38,38,38,40,43,46],
         [48,46,43,40,39,38,39,39,41,43,45,48,52], [61,53,48,46,45,44,44,45,46,48,51,58,65],
         [70,69,64,57,54,53,51,52,55,60,71,77,77]]

def belly(x, y):
    u, v = min(max((x + 60) / 10, 0), 11.999), min(max((y + 40) / 10, 0), 11.999)
    i, j = int(u), int(v); a, b = u - i, v - j
    return ((BELLY[j][i] * (1-a) + BELLY[j][i+1] * a) * (1-b) + (BELLY[j+1][i] * (1-a) + BELLY[j+1][i+1] * a) * b)

verts, faces, kind = [], [], []          # kind: egg, rim colour, spine tip
def vert(p, k):
    verts.append(tuple(p)); kind.append(k); return len(verts) - 1
def bridge(a, b):
    n = len(a)
    for i in range(n):
        faces.append((a[i], a[(i+1) % n], b[(i+1) % n], b[i]))
def fan(centre, ring, flip):
    n = len(ring)
    for i in range(n):
        faces.append((centre, ring[(i+1) % n], ring[i]) if flip else (centre, ring[i], ring[(i+1) % n]))
def wob(x, y, z, s):
    return noise.noise(Vector((x * s, y * s, z * s + 7.3)))

CY = 13.0
def hinge(a):                            # 1 where the flap joins the body, at the middle of the rear
    d = abs((a - tau / 4 + math.pi) % tau - math.pi)
    return max(0.0, 1 - (d / 0.62) ** 2) ** 0.9
def flap_edge(a):
    x = 50 * cos(a) * (1.0 + (0.06 if cos(a) < 0 else -0.05))       # lopsided: the left plates are larger
    y = (44 if sin(a) > 0 else 47) * sin(a)
    k = 1 + 0.030 * sin(5 * a + 0.8) + 0.018 * sin(9 * a + 2.1)
    return x * k - 1.5, CY + y * k + 12 * hinge(a)
def flap_z(x, y, r, a):
    low = 6.0 + 11.5 * r ** 2.6 + 1.2 * sin(2 * a + 0.6) * r
    return low + hinge(a) * r ** 4 * (belly(x, y) + 3.2 - low)

# --- egg mass -----------------------------------------------------------------
N = 44
def egg_ring(share, z, sink=False):
    ring = []
    for i in range(N):
        a = tau * i / N
        ex, ey = flap_edge(a)
        rear = max(0.0, sin(a)) * (1 - hinge(a))
        grow = 5.0 + 7.5 * rear + 5.5 * noise.noise(Vector((cos(a) * 1.9, sin(a) * 1.9, 3.1)))
        l = math.hypot(ex, ey - CY)
        s = share * (1 + grow / l) * (1 - 0.26 * hinge(a))
        x, y = ex * s, CY + (ey - CY) * s
        d = wob(x, y, z, 0.11)
        x *= 1 + 0.05 * d; y = CY + (y - CY) * (1 + 0.05 * d)
        zz = belly(x, y) + 3.5 if sink else min(z + 3.0 * wob(x, y, z, 0.16), belly(x, y) + 2)
        inside = math.hypot(x, y - CY) / l                      # stay on the inner side of the flap, up to its rim
        w = min(max((1.16 - inside) / 0.14, 0), 1)
        zz += w * max(0, flap_z(x, y, min(inside, 1), a) + 2.6 - zz)
        ring.append(vert((x, y, zz), (1, 0, 0)))
    return ring
rings = [egg_ring(s, z) for s, z in ((0.70, 13.0), (0.86, 16.5), (0.95, 19.5), (0.995, 23.0), (1.0, 27.5), (0.955, 32.5))]
rings.append(egg_ring(0.90, 0, True))
fan(vert((0, CY, 12), (1, 0, 0)), rings[0], True)
for a, b in zip(rings, rings[1:]):
    bridge(a, b)

# --- flap: one thin curved shell ------------------------------------------------
M = 48
def flap_ring(r, lift, rim):
    ring = []
    for i in range(M):
        a = tau * i / M
        ex, ey = flap_edge(a)
        x, y = ex * r, CY + (ey - CY) * r
        ring.append(vert((x, y, flap_z(x, y, r, a) + lift), (0, rim, 0)))
    return ring
low = [flap_ring(r, 0, k) for r, k in ((0.22, 0), (0.45, 0), (0.67, 0), (0.86, 0.35), (0.95, 0.9), (1.0, 1.0))]
top = [flap_ring(0.985, 1.7, 0.8), flap_ring(0.80, 1.9, 0)]
fan(vert((-1.0, CY, 6.2), (0, 0, 0)), low[0], True)
for a, b in zip(low + top, (low + top)[1:]):
    bridge(a, b)

# short uneven spines on the free rim
for i in range(34):
    a = tau * (i + rng.uniform(-0.33, 0.33)) / 34
    if hinge(a) > 0 or rng.random() < 0.12:
        continue
    ex, ey = flap_edge(a)
    out = Vector((ex, ey - CY, 0)).normalized(); side = Vector((-out.y, out.x, 0))
    c = Vector((ex, ey, flap_z(ex, ey, 1, a) + 0.8)) - out * 0.9
    w, l = rng.uniform(1.3, 2.1), rng.uniform(3.0, 5.6)
    base = [vert(c + side * w, (0, 1, 0)), vert(c - side * w, (0, 1, 0)), vert(c + Vector((0, 0, -1.7)), (0, 1, 0))]
    tip = vert(c + out * l + side * rng.uniform(-0.7, 0.7) + Vector((0, 0, rng.uniform(-1.4, 0.2))), (0, 1, 1))
    for j in range(3):
        faces.append((base[j], base[(j+1) % 3], tip))

# --- loose outer eggs that break up the outline ----------------------------------
def bead(p, r):
    ids = [vert(p + Vector(d) * r, (1, 0, 0)) for d in ((1,0,0), (0,1,0), (-1,0,0), (0,-1,0), (0,0,1), (0,0,-1))]
    for i in range(4):
        faces.append((ids[i], ids[(i+1) % 4], ids[4])); faces.append((ids[(i+1) % 4], ids[i], ids[5]))
for _ in range(138):
    while True:
        i = rng.randrange(N); a = tau * i / N
        if hinge(a) < 0.2 and rng.random() < 0.35 + 0.65 * max(0, sin(a)):
            break
    k = rng.choice((2, 3, 3, 4, 4)); f = rng.random(); g = rng.random()
    q = [Vector(verts[rings[m][n % N]]) for m, n in ((k, i), (k, i+1), (k+1, i+1), (k+1, i))]
    p = (q[0] * (1-f) + q[1] * f) * (1-g) + (q[3] * (1-f) + q[2] * f) * g
    bead(p, rng.uniform(0.85, 1.45))

mesh = bpy.data.meshes.new("KingCrabEggs")
mesh.from_pydata([(x / 1000, y / 1000, z / 1000) for x, y, z in verts], [], faces)
assert min(v[2] for v in verts) > 3, "it would touch the table"
data = mesh.color_attributes.new(name="Kind", type='FLOAT_COLOR', domain='POINT').data
for i, k in enumerate(kind):
    data[i].color = (*k, 1)
import bmesh
bm = bmesh.new(); bm.from_mesh(mesh)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bmesh.ops.triangulate(bm, faces=bm.faces)
for f in bm.faces: f.smooth = True
bm.to_mesh(mesh); bm.free()
print("TRIANGLES", len(mesh.polygons)); assert len(mesh.polygons) <= 2500
obj = bpy.data.objects.new("KingCrabEggs", mesh); bpy.context.collection.objects.link(obj)

# --- one material: beads and shell are told apart by the Kind colour ----------------
mat = bpy.data.materials.new("KingCrabEggs"); mat.use_nodes = True; mesh.materials.append(mat)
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
at = new("ShaderNodeAttribute", attribute_type='GEOMETRY', attribute_name="Kind")
sp = new("ShaderNodeSeparateXYZ"); put(sp.inputs[0], at.outputs["Color"])
egg, rim, tip = M_('GREATER_THAN', sp.outputs[0], 0.5), sp.outputs[1], sp.outputs[2]
broad, middle, fine, pores = cloud(0.032), cloud(0.115), cloud(0.49), cloud(1.4, 2)

# eggs
vo = new("ShaderNodeTexVoronoi", voronoi_dimensions='3D', feature='F1'); put(vo.inputs["Vector"], mm)
vo.inputs["Scale"].default_value = 0.62; vo.inputs["Randomness"].default_value = 0.55
ball = M_('SUBTRACT', 1.0, M_('MULTIPLY', vo.outputs["Distance"], vo.outputs["Distance"]), True)
own = new("ShaderNodeSeparateXYZ"); put(own.inputs[0], vo.outputs["Color"])
eggs = mix((0.022, 0.011, 0.028), (0.054, 0.027, 0.058), own.outputs[0])
eggs = mix(eggs, (0.060, 0.030, 0.034), M_('MULTIPLY', ramp(middle, [(0.45, 0.0), (0.68, 1.0)]), 0.55))
eggs = mix((0.0045, 0.003, 0.007), eggs, ramp(ball, [(0.45, 0.0), (0.80, 1.0)]))

# flap: KingCrab's own underside colours, thin plates with soft seams, ochre rim
shell = ramp(fine, [(0.14, (0.311, 0.184, 0.064)), (0.33, (0.468, 0.316, 0.142)), (0.51, (0.641, 0.485, 0.267)),
                    (0.69, (0.746, 0.624, 0.411)), (0.88, (0.810, 0.718, 0.541))])
bent = M_('ADD', xyz.outputs[0], 5.0)
fan_ = M_('SUBTRACT', xyz.outputs[1], 13.0)
curl = M_('MULTIPLY', M_('MULTIPLY', fan_, fan_), 0.0048)
lx = M_('ADD', M_('SUBTRACT', M_('ADD', xyz.outputs[0], 21.0), curl), M_('MULTIPLY', M_('SUBTRACT', middle, 0.5), 9.0))
rx = M_('ADD', M_('ADD', M_('SUBTRACT', xyz.outputs[0], 17.0), curl), M_('MULTIPLY', M_('SUBTRACT', middle, 0.5), 9.0))
step = M_('ADD', M_('MULTIPLY', M_('LESS_THAN', lx, 0.0), 5.5), M_('MULTIPLY', M_('GREATER_THAN', rx, 0.0), -4.0))
v = M_('ADD', M_('ADD', xyz.outputs[1], M_('MULTIPLY', M_('MULTIPLY', bent, bent), 0.0085)), M_('MULTIPLY', middle, 9.0))
v = M_('ADD', v, step)
across = M_('PINGPONG', M_('ADD', v, 99.5), 7.5)
left, right = M_('ABSOLUTE', lx), M_('ABSOLUTE', rx)
near = M_('MINIMUM', across, M_('MINIMUM', left, right))
seam = ramp(M_('DIVIDE', near, 5.0), [(0.0, 1.0), (0.10, 0.75), (0.32, 0.0)])
shell = mix(shell, (0.330, 0.190, 0.085), M_('MULTIPLY', seam, 0.45))
shell = mix(shell, (0.46, 0.235, 0.145), M_('MULTIPLY', ramp(broad, [(0.42, 0.0), (0.62, 1.0)]), 0.35))
edge = M_('MULTIPLY', rim, ramp(middle, [(0.25, 0.70), (0.60, 1.0)]))
shell = mix(shell, (0.330, 0.140, 0.045), M_('MULTIPLY', edge, 1.0, True))
shell = mix(shell, (0.150, 0.050, 0.028), M_('MULTIPLY', tip, 0.8))

out = new("ShaderNodeOutputMaterial"); bs = new("ShaderNodeBsdfPrincipled"); T.links.new(bs.outputs[0], out.inputs[0])
bs.inputs["Metallic"].default_value = 0
put(bs.inputs["Base Color"], mix(shell, eggs, egg))
dull = M_('ADD', 0.36, M_('MULTIPLY', middle, 0.26))
put(bs.inputs["Roughness"], mix(dull, M_('ADD', 0.30, M_('MULTIPLY', own.outputs[1], 0.16)), egg))
relief = M_('ADD', M_('MULTIPLY', ramp(M_('DIVIDE', near, 7.5), [(0.0, 0.0), (0.25, 0.75), (1.0, 1.0)]), 0.8),
            M_('ADD', M_('MULTIPLY', fine, 0.45), M_('MULTIPLY', pores, 0.18)))
bump = new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.75; bump.inputs["Distance"].default_value = 0.0008
put(bump.inputs["Height"], mix(relief, M_('MULTIPLY', ball, 1.5), egg)); put(bs.inputs["Normal"], bump.outputs[0])
bpy.context.view_layer.objects.active = obj; obj.select_set(True)
