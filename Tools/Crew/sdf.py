"""Small sculpting kit: blend rounded shapes in a grid, then turn the surface into a mesh."""
import numpy as np
from scipy.ndimage import zoom, map_coordinates
from skimage.measure import marching_cubes

A = lambda *v: np.array(v, np.float32)


def unit(v):
    v = np.asarray(v, np.float32)
    return v / max(np.linalg.norm(v), 1e-9)


# Each shape is (distance function of x y z, low corner, high corner).
def cone(a, b, ra, rb=None):
    """Rounded cone from a to b. ra, rb: end radii."""
    a, b, rb = A(*a), A(*b), ra if rb is None else rb
    ab = b - a
    L = max(float(ab @ ab), 1e-10)
    def f(x, y, z):
        h = np.clip(((x - a[0]) * ab[0] + (y - a[1]) * ab[1] + (z - a[2]) * ab[2]) / L, 0, 1)
        return np.sqrt((x - a[0] - h * ab[0]) ** 2 + (y - a[1] - h * ab[1]) ** 2 + (z - a[2] - h * ab[2]) ** 2) - (ra + (rb - ra) * h)
    r = max(ra, rb)
    return f, np.minimum(a, b) - r, np.maximum(a, b) + r


def ball(c, r, axes=None):
    """Ellipsoid. r: radius or three radii. axes: rows are its own x, y, z directions."""
    c, r = A(*c), np.broadcast_to(np.float32(r), 3)
    m = np.eye(3, dtype=np.float32) if axes is None else np.asarray(axes, np.float32)
    def f(x, y, z):
        p = [(x - c[0]) * m[i, 0] + (y - c[1]) * m[i, 1] + (z - c[2]) * m[i, 2] for i in range(3)]
        k0 = np.sqrt(sum((p[i] / r[i]) ** 2 for i in range(3)))
        k1 = np.sqrt(sum((p[i] / r[i] ** 2) ** 2 for i in range(3)))
        return k0 * (k0 - 1) / np.maximum(k1, 1e-6)
    R = r.max() if axes is not None else r
    return f, c - R, c + R


def box(c, half, r, axes=None):
    """Box with rounded edges. half: half sizes including the rounding r."""
    c, h = A(*c), A(*half) - r
    m = np.eye(3, dtype=np.float32) if axes is None else np.asarray(axes, np.float32)
    def f(x, y, z):
        q = [np.abs((x - c[0]) * m[i, 0] + (y - c[1]) * m[i, 1] + (z - c[2]) * m[i, 2]) - h[i] for i in range(3)]
        return np.sqrt(sum(np.maximum(v, 0) ** 2 for v in q)) + np.minimum(np.maximum(np.maximum(q[0], q[1]), q[2]), 0) - r
    R = np.linalg.norm(A(*half))
    return f, c - R, c + R


def ring(c, axis, R, r, squash=1.0):
    """Torus. axis: direction through the hole."""
    c, n = A(*c), unit(axis)
    def f(x, y, z):
        X, Y, Z = x - c[0], y - c[1], z - c[2]
        h = X * n[0] + Y * n[1] + Z * n[2]
        q = np.sqrt(np.maximum(X * X + Y * Y + Z * Z - h * h, 0)) - R
        return np.sqrt(q * q + (h / squash) ** 2) - r
    return f, c - R - r * max(1, squash), c + R + r * max(1, squash)


def warp(shape, move, extra, origin=0):
    """Bend a shape. move: x, y, z -> where to look it up. extra: added to the bounds. origin: where the shape's own zero sits."""
    f, lo, hi = shape
    return (lambda x, y, z: f(*move(x, y, z))), lo - extra + origin, hi + extra + origin


def frame(f, n):
    """Rows across, forward, normal."""
    f = unit(f); n = unit(np.asarray(n) - f * np.dot(f, n))
    return np.stack([np.cross(f, n), f, n])


class Lump:
    """A solid being sculpted. lo, hi: its box. h: grid step in metres."""
    def __init__(s, lo, hi, h, pad=.07):
        s.lo, s.h, s.pad = A(*lo), h, pad
        s.n = np.ceil((A(*hi) - s.lo) / h).astype(int) + 1
        s.ax = [(s.lo[i] + h * np.arange(s.n[i], dtype=np.float32)).reshape([-1 if j == i else 1 for j in range(3)]) for i in range(3)]
        s.d = np.full(s.n, 1, np.float32)

    def part(s, shape, pad=None):
        f, lo, hi = shape
        p = s.pad if pad is None else pad
        a = np.clip(np.floor((lo - p - s.lo) / s.h).astype(int), 0, s.n)
        b = np.clip(np.ceil((hi + p - s.lo) / s.h).astype(int) + 1, 0, s.n)
        cut = tuple(slice(a[i], b[i]) for i in range(3))
        if (b <= a).any():
            return None, None
        return cut, f(s.ax[0][cut[0]], s.ax[1][:, cut[1]], s.ax[2][:, :, cut[2]]).astype(np.float32)

    def add(s, shape, k=.01):
        cut, d = s.part(shape)
        if cut is None: return s
        e = s.d[cut]
        h = np.maximum(k - np.abs(e - d), 0) / max(k, 1e-6)
        s.d[cut] = np.minimum(e, d) - h * h * k * .25
        return s

    def cut(s, shape, k=.006):
        c, d = s.part(shape, .03)
        if c is None: return s
        e, d = s.d[c], -d
        h = np.maximum(k - np.abs(e - d), 0) / max(k, 1e-6)
        s.d[c] = np.maximum(e, d) + h * h * k * .25
        return s

    def keep(s, f, k=.008):
        """Keep only where f(x, y, z) < 0."""
        d = f(*s.ax)
        h = np.maximum(k - np.abs(s.d - d), 0) / k
        s.d = np.maximum(s.d, d) + h * h * k * .25
        return s

    def copy(s, grow=0.0):
        t = object.__new__(Lump); t.__dict__.update(s.__dict__); t.d = s.d - grow
        return t

    def dent(s, amp, size, seed=0, stretch=(1, 1, 1)):
        """Uneven surface. amp: metres. size: bump width in metres."""
        g = np.random.default_rng(seed)
        ext = s.n * s.h
        m = np.maximum(np.ceil(ext / (size * A(*stretch))).astype(int) + 3, 4)
        lat = g.uniform(-1, 1, m).astype(np.float32)
        z = zoom(lat, (s.n + 0.0) / m, order=3)
        s.d += amp * z[:s.n[0], :s.n[1], :s.n[2]]
        return s

    def mesh(s):
        v, f, _, _ = marching_cubes(s.d, 0)
        return v * s.h + s.lo, f
