"""Draws the warning signs, stencils, pipe labels and paper notes of a boat's rooms, as flat cards.

    python signs.py draw Name rooms.py out      needs Pillow and numpy: writes the four pictures and cards.json
    python signs.py place Name rooms.py out fbx   needs bpy: lays every card on the finished rooms and writes Name.fbx

Name: model name, e.g. HeronSigns. rooms.py: list of signs, see heron_signs.py. out: folder of the result.
fbx: folder with the finished room models, one folder each, as the game has them.
Lettering is always a picture, never a shape. A card is a grid of small squares pressed on the surface 2 mm in front of it,
so labels also bend round pipes. The colour picture's alpha is the shape of the sign: HeronSigns is drawn see-through.
"""
import json, math, os, random, runpy, sys

PX = 900          # picture points per metre of sign, unless a sign has its own "px"
SHEET = 2048      # side of the picture sheet
GAP = 10          # clear points between two signs on the sheet
FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../Assets/Minnow/Runtime/Resources/")
RED, ORANGE, YELLOW, BLUE, GREEN = (168, 28, 26), (214, 104, 22), (226, 178, 28), (22, 62, 122), (18, 104, 66)
# How build.py writes the rooms' own files, so that both have the same axes.
EXPORT = dict(object_types={"MESH"}, axis_forward="-Z", axis_up="Y", bake_space_transform=True,
              apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE", use_tspace=True)
INK, WHITE = (26, 27, 28), (232, 230, 220)


def size(s):
    """Picture points per metre of the sign s."""
    return s.get("px", PX)


def draw(name, signs, out):
    """Draws every sign once, packs them on one sheet and saves colour, normal and mask pictures."""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    import numpy as np

    def font(px, hand=False):
        """The game's own lettering. px: height. hand: handwriting instead of sign lettering."""
        return ImageFont.truetype(FONTS + ("Kalam-Bold.ttf" if hand else "BarlowCondensed-SemiBold.ttf"), max(6, int(px)))

    def line(d, text, box, colour, hand=False, left=False, group=()):
        """Writes one line as large as fits in box (x0, y0, x1, y1), centred, or from the left. group: lines that get the same size."""
        x0, y0, x1, y1 = box
        px = (y1 - y0) * (1.0 if hand else 1.18)
        while px > 6 and max(d.textlength(t, font=font(px, hand)) for t in (text, *group)) > x1 - x0:
            px *= .96
        d.text((x0 if left else (x0 + x1) / 2, (y0 + y1) / 2), text, font=font(px, hand), fill=colour, anchor="lm" if left else "mm")

    def cloud(w, h, size, rng):
        """Soft noise, 0 to 1. size: width of its patches in points."""
        small = rng.random((max(2, int(h / size) + 2), max(2, int(w / size) + 2))) * 255
        im = Image.fromarray(small.astype("uint8")).resize((w, h), Image.BICUBIC)
        return np.asarray(im, float) / 255

    def picture(s, rng):
        """One sign as an RGBA picture, with its wear. s: its entry in rooms.py. Returns picture and shine (0 to 1)."""
        PX = size(s)
        w, h = int(s["w"] * PX), int(s["h"] * PX)
        k = 2                                                 # drawn at twice the size, then made smaller
        im = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        W, H, m = w * k, h * k, int(min(w, h) * k * .05)      # size and margin
        kind, lines, shine = s["kind"], s["text"], .5
        if kind == "sign":                                    # coloured heading over black letters on white
            d.rounded_rectangle((0, 0, W - 1, H - 1), m * 1.6, fill=WHITE)
            d.rounded_rectangle((m * .6, m * .6, W - m * .6, H - m * .6), m * 1.2, outline=INK, width=max(2, m // 5))
            top = int(H * s.get("head", .34))
            tone = s["tone"]
            d.rounded_rectangle((m * 1.2, m * 1.2, W - m * 1.2, top), m, fill=tone)
            pen = INK if tone in (YELLOW, ORANGE) else WHITE
            word, x = lines[0], m * 2.5
            if tone in (RED, ORANGE, YELLOW):                 # the triangle with an exclamation mark
                b = (top - m * 1.2) * .74
                cy, cx = (top + m * 1.2) / 2, m * 3 + b * .58
                d.polygon([(cx, cy - b * .52), (cx - b * .58, cy + b * .48), (cx + b * .58, cy + b * .48)], fill=pen)
                d.text((cx, cy + b * .14), "!", font=font(b * .78), fill=tone, anchor="mm")
                x = cx + b * .66
            line(d, word, (x, m * 1.7, W - m * 2.4, top - m * .5), pen)
            rest = lines[1:]
            step = (H - top - m * 1.6) / len(rest)
            for i, t in enumerate(rest):
                line(d, t, (m * 2, top + m * .4 + i * step + step * .07, W - m * 2, top + m * .4 + (i + 1) * step - step * .07), INK, group=rest)
        elif kind == "plate":                                 # one colour with white letters, first line larger
            d.rounded_rectangle((0, 0, W - 1, H - 1), m * 1.6, fill=s["tone"])
            d.rounded_rectangle((m * .7, m * .7, W - m * .7, H - m * .7), m * 1.1, outline=WHITE, width=max(2, m // 4))
            big = s.get("head", .5) if len(lines) > 1 else 1
            y = m * 1.4
            for i, t in enumerate(lines):
                tall = (H - m * 2.8) * (big if i == 0 else (1 - big) / (len(lines) - 1))
                line(d, t, (m * 2.4, y + tall * .08, W - m * 2.4, y + tall * .92), WHITE, left=s.get("left", False) and i > 0, group=lines[1:] if i else ())
                y += tall
        elif kind == "label":                                 # small engraved strip, one line, no screws
            d.rounded_rectangle((0, 0, W - 1, H - 1), m * 1.2, fill=s["tone"])
            line(d, lines[0], (W * .07, H * .14, W * .93, H * .86), WHITE)
        elif kind == "dial":                                  # round panel meter: text = [unit, small line], scale = (first, last, step, small steps)
            first, last, step, small = s["scale"]
            c, a = W / 2, W / 2                               # middle and radius
            d.ellipse((0, 0, W - 1, H - 1), fill=(238, 236, 226))

            def spot(v, far):
                """The point at the value v, far: share of the radius. The scale runs clockwise over 240 degrees, open at the bottom."""
                t = math.radians(210 - 240 * (v - first) / (last - first))
                return c + math.cos(t) * a * far, c - math.sin(t) * a * far

            for lo, hi, tone in s.get("bands", ()):           # coloured ranges along the scale
                d.line([spot(lo + (hi - lo) * i / 60, .80) for i in range(61)], fill=tone, width=int(a * .07), joint="curve")
            d.line([spot(first + (last - first) * i / 120, .84) for i in range(121)], fill=INK, width=max(2, int(a * .014)))
            n = round((last - first) / step * small)
            for i in range(n + 1):
                v, big = first + i * step / small, i % small == 0
                d.line((*spot(v, .84), *spot(v, .70 if big else .77)), fill=INK, width=max(2, int(a * (.030 if big else .014))))
                if big:
                    d.text(spot(v, .54), f"{v:g}", font=font(a * .23), fill=INK, anchor="mm")
            d.text((c, c + a * .36), lines[0], font=font(a * .30), fill=INK, anchor="mm")
            d.text((c, c + a * .64), lines[1], font=font(a * .15), fill=INK, anchor="mm")
            q, z = spot(s["value"], .78), spot(s["value"], -.20)
            u = ((q[1] - z[1]) / a * .035, -(q[0] - z[0]) / a * .035)      # half the needle's width at its thick end
            d.polygon([(z[0] + u[0] * a, z[1] + u[1] * a), (z[0] - u[0] * a, z[1] - u[1] * a), q], fill=(20, 20, 22))
            d.ellipse((c - a * .11, c - a * .11, c + a * .11, c + a * .11), fill=(34, 34, 36))
            d.ellipse((c - a * .035, c - a * .035, c + a * .035, c + a * .035), fill=(120, 118, 110))
            shine = .8
        elif kind == "letters":                               # painted by hand, without bridges
            line(d, lines[0], (W * .01, H * .02, W * .99, H * .98), s["tone"] + (255,))
            shine = .4
        elif kind == "stencil":                               # sprayed letters: bridges through the closed ones, soft edge
            step = H / len(lines)
            for i, t in enumerate(lines):
                px = step * 1.12
                while px > 6 and max(sum(d.textlength(c, font=font(px)) + px * .05 for c in q) for q in ([t] if "head" in s else lines)) > W * .96:
                    px *= .97
                wide = sum(d.textlength(c, font=font(px)) + px * .05 for c in t)
                x = (W - wide) / 2
                for c in t:
                    a = d.textlength(c, font=font(px))
                    d.text((x, (i + .5) * step), c, font=font(px), fill=s["tone"] + (255,), anchor="lm")
                    if c in "ABDOPQR046890&":
                        d.rectangle((x + a / 2 - px * .028, i * step, x + a / 2 + px * .028, (i + 1) * step), fill=(0, 0, 0, 0))
                    x += a + px * .05
            shine = .3
        elif kind == "mark":                                  # stripes and arrows on a deck: text = ["line"], ["dash"], ["arrow"] or ["hazard"]
            if lines[0] == "arrow":                           # points down the card, its arms run up to the corners
                arm = s["arm"] * PX * k                       # thickness of an arm along the card
                d.polygon([(0, 0), (W / 2, H - arm), (W, 0), (W, arm), (W / 2, H), (0, arm)], fill=s["tone"] + (255,))
            elif lines[0] == "hazard":                        # leaning stripes, as wide as the gaps between them
                n = s["stripes"]                              # how many
                step = (W + H) / n                            # from one stripe to the next; each leans H sideways, which is 45 degrees
                for i in range(n):
                    x = i * step - H + step / 4
                    d.polygon([(x, 0), (x + step / 2, 0), (x + step / 2 + H, H), (x + H, H)], fill=s["tone"] + (255,))
            else:
                d.rectangle((0, 0, W, H), fill=s["tone"] + (255,))
            shine = .3
        elif kind == "pipe":                                  # pipe label: colour band, name and arrow
            d.rectangle((0, 0, W, H), fill=s["tone"])
            a = H * .36
            line(d, lines[0], (H * .15, H * .06, W - H * 1.08, H * .94), WHITE)
            x, y = W - H * .3, H / 2
            d.polygon([(x, y), (x - a, y - a), (x - a, y - a * .4), (x - a * 2, y - a * .4), (x - a * 2, y + a * .4), (x - a, y + a * .4), (x - a, y + a)], fill=WHITE)
        elif kind == "paper":                                 # a taped sheet in a plastic sleeve, handwriting on ruled lines
            d.rectangle((0, 0, W, H), fill=(216, 211, 192))
            step = H * .86 / len(lines)
            for i, t in enumerate(lines):
                y = H * .08 + i * step
                if i:
                    d.line((W * .06, y + step * .92, W * .94, y + step * .92), fill=(150, 165, 180), width=k)
                line(d, t, (W * .08, y, W * .93, y + step * .95), (28, 40, 92) if i else INK, True, True, lines[1:] if i else ())
            for x in (W * .5,):
                d.rectangle((x - W * .13, 0, x + W * .13, H * .055), fill=(186, 176, 140))
            shine = .45
        elif kind == "chalk":                                 # grease pencil straight on the wall
            step = H / len(lines)
            for i, t in enumerate(lines):
                if t.startswith("#"):                         # "#7": a tally of seven strokes
                    x, n = W * .06 + W * .30, int(t[1:].split()[0])
                    line(d, t.split(" ", 1)[1], (W * .02, i * step, W * .30, (i + 1) * step), s["tone"] + (255,), True, True, [q.split(" ", 1)[1] for q in lines])
                    for q in range(n):
                        if q % 5 == 4:
                            d.line((x - step * .95, (i + .72) * step, x + step * .02, (i + .3) * step), fill=s["tone"] + (255,), width=int(step * .055))
                            x += step * .28
                        else:
                            lean = rng.normal(0, step * .03)
                            d.line((x + lean, (i + .22) * step, x - lean, (i + .8) * step), fill=s["tone"] + (255,), width=int(step * .055))
                            x += step * .22
                else:
                    line(d, t, (W * .02, i * step, W * .97, (i + 1) * step), s["tone"] + (255,), True, True)
            shine = .25
        im = im.resize((w, h), Image.LANCZOS)
        a = np.asarray(im, float)
        rgb, alpha = a[..., :3].copy(), a[..., 3] / 255
        big, mid, fine = cloud(w, h, 90, rng), cloud(w, h, 16, rng), cloud(w, h, 2.2, rng)
        old = s.get("wear", .5)
        rgb[alpha < .1] = WHITE if kind in ("sign", "dial") else s["tone"]                          # no dark rim round the corners
        if kind in ("letters", "stencil", "chalk"):                   # thin and patchy paint
            rgb[:] = s["tone"]
            rgb *= (.9 + .25 * mid)[..., None]
            keep = np.clip(1.25 - old * (.5 * big + .55 * mid + .5 * fine), .12, 1)
            alpha = np.asarray(Image.fromarray((alpha * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(.8)), float) / 255 * keep * .93
        elif kind == "mark":                                  # boots wear it down to the plate, most in patches
            rgb[:] = s["tone"]
            rgb *= (.82 + .3 * mid)[..., None]
            alpha *= np.clip(3.2 - 4.4 * old * (.55 * big + .3 * mid + .45 * fine), .08, .95)
        else:
            grey = rgb.mean(-1, keepdims=True)                # sun and salt fade it, dirt gathers low and at the rim
            rgb += (grey * .5 + 95 - rgb) * (.05 + .17 * old * big)[..., None]
            yy, xx = np.mgrid[0:h, 0:w]
            rim = np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy)) / PX      # metres to the rim
            dirt = np.clip(.42 * old * (mid * .7 + big * .6 - .25) + .35 * old * np.exp(-rim / .006) * (.4 + mid) + .12 * old * (yy / h) ** 3, 0, .75)
            rgb += (np.array([92, 78, 58.]) - rgb) * dirt[..., None]
            if kind == "dial":                                # the ring's shadow on the face
                far = np.hypot(xx - w / 2, yy - h / 2) / (w / 2)
                rgb *= (1 - .45 * np.clip((far - .86) / .14, 0, 1) ** 1.5)[..., None]
            for _ in range(0 if kind == "dial" else int(26 * old * s["w"] * s["h"] / .1)):                              # small scratches down to the plastic or metal
                x, y, t, n = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(0, math.pi), rng.uniform(5, 45)
                for q in np.arange(0, n, .5):
                    i, j = int(y + math.sin(t) * q), int(x + math.cos(t) * q)
                    if 0 <= i < h and 0 <= j < w:
                        rgb[i, j] += (np.array([176, 172, 158.]) - rgb[i, j]) * .5
            if kind in ("sign", "plate"):                     # four screws, each with a short rust run
                e = .014 * PX
                for x, y in ((e, e), (w - e, e), (e, h - e), (w - e, h - e)):
                    r = np.hypot(xx - x, yy - y)
                    run = np.exp(-((xx - x - 1.5 * np.sin(yy / 9)) / 2.6) ** 2) * (yy > y) * np.exp(-np.clip(yy - y, 0, None) / rng.uniform(8, 34))
                    rgb += (np.array([112, 58, 26.]) - rgb) * np.clip(run * 1.1 * old + .6 * np.exp(-((r - .0045 * PX) / 1.4) ** 2), 0, .85)[..., None]
                    rgb = np.where((r < .0042 * PX)[..., None], np.array([150, 148, 138.]) * (1.1 - .35 * (yy - y + 4) / 8)[..., None], rgb)
            bite = (fine * .5 + mid * .8) > 1.0 - .05 * old                                    # nibbled rim
            if kind not in ("dial", "label"):
                alpha = np.where((rim < .0035) & bite, 0, alpha)
        return np.dstack([np.clip(rgb, 0, 255), np.clip(alpha, 0, 1) * 255]).astype("uint8"), shine

    sheet = np.zeros((SHEET, SHEET, 4), "uint8")
    sheet[..., :3] = 120
    mask = np.zeros((SHEET, SHEET, 4), "uint8")
    mask[..., 1] = 255                                        # metal, shade, detail, shine
    rng = np.random.default_rng(7)
    order = sorted(range(len(signs)), key=lambda i: -max(1, int(signs[i]["h"] * size(signs[i]))))
    x = y = GAP
    high = 0
    cards = [None] * len(signs)
    for i in order:                                           # rows, tallest signs first
        # Marks have their own chance, so that adding one leaves the wear of every sign as it was.
        im, shine = picture(signs[i], np.random.default_rng(i) if signs[i]["kind"] == "mark" else rng)
        h, w = im.shape[:2]
        if x + w + GAP > SHEET:
            x, y, high = GAP, y + high + GAP, 0
        assert y + h + GAP <= SHEET, "sheet is full"
        g = GAP // 2                                          # colour also under the clear rim, so distant copies do not turn grey
        block = np.pad(im, ((g, g), (g, g), (0, 0)), "edge")
        block[:g, :, 3] = block[-g:, :, 3] = 0
        block[:, :g, 3] = block[:, -g:, 3] = 0
        sheet[y - g:y + h + g, x - g:x + w + g] = block
        mask[y - g:y + h + g, x - g:x + w + g, 3] = int(shine * 255)
        cards[i] = [x / SHEET, y / SHEET, (x + w) / SHEET, (y + h) / SHEET]
        x, high = x + w + GAP, max(high, h)
    print("sheet used down to", y + high, "of", SHEET)
    os.makedirs(out, exist_ok=True)
    Image.fromarray(sheet).save(f"{out}/{name}-Colour.png")
    Image.fromarray(mask).save(f"{out}/{name}-Mask.png")
    Image.new("RGB", (64, 64), (128, 128, 255)).save(f"{out}/{name}-Normal.png")
    json.dump(cards, open(f"{out}/cards.json", "w"))


def place(name, signs, out, models, rooms):
    """Presses every card on the rooms and exports the mesh. rooms: names of the finished models. models: their folder."""
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    cards = json.load(open(f"{out}/cards.json"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    spots, faces = [], []                                     # every wall, pipe and board of the rooms
    for n in rooms:
        bpy.ops.import_scene.fbx(filepath=f"{models}/{n}/{n}.fbx")
        for o in bpy.context.selected_objects:
            if o.type == "MESH":
                b = len(spots)
                spots += [o.matrix_world @ v.co for v in o.data.vertices]
                faces += [tuple(b + i for i in p.vertices) for p in o.data.polygons]
    tree = BVHTree.FromPolygons(spots, faces)
    points, quads, uvs = [], [], []
    for s, (u0, v0, u1, v1) in zip(signs, cards):
        eye, way = Vector(s["at"]), Vector(s["way"]).normalized()          # a clear spot in front of the sign, and the direction to look
        # On a floor the sign is read by someone who looks at the bow.
        right = Vector((-1, 0, 0)) if way.z < -.9 else way.cross(Vector((0, 0, 1))).normalized()
        up = right.cross(way)
        t = math.radians(s.get("turn", 0))                                 # clockwise, seen from the room
        right, up = right * math.cos(t) - up * math.sin(t), right * math.sin(t) + up * math.cos(t)
        bend = s["kind"] == "pipe"
        nx, ny = s.get("grid", (1, 10) if bend else (1, 1))
        bend = nx * ny > 1
        base, depth = len(points), []
        for j in range(ny + 1):
            for i in range(nx + 1):
                x, y = (i / nx - .5) * s["w"], (.5 - j / ny) * s["h"]
                p = eye + right * x + up * y
                if s.get("loose"):                                          # its surface is in no finished model, so "at" is the exact place
                    points.append(p)
                    continue
                hit = tree.ray_cast(p, way, 9)
                assert hit[0], (s["text"], "meets nothing")
                depth.append(hit[3])
                if bend:                                                    # a weld or a ridge between two points must not cut the letters
                    near = [tree.ray_cast(p + right * k * s["w"] / nx / 6, way, 9)[3] or 9 for k in range(-6, 7)]
                    hit = (hit[0] + way * (min(near) - hit[3]), *hit[1:])
                points.append(hit[0] + (hit[1] if hit[1].dot(way) < 0 else -hit[1]) * s.get("lift", .002))
        # Looks at nine more spots, so that a bolt or a frame under the card is noticed.
        more = [] if s.get("loose") else [tree.ray_cast(eye + right * a * s["w"] + up * b * s["h"], way, 4)[3] or 9 for a in (-.45, -.25, 0, .25, .45) for b in (-.45, 0, .45)]
        if s["kind"] == "dial":                                             # round face inside a ring: only the middle counts, the clear corners lie behind the ring
            deep = tree.ray_cast(eye, way, 9)[3]
            for q in range(4):
                points[base + q] = eye + way * (deep - s.get("lift", .002)) + (points[base + q] - eye) - way * (points[base + q] - eye).dot(way)
        elif not bend and not s.get("loose"):
            near, far = min(depth + more), max(depth + more)
            print(f"{s['text'][0]:26s} depth {near:.3f} to {far:.3f}", "" if far - near < .004 else "  <-- NOT FLAT")
            if far - near >= .0005:                                         # flat card in front of the highest spot
                for q, dep in enumerate(depth):
                    points[base + q] += way * (near - dep)
        for j in range(ny):
            for i in range(nx):
                a = base + j * (nx + 1) + i
                quads.append((a + nx + 1, a + nx + 2, a + 1, a))
                e = [(u0 + (u1 - u0) * (i + c) / nx, 1 - v0 - (v1 - v0) * (j + r) / ny) for c, r in ((0, 1), (1, 1), (1, 0), (0, 0))]
                uvs += e
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], quads)
    layer = mesh.uv_layers.new(name="UVMap")
    for i, uv in enumerate(uvs):
        layer.data[i].uv = uv
    mesh.materials.append(bpy.data.materials.new(name))
    o = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(o)
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.export_scene.fbx(filepath=f"{out}/{name}.fbx", use_selection=True, **EXPORT)
    json.dump({"triangles": 2 * len(quads), "signs": len(signs)}, open(f"{out}/stats.json", "w"))
    print(name, 2 * len(quads), "triangles,", len(signs), "signs")


if __name__ == "__main__":
    step, name, rooms, out = sys.argv[1:5]
    names = {k: v for k, v in globals().items() if k.isupper()}
    r = runpy.run_path(rooms, init_globals=names)
    SHEET = r.get("SHEET", SHEET)                             # a short list may ask for a smaller sheet
    os.makedirs(out, exist_ok=True)
    if step == "draw":
        draw(name, r["SIGNS"], out)
    else:
        place(name, r["SIGNS"], out, sys.argv[5], r["ROOMS"])
