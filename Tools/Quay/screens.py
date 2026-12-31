#!/usr/bin/env python3
"""Draw the pictures on the screens, papers and red button of the Northbound's bridge into Tools/Quay/screens.

    python Tools/Quay/screens.py [folder-with-camera-stills]

folder-with-camera-stills: cam1.png to cam7.png, renders of the ship from her own deck cameras. Without it, cameras.png stays as it is.
models.py lays the pictures flat on BridgeGlow, BridgeConsole, BridgeOutfit and RaveButton. Every number shown is made up, and none stands for a state of the game.
"""
import math
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

from dials import GAUGES, turn

HERE = Path(__file__).resolve().parent                       # this folder
FONTS = HERE.parents[1] / "Assets/Minnow/Runtime/Resources"  # the game's own lettering
INK, DIM, AMBER, GREEN, RED, NIGHT = "#dff3ee", "#7fa3a6", "#ffb84a", "#4fdc86", "#ff5a48", "#07131a"        # colours on every screen


def font(high, name="BarlowCondensed-SemiBold"):
    """Lettering high pixels tall. name: file in the game's Resources."""
    return ImageFont.truetype(str(FONTS / (name + ".ttf")), high)


def sheet(wide, high, back=NIGHT):
    """New picture and its pen. wide, high: pixels. back: background colour."""
    image = Image.new("RGB", (wide, high), back)
    return image, ImageDraw.Draw(image)


def bar(pen, wide, title, right):
    """Title line across the top. wide: of the picture. title, right: text at its two ends."""
    pen.rectangle((0, 0, wide, 30), fill="#12303a")
    pen.text((12, 3), title, INK, font(22))
    pen.text((wide - 12, 3), right, AMBER, font(22), anchor="ra")


def cameras(folder):
    """Six deck cameras on one screen. folder: the stills."""
    image, pen = sheet(1024, 576, "#030608")
    # Still, name on the screen, then left, top, width and height of its tile.
    for still, name, x, y, w, h in (("cam1", "RAIL", 0, 0, 680, 382), ("cam2", "POT STACK", 684, 0, 340, 189), ("cam3", "FORWARD LOOKING AFT", 684, 193, 340, 189),
                                    ("cam7", "BOW", 0, 386, 339, 190), ("cam4", "STERN", 343, 386, 337, 190), ("cam6", "SORTING ROOM", 684, 386, 340, 190)):
        shot = Image.open(folder / (still + ".png")).convert("RGB")
        if still == "cam6":
            shot = ImageEnhance.Brightness(shot).enhance(2.2)
        cut = min(shot.width / w, shot.height / h)            # crop to the tile's shape
        left, top = (shot.width - w * cut) / 2, (shot.height - h * cut) / 2
        image.paste(ImageEnhance.Color(shot.crop((int(left), int(top), int(left + w * cut), int(top + h * cut))).resize((w, h))).enhance(.75), (x, y))
        pen.text((x + 8, y + 4), name, INK, font(20), stroke_width=2, stroke_fill="black")
        pen.text((x + w - 8, y + h - 24), "05:42", INK, font(18), anchor="ra", stroke_width=2, stroke_fill="black")
    image.save(HERE / "screens/cameras.png")


