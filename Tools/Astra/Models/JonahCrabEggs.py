# Made by hand: egg clutch (sponge) and broad belly flap of a female Jonah crab.
# Built in JonahCrab's own coordinates (front -Y), so it fits at JonahCrab's position and rotation.
# Worked out in KingCrabEggs' larger millimetres and scaled at the end: S across, H in height.
S, H = 0.60, 0.33
import bpy, math, random
from mathutils import Vector, noise
rng = random.Random(41)
tau, sin, cos = math.tau, math.sin, math.cos

# Height of JonahCrab's belly in mm, seen from below; rows y -40..40, columns x -40..40, every 8 mm.
BELLY = [[16.2, 28.3, 26.1, 17.1, 14.1, 16.7, 13.7, 16.7, 26.9, 28.7, 28.7],
         [10.1, 13.6, 15.0, 11.4, 10.8, 10.5, 10.8, 11.3, 13.7, 14.0, 10.7],
         [9.6, 10.9, 10.3, 9.1, 8.7, 9.0, 8.8, 8.7, 10.1, 11.4, 10.7],
         [12.2, 10.2, 9.0, 9.0, 9.0, 7.8, 9.0, 9.0, 9.0, 9.9, 11.6],
         [11.2, 9.2, 9.0, 8.3, 8.8, 6.3, 8.9, 8.3, 9.0, 9.0, 10.8],
         [11.0, 9.0, 9.0, 9.0, 9.0, 6.3, 9.0, 8.9, 9.0, 9.0, 10.6],
         [11.4, 9.6, 9.0, 8.4, 9.0, 6.2, 9.0, 8.4, 9.0, 9.3, 11.1],
         [16.2, 10.8, 9.1, 9.0, 7.9, 6.2, 7.0, 8.8, 9.0, 10.5, 14.3],
         [12.0, 13.0, 11.2, 10.0, 9.2, 8.1, 8.8, 9.9, 11.0, 13.0, 11.5],
         [14.4, 22.7, 20.8, 18.4, 13.7, 11.8, 13.4, 17.3, 19.8, 21.7, 13.6],
         [27, 27, 26.6, 26.6, 23.9, 22.5, 23.0, 23.9, 25.1, 27, 27]]

def belly(x, y):
    u, v = min(max((x * S + 40) / 8, 0), 9.999), min(max((y * S + 40) / 8, 0), 9.999)
    i, j = int(u), int(v); a, b = u - i, v - j
    return ((BELLY[j][i] * (1-a) + BELLY[j][i+1] * a) * (1-b) + (BELLY[j+1][i] * (1-a) + BELLY[j+1][i+1] * a) * b) / H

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
    x = 37 * cos(a) * (1 + 0.16 * sin(a))
    y = (42 if sin(a) > 0 else 45) * sin(a)
    k = 1 + 0.012 * sin(5 * a + 0.8) + 0.010 * sin(9 * a + 2.1)
    return x * k, CY + y * k + 14 * hinge(a)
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
        grow = 15.0 + 5.0 * rear + 5.0 * noise.noise(Vector((cos(a) * 1.9, sin(a) * 1.9, 3.1))) + 2.6 * noise.noise(Vector((cos(a) * 4.1, sin(a) * 4.1, 8.4)))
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
    bead(p, rng.uniform(1.0, 1.9))

mesh = bpy.data.meshes.new("JonahCrabEggs")
mesh.from_pydata([(x * S / 1000, y * S / 1000, z * H / 1000) for x, y, z in verts], [], faces)
assert min(v[2] for v in verts) * H > .8, "it would touch the table"
data = mesh.color_attributes.new(name="Kind", type='FLOAT_COLOR', domain='POINT').data
for i, k in enumerate(kind):
    data[i].color = (*k, 1)
import bmesh
bm = bmesh.new(); bm.from_mesh(mesh)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bmesh.ops.triangulate(bm, faces=bm.faces)
for f in bm.faces: f.smooth = True
bm.to_mesh(mesh); bm.free()
print("TRIANGLES", len(mesh.polygons)); assert len(mesh.polygons) <= 2500
obj = bpy.data.objects.new("JonahCrabEggs", mesh); bpy.context.collection.objects.link(obj)

# --- one material: beads and shell are told apart by the Kind colour ----------------
mat = bpy.data.materials.new("JonahCrabEggs"); mat.use_nodes = True; mesh.materials.append(mat)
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
s = new("ShaderNodeVectorMath", operation='SCALE'); put(s.inputs[0], co); s.inputs["Scale"].default_value = 1000 / S; mm = s.outputs[0]
xyz = new("ShaderNodeSeparateXYZ"); put(xyz.inputs[0], mm)
at = new("ShaderNodeAttribute", attribute_type='GEOMETRY', attribute_name="Kind")
sp = new("ShaderNodeSeparateXYZ"); put(sp.inputs[0], at.outputs["Color"])
egg, rim, tip = M_('GREATER_THAN', sp.outputs[0], 0.5), sp.outputs[1], sp.outputs[2]
broad, middle, fine, pores = cloud(0.032), cloud(0.115), cloud(0.49), cloud(1.4, 2)

