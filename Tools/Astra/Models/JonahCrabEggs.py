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
TIP, REAR = CY - 46, CY + 41              # flap's tip (toward the mouth) and its hinge, along y
CUTS = [0.0, 0.15, 0.33, 0.50, 0.65, 0.78, 0.89, 1.0]     # joints between its seven plates, from tip to hinge
WIDTH = [(0, 0), (.02, 5.5), (.06, 11), (.10, 15.5), (.15, 20), (.24, 28.5), (.33, 33.5), (.42, 36.2), (.50, 37.3), (.58, 37.6), (.65, 37), (.78, 34), (.89, 29), (1, 24)]
def half(t):                             # half the flap's width at t (0 tip, 1 hinge)
    for (a, p), (b, q) in zip(WIDTH, WIDTH[1:]):
        if t <= b:
            return p + (q - p) * (t - a) / (b - a)
    return WIDTH[-1][1]
def sheet(u, t):                         # height of the flap at u (-1..1 across) and t: hollow toward the body, ridge along the middle
    z = 6.0 + 9.5 * abs(u) ** 3 * min(1, half(t) / 30) + 13 * max(0, 1 - t / 0.30) ** 2
    z += 1.5 * math.exp(-((abs(u) - 0.36) / 0.12) ** 2) - 1.0 * math.exp(-(u / 0.24) ** 2)
    return z + 46 * max(0, (t - 0.72) / 0.28) ** 1.5        # rises along the body to the hinge under the shell's rear edge
OUTLINE = []                              # angle and distance from the flap's middle of points round its edge
for k in range(400):
    q = k / 400
    for side in (-1, 1):
        OUTLINE.append((math.atan2(TIP + q * (REAR - TIP) - CY, side * half(q)) % tau, math.hypot(TIP + q * (REAR - TIP) - CY, half(q))))
for k in range(60):
    x = -half(1) + 2 * half(1) * k / 59
    OUTLINE.append((math.atan2(REAR - CY, x) % tau, math.hypot(REAR - CY, x)))
OUTLINE.sort()
def flap_edge(a):
    a %= tau
    l = min(OUTLINE, key=lambda o: abs((o[0] - a + math.pi) % tau - math.pi))[1]
    return l * cos(a), CY + l * sin(a)
def flap_z(x, y, r, a):
    t = min(max((y - TIP) / (REAR - TIP), 0.02), 1)
    return sheet(min(max(x / max(half(t), 1), -1), 1), t)

# --- egg mass -----------------------------------------------------------------
N = 72
def egg_ring(share, z, sink=False):
    ring = []
    for i in range(N):
        a = tau * i / N
        ex, ey = flap_edge(a)
        rear = max(0.0, sin(a)) * (1 - hinge(a))
        grow = 16.5 + 5.0 * rear + 5.0 * noise.noise(Vector((cos(a) * 1.9, sin(a) * 1.9, 3.1))) + 5.0 * noise.noise(Vector((cos(a) * 3.6, sin(a) * 3.6, 8.4)))
        l = math.hypot(ex, ey - CY)                              # the flap's edge
        keep = min(1, 45 / l)                                   # the clutch rounds off the flap's rear corners
        s = share * (keep + grow / l) * (1 - 0.34 * hinge(a))
        x, y = ex * s, CY + (ey - CY) * s
        d = wob(x, y, z, 0.11)
        x *= 1 + 0.07 * d; y = CY + (y - CY) * (1 + 0.07 * d)
        zz = belly(x, y) + 3.5 if sink else min(z + 5.5 * wob(x, y, 0, 0.10) + 3.5 * wob(x, y, z, 0.21), belly(x, y) + 2)
        inside = math.hypot(x, y - CY) / l                      # stay on the inner side of the flap, up to its rim
        w = min(max((1.20 - inside) / 0.12, 0), 1)
        zz += w * max(0, flap_z(x, y, min(inside, 1), a) + 4.2 - zz)
        ring.append(vert((x, y, zz), (1, 0, 0)))
    return ring
rings = [egg_ring(s, z) for s, z in ((0.70, 13.0), (0.86, 16.5), (0.95, 19.5), (0.995, 23.0), (1.0, 27.5), (0.955, 32.5))]
rings.append(egg_ring(0.90, 0, True))
fan(vert((0, CY, 12), (1, 0, 0)), rings[0], True)
for a, b in zip(rings, rings[1:]):
    bridge(a, b)