def sounder(rng):
    """Echo sounder: strong colours over a soft bottom, newest on the right. rng: random numbers."""
    w, h = 768, 432
    image = Image.new("RGB", (w, h))
    scale = ((0, (4, 14, 44)), (.2, (16, 60, 130)), (.4, (30, 150, 160)), (.6, (90, 200, 70)), (.8, (250, 210, 50)), (1, (200, 36, 24)))        # echo strength to colour
    schools = [(rng.uniform(0, w), rng.uniform(110, 225), rng.uniform(16, 60), rng.uniform(6, 22)) for _ in range(9)]        # middle, depth, half length, half height
    dots = image.load()
    for x in range(w):
        floor = 262 + 22 * math.sin(x * .008) + 9 * math.sin(x * .031 + 1) + rng.uniform(-2, 2)       # row of the bottom
        for y in range(30, h):
            level = .05 + rng.random() ** 9 * .5                                                       # empty water
            level += max(0, 1 - (y - 30) / 26) * (.55 + .4 * rng.random())                             # the ship's own noise at the surface
            for sx, sy, a, b in schools:
                d = ((x - sx) / a) ** 2 + ((y - sy) / b) ** 2
                if d < 1:
                    level += (1 - d) * (.3 + .6 * rng.random())
            if y > floor:
                level = max(0, 1 - (y - floor) / 60) * (.86 + .14 * rng.random()) + .05
            level = min(1, level)
            a, b = next((p, q) for p, q in zip(scale, scale[1:]) if level <= q[0])
            t = (level - a[0]) / (b[0] - a[0])
            dots[x, y] = tuple(int(p + (q - p) * t) for p, q in zip(a[1], b[1]))
    pen = ImageDraw.Draw(image)
    bar(pen, w, "SOUNDER   38 kHz", "GAIN 7   AUTO")
    for i in range(1, 6):
        pen.line((w - 14, 30 + 67 * i, w, 30 + 67 * i), INK, 2)
        pen.text((w - 20, 18 + 67 * i), str(20 * i), INK, font(22), anchor="ra", stroke_width=2, stroke_fill="black")
    pen.text((16, 40), "68.0", INK, font(76), stroke_width=4, stroke_fill="black")
    pen.text((140, 80), "m", INK, font(34), stroke_width=3, stroke_fill="black")
    pen.text((16, h - 34), "WATER 3.1 C", AMBER, font(24), stroke_width=2, stroke_fill="black")
    image.save(HERE / "screens/sounder.png")


def moored():
    """What the chart screen shows until the live chart comes on."""
    w, h = 768, 488
    image, pen = sheet(w, h, "#0d3a52")
    for i in range(1, 12):
        pen.line((i * 64, 30, i * 64, h), "#17506b")
    for i in range(1, 7):
        pen.line((0, 30 + i * 60, w, 30 + i * 60), "#17506b")
    rng = random.Random(5)
    for k, code in enumerate(("#15506e", "#1d6684", "#2b7f98")):
        edge = [(430 + 46 * k + 70 * math.sin(y * .012 + 1) + 16 * math.sin(y * .05 + k), y) for y in range(30, h + 6, 6)]
        pen.polygon(edge + [(w, h), (w, 30)], fill=code)
    coast = [(580 + 62 * math.sin(y * .012 + .8) + 13 * math.sin(y * .06), y) for y in range(30, h + 6, 6)]
    pen.polygon(coast + [(w, h), (w, 30)], fill="#8d7a52", outline="#2a2413")
    for _ in range(46):
        x, y = rng.randrange(20, 470), rng.randrange(50, h - 30)
        pen.text((x, y), str(rng.randrange(14, 96)), "#8fc3d1", font(17))
    ship = (505, 236)
    pen.polygon([(ship[0], ship[1] - 16), (ship[0] + 8, ship[1] + 12), (ship[0] - 8, ship[1] + 12)], outline=AMBER, fill="#3a2a08")
    bar(pen, w, "CHART   /   NORTH UP", "STANDBY")
    pen.text((24, h - 44), "MOORED.  LIVE CHART STARTS UNDER WAY", INK, font(26), stroke_width=2, stroke_fill="#07202c")
    image.save(HERE / "screens/moored.png")


