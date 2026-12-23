"""Draws Bell Bank's decals: flat pictures that Unity projects onto the pier, the shed and the lighthouse.
Run from the repo root: python3 Tools/BellDecals/draw.py [sheet.png]. Writes Assets/Minnow/Art/BellDecals/*.png with their .meta.
Pass a file name to also get one picture of all of them on gray. Needs Pillow, numpy and the Carlito Bold font (SIL Open Font License).
BellBuilder.Decals places them, with the sizes in metres given beside each one here."""
import sys, uuid
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUT = Path("Assets/Minnow/Art/BellDecals")                    # where the pictures go
META = Path("Assets/Minnow/Art/Astra/QuayScale/QuayScale-Colour.png.meta")  # import settings to start from
FONT = "/usr/share/fonts/truetype/crosextra/Carlito-Bold.ttf"
SHEET = []                                                    # finished pictures, for the overview


def noise(w, h, cells, seed, aspect=1.0, soft=1.6):
    """Soft random blotches from 0 to 1 that tile. w, h: pixels. cells: blotches across. aspect: above 1 stretches them downward.
    soft: higher leaves out more of the fine detail."""
    rng = np.random.default_rng(seed)
    fx, fy = np.meshgrid(np.fft.fftfreq(w) * w, np.fft.fftfreq(h) * w * aspect)  # waves across the picture
    r = np.hypot(fx, fy)                                      # wave number, any direction
    keep = np.where(r < 1, 0, np.minimum(1, (cells / np.maximum(r, 1)) ** soft))  # fine detail fades out
    field = np.fft.ifft2(np.fft.fft2(rng.normal(size=(h, w))) * keep).real
    rank = field.argsort(axis=None).argsort().reshape(h, w)   # even spread, so a threshold is a share of the area
    return rank / (w * h - 1)


def step(a, b, x):
    """Smooth 0 to 1 as x goes from a to b."""
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def save(name, rgb, alpha, tile=False):
    """name: file name. rgb: height x width x 3, 0 to 255. alpha: cover, 0 to 1. tile: repeats instead of ending at its edge."""
    h, w = alpha.shape
    if not tile:                                              # a clear rim, or the edge smears over the rest of the wall
        alpha = alpha.copy()
        alpha[[0, 1, -2, -1], :] = 0
        alpha[:, [0, 1, -2, -1]] = 0
    rgba = np.dstack([np.broadcast_to(rgb, (h, w, 3)), alpha * 255]).clip(0, 255).astype(np.uint8)
    picture = Image.fromarray(rgba, "RGBA")
    OUT.mkdir(parents=True, exist_ok=True)
    picture.save(OUT / f"{name}.png", optimize=True)
    text = META.read_text()
    guid = uuid.uuid5(uuid.NAMESPACE_URL, f"minnow/bell-decals/{name}").hex  # stays the same on every run
    for old, new in (("guid: " + text.split("guid: ")[1][:32], "guid: " + guid), ("alphaUsage: 0", "alphaUsage: 1"),
                     ("alphaIsTransparency: 0", "alphaIsTransparency: 1"), ("aniso: 1", "aniso: 8"),
                     *(() if tile else (("wrapU: 0", "wrapU: 1"), ("wrapV: 0", "wrapV: 1")))):
        assert old in text, old
        text = text.replace(old, new)
    (OUT / f"{name}.png.meta").write_text(text)
    SHEET.append((name, picture))


