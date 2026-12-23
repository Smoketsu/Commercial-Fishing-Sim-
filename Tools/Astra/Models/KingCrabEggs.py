# Made by hand: egg clutch and broad belly flap of a female red king crab.
# Built in KingCrab's own coordinates (front -Y, millimetres here), so it fits at KingCrab's position and rotation.
import bpy, math, random
from mathutils import Vector, noise
rng = random.Random(41)
tau, sin, cos = math.tau, math.sin, math.cos

# Height of KingCrab's belly, seen from below; rows y -50..90, columns x -70..70, every 10 mm.
BELLY = [[47.8, 46.5, 49.7, 60, 51.8, 45.5, 44.5, 44.5, 45.6, 48.2, 55.8, 56, 48.2, 45.4, 46.1],
         [51.2, 43.3, 40.3, 42.9, 41.8, 38.9, 38.2, 38.2, 38.1, 39.5, 43.2, 41.8, 40.0, 43.0, 51.3],
         [51.4, 45.9, 41.7, 37.7, 37.2, 35.3, 35.1, 35.8, 34.9, 35.6, 37.7, 37.7, 42.8, 50.4, 52.5],
         [56.4, 44.8, 38.2, 34.8, 33.8, 34.3, 35.0, 31.8, 34.9, 34.1, 33.7, 35.3, 39.7, 44.7, 53.3],
         [47.1, 40.1, 36.1, 33.5, 32.3, 32.2, 31.5, 30.6, 33.1, 32.4, 32.9, 33.8, 36.6, 41.5, 50.4],
         [42.9, 36.7, 34.4, 34.2, 34.2, 33.9, 30.7, 30.2, 33.8, 33.2, 34.4, 34.0, 34.7, 38.1, 44.3],
         [39.9, 34.6, 32.4, 31.6, 31.5, 31.9, 30.3, 30.0, 32.7, 31.8, 31.3, 31.8, 32.7, 35.2, 41.7],
         [39.7, 35.0, 33.0, 32.2, 32.0, 32.2, 30.2, 30.0, 32.9, 32.4, 31.8, 32.2, 33.2, 35.5, 40.9],
         [41.3, 36.4, 35.2, 34.5, 34.0, 34.0, 30.4, 30.2, 31.8, 33.7, 34.2, 34.7, 35.3, 37.1, 43.0],
         [43.3, 37.7, 34.2, 33.1, 32.4, 32.3, 30.8, 30.5, 31.9, 32.3, 32.6, 33.0, 35.0, 39.1, 45.5],
         [48.0, 41.6, 37.2, 35.5, 34.7, 32.7, 31.4, 31.1, 32.2, 34.8, 34.4, 35.8, 38.3, 43.2, 52.4],
         [56.0, 48.3, 43.4, 39.9, 37.2, 34.3, 32.3, 31.9, 33.1, 36.9, 37.9, 40.5, 45.5, 51.6, 59.0],
         [61.1, 60.7, 53.3, 47.3, 44.3, 40.3, 38.3, 37.7, 38.8, 42.4, 45.4, 50.4, 57.9, 65.1, 62.9],
         [72, 71, 69.2, 64.4, 56.8, 54.2, 52.7, 46.3, 52.2, 55.2, 60.1, 68, 72, 73, 73.4],
         [78, 77, 76, 75, 73, 72, 72, 71.6, 72, 73, 74, 75, 76, 77, 78]]

def belly(x, y):
    u, v = min(max((x + 70) / 10, 0), 13.999), min(max((y + 50) / 10, 0), 13.999)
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

CY = 18.0
def hinge(a):                            # 1 where the flap joins the body, at the middle of the rear
    d = abs((a - tau / 4 + math.pi) % tau - math.pi)
    return max(0.0, 1 - (d / 0.92) ** 2) ** 0.75
def flap_edge(a):
    x = 51 * cos(a) * (1.0 + (0.06 if cos(a) < 0 else -0.05))       # lopsided: the left plates are larger
    y = (45 if sin(a) > 0 else 50) * sin(a)
    k = 1 + 0.030 * sin(5 * a + 0.8) + 0.018 * sin(9 * a + 2.1)
    return x * k - 1.5, CY + y * k + 20 * hinge(a)
