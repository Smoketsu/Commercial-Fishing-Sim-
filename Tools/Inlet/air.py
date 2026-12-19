"""Compile the game's actual cloud and cove functions for the offline GL pass."""
from pathlib import Path
from math import sin,cos
import numpy as np

def air_shader():
    src=Path(__file__).resolve().parents[2]/'Assets/Minnow/Runtime/InletAir.shader'
    shared=src.read_text().split('// Begin shared air math')[1].split('// End shared air math')[0]
    return """#version 330
in vec2 st;out vec4 color;
uniform mat4 inv;
uniform vec3 eye;
uniform vec4 _Breeze,_Daylight;
uniform sampler2D density,scene,zbuffer;
uniform float _Simple;
#define saturate(x) clamp(x,0.,1.)
#define lerp mix
#define float2 vec2
#define float3 vec3
#define float4 vec4
float AirNoise(vec2 uv,float mip){return textureLod(density,uv,mip).r;}
"""+shared

class Air:
    def __init__(self,ctx,folder,trees,width,height,flat):
        self.ctx=ctx
        self.frames=np.memmap(folder/'air.bin','<f4',mode='r').reshape(864,29+2*len(trees.stems))
        self.sun=trees.sun
        fs=air_shader()+"""
void main(){
 float depth=texture(zbuffer,st).r;
 vec4 q=inv*vec4(st*2.-1.,depth*2.-1.,1.);
 vec3 delta=q.xyz/q.w-eye;
 vec4 fog=InletLayer(eye,normalize(delta),length(delta),step(1.,depth));
 color=vec4(texture(scene,st).rgb*(1.-fog.a)+fog.rgb,1.);
}
"""
        self.prog=ctx.program(vertex_shader=flat,fragment_shader=fs)
        self.va=ctx.vertex_array(self.prog,[])
        self.noise=ctx.texture((512,512),1,(folder/'air.r8').read_bytes())
        self.noise.build_mipmaps()
        self.out=ctx.framebuffer(ctx.texture((width,height),4))
        self.prog['_Simple']=0.
        self.prog['density']=4;self.prog['scene']=5;self.prog['zbuffer']=6

    def shot(self,j,trees,hull,basis,eye,tar):
        t=j/24
        row=self.frames[j]
        clock,sign,cloud,mist,late=row[:5]
        trees.wind=row[29:].reshape(-1,2)
        trees.ripples=row[5:29].reshape(8,3)
        a=int(clock)
        sun=self.sun[a]+(self.sun[a+1]-self.sun[a])*(clock-a)
        self.prog['_Breeze']=(clock,sign,cloud,mist)
        self.prog['_Daylight']=(*sun,late)
        def v(*xyz):return np.array(xyz,'f')
        if t<9:
            # Reuse the established helm track. Look through the starboard windows.
            fov=59
        elif t<16:
            hull=v(-20,-100,0)
            eye=v(-76,1.68+.049*sin(t*1.84),50)
            tar=v(-133,3.3,25)
            fov=27
        elif t<26:
            hull=v(-20,-100,0)
            eye=v(-74,3.3+.028*sin(t*1.87),99)
            tar=v(-98,13,98)
            fov=32
        else:
            hull=v(-15,-100,0)
            eye=v(27,3.8+.057*sin(t*1.42),-14)
            tar=eye+v(-.93,.20,-.39)
            fov=49
        return eye,tar,hull,fov,sun,float(late)*(.47 if t<16 else .88)

    def finish(self,output,eye,vp):
        self.prog['eye']=tuple(eye)
        self.prog['inv'].write(np.linalg.inv(vp).T.astype('f').tobytes())
        self.noise.use(4)
        output.color_attachments[0].use(5);output.depth_attachment.use(6)
        self.out.use()
        self.va.render(vertices=3)
        return self.out.read(components=3)