def sign():
    """Worn white lettering and a herring. 4.3 x 1.31 m, drawn at 2048 x 624 and stored at 2048 x 512."""
    w, h = 2048, 624
    art = Image.new("L", (w, h), 0)                           # white paint, 255 where it covers
    pen = ImageDraw.Draw(art)
    # The herring: body outline from two curves, forked tail, fins.
    t = np.linspace(0, 1, 60)
    x0, x1, cy = 150, 640, 312                                # nose, tail root, middle line
    half = 100 * np.sin(np.pi * t ** .72) ** .8 * (1 - .15 * t) + 11 * t  # half height of the body
    xs = x0 + (x1 - x0) * t
    pen.polygon([*zip(xs, cy - half * .92), *zip(xs[::-1], (cy + half)[::-1])], fill=255)
    pen.polygon([(625, cy), (770, cy - 112), (728, cy), (770, cy + 112)], fill=255)
    pen.polygon([(370, cy - 84), (435, cy - 142), (468, cy - 78)], fill=255)
    pen.polygon([(430, cy + 86), (478, cy + 134), (508, cy + 72)], fill=255)
    pen.arc((195, cy - 86, 285, cy + 86), -72, 72, fill=0, width=9)      # gill
    pen.ellipse((196, cy - 36, 222, cy - 10), fill=0)                    # eye
    pen.line([(300, cy - 10), (610, cy - 4)], fill=0, width=5)           # side line
    for text, size, y in (("BELL BANK", 236, 215), ("HERRING CO.", 176, 415)):
        pen.text((1390, y), text, font=ImageFont.truetype(FONT, size), fill=255, anchor="mm")
    pen.rounded_rectangle((34, 34, w - 34, h - 34), 26, outline=255, width=9)
    paint = np.asarray(art.resize((2048, 512), Image.LANCZOS)) / 255
    wear = noise(2048, 512, 60, 1) * .6 + noise(2048, 512, 9, 2) * .4    # chips, mostly in patches
    grime = noise(2048, 512, 14, 3, 5)[..., None]
    save("Sign", np.array([222, 220, 205]) - grime * [34, 40, 48], paint * step(.14, .22, wear) * .96)


def peel():
    """Paint flaked off boards, thickest near the ground. 12.8 x 2 m."""
    w, h = 2048, 512
    low = np.linspace(0, 1, h)[:, None]                       # 1 at the ground
    flake = noise(w, h, 150, 4, .55) * .55 + noise(w, h, 16, 5) * .45
    cover = step(.0, .035, flake - (.93 - .36 * low ** 2.2))
    ends = np.minimum(np.linspace(0, 1, w), np.linspace(1, 0, w))[None, :]
    bare = noise(w, h, 40, 6, .3)[..., None]                  # gray weathered wood, some of it still primed
    save("Peel", np.array([112, 98, 82]) + bare * [58, 54, 46], cover * step(0, .02, ends) * step(0, .12, low) * .9)


def run(name, seed, colour, length):
    """Streaks running down from a wet edge. name: file. seed: pattern. colour: 0 to 255. length: how far they reach, 0 to 1."""
    w, h = 256, 512
    x = np.linspace(-1, 1, w)[None, :]
    y = np.linspace(0, 1, h)[:, None]
    lines = noise(w, h, 22, seed, 14)                        # long thin lines
    reach = length * (.45 + .75 * noise(w, 1, 9, seed + 1))   # each line stops at its own height
    cover = step(.42, .95, lines) * (1 - step(reach * .35, reach, y)) * (1 - step(.45, .98, np.abs(x))) * step(0, .02, y)
    save(name, np.array(colour) + noise(w, h, 30, seed + 2)[..., None] * [30, 20, 12], cover * .85)