def flap_z(x, y, r, a):
    low = 6.0 + 11.5 * r ** 2.6 + 1.2 * sin(2 * a + 0.6) * r
    return low + hinge(a) * r ** 14 * (belly(x, y) + 3.2 - low)

# --- egg mass -----------------------------------------------------------------
N = 54
def egg_ring(share, z, sink=False):
    ring = []
    for i in range(N):
        a = tau * i / N
        ex, ey = flap_edge(a)
        rear = max(0.0, sin(a)) * (1 - hinge(a))
        grow = 6.0 + 8.0 * rear + 5.0 * noise.noise(Vector((cos(a) * 1.9, sin(a) * 1.9, 3.1))) + 6.5 * noise.noise(Vector((cos(a) * 4.1, sin(a) * 4.1, 8.4)))
        l = math.hypot(ex, ey - CY)
        s = share * (1 + grow / l) * (1 - 0.34 * hinge(a))
        x, y = ex * s, CY + (ey - CY) * s
        d = wob(x, y, z, 0.11)
        x *= 1 + 0.07 * d; y = CY + (y - CY) * (1 + 0.07 * d)
        zz = belly(x, y) + 3.5 if sink else min(z + 5.5 * wob(x, y, 0, 0.10) + 3.5 * wob(x, y, z, 0.21), belly(x, y) + 2)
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
M = 50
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
for _ in range(92):
    while True:
        i = rng.randrange(N); a = tau * i / N
        if hinge(a) < 0.2 and rng.random() < 0.35 + 0.65 * max(0, sin(a)):
            break
    k = rng.choice((2, 3, 3, 4, 4)); f = rng.random(); g = rng.random()
    q = [Vector(verts[rings[m][n % N]]) for m, n in ((k, i), (k, i+1), (k+1, i+1), (k+1, i))]
    p = (q[0] * (1-f) + q[1] * f) * (1-g) + (q[3] * (1-f) + q[2] * f) * g
    bead(p, rng.uniform(1.0, 1.6))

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
vo = new("ShaderNodeTexVoronoi", voronoi_dimensions='3D', feature='F1'); ve = new("ShaderNodeTexVoronoi", voronoi_dimensions='3D', feature='DISTANCE_TO_EDGE')
for n in (vo, ve):
    put(n.inputs["Vector"], mm); n.inputs["Scale"].default_value = 0.50; n.inputs["Randomness"].default_value = 0.92
part = M_('DIVIDE', ve.outputs["Distance"], M_('ADD', M_('ADD', ve.outputs["Distance"], vo.outputs["Distance"]), 0.02))      # 0 at a bead's edge, 1 in its middle
flat = M_('SUBTRACT', 1.0, part)
ball = M_('SQRT', M_('SUBTRACT', 1.0, M_('MULTIPLY', flat, flat), True))
own = new("ShaderNodeSeparateXYZ"); put(own.inputs[0], vo.outputs["Color"])
eggs = mix((0.013, 0.007, 0.019), (0.070, 0.034, 0.074), own.outputs[0])
eggs = mix(eggs, (0.082, 0.040, 0.040), M_('MULTIPLY', ramp(own.outputs[2], [(0.55, 0.0), (0.95, 1.0)]), 0.6))
eggs = mix((0.004, 0.002, 0.006), eggs, ramp(ball, [(0.30, 0.0), (0.72, 1.0)]))
eggs = mix(eggs, (0.165, 0.110, 0.170), ramp(ball, [(0.90, 0.0), (1.0, 0.30)]))

# flap: KingCrab's own underside colours, thin plates with soft seams, ochre rim
shell = ramp(fine, [(0.14, (0.311, 0.184, 0.064)), (0.33, (0.468, 0.316, 0.142)), (0.51, (0.641, 0.485, 0.267)),
                    (0.69, (0.746, 0.624, 0.411)), (0.88, (0.810, 0.718, 0.541))])
