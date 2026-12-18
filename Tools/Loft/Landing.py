"""Optional director's view of a recorded host catch. Called from Preview.py."""
import bpy, math, json
from mathutils import Quaternion, Vector

def render(scene,sky,cam,prefix,capture,*selection):
    data=json.load(open(capture))
    scene.cycles.samples=4
    scene.cycles.max_bounces=3
    scene.render.use_persistent_data=True
    sky.sun_rotation=2.1
    sky.sun_elevation=.76
    scene.view_settings.exposure=-1.62
    def v(p): return Vector((p[0],p[2],p[1]))
    def q(p): return Quaternion((p[3],-p[0],-p[2],-p[1]))
    X,Y,Z=Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1))
    def gear(name):
        geo=bpy.data.meshes.new(name)
        ob=bpy.data.objects.new(name,geo)
        scene.collection.objects.link(ob)
        verts,normals,ids,faces=[],[],[],[]
        for i,g in enumerate(data['parts'][name]):
            m=bpy.data.materials.new(g['colour'])
            m.use_nodes=True
            shader=m.node_tree.nodes.get('Principled BSDF')
            shader.inputs['Base Color'].default_value=[(a/255)**2.2 for a in bytes.fromhex(g['colour'])]+[1]
            shader.inputs['Metallic'].default_value=g['metal']
            shader.inputs['Roughness'].default_value=1-g['gloss']
            geo.materials.append(m)
            start=len(verts)
            verts.extend(map(v,g['points']))
            normals.extend(map(v,g['normals']))
            for j in range(start,len(verts),3):
                faces.append((j,j+2,j+1))
                ids.append(i)
        geo.from_pydata(verts,[],faces)
        geo.update()
        for f,i in zip(geo.polygons,ids):
            f.use_smooth=True
            f.material_index=i
        geo.normals_split_custom_set_from_vertices(normals)
        ob.rotation_mode='QUATERNION'
        return ob
    fish,rear,fin,tray,left,right,a,b=map(gear,['Mackerel','Peduncle','Fork','Tray','Left','Right','Sleeve','Sleeve'])
    rear.parent=fish
    rear.location=-Y*data['tail']
    fin.parent=rear
    fin.location=Y*(data['tail']-data['fin'])
    tray.location=(-1.64,-.35,.642)
    lid=bpy.data.objects['Ice lid']
    pivot=Vector((-2.045,-.35,.735))
    for vert in lid.data.vertices: vert.co-=pivot
    lid.location=pivot
    for i,f in enumerate(data['frames']):
        if selection and str(i) not in selection: continue
        t=f['tick']/50
        lid.rotation_euler.y=-math.radians(87)*max(0,min(1,(t-4.12)*2.2)) if f['open'] else 0
        held=f['phase']=='Held'
        tray.hide_render=not f['count']
        for ob in (left,right,a,b): ob.hide_render=not held
        fish.location=v(f['mouth'])
        fish.rotation_quaternion=q(f['body'])
        rear.rotation_quaternion=q(f['tail'])
        fin.rotation_quaternion=q(f['fork'])
        if held:
            # Third-person carry, viewed just behind the wrists.
            centre=v(f['feet'])-.49*X+1.14*Z
            yaw=Quaternion(Z,math.pi/2)
            fish.location=centre+yaw@fish.location
            fish.rotation_quaternion=yaw@fish.rotation_quaternion
            for hand,sleeve,sign in ((right,a,1),(left,b,-1)):
                hand.location=centre+Y*sign*.092-Z*.018
                hand.rotation_quaternion=yaw@Quaternion(Z,-1.46 if sign==1 else 0)
                sleeve.location=hand.location+X*.043+Y*.044*sign-Z*.019
                sleeve.rotation_quaternion=(X*.43+sign*Y*.18-Z*.17).to_track_quat('Y','Z')
            cam.location=centre+X*.63+Z*.354
            target=centre-X*.18+Z*.022
            cam.data.lens=29
        elif f['count']:
            fish.location=tray.location+Vector((-.1845,.203,-.003))
            fish.rotation_quaternion=Quaternion(Y,math.pi/2)
            rear.rotation_quaternion=fin.rotation_quaternion=Quaternion()
            cam.location=(-.59,-.68,1.92)
            target=Vector(tray.location)
            cam.data.lens=46+4*(t-5)
        elif t<.92:
            cam.location=(-.11,-2.97,1.63)
            target=fish.location-fish.rotation_quaternion@(.19*Y)
            cam.data.lens=31
        else:
            target=fish.location-fish.rotation_quaternion@(.19*Y)
            target.z=.083
            cam.location=target+Vector((.49,-.475,.439))
            cam.data.lens=39
        cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
        scene.render.filepath=prefix+('%03d.png'%i)
        bpy.ops.render.render(write_still=True)
