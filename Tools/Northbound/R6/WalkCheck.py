"""Check the walkable layout against the full R6 ship without Unity.

Run Unpack.py full first, then python WalkCheck.py. Needs Python 3.10+ and NumPy.
It fills a 5 cm grid with the ship's surfaces, finds every place a crew member fits,
and spreads out from the spawn point. It fails if the tour, a ladder end or a crew
post cannot be reached. It does not replace a walk in Unity: the ship is level and
the player is a simple cylinder.

F, S, U are forward, starboard and up in metres from the transom at main deck height.
"""
from collections import deque
import json, struct
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent          # folder holding this script and the GLB
WALK = json.loads((ROOT.parents[2] / 'Assets/Minnow/Resources/Northbound/Walk.json').read_text('utf8'))  # shared layout
BODY = WALK['body']                             # player size: radius, height, step (metres)
CELL = .05                                      # grid spacing in metres
LOW = np.array([-1., -6., -4.])                 # F, S, U of the grid's first corner
SIZE = (730, 240, 200)                          # number of cells along F, S, U
HEAD = 1.78                                     # clear height a standing player needs
REACH = 1.2                                     # how close a player must be to take a post; matches NorthboundWalk.Reach
fsu = lambda p: np.array([p[2], p[0], p[1]], float)   # layout [S, U, F] to grid order F, S, U


def ship():
    """Return triangles (n, 3 corners, F/S/U) and the mesh name of each triangle."""
    blob = (ROOT / 'Northbound-A2-R6.glb').read_bytes()
    size = struct.unpack_from('<I', blob, 12)[0]      # length of the GLB's JSON header
    doc = json.loads(blob[20:20 + size])

    def read(i):
        a = doc['accessors'][i]; v = doc['bufferViews'][a['bufferView']]   # accessor and its byte range
        kind = {5123: '<u2', 5125: '<u4', 5126: '<f4'}[a['componentType']]
        return np.frombuffer(blob, kind, count=a['count'] * (3 if a['type'] == 'VEC3' else 1),
                             offset=size + 28 + v.get('byteOffset', 0) + a.get('byteOffset', 0))
    tri, name = [], []
    for mesh in doc['meshes']:
        for part in mesh['primitives']:
            xyz = read(part['attributes']['POSITION']).reshape(-1, 3)[read(part['indices'])].reshape(-1, 3, 3)
            tri.append(xyz[:, :, [2, 0, 1]] * [-1., 1., 1.]); name += [mesh['name']] * len(xyz)
    return np.concatenate(tri), np.array(name)


