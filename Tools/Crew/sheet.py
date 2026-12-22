"""Join pictures from look.py side by side with a caption under each.

    python Tools/Crew/sheet.py OUT.png COLUMNS "caption=picture.png" ...
"""
import sys

from PIL import Image, ImageDraw, ImageFont

out, columns, *pairs = sys.argv[1:]
columns = int(columns)                                       # pictures per row
items = [p.split("=", 1) for p in pairs]                     # (caption, file)
pictures = [Image.open(f).convert("RGB") for _, f in items]
w, h = pictures[0].size                                      # every picture is fitted to the first one's size
bar = 64                                                     # caption height in pixels
rows = -(-len(items) // columns)
sheet = Image.new("RGB", (w * columns, (h + bar) * rows), "#0f2c3a")
draw, font = ImageDraw.Draw(sheet), ImageFont.load_default(34)
for i, ((caption, _), picture) in enumerate(zip(items, pictures)):
    x, y = i % columns * w, i // columns * (h + bar)
    sheet.paste(picture.resize((w, h)), (x, y))
    draw.text((x + w / 2, y + h + bar / 2), caption, "#fdfbf5", font, "mm")
sheet.save(out)
