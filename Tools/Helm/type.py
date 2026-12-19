"""Rebuild the monochrome glyph strip using Barlow Condensed Bold, Inkscape and ImageMagick."""
from pathlib import Path
import subprocess, tempfile
chars = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ.%!-<°+/"
with tempfile.TemporaryDirectory() as temp:
    art = Path(temp)/'type.svg'
    art.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{48*len(chars)}" height="60"><rect width="100%" height="100%"/>' +
        ''.join(f'<text x="{48*i+24}" y="49" font-family="Barlow Condensed" font-weight="bold" font-size="58" fill="white" text-anchor="middle">{c if c!="<" else "&lt;"}</text>' for i,c in enumerate(chars))+'</svg>')
    subprocess.run(['inkscape',str(art),'-o',str(art.with_suffix('.png'))],check=True)
    target=Path(__file__).resolve().parents[2]/'Assets/Minnow/Art/Marine.bytes'
    subprocess.run(['convert',str(art.with_suffix('.png')),'-depth','8','gray:'+str(target)],check=True)
    assert target.stat().st_size==48*60*len(chars)