# eggs
vo = new("ShaderNodeTexVoronoi", voronoi_dimensions='3D', feature='F1'); ve = new("ShaderNodeTexVoronoi", voronoi_dimensions='3D', feature='DISTANCE_TO_EDGE')
for n in (vo, ve):
    put(n.inputs["Vector"], mm); n.inputs["Scale"].default_value = 0.88; n.inputs["Randomness"].default_value = 0.92
part = M_('DIVIDE', ve.outputs["Distance"], M_('ADD', M_('ADD', ve.outputs["Distance"], vo.outputs["Distance"]), 0.02))      # 0 at a bead's edge, 1 in its middle
flat = M_('SUBTRACT', 1.0, part)
ball = M_('SQRT', M_('SUBTRACT', 1.0, M_('MULTIPLY', flat, flat), True))
own = new("ShaderNodeSeparateXYZ"); put(own.inputs[0], vo.outputs["Color"])
eggs = mix((0.50, 0.150, 0.022), (0.74, 0.300, 0.050), own.outputs[0])
eggs = mix(eggs, (0.235, 0.070, 0.018), M_('MULTIPLY', ramp(broad, [(0.44, 0.0), (0.66, 1.0)]), 0.75))
eggs = mix(eggs, (0.30, 0.070, 0.012), M_('MULTIPLY', ramp(own.outputs[2], [(0.55, 0.0), (0.95, 1.0)]), 0.6))
eggs = mix((0.20, 0.052, 0.010), eggs, ramp(ball, [(0.10, 0.0), (0.60, 1.0)]))
eggs = mix(eggs, (0.80, 0.42, 0.13), ramp(ball, [(0.90, 0.0), (1.0, 0.30)]))

# flap: KingCrab's own underside colours, thin plates with soft seams, ochre rim
shell = ramp(fine, [(0.14, (0.311, 0.184, 0.064)), (0.33, (0.468, 0.316, 0.142)), (0.51, (0.641, 0.485, 0.267)),
                    (0.69, (0.746, 0.624, 0.411)), (0.88, (0.810, 0.718, 0.541))])
gx = xyz.outputs[0]
bow = M_('MULTIPLY', M_('MULTIPLY', gx, gx), 0.0035)                          # seams bow toward the tip at the sides
along = M_('DIVIDE', M_('ADD', M_('SUBTRACT', xyz.outputs[1], bow), M_('ADD', 40.0, M_('MULTIPLY', M_('SUBTRACT', cloud(0.06, 1.0), 0.5), 5.0))), 115.0)
cuts = [0.16, 0.33, 0.47, 0.60, 0.72, 0.83]
steps, lines = [(0.0, 0.3)], [(0.0, 0.0)]
for c in cuts:
    steps += [(c - 0.010, 0.3), (c + 0.008, 1.0)]; lines += [(c - 0.016, 0.0), (c, 1.0), (c + 0.018, 0.0)]
plate, seam = ramp(along, steps + [(1.0, 0.3)]), ramp(along, lines + [(1.0, 0.0)])
shell = mix(shell, (0.300, 0.150, 0.060), M_('MULTIPLY', M_('MULTIPLY', seam, ramp(middle, [(0.35, 0.5), (0.62, 1.0)])), 0.62))
shell = mix(shell, (0.52, 0.215, 0.110), M_('MULTIPLY', ramp(broad, [(0.42, 0.0), (0.62, 1.0)]), 0.38))
spots = ramp(cloud(0.33, 2.0), [(0.60, 0.0), (0.68, 1.0)])
shell = mix(shell, (0.36, 0.085, 0.040), M_('MULTIPLY', spots, 0.35))
edge = M_('MULTIPLY', rim, ramp(middle, [(0.25, 0.70), (0.60, 1.0)]))
shell = mix(shell, (0.330, 0.140, 0.045), M_('MULTIPLY', edge, 1.0, True))

out = new("ShaderNodeOutputMaterial"); bs = new("ShaderNodeBsdfPrincipled"); T.links.new(bs.outputs[0], out.inputs[0])
bs.inputs["Metallic"].default_value = 0
put(bs.inputs["Base Color"], mix(shell, eggs, egg))
dull = M_('ADD', 0.36, M_('MULTIPLY', middle, 0.26))
put(bs.inputs["Roughness"], mix(dull, M_('ADD', 0.17, M_('MULTIPLY', own.outputs[1], 0.14)), egg))
plates = M_('MULTIPLY', plate, 1.3)
relief = M_('ADD', plates, M_('ADD', M_('MULTIPLY', fine, 0.35), M_('MULTIPLY', pores, 0.15)))
bump = new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.75; bump.inputs["Distance"].default_value = 0.0005
put(bump.inputs["Height"], mix(relief, M_('MULTIPLY', ball, 1.7), egg)); put(bs.inputs["Normal"], bump.outputs[0])
bpy.context.view_layer.objects.active = obj; obj.select_set(True)