def engine():
    """Main engine and hydraulics page."""
    w, h = 768, 480
    image, pen = sheet(w, h)
    bar(pen, w, "MAIN ENGINE", "ALL NORMAL")
    for i, (name, share, value, unit) in enumerate((("BATTERY", .7, "27.8", "V"), ("OIL", .62, "58", "psi"), ("COOLANT", .55, "74", "C"), ("EXHAUST", .1, "61", "C"), ("GEAR OIL", .58, "290", "psi"), ("FUEL", .8, "24", "gph max"))):
        x, y = 20 + 250 * (i % 3), 48 + 146 * (i // 3)
        pen.rectangle((x, y, x + 228, y + 130), outline="#1f4a55", width=2)
        pen.text((x + 12, y + 6), name, DIM, font(24))
        pen.text((x + 12, y + 30), value, INK, font(56))
        pen.text((x + 216, y + 56), unit, DIM, font(24), anchor="ra")
        pen.rectangle((x + 12, y + 102, x + 216, y + 116), fill="#12303a")
        pen.rectangle((x + 12, y + 102, x + 12 + 204 * share, y + 116), fill=GREEN)
        pen.rectangle((x + 190, y + 102, x + 216, y + 116), fill="#6a2018")
    pen.text((20, 346), "HYDRAULICS", DIM, font(24))
    for i, name in enumerate(("CRANE", "BLOCK", "LAUNCHER", "ANCHOR", "CIRC 1", "CIRC 2")):
        x = 20 + 122 * i
        on = i > 3
        pen.rounded_rectangle((x, 380, x + 112, 456), 8, fill="#173f33" if on else "#1a2a30", outline=GREEN if on else "#35525a", width=2)
        pen.text((x + 56, 386), name, INK, font(24), anchor="ma")
        pen.text((x + 56, 416), "ON" if on else "READY", GREEN if on else DIM, font(26), anchor="ma")
    image.save(HERE / "screens/engine.png")


def tally(rng):
    """The mate's crab count on the bridge computer. rng: random numbers."""
    w, h = 768, 480
    image, pen = sheet(w, h, "#f2f3ee")
    pen.rectangle((0, 0, w, 34), fill="#2b6a55")
    pen.text((12, 5), "string counts.xls", "#ffffff", font(22))
    heads = ("STRING", "POTS", "SOAK h", "DEPTH m", "KEEPERS", "PER POT")
    for i, name in enumerate(heads):
        pen.rectangle((i * 128, 34, i * 128 + 128, 66), fill="#d5dcd4", outline="#a9b3aa")
        pen.text((i * 128 + 64, 37), name, "#22302b", font(23), anchor="ma")
    total = 0                                                # crab kept from all strings
    for row in range(12):
        pots, per = rng.choice((8, 10, 12)), rng.randrange(4, 31)
        total += pots * per
        for i, value in enumerate((f"A{row + 1}", pots, rng.randrange(18, 49), rng.randrange(74, 132), pots * per, per)):
            fill = "#cfeccb" if i == 5 and per > 20 else "#f6d3c8" if i == 5 and per < 8 else "#ffffff"
            pen.rectangle((i * 128, 66 + row * 31, i * 128 + 128, 97 + row * 31), fill=fill, outline="#c9cfc8")
            pen.text((i * 128 + 64, 69 + row * 31), str(value), "#1c2622", font(23), anchor="ma")
    pen.rectangle((0, 440, w, h), fill="#dfe5dd")
    pen.text((12, 446), f"TOTAL  {total}", "#1c2622", font(26))
    image.save(HERE / "screens/tally.png")


def weather():
    """Wind, sea and barometer page for the small screen on the dash."""
    w, h = 640, 416
    image, pen = sheet(w, h)
    bar(pen, w, "COASTAL FORECAST", "TODAY")
    c, r = (170, 226), 148                                   # middle and radius of the wind dial
    pen.ellipse((c[0] - r, c[1] - r, c[0] + r, c[1] + r), outline=DIM, width=3)
    for i in range(36):
        t, long_ = i * math.tau / 36, 20 if i % 3 == 0 else 10
        pen.line((c[0] + r * math.sin(t), c[1] - r * math.cos(t), c[0] + (r - long_) * math.sin(t), c[1] - (r - long_) * math.cos(t)), INK, 2)
    pen.polygon([(c[0] - 22, c[1] + 50), (c[0], c[1] - 64), (c[0] + 22, c[1] + 50)], outline=DIM)
    t = math.radians(312)
    pen.line((c[0] + 40 * math.sin(t), c[1] - 40 * math.cos(t), c[0] + (r - 14) * math.sin(t), c[1] - (r - 14) * math.cos(t)), AMBER, 9)
    for i, (name, value) in enumerate((("WIND", "NW 18 kn"), ("GUST", "26 kn"), ("BAROMETER", "998 falling"), ("AIR", "-4 C"))):
        pen.text((354, 44 + 90 * i), name, DIM, font(24))
        pen.text((354, 68 + 90 * i), value, INK, font(44))
    image.save(HERE / "screens/weather.png")


def small():
    """Displays of the autopilot, the radios and the alarm panel, one above the other in one picture, 512 x 640.

    Rows from the top: autopilot 0-160, first radio 160-280, second radio 280-400, alarm windows 400-640.
    """
    image, pen = sheet(512, 640, "#0b0f10")
    pen.rectangle((0, 0, 512, 159), fill="#8fb39a")
    pen.text((18, 6), "STANDBY", "#10201a", font(34))
    pen.text((256, 30), "042", "#10201a", font(118), anchor="ma")
    pen.text((350, 40), "o", "#10201a", font(40))
    pen.text((496, 6), "RUDDER 0", "#10201a", font(34), anchor="ra")
    for y, channel, name in ((160, "16", "DISTRESS / CALLING"), (280, "08", "SHIP TO SHIP")):
        pen.rectangle((0, y, 512, y + 119), fill="#e58b2c")
        pen.text((20, y - 8), channel, "#241203", font(108))
        pen.text((150, y + 14), name, "#241203", font(38))
        pen.text((150, y + 62), "25W   INTL   SCAN", "#241203", font(36))
    names = ("BILGE FWD", "BILGE AFT", "OIL PRESS", "COOLANT HOT", "HYD LEVEL", "HOLD PUMP", "STEER GEAR", "DECK LIGHTS")
    for i, name in enumerate(names):
        x, y = 4 + 127 * (i % 4), 406 + 117 * (i // 4)
        lit = i in (5, 7)                                    # windows that are lit now: two normal notices
        pen.rounded_rectangle((x, y, x + 121, y + 110), 6, fill="#e9b64a" if lit else "#43210f" if i < 4 else "#3b3417")
        first, second = name.split()
        pen.text((x + 60, y + 14), first, "#1b1206" if lit else "#c9a988", font(36), anchor="ma")
        pen.text((x + 60, y + 54), second, "#1b1206" if lit else "#c9a988", font(36), anchor="ma")
    image.save(HERE / "screens/small.png")


def papers(rng):
    """Four papers side by side, 256 x 340 each: logbook page, tide table, bag of notes, crew photo. rng: random numbers."""
    image, pen = sheet(1024, 340, "#efe8d2")
    hand = lambda size: font(size, "Kalam-Bold")             # handwriting
    pen.text((16, 8), "Log", "#27364f", hand(30))
    for i, line in enumerate(("0510 left string 3", "NW 18, sea 2 m", "ice on the rail,", "crew knocked it off", "0542 on A7, 12 pots", "coffee is OUT", "fuel 6200 gal")):
        pen.line((12, 84 + 34 * i, 244, 84 + 34 * i), "#9db4c4", 1)
        pen.text((16, 52 + 34 * i), line, "#27364f", hand(22))
    pen.rectangle((256, 0, 511, 340), fill="#e4ecec")
    pen.rectangle((256, 0, 511, 40), fill="#1f5a72")
    pen.text((384, 4), "TIDES   DECEMBER", "#ffffff", font(26), anchor="ma")
    for i in range(12):
        pen.text((268, 46 + 24 * i), f"{13 + i}   {rng.randrange(0, 12):02}:{rng.randrange(60):02}  {rng.uniform(.2, 3.9):.1f}   {rng.randrange(12, 24)}:{rng.randrange(60):02}  {rng.uniform(.2, 3.9):.1f}", "#22323a", font(21))
    pen.rectangle((512, 0, 767, 340), fill="#f3dc62")
    for i, line in enumerate(("CALL", "HARBOR", "MASTER", "re: berth 2", "before 6!")):
        pen.text((640, 14 + 60 * i), line, "#2b2a20", hand(46 if i < 3 else 38), anchor="ma")
    pen.rectangle((768, 0, 1023, 340), fill="#f4f1e8")       # a snapshot of the boat, white border
    pen.rectangle((782, 14, 1009, 280), fill="#8fb4c4")
    pen.rectangle((782, 176, 1009, 280), fill="#2c5a6b")
    pen.polygon([(806, 200), (980, 200), (962, 232), (826, 232)], fill="#8c2f22")
    pen.rectangle((836, 158, 884, 200), fill="#e6e2d4")
    pen.line((930, 200, 930, 120), "#d79a2b", 5)
    pen.line((930, 122, 966, 140), "#d79a2b", 5)
    pen.text((896, 288), "Day one", "#33384a", hand(30), anchor="ma")
    image.filter(ImageFilter.SMOOTH).save(HERE / "screens/papers.png")


def gauges():
    """Faces of the round gauges, three to a row, 512 pixels each: matt black, faded white marks, thin green and red arcs."""
    big = 1024                                               # drawn at twice the size, then made smaller
    image = Image.new("RGB", (1536, 1024))
    white, faint = "#d8d3c2", "#a5a294"
    for i, (name, (word, unit, low, high, step, small_, _, green, red)) in enumerate(GAUGES.items()):
        face, pen = sheet(big, big, "#101314")
        middle = big / 2

        def spot(value, r):                                  # pixel at a value, r: share of the radius
            a = math.radians(turn(name, value))
            return middle + r * middle * math.sin(a), middle - r * middle * math.cos(a)
        for ends, colour in ((green, "#3f8a5a"), (red, "#b03a2a")):
            if ends:
                pen.arc((big * .055, big * .055, big * .945, big * .945), turn(name, ends[0]) - 90, turn(name, ends[1]) - 90, colour, 22)
        steps = round((high - low) / step)
        for k in range(steps * small_ + 1):
            value, main = low + k * step / small_, k % small_ == 0
            pen.line((*spot(value, .83), *spot(value, .67 if main else .75)), white if main else faint, 11 if main else 6)
            if main:
                label = ("E", "1/2", "F")[k // small_] if name == "fuel" else f"{value:g}"
                pen.text(spot(value, .52), label, white, font(104 if len(label) < 3 else 90), anchor="mm")
        pen.text((middle, big * .765), word, white, font(76), anchor="mm")
        pen.text((middle, big * .84), unit, faint, font(62), anchor="mm")
        small_face = face.resize((512, 512), Image.LANCZOS)
        dust = Image.new("L", (512, 512), 0)                 # dust that gathers along the rim, more at the bottom
        ImageDraw.Draw(dust).ellipse((0, 0, 511, 511), outline=70, width=26)
        ImageDraw.Draw(dust).arc((6, 6, 505, 505), 25, 155, 110, 30)
        small_face.paste("#6d6350", (0, 0), dust.filter(ImageFilter.GaussianBlur(13)))
        image.paste(small_face, (i % 3 * 512, i // 3 * 512))
    image.save(HERE / "screens/gauges.png")


def rave():
    """Faceplate of the button that should not be pressed, 760 x 800: hazard stripes round the edge, the words above and below the button."""
    image, pen = sheet(760, 800, "#17191a")
    for x in range(-800, 760, 80):                           # slanted stripes, covered in the middle by the yellow field
        pen.polygon(((x, 800), (x + 40, 800), (x + 840, 0), (x + 800, 0)), fill="#f0b52a")
    pen.rounded_rectangle((44, 44, 716, 756), 18, fill="#f0b52a", outline="#17191a", width=8)
    pen.text((380, 134), "DO NOT", "#17191a", font(184), anchor="mm", stroke_width=3)
    pen.text((380, 662), "PRESS", "#17191a", font(184), anchor="mm", stroke_width=3)
    image.save(HERE / "screens/rave.png")


if __name__ == "__main__":
    (HERE / "screens").mkdir(exist_ok=True)
    if len(sys.argv) > 1:
        cameras(Path(sys.argv[1]))
    sounder(random.Random(3))
    moored()
    engine()
    tally(random.Random(11))
    weather()
    small()
    papers(random.Random(7))
    gauges()
    rave()
