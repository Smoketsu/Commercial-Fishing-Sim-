"""Run after Preview.py exports a packed boat. Supply the source JSON after --."""
import json
import sys
from pathlib import Path

import bpy

source = Path(sys.argv[sys.argv.index('--') + 1])
groups = json.loads(source.read_text(encoding='utf-8'))
objects = bpy.data.objects
assert set(objects.keys()) == set(groups), "Exported groups differ from source"
total = 0
for name, group in groups.items():
    mesh = objects[name].data
    count = sum(len(batch) // 3 for batch in group['faces'].values())
    assert len(mesh.polygons) == count, name
    assert len(mesh.materials) == len(group['faces']), name
    assert mesh.uv_layers.active and mesh.has_custom_normals, name
    assert not mesh.validate(), name
    total += count

# Check the exact bytes so a model with stale or renamed source maps fails here.
art = Path(__file__).resolve().parents[2] / 'Assets/Minnow/Art/Marks.png'
maps = {key for group in groups.values() for key in group['maps'].values() if key and key not in ('Marks','Livery')}
files = [Path(f'{source}-{key}-{channel}.tga') for key in maps for channel in ('Colour','Mask','Normal')]
files.extend([art,art.with_name('Livery.png')])
files.append(Path(f"{source}-Helm.tga"))
images = [im for im in bpy.data.images if im.source == 'FILE']
assert len(images) == len(files), "Unexpected texture count"
for path in files:
    image = bpy.data.images[path.name]
    assert image.packed_file and image.packed_file.data == path.read_bytes(), path
    color = 'sRGB' if path.suffix == ".png" or path.stem.endswith("-Helm") or path.stem.endswith('-Colour') else 'Non-Color'
    assert image.colorspace_settings.name == color, path
print(f'PASS  {len(groups)} meshes, {total} triangles and {len(files)} packed textures')
