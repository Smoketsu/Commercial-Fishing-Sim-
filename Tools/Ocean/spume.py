"""Bake a 4 x 4 spray opacity flipbook. Run from repo root with numpy, scipy and Pillow."""
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter
from PIL import Image

# Each fan starts as an uneven sheet with common roots. Sample a ballistic
# expansion about the centre of mass. The runtime supplies gravity and wind.
rng = np.random.default_rng(94)
roots = 33
n = 6500
index = rng.integers(roots, size=n)
angle = rng.uniform(-.99, .99, roots)[index] + rng.normal(0, .048, n)
speed = rng.uniform(.32, .88, roots)[index] * rng.uniform(.24, 1.04, n)
velocity = np.stack([np.sin(angle), np.cos(angle), rng.normal(0, .21, n)], axis=1)
velocity *= speed[:, None]
velocity[:, 1] -= .31
origin = rng.normal(0, [.069, .038, .04], (n, 3))
origin[:, 0] += velocity[:, 0] * .25
out = np.zeros((1024,1024), np.uint8)
for i in range(16):
    t = i/15
    p = origin + velocity * (.60 + .54*t)
    p[:, 0] += t*.12*np.sin(14*p[:, 1]+8*p[:, 2])
    p[:, 1] += t*.065*np.sin(17*p[:, 0]+9*p[:, 2])
    a = (p[:, :2]*np.array([129,-164]) + [128,144]).astype(int).clip(0,255)
    density = np.zeros((256,256))
    np.add.at(density, (a[:, 1],a[:, 0]), 1)
    fog = gaussian_filter(density, 4)
    beads = gaussian_filter(density, .40)
    y,x = np.mgrid[:256,:256]
    edge = np.clip((1-((x-128)/120)**2-((y-128)/120)**2)*4,0,1)
    alpha = (1-np.exp(-(1.13*beads+.013*fog)))*edge
    row,col = divmod(i,4)
    out[256*row:256*(row+1),256*col:256*(col+1)] = (255*alpha).astype(np.uint8)
Image.fromarray(out).save(Path("Assets/Minnow/Runtime/Resources/MinnowSpume.png"))