# --- flap: seven overlapping plates, one thin curved shell -----------------------
COLS = 19
grid = []                                 # rows of the outer face, from tip to hinge
for n, (a, b) in enumerate(zip(CUTS, CUTS[1:])):
    for s in ((0.13, 0.42, 0.72, 1.0) if n == 0 else (0.0, 0.10, 0.55, 1.0)):
        q = a + (b - a) * s
        slip = (0 if n == 0 else 0.25 * (s == 0)) + 2.1 * max(0, s - 0.10) / 0.90     # each plate starts outside its neighbour and dives under the next
        row = []
        for c in range(COLS):
            u = sin((c / (COLS - 1) - 0.5) * math.pi)
            w = half(q) * (1 + 0.035 * sin(math.pi * min(1, s * 1.05))) + (0.7 if s in (0.0, 0.10) and n else 0)
            y = TIP + q * (REAR - TIP) + 3.6 * (1 - u * u) * min(1, q * 4) - 1.8       # the joints bow away from the tip in the middle
            row.append(vert((u * w, y, sheet(u, q) + slip * (1 - 0.5 * abs(u) ** 6)), (0, abs(u) ** 5, 1.0 if s == 1.0 and n < 6 else 0.0)))
        grid.append(row)
for a, b in zip(grid, grid[1:]):
    for c in range(COLS - 1):
        faces.append((a[c], a[c + 1], b[c + 1], b[c]))
point = vert((0, TIP - 0.6, sheet(0, 0)), (0, 0.8, 0))
fan(point, grid[0], True); faces.pop()        # rounded tip
border = [r[0] for r in grid] + grid[-1][1:-1] + [r[-1] for r in reversed(grid)] + [point]                        # turned-in edge that gives the shell its thickness
inner = [vert(((v := Vector(verts[i])).x * 0.955, CY + (v.y - CY) * 0.965, v.z + 2.6), (0, 1, 0)) for i in border]
for i in range(len(border) - 1):
    faces.append((border[i], border[i + 1], inner[i + 1], inner[i]))
faces.append((border[-1], border[0], inner[0], inner[-1]))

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
seam = ramp(tip, [(0.0, 0.0), (0.45, 0.10), (1.0, 1.0)])
shell = mix(shell, (0.300, 0.150, 0.060), M_('MULTIPLY', M_('MULTIPLY', seam, ramp(middle, [(0.35, 0.5), (0.62, 1.0)])), 0.85))
shell = mix(shell, (0.52, 0.190, 0.090), M_('MULTIPLY', ramp(broad, [(0.40, 0.0), (0.62, 1.0)]), 0.55))
spots = ramp(cloud(0.33, 2.0), [(0.60, 0.0), (0.68, 1.0)])
shell = mix(shell, (0.36, 0.085, 0.040), M_('MULTIPLY', spots, 0.35))
edge = M_('MULTIPLY', rim, ramp(middle, [(0.25, 0.70), (0.60, 1.0)]))
shell = mix(shell, (0.330, 0.140, 0.045), M_('MULTIPLY', edge, 1.0, True))

out = new("ShaderNodeOutputMaterial"); bs = new("ShaderNodeBsdfPrincipled"); T.links.new(bs.outputs[0], out.inputs[0])
bs.inputs["Metallic"].default_value = 0
put(bs.inputs["Base Color"], mix(shell, eggs, egg))
dull = M_('ADD', 0.36, M_('MULTIPLY', middle, 0.26))
put(bs.inputs["Roughness"], mix(dull, M_('ADD', 0.17, M_('MULTIPLY', own.outputs[1], 0.14)), egg))
relief = M_('ADD', M_('MULTIPLY', middle, 0.8), M_('ADD', M_('MULTIPLY', fine, 0.35), M_('MULTIPLY', pores, 0.15)))
bump = new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.75; bump.inputs["Distance"].default_value = 0.0005
put(bump.inputs["Height"], mix(relief, M_('MULTIPLY', ball, 1.7), egg)); put(bs.inputs["Normal"], bump.outputs[0])
bpy.context.view_layer.objects.active = obj; obj.select_set(True)
