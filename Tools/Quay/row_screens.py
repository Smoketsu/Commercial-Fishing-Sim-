#!/usr/bin/env python3
"""Draw the pictures of Lantern Row into Tools/Quay/screens: the roulette cloth, the slot machine's front, the drinks board and the table of wins.

    python Tools/Quay/row_screens.py

row.py lays them on RowRoulette, RowSlot, RowBarCounter and RowCasinoRoom. Prices and odds are those of Assets/Minnow/Core/LanternRow.cs. Change both together.
"""
import math

from screens import HERE, font, sheet

RED, BLACK, GREEN, CLOTH, GOLD, CREAM = "#a5281f", "#17181a", "#1f7a4c", "#1d5a41", "#d9a944", "#f1e6c8"        # colours of the casino
REDS = {1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36}        # red pockets, as LanternRow.reds
WHEEL = [0, 32, 15, 19, 4, 21, 2, 25, 17, 34, 6, 27, 13, 36, 11, 30, 8, 23, 10, 5, 24, 16, 33, 1, 20, 14, 31, 9, 22, 18, 29, 7, 28, 12, 35, 3, 26]        # order of a wheel with one zero


def colour(n):
    """Colour of pocket n."""
    return GREEN if n == 0 else RED if n in REDS else BLACK


def cloth():
    """The betting cloth, 1024 wide. Its long side runs along the table."""
    image, pen = sheet(1024, 640, CLOTH)
    pen.rounded_rectangle((14, 14, 1010, 626), 26, outline=GOLD, width=5)
    cell, left, top = 70, 124, 60                            # size of a number's box and where the first one lies, pixels
    pen.rounded_rectangle((left - 74, top, left - 4, top + 3 * cell), 24, fill=GREEN, outline=CREAM, width=4)
    pen.text((left - 39, top + 1.5 * cell), "0", CREAM, font(54), anchor="mm")
    for n in range(1, 37):
        x, y = left + (n - 1) // 3 * cell, top + (2 - (n - 1) % 3) * cell
        pen.rectangle((x, y, x + cell, y + cell), fill=colour(n), outline=CREAM, width=3)
        pen.text((x + cell / 2, y + cell / 2), str(n), CREAM, font(40), anchor="mm")
    for i, (text, fill) in enumerate((("RED  PAYS 2", RED), ("BLACK  PAYS 2", BLACK))):
        x = left + i * 6 * cell
        pen.rectangle((x, top + 3 * cell + 14, x + 6 * cell, top + 3 * cell + 120), fill=fill, outline=CREAM, width=4)
        pen.text((x + 3 * cell, top + 3 * cell + 67), text, CREAM, font(58), anchor="mm")
    pen.text((512, 480), "THE LUCKY LOBSTER", GOLD, font(84), anchor="mm")
    pen.text((512, 562), "GREEN ZERO PAYS 36", CREAM, font(44), anchor="mm")
    image.save(HERE / "screens/row-cloth.png")


def wheel():
    """The numbered ring of the wheel, seen from above."""
    image, pen = sheet(768, 768, "#5b3317")
    step = 360 / 37                                          # degrees of one pocket
    for i, n in enumerate(WHEEL):
        a = i * step - 90                                    # where this pocket starts, degrees
        pen.pieslice((8, 8, 760, 760), a - step / 2, a + step / 2, fill=colour(n), outline=GOLD, width=3)
    for i, n in enumerate(WHEEL):
        a = math.radians(i * step - 90)
        word, ink = sheet(70, 70, colour(n))
        ink.text((35, 35), str(n), CREAM, font(44), anchor="mm")
        word = word.rotate(-i * step, fillcolor=colour(n)).crop((11, 11, 59, 59))
        image.paste(word, (int(384 + 334 * math.cos(a)) - 24, int(384 + 334 * math.sin(a)) - 24))
    pen.ellipse((96, 96, 672, 672), fill="#6d3d1c", outline=GOLD, width=10)
    for i in range(8):
        a = math.radians(i * 45)
        pen.line((384, 384, 384 + 280 * math.cos(a), 384 + 280 * math.sin(a)), fill="#8f5527", width=8)
    image.save(HERE / "screens/row-wheel.png")


def sign(pen, kind, x, y):
    """One sign of the reels. kind: number in LanternRow.Signs. x, y: its middle."""
    if kind == 0:                                            # boot
        pen.polygon([(x - 30, y - 50), (x + 14, y - 50), (x + 14, y + 8), (x + 48, y + 22), (x + 48, y + 46), (x - 30, y + 46)], fill="#4b5a3a")
        pen.rectangle((x - 34, y + 40, x + 50, y + 52), fill="#23281d")
    elif kind in (1, 2):                                     # herring, and a cod that is bigger and browner
        fill, big = (("#5f86a0", 40), ("#8c7a4e", 50))[kind - 1]
        pen.ellipse((x - big, y - big * .42, x + big * .8, y + big * .42), fill=fill)
        pen.polygon([(x + big * .6, y), (x + big * 1.2, y - big * .5), (x + big * 1.2, y + big * .5)], fill=fill)
        pen.ellipse((x - big * .75, y - 8, x - big * .75 + 11, y + 3), fill="#111111")
    else:                                                    # crab and lobster
        fill = "#d2622a" if kind == 3 else "#c22a20"
        for s in (-1, 1):
            for k in range(3):
                pen.line((x, y + k * 12 - 8, x + s * 50, y + k * 20 - 16), fill=fill, width=7)
            pen.ellipse((x + s * 42 - 17, y - 60, x + s * 42 + 17, y - 26), fill=fill)
            pen.line((x + s * 16, y - 10, x + s * 40, y - 40), fill=fill, width=9)
        if kind == 3:
            pen.ellipse((x - 38, y - 24, x + 38, y + 30), fill=fill)
        else:
            pen.ellipse((x - 18, y - 34, x + 18, y + 28), fill=fill)
            pen.polygon([(x - 14, y + 20), (x + 14, y + 20), (x + 24, y + 62), (x - 24, y + 62)], fill=fill)
        for s in (-1, 1):
            pen.ellipse((x + s * 10 - 5, y - 30, x + s * 10 + 5, y - 20), fill="#111111")


def slot():
    """Front of the machine: its name, three reels and what wins."""
    image, pen = sheet(640, 900, "#7c1c22")
    pen.rounded_rectangle((12, 12, 628, 888), 30, outline=GOLD, width=8)
    pen.text((320, 88), "LOBSTER POT", "#ffd875", font(104), anchor="mm")
    for i, kind in enumerate((4, 4, 3)):
        x = 56 + i * 180
        pen.rounded_rectangle((x, 170, x + 168, 460), 14, fill="#efe6cf", outline=GOLD, width=7)
        sign(pen, kind, x + 84, 315)
        pen.line((x + 8, 226, x + 160, 226), fill="#c9bda0", width=3)
        pen.line((x + 8, 404, x + 160, 404), fill="#c9bda0", width=3)
    pen.polygon([(30, 300), (50, 315), (30, 330)], fill="#ffd875")
    for i, (kind, pays) in enumerate(((4, 100), (3, 50), (2, 24), (1, 8), (0, 2))):
        y = 520 + i * 62                                     # middle of this line
        small, ink = sheet(120, 130, "#7c1c22")
        sign(ink, kind, 60, 62)
        small = small.resize((56, 60))
        for k in range(3):
            image.paste(small, (90 + k * 66, y - 30))
        pen.text((550, y), str(pays), "#ffd875", font(64), anchor="rm")
    pen.text((320, 838), "2 LOBSTERS 4      2 HERRING 1", "#ffd875", font(44), anchor="mm")
    image.save(HERE / "screens/row-slot.png")


def drinks():
    """Chalk board behind the bar."""
    image, pen = sheet(900, 560, "#20262a")
    pen.text((450, 62), "THE SOGGY GULL", "#f2d27c", font(88), anchor="mm")
    pen.line((90, 118, 810, 118), fill="#d8d3c4", width=4)
    for i, (name, price) in enumerate((("Pint", "$4"), ("Round for the house", "$4 a head"), ("Bilgewater", "$12"))):
        y = 184 + i * 92
        pen.text((70, y), name, "#e9e4d5", font(70), anchor="lm")
        pen.text((830, y), price, "#9fd6c2", font(70), anchor="rm")
    pen.text((450, 444), "Do not ask what is in the Bilgewater", "#c98f86", font(46), anchor="mm")
    pen.text((450, 506), "No oars, no gulls, no credit", "#8f9b9f", font(46), anchor="mm")
    image.save(HERE / "screens/row-drinks.png")


if __name__ == "__main__":
    cloth()
    wheel()
    slot()
    drinks()
