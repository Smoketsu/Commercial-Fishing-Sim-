"""Run the shared shader functions against known world-space sightlines."""
import sys
from pathlib import Path
import moderngl
import numpy as np
from air import air_shader

ctx=moderngl.create_standalone_context(backend='egl')
noise=ctx.texture((512,512),1,(Path(sys.argv[1])/'air.r8').read_bytes())
noise.build_mipmaps()
noise.use(0)
program=ctx.program(vertex_shader="""#version 330
out vec2 st;
void main(){st=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(2.*st-1.,0.,1.);}
""",fragment_shader=air_shader()+"""
uniform vec3 direction;uniform float distanceM,openSky;
void main(){
 vec3 ray=normalize(direction+vec3(0.,.15*(st.y-.5),st.x-.5));
 color=InletLayer(eye,ray,distanceM,openSky);
}
""")
target=ctx.framebuffer(ctx.texture((128,64),4,dtype='f4'))
target.use()
vao=ctx.vertex_array(program,[])
program['density']=0
program['_Daylight']=(.95,.22,-.22,.84)

def sample(t=46,pos=(-76,1.68,50),direction=(-1.,0.,-.44),sky=0,stop=500,simple=0,storm=0):
    program['eye']=pos
    program['direction']=direction
    program['_Breeze']=(t,1.,1.-storm,1.-storm)
    program['_Simple']=simple
    program['openSky']=sky
    program['distanceM']=stop
    vao.render(vertices=3)
    rgba=np.frombuffer(target.read(components=4,dtype='f4'),dtype='f4').reshape(-1,4)
    assert np.isfinite(rgba).all() and np.min(rgba)>=0 and np.max(rgba[:,3])<=1
    return rgba[:,3]

mist=sample()
assert .12<mist.max()<=.611 and np.mean(abs(mist-sample(52)))>.005
assert np.array_equal(mist,sample())
assert np.array_equal(mist,sample(simple=1)) # Low graphics must hide as much as High.
for params in [dict(stop=3),dict(storm=1),dict(pos=(0,2,-96),direction=(0,0,1))]:
    assert not sample(**params).any(),params
for simple in [0,1]:
    args=dict(pos=(0,30,0),direction=(-1,.4,0),simple=simple)
    assert not sample(**args).any()
    assert not sample(**args,sky=1,storm=1).any()
    clouds=sample(**args,sky=1)
    assert clouds.max()>.32 and np.mean(abs(clouds-sample(53,**args,sky=1)))>.01
print(f'Air shader | 8192 rays per view | mist peak {mist.max():.3f} | clear berth, depth, motion, storm fade, low detail passed')