gx, gy = M_('ADD', xyz.outputs[0], 2.0), M_('SUBTRACT', 88.0, xyz.outputs[1])
reach = M_('SQRT', M_('ADD', M_('MULTIPLY', gx, gx), M_('MULTIPLY', gy, gy)))
slow = cloud(0.045, 1.0)
sway = M_('MULTIPLY', M_('SUBTRACT', slow, 0.5), 0.17)
turn = M_('ADD', M_('ADD', M_('MULTIPLY', M_('ARCTAN2', gx, gy), 0.42), 0.5), M_('ADD', sway, 0.0))
cuts = [0.14, 0.27, 0.37, 0.455, 0.545, 0.64, 0.75, 0.87]                 # uneven: the left plates are broader
steps, lines = [(0.0, 0.5)], [(0.0, 0.0)]
for c in cuts:
    steps += [(c - 0.012, 1.0), (c + 0.010, 0.25)]; lines += [(c - 0.020, 0.0), (c + 0.004, 1.0), (c + 0.028, 0.0)]
fan_step, fan_line = ramp(turn, steps + [(1.0, 0.8)]), ramp(turn, lines + [(1.0, 0.0)])
ring = M_('DIVIDE', M_('ADD', M_('ADD', reach, M_('MULTIPLY', M_('SUBTRACT', slow, 0.5), 26.0)), M_('MULTIPLY', M_('SINE', M_('MULTIPLY', turn, 21.0)), 5.0)), 130.0)
ring_step = ramp(ring, [(0.0, 0.2), (0.455, 1.0), (0.475, 0.35), (0.70, 1.0), (0.72, 0.45), (1.0, 1.0)])
ring_line = ramp(ring, [(0.44, 0.0), (0.468, 1.0), (0.485, 0.0), (0.69, 0.0), (0.715, 1.0), (0.73, 0.0)])
kn = new("ShaderNodeTexVoronoi", voronoi_dimensions='3D', feature='F1'); put(kn.inputs["Vector"], mm); kn.inputs["Scale"].default_value = 0.20
knob_here = M_('MULTIPLY', ramp(M_('DIVIDE', reach, 60.0), [(0.20, 0.0), (0.32, 1.0), (0.62, 1.0), (0.82, 0.0)]), ramp(M_('DIVIDE', M_('ABSOLUTE', gx), 20.0), [(0.35, 1.0), (0.70, 0.0)]))
knob = ramp(kn.outputs["Distance"], [(0.0, 1.0), (0.42, 0.85), (0.80, 0.0)])
seam = M_('MAXIMUM', M_('MULTIPLY', fan_line, M_('SUBTRACT', 1.0, knob_here)), M_('MULTIPLY', ring_line, 0.55))
shell = mix(shell, (0.330, 0.190, 0.085), M_('MULTIPLY', M_('MULTIPLY', seam, ramp(middle, [(0.35, 0.5), (0.62, 1.0)])), 0.58))
shell = mix(shell, (0.46, 0.235, 0.145), M_('MULTIPLY', ramp(broad, [(0.42, 0.0), (0.62, 1.0)]), 0.35))
edge = M_('MULTIPLY', rim, ramp(middle, [(0.25, 0.70), (0.60, 1.0)]))
shell = mix(shell, (0.330, 0.140, 0.045), M_('MULTIPLY', edge, 1.0, True))
shell = mix(shell, (0.150, 0.050, 0.028), M_('MULTIPLY', tip, 0.8))

out = new("ShaderNodeOutputMaterial"); bs = new("ShaderNodeBsdfPrincipled"); T.links.new(bs.outputs[0], out.inputs[0])
bs.inputs["Metallic"].default_value = 0
put(bs.inputs["Base Color"], mix(shell, eggs, egg))
dull = M_('ADD', 0.36, M_('MULTIPLY', middle, 0.26))
put(bs.inputs["Roughness"], mix(dull, M_('ADD', 0.17, M_('MULTIPLY', own.outputs[1], 0.14)), egg))
plates = mix(M_('ADD', M_('MULTIPLY', fan_step, 1.5), M_('MULTIPLY', ring_step, 0.8)), M_('MULTIPLY', knob, 2.4), knob_here)
relief = M_('ADD', plates, M_('ADD', M_('MULTIPLY', fine, 0.35), M_('MULTIPLY', pores, 0.15)))
bump = new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.75; bump.inputs["Distance"].default_value = 0.0008
put(bump.inputs["Height"], mix(relief, M_('MULTIPLY', ball, 1.7), egg)); put(bs.inputs["Normal"], bump.outputs[0])
bpy.context.view_layer.objects.active = obj; obj.select_set(True)
