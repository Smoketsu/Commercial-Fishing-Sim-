"""Fill texels the bake missed with their nearest good neighbour. python fill.py FOLDER"""
import sys
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, binary_dilation
for s in ("Head", "Body"):
    load = lambda k: np.array(Image.open(f"{sys.argv[1]}/{s}-{k}.png"))
    c, n, m = load("Colour")[..., :3], load("Normal")[..., :3], load("Mask")
    bad = binary_dilation((c.max(-1) < 14) | (n[..., 2] < 128), iterations=2)   # never painted, or a bump facing inwards
    y, x = distance_transform_edt(bad, return_distances=False, return_indices=True)
    for k, v in (("Colour", c), ("Normal", n), ("Mask", m)): Image.fromarray(v[y, x]).save(f"{sys.argv[1]}/{s}-{k}.png", optimize=False)
    print(s, round(bad.mean(), 3))
