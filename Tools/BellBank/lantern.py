"""Analytic beam scattering and lens bloom in front of depth-tested world geometry."""
import moderngl as gl,numpy as np
from math import sin,cos,radians
beam=lights=None
def cast(c,vp,eye,t,h,raw,pg,power):
    global beam,lights
    if beam is None:
        beam=pg("""in vec3 p;uniform mat4 vp;out vec3 point;
void main(){point=p;gl_Position=vp*vec4(p,1.);}""","""
in vec3 point;uniform vec3 eye,axis;uniform float beamPower;out vec4 color;
void main(){
 vec3 q=point-vec3(154.,28.,365.);
 float r=dot(q,axis);
 float y=length(q-r*axis)/(.95+.061*r);
 float b=(.19*exp(-y*y*19.)+.21*exp(-y*y*4.))*(1.-smoothstep(30.,510.,r));
 b*=.72+.58*max(0.,dot(axis,normalize(eye-vec3(154.,28.,365.))));
 color=vec4(vec3(.96,.92,.81),beamPower*b*exp(-length(eye-point)*.00187));
}""")
        lights=pg("""in vec3 p,hue;in float scale;uniform mat4 vp;uniform float height;out vec3 tint;
void main(){gl_Position=vp*vec4(p,1);float z=gl_Position.w;
 gl_PointSize=clamp(height*scale/max(z,1.),6.,height*.36);
 tint=hue*exp(-.0013*z);gl_Position.z-=.000009;}""","""
in vec3 tint;out vec4 color;
void main(){vec2 q=gl_PointCoord*2.-1.;float r=length(q);
 float energy=exp(-5.8*r)*.54+1.85*exp(-r*r*420.)+.33*exp(-abs(q.y)*85.-abs(q.x)*3.5);
 color=vec4(tint,energy*(1.-smoothstep(.79,1.,r)));}""")
    if eye[0]>1460:return
    c.blend_func=gl.SRC_ALPHA,gl.ONE
    fb=c.fbo;fb.depth_mask=False
    lens=np.array([154.,28.,365.])
    a=radians(50+30*t);axis=np.array([sin(a),-.016,cos(a)]);axis/=np.linalg.norm(axis)
    if power>0:
        beam['beamPower']=power
        side=np.cross(axis,eye-lens);side/=np.linalg.norm(side)
        end=lens+axis*560
        beam['eye']=tuple(eye);beam['axis']=tuple(axis);beam['vp'].write(vp)
        v=[lens-.9*side,lens+.9*side,end+side*36,end-side*36]
        strip=raw(beam,np.array(v)[[0,1,2,2,3,0]],'3f','p');strip.render();strip.release()
    face=(eye-lens);face/=np.linalg.norm(face)
    flash=power*max(0.,axis@face)**150
    bulbs=[[*list(lens+2.2*face),1+.6*flash,.8+.72*flash,.53+.85*flash,17+60*flash],
           [154,36.7,315,1,.12,.035,5.6]]
    for z in [285,315]:bulbs.append([205,6.34,z,1.35,.9,.45,7])
    for x in [217,233]:
        for z in [288,312]:bulbs.append([x,1.63,z,1.14,.76,.34,2.7])
    for x,z in [(191,291),(187,307),(140,275),(140,312),(147,337)]:bulbs.append([x,5,z,1,.45,.13,7])
    for i,(x,z) in enumerate([(435,430),(1010,655)]):
        bulbs.append([x,4.04+1.5*i+.19*sin(1.7*t+i),z,1.28,.72,.18,5])
    lights['vp'].write(vp);lights['height']=h
    points=raw(lights,np.array(bulbs),'3f 3f 1f','p','hue','scale')
    points.render(gl.POINTS);points.release();fb.depth_mask=True
    c.blend_func=gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA
