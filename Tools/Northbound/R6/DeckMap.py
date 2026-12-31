"""Write Core/NorthboundMap.cs: every spot on the Northbound where a crew member can stand.

Run Unpack.py full first, then python DeckMap.py. Takes about 20 seconds. Needs NumPy.
The game rules run without Unity, so they cannot ask the ship's mesh. This stores the answer
of WalkCheck.py instead. Run it again whenever the ship model or Walk.json changes.
"""
import base64, textwrap, zlib
import numpy as np
import WalkCheck as W

LONG, WIDE, SIDE = 684, 184, -4.6   # stored columns along F from 0, along S from SIDE, in cells of W.CELL
LAYERS = 3                          # most decks above one another in one column
DECKS = [(-3.2, -2.7, -2.85), (-.35, .1, 0), (2.1, 2.5, 2.38), (2.9, 3.3, 3.15)]  # low, high, true deck height
NONE, RAMP = 0, 250                 # stored byte for "no footing" and for the first stair ramp
DROP = .8                           # a side step off a stair is stopped above this height, metres: NorthboundHull.headroom and a little more
OUT = W.ROOT.parents[2] / 'Assets/Minnow/Core/NorthboundMap.cs'


def reachable():
    """Every standing cell the player can get to, ladders included."""
    stand, _ = W.layout()
    seen = W.spread(stand, [W.cell(stand, W.WALK['spawn'])])
    for _ in W.WALK['ladders']:
        for ladder in W.WALK['ladders']:
            a, b = (W.cell(stand, p) for p in (ladder['path'][:3], ladder['path'][-3:]))
            if seen[a] != seen[b]: seen |= W.spread(stand, [a, b])
    return seen


def straighten(cells):
    """Make every stair as wide over its whole length as where it is narrowest, and the passage to each end too.

    cells[i, j]: {footing height: stored byte} of one column. A lane that starts wider than it goes on is a trap:
    whoever keeps to that side walks into a dead end partway along the stair.
    """
    for n, ramp in enumerate(W.WALK['ramps']):
        on = {c for c, found in cells.items() if RAMP + n in found.values()}       # columns with this stair
        rows = sorted({i for i, _ in on}); lanes = {j for _, j in on}              # the stair's cells along and across
        whole = {j for j in lanes if all((i, j) in on for i in rows)}              # lanes that run from end to end
        for j in lanes - whole:
            out = -1 if j < min(whole) else 1                                      # towards the stair's side wall
            for i in rows:                                                         # the stair itself, and a deck so close under it that they would drop onto it
                top = max([h for h, b in cells[i, j].items() if b == RAMP + n], default=np.inf)
                cells[i, j] = {h: b for h, b in cells[i, j].items() if b != RAMP + n and not top - DROP < h < top}
            for end, step in (ramp['low'], 1), (ramp['high'], -1):                 # past its foot forward, past its head aft
                deck = round((end[1] - W.LOW[2]) / W.CELL)                         # stored byte of the deck there
                i = rows[-1 if step > 0 else 0] + step
                # Only as long as the wall goes on: up to where there is footing farther out.
                while deck in cells[i, j].values() and deck not in cells[i, j + out].values():
                    cells[i, j] = {h: b for h, b in cells[i, j].items() if b != deck}; i += step


def main():
    seen = reachable()
    cells = {}                                                    # column: {footing height: stored byte}
    out = np.zeros((LAYERS, LONG, WIDE), 'u1')                    # highest footing first
    f0, s0 = round(-W.LOW[0] / W.CELL), round((SIDE - W.LOW[1]) / W.CELL)  # first stored cell in WalkCheck's grid
    for i in range(LONG):
        for j in range(WIDE):
            f, s = (i + .5) * W.CELL, SIDE + (j + .5) * W.CELL    # middle of the column
            found = {}                                            # footing height: stored byte
            for k in np.where(seen[i + f0, j + s0])[0]:
                h = W.LOW[2] + (k + 1) * W.CELL                   # top of the cell
                byte = int(k) + 1
                for n, ramp in enumerate(W.WALK['ramps']):        # stairs are stored as "on ramp n"
                    a, b = W.fsu(ramp['low']), W.fsu(ramp['high'])
                    t = (f - a[0]) / (b[0] - a[0])
                    on = a[2] + t * (b[2] - a[2])                 # height of the slope here
                    if 0 <= t <= 1 and abs(s - a[1]) < ramp['width'] / 2 and -.6 < h - on < .3:  # treads just under it too
                        h, byte = on, RAMP + n
                if byte < RAMP:
                    for low, high, deck in DECKS:                 # planks and seams count as one flat deck
                        if low <= h <= high: h = deck; byte = round((deck - W.LOW[2]) / W.CELL)
                found[round(h, 3)] = byte
            cells[i, j] = found
    straighten(cells)
    for i in range(LONG):
        for j in range(WIDE):
            found = cells[i, j]
            keep = []                                             # drop a lip just under a better footing
            for h in sorted(found, reverse=True):
                if not keep or keep[-1] - h > W.BODY['step']: keep.append(h)
            assert len(keep) <= LAYERS
            for n, h in enumerate(keep): out[n, i, j] = found[h]
    text = base64.b64encode(zlib.compress(out.tobytes(), 9)[2:-4]).decode()  # raw deflate, as DeflateStream reads
    ramps = ',\n'.join('            {%s}' % ','.join(
        f'{v:g}f' for v in (r['low'][2], r['low'][1], r['high'][2], r['high'][1])) for r in W.WALK['ramps'])
    body = '+\n'.join(f'            "{line}"' for line in textwrap.wrap(text, 150))
    OUT.write_text(f'''namespace Minnow
{{
    // Written by Tools/Northbound/R6/DeckMap.py from the real ship. Do not edit by hand.
    // Raw deflate of [layer, along, across] bytes, highest footing first. Byte 0: nobody can stand here.
    // 1-249: footing at byte * {W.CELL:g} {W.LOW[2]:+g} m. From {RAMP}: on stair ramp (byte - {RAMP}).
    static class NorthboundMap
    {{
        public const int Layers={LAYERS},Long={LONG},Wide={WIDE},Ramp={RAMP}; // Size of the grid, and the first ramp byte.
        public const float Cell={W.CELL:g}f,Side={SIDE:g}f,Low={W.LOW[2]:g}f;     // Cell size, port edge and height of byte 0, metres.
        // One row for each stair: metres forward of the transom and height at its foot, then at its head.
        public static readonly float[,] Ramps={{
{ramps}
        }};
        public const string Data=
{body};
    }}
}}
''', 'utf8')
    print(f'{(out > 0).any(0).sum() * W.CELL ** 2:.0f} m2 of footing, {len(text) / 1024:.0f} KB')


if __name__ == '__main__':
    main()
