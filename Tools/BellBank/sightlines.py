"""Blender offline sightline study. Run from repo root after exporting Tools/Loft."""
from pathlib import Path
# Use the checkout's actual mesh, UVs and surface routines up to the camera setup.
loader=Path('Tools/Loft/Preview.py').read_text().split("if 'Landing' in sys.argv:")[0]
exec(compile(loader,'Tools/Loft/Preview.py','exec'))
bank=json.loads(Path('Docs/BellBank/BellBank.json').read_text())
a,b=bank['routes'][1][1:3]
theta=math.atan2(b[0]-a[0],b[1]-a[1])
east=680;north=a[1]+(east-a[0])*(b[1]-a[1])/(b[0]-a[0])
def loc(e,n,h):
    return ((e-east)*math.cos(theta)-(n-north)*math.sin(theta),(e-east)*math.sin(theta)+(n-north)*math.cos(theta),h-.785)
def put(name,p,size,color,kind='box',roll=0):
    if kind=='box':bpy.ops.mesh.primitive_cube_add(size=1,location=loc(*p))
    elif kind=='cylinder':bpy.ops.mesh.primitive_cylinder_add(vertices=18,radius=.5,depth=1,location=loc(*p))
    else:bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=6,radius=.5,location=loc(*p))
    o=bpy.context.object;o.name=name;o.scale=size;o.rotation_euler=(0,math.radians(roll),theta)
    o.data.materials.append(mat(color))
e,n0=bank['reef']
for side,faces in enumerate(bank['rocks']):
    points=[loc(e+x,n0+z,y) for x,z,y in faces]
    ob=mesh('Tooth',points,[(k,k+2,k+1) for k in range(0,len(points),3)])
    ob.data.materials.append(mat('262C2D' if side==0 else '343B3D'))
for i in range(18):
    t=math.pi*i/9
    put('White water',(e+107*math.sin(t),n0+107*math.cos(t),.2),(32,9,.55),'E7EBDD','foam')
    bpy.context.object.rotation_euler.z=theta-t
e,n0=bank['pair']
put('Pair',(e,n0,0),(3,3,1.7),'EDAB37','cylinder')
put('Spar',(e,n0,2),(.33,.33,6),'262C2D')
for z in [2.8,4.7]:put('Topmark',(e,n0,z),(1.28,1.28,1.28),'EDAB37','box',45)
# Indexed rock positions and float dimensions. Mist is illustrative, independent of HDRP.
scene.render.resolution_y=int(width)*9//16
scene.render.image_settings.file_format='JPEG'
scene.render.image_settings.quality=93
scene.cycles.samples=24
scene.cycles.use_denoising=False
scene.cycles.max_bounces=5
sky.sun_rotation=3.8
sky.sun_elevation=.34
scene.view_settings.exposure=-.88
camera.data.clip_end=2000
scene.world.mist_settings.use_mist=True
scene.world.mist_settings.falloff='LINEAR'
scene.view_layers[0].use_pass_mist=True
scene.use_nodes=True
tree=scene.node_tree;tree.nodes.clear()
layer=tree.nodes.new('CompositorNodeRLayers')
mix=tree.nodes.new('CompositorNodeMixRGB')
mix.inputs[2].default_value=(1.4,1.72,1.9,1)
output=tree.nodes.new('CompositorNodeComposite')
tree.links.new(layer.outputs['Mist'],mix.inputs[0]);tree.links.new(layer.outputs['Image'],mix.inputs[1]);tree.links.new(mix.outputs[0],output.inputs['Image'])
for fog in [False,True]:
    scene.world.mist_settings.start=9 if fog else 410
    scene.world.mist_settings.depth=313 if fog else 1000
    for name,place,target in [('Helm',(0,2.57,1.63),(0,4.57,1.277)),('Aft',(0,-16,7),(0,5,1.5))]:
        camera.location=place
        camera.rotation_euler=(Vector(target)-Vector(place)).to_track_quat('-Z','Y').to_euler()
        camera.data.lens=17.54
        scene.render.filepath=prefix+name+('Fog' if fog else 'Clear')+'.jpg'
        bpy.ops.render.render(write_still=True)