def crack():
    """A branching crack with a damp edge. .7 x 1.6 m."""
    w, h = 256, 512
    big = Image.new("L", (w * 2, h * 2), 0)
    pen = ImageDraw.Draw(big)
    rng = np.random.default_rng(12)

    def grow(x, y, lean, left, wide):
        """x, y: start. lean: sideways drift. left: steps to go. wide: line width, all in pixels."""
        while left > 0:
            nx, ny = x + lean + rng.normal(0, 13), y + rng.uniform(16, 34)
            pen.line([(x, y), (nx, ny)], fill=255, width=max(2, round(wide)))
            if left > 8 and rng.random() < .17:
                grow(nx, ny, lean + rng.choice([-19, 19]), left // 2, wide * .6)
            x, y, left, wide = nx, ny, left - 1, wide * .975
    grow(w * 1.0, 30, 0, 35, 7)
    line = np.asarray(big.resize((w, h), Image.LANCZOS)) / 255
    damp = np.asarray(big.filter(ImageFilter.GaussianBlur(17)).resize((w, h))) / 255
    cover = np.maximum(line * .92, np.minimum(1, damp * 2.2) * .34)
    save("Crack", np.where(line[..., None] > .3, [44, 41, 38], [112, 98, 80]), cover)


def slab():
    """Joints, hairline cracks and wear of one concrete slab, repeated over the yard. 5 x 5.7 m."""
    n = 1024
    u = np.abs((np.arange(n) + .5) / n - .5)                  # .5 at the slab's edge
    edge = .5 - np.maximum(u[None, :], u[:, None]) + (noise(n, n, 60, 20) - .5) * .003
    joint = 1 - step(.004, .0065, edge)                       # tar in the joint
    dirt = (1 - step(.0, .05, edge)) * noise(n, n, 40, 21)    # dirt gathers beside it
    blot = step(.55, .98, noise(n, n, 8, 22) * .6 + noise(n, n, 60, 23) * .4)
    split = np.abs(noise(n, n, 3, 24, 1, 2.6) - .5)          # follows one contour of soft noise
    hair = (1 - step(.002, .006, split)) * step(.45, .6, noise(n, n, 3, 26, 1, 3))
    cover = np.maximum.reduce([joint * .92, dirt * .5, blot * .3, hair * .7])
    save("Slab", np.where((np.maximum(joint, hair) > .4)[..., None], [36, 35, 33], [74, 70, 62]), cover, True)


def spill(name, seed, colour, strong):
    """A round spill with a ragged edge. name: file. seed: shape. colour: 0 to 255. strong: cover in its middle, 0 to 1."""
    n = 512
    x, y = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, n))
    r = np.hypot(x, y) + (noise(n, n, 3, seed, 1, 3.2) - .5) * .62 + (noise(n, n, 40, seed + 1) - .5) * .05
    drops = step(.975, .985, noise(n, n, 30, seed + 2, 1, 3)) * (1 - step(.75, .95, np.hypot(x, y)))
    cover = np.maximum((1 - step(.42, .6, r)) * (.72 + .28 * noise(n, n, 12, seed + 3)), drops * .7)
    save(name, np.array(colour), cover * (1 - step(.88, .98, np.hypot(x, y))) * strong)


def tracks():
    """Two dark lines from the cart's tires. 1.5 m wide, 12 m long, running along the picture's width."""
    w, h = 2048, 256
    y = np.linspace(-.75, .75, h)[:, None]                    # metres from the middle
    along = np.linspace(0, 1, w)[None, :]
    bend = .05 * np.sin(along * 7) * along
    tread = .75 + .25 * np.sin(along * 1100 + np.abs(y) * 60)
    cover = sum(1 - step(.055, .085, np.abs(y - s * .52 - bend)) for s in (-1, 1)) * tread
    cover = cover * step(.3, .8, noise(w, h, 40, 40) * .5 + noise(w, h, 5, 41) * .5) * step(0, .12, along) * (1 - step(.8, 1, along))
    save("Tracks", np.array([38, 36, 34]), cover * .7)


def paint(name, text, w, h, seed):
    """Worn yellow road paint. name: file. text: words, or None for a plain line. w, h: pixels. seed: wear."""
    art = Image.new("L", (w, h), 0 if text else 255)
    if text:
        ImageDraw.Draw(art).text((w / 2, h / 2), text, font=ImageFont.truetype(FONT, int(h * .72)), fill=255, anchor="mm")
    wear = noise(w, h, 90, seed) * .55 + noise(w, h, 7, seed + 1) * .45
    dirt = noise(w, h, 20, seed + 2)[..., None]
    save(name, np.array([196, 146, 42]) - dirt * [46, 40, 14], np.asarray(art) / 255 * step(.3, .42, wear) * .9)


sign()
peel()
run("Rust", 8, [104, 52, 26], .95)
crack()
slab()
spill("Oil", 30, [26, 25, 24], .8)
spill("Puddle", 35, [52, 52, 50], .75)
tracks()
paint("Line", None, 2048, 32, 50)
paint("KeepClear", "KEEP CLEAR", 1024, 256, 53)
if len(sys.argv) > 1:
    board = Image.new("RGB", (1400, 780), (128, 126, 120))   # overview on concrete gray
    x = y = tall = 0
    for name, picture in SHEET:
        small = picture.copy()
        small.thumbnail((690, 330))
        if name == "Sign":
            board.paste((38, 78, 112), (x, y, x + small.width, y + small.height))
        if name == "Peel":
            board.paste((120, 38, 30), (x, y, x + small.width, y + small.height))
        if x + small.width > 1400:
            x, y, tall = 0, y + tall + 10, 0
        board.paste(small, (x, y), small)
        x, tall = x + small.width + 10, max(tall, small.height)
    board.save(sys.argv[1])