def grid(tri):
    """Mark every cell touched by a triangle."""
    out = np.zeros(SIZE, bool)
    edge = np.linalg.norm(tri - np.roll(tri, 1, 1), axis=2).max(1)          # longest side of each triangle
    parts = np.maximum(1, np.ceil(edge / (CELL * .6))).astype(int)          # samples needed along that side
    for n in np.unique(parts):
        i, j = np.meshgrid(np.arange(n + 1), np.arange(n + 1), indexing='ij')
        ok = i + j <= n; u = i[ok] / n; v = j[ok] / n                       # sample weights inside a triangle
        group = tri[parts == n]; chunk = max(1, 2_000_000 // len(u))        # triangles handled at once
        for c in range(0, len(group), chunk):
            t = group[c:c + chunk]
            p = (t[:, None, 0] * (1 - u - v)[:, None] + t[:, None, 1] * u[:, None] + t[:, None, 2] * v[:, None]).reshape(-1, 3)
            k = np.floor((p - LOW) / CELL + 1e-6).astype(int)
            k = k[((k >= 0) & (k < SIZE)).all(1)]
            out[k[:, 0], k[:, 1], k[:, 2]] = True
    return out


def inside(tri, low, high):
    """True for triangles lying wholly inside a box given in layout order."""
    return ((tri >= fsu(low)) & (tri <= fsu(high))).all((1, 2))


def quad(a, b, c, d):
    return np.array([[a, b, c], [a, c, d]])


def layout():
    """Return body-blocking cells, cells that may be stood in, and the count of cut triangles."""
    tri, name = ship()
    keep = np.array([not n.startswith(tuple(WALK['ignore'])) for n in name])   # meshes with collision
    cut = np.zeros(len(tri), bool)                                             # triangles removed by the builder
    for box in WALK['cuts']:
        hit = inside(tri, box['min'], box['max']) & (name == box['mesh'])
        assert hit.any(), box['name'] + ' removes nothing'
        cut |= hit
    keep &= ~cut
    for mark in WALK['paint']:                                                 # raised markings the builder lays flat
        low, high, at = np.array(mark['min']), np.array(mark['max']), mark['at']
        across = 0 if high[0] - low[0] < high[1] - low[1] else 1               # layout axis through the slab: S or U
        axis = across + 1                                                      # the same axis in F, S, U order
        hit = inside(tri, low, high) & (name == mark['mesh'])                  # every triangle of these slabs
        side = tri[:, :, axis]                                                 # each corner's place through the slab
        outer = hit & (np.ptp(side, 1) <= .001) & (abs(side.min(1) - at) >= abs((low[across] + high[across]) / 2 - at))
        assert outer.any(), mark['name'] + ' finds nothing'
        keep &= ~hit | outer                                                   # sides and backs go
        tri[outer, :, axis] = at
    floors = []                                                                # ramps and added treads
    for ramp in WALK['ramps']:
        a, b = fsu(ramp['low']), fsu(ramp['high']); w = np.array([0, ramp['width'] / 2, 0])
        slope = np.degrees(np.arctan2(b[2] - a[2], abs(a[0] - b[0])))
        assert slope < BODY['slope'], ramp['name']
        floors.append(quad(a - w, a + w, b + w, b - w))
        # The ramp carries the player over the treads, so drop treads at or just under it.
        mid = tri.mean(1); t = (mid[:, 0] - a[0]) / (b[0] - a[0])              # 0 at the foot, 1 at the head
        rise = mid[:, 2] - (a[2] + t * (b[2] - a[2]))                          # height above the ramp
        keep &= ~((t > -.02) & (t < 1.02) & (abs(mid[:, 1] - a[1]) < ramp['width'] / 2 + .1) & (rise < .06) & (rise > -.4))
    for box in WALK['treads']:
        a, b = fsu(box['min']), fsu(box['max'])
        floors.append(quad(a * [1, 1, 0] + b * [0, 0, 1], np.array([b[0], a[1], b[2]]), b, np.array([a[0], b[1], b[2]])))
    hull = grid(tri[keep]); deck = grid(np.concatenate(floors))               # ship cells, added floor cells
    fat = np.zeros_like(hull); n = int(np.ceil(BODY['radius'] / CELL))        # hull widened by the player's radius
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            if i * i + j * j < (BODY['radius'] / CELL) ** 2 - 1e-6:           # accurate to one 5 cm cell
                fat |= np.roll(hull, (i, j), (0, 1))
    total = np.concatenate([np.zeros(SIZE[:2] + (1,), 'i4'), np.cumsum(fat, 2, dtype='i4')], 2)
    foot = int(round(BODY['step'] / CELL)) + 1; head = int(round(HEAD / CELL))  # first and last body cells
    last = SIZE[2] - head - 1
    clear = np.zeros_like(hull)
    clear[:, :, :last] = total[:, :, head:head + last] == total[:, :, foot:foot + last]
    floor = hull | deck
    floor[:, :, :-1] &= ~(hull | deck)[:, :, 1:]                               # keep only top surfaces
    return floor & clear, int(cut.sum())


def cell(stand, point):
    """Nearest standing cell to a layout point, allowing 25 cm in height."""
    i, j, k = np.floor((fsu(point) - LOW) / CELL + 1e-6).astype(int)
    for d in sorted(range(-5, 6), key=abs):
        if stand[i, j, k + d]:
            return i, j, k + d


def spread(stand, starts):
    """Flood outwards over standing cells no more than one step apart."""
    seen = np.zeros_like(stand); queue = deque(starts); up = int(round(BODY['step'] / CELL))
    for s in starts: seen[s] = True
    while queue:
        i, j, k = queue.popleft()
        for x, y in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
            for z in range(k - up, k + up + 1):
                if stand[x, y, z] and not seen[x, y, z]:
                    seen[x, y, z] = True; queue.append((x, y, z))
    return seen


def straight(seen, a, b):
    """Follow a straight leg. Return the first blocked point, or None."""
    a, b = fsu(a), fsu(b); n = int(np.linalg.norm((b - a)[:2]) / (CELL / 2)) + 1
    k = None                                                                   # current height cell
    for t in np.linspace(0, 1, n + 1):
        p = a + (b - a) * t; i, j = np.floor((p[:2] - LOW[:2]) / CELL + 1e-6).astype(int)
        heights = np.where(seen[i, j])[0]
        k0 = np.floor((a[2] - LOW[2]) / CELL) if k is None else k
        near = heights[abs(heights - k0) <= 6]
        if not len(near): return p.round(2)
        k = near.max()                                                         # a player steps up onto whatever is there
    end = LOW[2] + k * CELL
    return None if abs(end - b[2]) < .25 else np.append(b[:2], end).round(2)


def main():
    stand, cut = layout()
    ends = [p for ladder in WALK['ladders'] for p in (ladder['path'][:3], ladder['path'][-3:])]   # x, y, z triples
    bad = []                                                                  # problems found
    seen = spread(stand, [cell(stand, WALK['spawn'])])                        # everywhere the player can get to
    for _ in WALK['ladders']:                                                 # a ladder may lead to another
        for ladder in WALK['ladders']:
            a, b = (cell(stand, p) for p in (ladder['path'][:3], ladder['path'][-3:]))
            if a is None or b is None: bad.append(ladder['name'] + ' has no footing'); continue
            if seen[a] != seen[b]: seen |= spread(stand, [a, b])
    print(f'{cut} stairwell triangles cut, {seen.any(2).sum() * CELL ** 2:.0f} m2 of ship reachable on foot')
    for p in ends:
        c = cell(stand, p)
        if c is None or not seen[c]: bad.append(f'ladder end {p} is not reachable')
    up = np.arange(SIZE[2]) * CELL + LOW[2]                                   # height of each grid layer
    for post in WALK['posts']:
        i, j, k = np.where(seen & (abs(up - post['floor']) < .3))
        eye = fsu(post['eye'])                                                # where the player's eyes go
        gap = np.hypot(LOW[0] + (i + .5) * CELL - eye[0], LOW[1] + (j + .5) * CELL - eye[1]).min(initial=99)
        print(f"{post['name']:16s} nearest footing {gap:.2f} m")
        if gap > REACH - .2: bad.append(post['name'] + ' is out of reach')
    here = WALK['spawn']; length = 0                                          # tour position and distance
    for leg in WALK['tour']:
        if not leg.get('ladder'):
            stop = straight(seen, here, leg['at'])
            if stop is not None: bad.append(f"leg {here} to {leg['at']} stops at F, S, U {stop}")
        length += np.linalg.norm(np.subtract(leg['at'], here)); here = leg['at']
    print(f'Tour {length:.0f} m, {len(WALK["tour"])} legs')
    if bad: raise SystemExit('\n'.join(['FAIL'] + bad))
    print('PASS')


if __name__ == '__main__':
    main()
