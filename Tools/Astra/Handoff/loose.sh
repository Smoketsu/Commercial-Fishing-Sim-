S="SCRATCHPAD"; export MSYS_NO_PATHCONV=1
tar -C $S/wt/Tools/Astra -cf - loose_fish.py build.py | wsl -d Astra -- bash -c 'mkdir -p ~/loose && tar -C ~/loose -xf -'
cat <<'L' | wsl -d Astra -- bash -ls
cd ~/loose; ~/astra-venv/bin/python loose_fish.py ~/Astra-Models/Assets/Minnow/Art/Astra/PackingMackerel ~/loose/LooseMackerel .31 2>&1 | grep -vE "Deprec|use_nodes|^$|Fra:|Saved|Time" | tail -15
cat > pair.py <<'Q'
import bpy,sys
from pathlib import Path
from mathutils import Vector
sys.path.insert(0,"."); from build import finish
A=Path("/home/astra/Astra-Models/Assets/Minnow/Art/Astra")
bpy.ops.wm.read_factory_settings(use_empty=True)
for folder,x,s in ((A/"PackingMackerel",-.06,.8611),(Path("LooseMackerel").resolve(),.06,1)):
    old=set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=str(folder/(folder.name+".fbx"))); o=(set(bpy.data.objects)-old).pop()
    m=[]
    for k in ("Colour","Normal","Mask"):
        i=bpy.data.images.load(str(folder/f"{folder.name}-{k}.png")); i.colorspace_settings.name="sRGB" if k=="Colour" else "Non-Color"; i.alpha_mode="CHANNEL_PACKED" if k=="Mask" else i.alpha_mode; m.append(i)
    finish(o,*m); o.scale=(s,)*3; o.location=(x,0,0 if s<1 else .0203)
sc=bpy.context.scene; sc.render.engine="CYCLES"; sc.cycles.samples=24; sc.render.resolution_x,sc.render.resolution_y=1200,800
sc.world=bpy.data.worlds.new("w"); sc.world.use_nodes=True; sc.world.node_tree.nodes["Background"].inputs[0].default_value=(.5,.55,.62,1)
l=bpy.data.objects.new("l",bpy.data.lights.new("l","SUN")); l.data.energy=3; l.rotation_euler=(.7,.3,.6); sc.collection.objects.link(l)
c=bpy.data.objects.new("c",bpy.data.cameras.new("c")); c.data.clip_start=.01; sc.collection.objects.link(c); sc.camera=c
for n,e,t in (("near",(.0,-.32,.33),(0,-.02,.02)),("stand",(0,-.9,1.2),(0,0,0))):
    c.location=e; c.rotation_euler=(Vector(t)-Vector(e)).to_track_quat("-Z","Y").to_euler(); sc.render.filepath=str(Path("LooseMackerel").resolve()/("pair-"+n+".png")); bpy.ops.render.render(write_still=True)
Q
~/astra-venv/bin/python pair.py 2>&1 | grep -E "Error|line"
L
wsl -d Astra -- tar -C /home/astra/loose/LooseMackerel -cf - . | tar -C $S/shots/LooseMackerel -xf -; ls -la $S/shots/LooseMackerel | cut -c30-
