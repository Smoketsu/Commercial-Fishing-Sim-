"""Draw the Unity tree bank and exported instances in the offline review renderer."""
import gzip, struct, io
from pathlib import Path
import numpy as np
from PIL import Image

vs="""#version 330
in vec3 p,n,root;in vec2 st,lean;uniform vec3 ripple;in float height,yaw;
uniform mat4 vp;uniform float mirror;
out vec2 uv;out vec3 N,w;out float level;
void main(){
 float c=cos(yaw),s=sin(yaw);
 mat3 r=mat3(c,0,-s,0,1,0,s,0,c);
 vec3 q=p;
 float top=smoothstep(.54,.91,p.y),base=1.-smoothstep(.23,.62,p.y);
 float flex=dot(ripple,vec3(base,1.-top-base,top))*smoothstep(.028,.29,length(p.xz))*smoothstep(.08,.4,p.y);
 q+=vec3(.8,.56,.32)*flex;
 w=root+r*q*height;
 w.xz+=lean*p.y*height;
 uv=st;N=r*n;level=p.y;
 gl_Position=vp*vec4(w.x,w.y*mirror,w.z,1);
}"""
fs="""#version 330
uniform sampler2D atlas;uniform vec3 eye,sun;uniform float late;
in vec2 uv;in vec3 N,w;in float level;out vec4 color;
void main(){
 vec4 tex=texture(atlas,uv);
 if(tex.a<.34)discard;
 vec3 normal=normalize(N);
 float light=.32+.68*abs(dot(normal,sun));
 vec3 fill=mix(vec3(.50,.58,.72),vec3(.32,.36,.49),late);
 vec3 key=mix(vec3(.83,.73,.5),vec3(.89,.45,.23),late);
 vec3 rgb=tex.rgb*(fill+key*light)*(.58+.58*level);
 vec3 haze=mix(vec3(.8,.865,.89),vec3(1,.677,.456),late);
 color=vec4(mix(haze,rgb,exp(-distance(w,eye)*.00155)),1);
}"""

class Trees:
    def __init__(self,ctx,folder):
        self.groups=[]
        if not (folder/'forest.bin').is_file():return
        art=folder
        if not (art/'InletCanopy.bytes').is_file():
            art=Path(__file__).resolve().parents[2]/'Assets/Minnow/Art'
        self.stems=np.fromfile(folder/'forest.bin','<f4').reshape(-1,6)
        self.sun=np.fromfile(folder/'sun.bin','<f4').reshape(-1,3)
        self.wind=np.zeros((len(self.stems),2),'f')
        self.ripples=np.zeros((8,3),'f')
        self.g=ctx.program(vertex_shader=vs,fragment_shader=fs)
        pix=Image.open(art/'InletCanopy.bytes').convert('RGBA').transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        self.tex=ctx.texture(pix.size,4,pix.tobytes())
        self.tex.build_mipmaps(max_level=4)
        self.g['atlas']=3
        buf=io.BytesIO(gzip.decompress((art/'InletTrees.bytes').read_bytes()))
        for index in range(16):
            v,f=struct.unpack('<ii',buf.read(8))
            verts=ctx.buffer(buf.read(v*32))
            inst=ctx.buffer(reserve=28*len(self.stems))
            va=ctx.vertex_array(self.g,[(verts,'3f 3f 2f','p','n','st'),(inst,'3f 1f 1f 2f /i','root','height','yaw','lean')],
                                ctx.buffer(buf.read(f*2)),index_element_size=2)
            self.groups.append((inst,va))

    def prepare(self,eye,tar,sun,late):
        if not self.groups:return
        self.tex.use(3)
        self.g['eye']=tuple(eye);self.g['sun']=tuple(sun);self.g['late']=late
        d=self.stems[:,:3]-eye
        distance=np.linalg.norm(d,axis=1)
        use=(distance<1800)&((distance<84)|(d@(tar-eye)>.42*distance-22))
        lod=self.stems[:,5]*2+(distance>76)
        self.visible=[]
        for i,(inst,va) in enumerate(self.groups):
            mask=use&(lod==i)
            batch=np.column_stack((self.stems[mask,:5],self.wind[mask]))
            if len(batch):
                inst.write(batch)
                self.visible.append((va,len(batch),i))

    def draw(self,vp,mirror=1,depth=False):
        if not self.groups:return
        self.g['vp'].write(vp.T.astype('f').tobytes())
        self.g['mirror']=mirror
        for va,n,i in self.visible:
            card=i%2
            self.g['ripple']=(0.,0.,0.) if card else tuple(self.ripples[i//2])
            if depth and card:continue
            va.render(instances=n)
