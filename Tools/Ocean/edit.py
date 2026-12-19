import os
from film import *


def font(n, mono=False):
    name = (
        "dm-mono/DMMono_400Regular.ttf"
        if mono
        else "barlow-condensed/BarlowCondensed_700Bold.ttf"
    )
    try:
        return ImageFont.truetype(
            str(Path(os.getenv("FONTS", "/usr/share/fonts/truetype/artifacts")) / name),
            n,
        )
    except OSError:
        return ImageFont.truetype(
            "DejaVuSansMono.ttf" if mono else "DejaVuSans-Bold.ttf", n
        )


def pipe(file, W, H):
    return sp.Popen(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-s",
            f"{W}x{H}",
            "-pix_fmt",
            "rgb24",
            "-framerate",
            "25",
            "-i",
            "-",
            "-c:v",
            "libx264",
            "-threads",
            "3",
            "-crf",
            "16",
            "-preset",
            "veryfast",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            file,
        ],
        stdin=sp.PIPE,
    )


cream = "#f2f4ed"
teal = "#78e4d9"
navy = "#0b212d"
gold = "#ffc778"


def hero():
    p = pipe("runs/continuous.mp4", w, 720)
    for i in range(500):
        im = Image.new("RGB", (w, 720), navy)
        im.paste(frame(i, "orbit"))
        d = ImageDraw.Draw(im)
        d.text((24, 662), "TIN MINNOW   /   0.9.4", font=font(32), fill=cream)
        text = (
            "IDLE"
            if i < 65
            else (
                "AHEAD"
                if i < 175
                else "PORT TURN" if i < 300 else "NEUTRAL   /   COAST"
            )
        )
        d.text((w // 2, 683), text, font=font(24, True), fill=gold, anchor="mm")
        d.text(
            (w - 22, 683),
            "OFFLINE  •  CALM COAST",
            font=font(18, True),
            fill=teal,
            anchor="rm",
        )
        p.stdin.write(im.tobytes())
    p.stdin.close()
    assert p.wait() == 0


def compare():
    p = pipe("Minnow-Sea-Comparison.mp4", 1440, 538)
    for sh, title, a, b in [
        ("helm", "Approaching swell", 0, 90),
        ("rail", "Bow contact", 85, 175),
        ("turn", "Turn to port", 175, 300),
        ("turn", "Neutral and coast", 300, 450),
        ("beam", "Beam sea    /    750 kg to port", 0, 130),
    ]:
        for i in range(a, b):
            im = Image.new("RGB", (1440, 538), navy)
            d = ImageDraw.Draw(im)
            for k in [0, 1]:
                im.paste(
                    frame(i, sh, not k).resize((718, 404), Image.Resampling.LANCZOS),
                    (722 * k, 62),
                )
                d.text(
                    (22 + 722 * k, 11),
                    "STOCK" if not k else "0.9.4",
                    font=font(34),
                    fill=cream if not k else teal,
                )
                n = data[2 * (sh == "beam") + k][i][0][15]
                d.text(
                    (694 + 722 * k, 30),
                    f"{abs(n):04.1f} KN",
                    font=font(23, True),
                    fill=gold,
                    anchor="rm",
                )
            d.text((22, 478), title, font=font(34), fill=cream)
            d.text(
                (1418, 501),
                "OFFLINE  /  SYNTHETIC SWELL  /  MATCHED INPUTS",
                font=font(18, True),
                fill=teal,
                anchor="rm",
            )
            p.stdin.write(im.tobytes())
    p.stdin.close()
    assert p.wait() == 0


hero()
compare()
