from pathlib import Path
import numpy as np, moderngl as gl, struct, json, math, sys, subprocess as sp
from PIL import Image, ImageDraw, ImageFont

C = gl.create_standalone_context(backend="egl")


def tracks(name):
    r = []
    with open("runs/" + name + ".bin", "rb") as f:
        while x := f.read(80):
            s = struct.unpack("<18f2i", x)
            r.append(
                (
                    np.array(s[:-2]),
                    np.fromfile(f, "f", s[-2] * 11).reshape(-1, 11),
                    np.fromfile(f, "f", s[-1] * 5).reshape(-1, 5),
                )
            )
    return r


data = [tracks(a + str(b)) for b in [0, 1] for a in ["stock", "launch"]]


def norm(a):
    return a / np.linalg.norm(a)


size = 1152, 648
w, h = size
out = C.simple_framebuffer(size)
field = C.texture((768, 768), 2, dtype="f2")
buf = C.framebuffer([field])
field.repeat_x = field.repeat_y = False


def pg(v, f):
    return C.program(
        vertex_shader="#version 330\n" + v, fragment_shader="#version 330\n" + f
    )


quad = np.array([[-1, -1], [1, -1], [1, 1], [-1, -1], [1, 1], [-1, 1]], "f")


def raw(p, arr, fmt, *keys):
    return C.vertex_array(p, [(C.buffer(arr.astype("f")), fmt, *keys)])


noisepart = """
float hash(vec2 p){vec3 h=fract(p.xyx*vec3(.1031,.103,.0973)); h+=dot(h,h.yzx+33.33);return fract((h.x+h.y)*h.z);}
float noise(vec2 p){
 vec2 a=floor(p),f=fract(p);f=f*f*(3.-2.*f);
 return mix(mix(hash(a),hash(a+vec2(1,0)),f.x),mix(hash(a+vec2(0,1)),hash(a+1.),f.x),f.y);
}
"""
stamp = pg(
    """in vec2 q,pt,fw,wh,power;in float seed;out vec2 uv;out vec2 strength;out vec2 soil;
void main(){uv=q;strength=power;soil=pt+seed+q*wh;gl_Position=vec4((pt+0.5*(fw.yx*vec2(1,-1)*q.x*wh.x+fw*q.y*wh.y))/60.,0,1);}""",
    noisepart
    + """
in vec2 uv,soil,strength;out vec2 c;
void main(){float a=dot(uv,uv);float n=.25+.85*noise(soil*1.7)+.48*noise(soil*4.);c=strength*max(0.,1.-a)*vec2(n,1); }""",
)
common = """
uniform mat4 vp;
uniform vec3 eye,org;
uniform mat3 rot;
uniform float t,amp,course;
uniform sampler2D foam;
vec2 fm(vec2 x){vec2 uv=(x-org.xz)/120.+.5;return textureLod(foam,uv,0).xy;}
float wave(float k,float a,vec2 p){return sin(k*dot(p,vec2(sin(a),cos(a)))+sqrt(9.81*k)*t);}
float height(vec2 p){
return amp*(.58*wave(.156,course,p)+.32*wave(.231,course+.19,p)+.21*wave(.49,course-.68,p)+.086*wave(.91,course+.52,p))+fm(p).y;}
"""
light = noisepart + """
vec3 sun=normalize(vec3(-.69,.34,.66));
vec3 air(vec3 d){
 float c=max(0.,dot(d,sun));float y=clamp(d.y,0.,1.);
 vec3 sky=mix(vec3(.95,.86,.73),vec3(.24,.55,.76),sqrt(min(1.,y*1.8)));
 vec2 p=d.xz/(y+.025);
 float cloud=smoothstep(.47,.85,noise(p*.65)+noise(p*2.7)*.28+noise(p*6.)*.09);
 sky=mix(sky,vec3(1.,.968,.89),cloud*.68);
 return sky+vec3(1.,.82,.48)*(.35*pow(c,14.)+1.4*pow(c,880.));
}
"""
sky = pg(
    """in vec2 q;uniform mat3 rays;out vec3 dir;void main(){dir=rays*vec3(q,1);gl_Position=vec4(q,1,1);}""",
    light + """
in vec3 dir;out vec4 c;void main(){
 vec3 d=normalize(dir);float a=atan(d.x,d.z);vec3 col=air(d);
 for(int j=0;j<3;j++){
 float i=float(j);vec2 p=vec2(a*4.,i*6.);
 float z=(.125-.033*i)*(.25+noise(p)*.78+.38*noise(p*3.)+.15*noise(p*9.)+.064*noise(p*25.)+.052*noise(p*112.))-.045;
 if(d.y<z)col=mix(vec3(.22,.36,.41),vec3(.79,.8,.79),.65-.2*i+.14*noise(7.*p)-d.y*.55);
 }
 c=vec4(col,1);}""",
)
skyvao = raw(sky, quad, "2f", "q")
sea = pg(
    common
    + """
in vec2 mesh;out vec3 pos;void main(){vec2 p=mesh+floor(org.xz*4.)*.25;pos=vec3(p.x,height(p),p.y);gl_Position=vp*vec4(pos,1);}""",
    common + light + """
in vec3 pos;out vec4 c;
void main(){
 vec3 d=normalize(pos-eye);float dist=length(pos-eye);
 vec2 p=pos.xz;
 vec2 f=fm(p+vec2(noise(p*.64+t*.2)-.5,noise(p*.83-t*.17)-.5)*.8); f.x*=.6+noise(p*.68-t*.19)*.58;
 vec2 tilts=vec2(height(p+vec2(.09,0)),height(p+vec2(0,.09)))-height(p);
 float ripple=noise(p*1.3+t*.62)*.035+noise(p*4.-t*.84)*.016+noise(p*11.+t)*.005;
 vec2 tilt=tilts/.09+vec2(dFdx(ripple),dFdy(ripple))*(4./(1.+.018*dist))+vec2(noise(p*1.74+t*.46)-.5,noise(p*1.26-t*.4)-.5)*.108+vec2(noise(p*.75-t*.48)-.5,noise(p*.41+t*.38)-.5)*.092+vec2(noise(p*5.1-t*.76)-.5,noise(p*4.4+t*.87)-.5)*.086;
 vec3 n=normalize(vec3(-tilt.x,1.,-tilt.y));
 vec3 r=reflect(d,n);
 float rim=pow(1.-max(.0,dot(-d,n)),3.8);
 float shine=max(0.,dot(sun,r));
 vec3 col=mix(vec3(.025,.216,.284)+vec3(.055,.14,.096)*(.5+pos.y),air(r),.16+.68*rim);
 col+=vec3(1.,.86,.51)*(.32*pow(shine,85.)+2.1*pow(shine,1150.));
 vec3 rel=transpose(rot)*(pos-org);float shadow=length((rel.xz-vec2(.65,-.5))/vec2(3.6,7.4));
 col*=.53+.47*smoothstep(.63,1.21,shadow);
 float eddy=noise(p*2.4+t*.3)*.54+noise(p*8.-.6*t)*.32+noise(p*24.)*.48;
 float bubbles=clamp(f.x*(.29+.81*eddy),0.,1.);
 col=mix(col,vec3(.36,.75,.74),min(1.,f.x*1.56));
 col=mix(col,vec3(.99,1.,.99),smoothstep(.35,.93,eddy+.45*bubbles)*min(1.,bubbles*1.5));
 c=vec4(mix(col,vec3(.72,.77,.775),smoothstep(45.,530.,dist)*.88),1);
}""",
)
x = np.arange(-180, 181)
x = x * 0.19 + np.sign(x) * np.maximum(abs(x) - 122, 0) ** 3 * 0.0036
grid = np.stack(np.meshgrid(x, x), -1).astype("f")
n = len(x)
a = np.arange(n * n).reshape(n, n)[:-1, :-1]
idx = np.stack([a, a + 1, a + n, a + n, a + 1, a + n + 1], -1).astype("i")
water = C.vertex_array(sea, [(C.buffer(grid), "2f", "mesh")], C.buffer(idx))
boat = pg(
    common + """
in vec3 pos,nor,tint;in vec2 uv;out vec2 tex;out vec3 p,N,col;
void main(){p=org+rot*pos;N=rot*nor;tex=uv;col=tint;gl_Position=vp*vec4(p,1);}""",
    common + light + """
uniform sampler2D skin;uniform float glass;in vec3 p,N,col;in vec2 tex;out vec4 c;
void main(){vec3 n=normalize(N),v=normalize(eye-p);
vec3 base=texture(skin,tex).rgb*col;
vec3 r=reflect(-v,n);float k=max(0.,dot(r,sun));
float high=max(.0,dot(n,sun));
vec3 paint=base*(vec3(.53,.66,.76)+.22*n.y+vec3(.63,.53,.35)*high);
paint+=vec3(.27,.31,.33)*pow(1.-abs(dot(v,n)),4.)+.46*pow(k,65.);
if(glass>.5)paint=mix(vec3(.04,.17,.21),air(r),.47);
c=vec4(paint,glass>.5?.24:1.);}""",
)
groups = {}
for name, g in json.load(open("boat.json")).items():
    for k, vs in g["faces"].items():
        tex = g["maps"][k]
        rgb = np.array(list(bytes.fromhex(k))) / 255 if len(k) == 6 else np.ones(3)
        groups.setdefault(tex, []).append(
            np.column_stack(
                (
                    np.array(vs)[:, [0, 2, 1]],
                    np.array(g["normals"][k])[:, [0, 2, 1]],
                    np.tile(rgb, (len(vs), 1)),
                    g["uv"][k],
                )
            )
        )
models = []
for k, arr in sorted(groups.items(), key=lambda it: it[0] == ""):
    im = (
        Image.open(
            str(Path(__file__).resolve().parents[2] / "Assets/Minnow/Art/Marks.png")
            if k == "Marks"
            else "boat.json-" + k + "-Colour.tga"
        )
        .convert("RGB")
        .transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        if k
        else Image.new("RGB", (2, 2), "white")
    )
    tex = C.texture(im.size, 3, im.tobytes())
    tex.build_mipmaps()
    models.append(
        (
            tex,
            raw(boat, np.vstack(arr), "3f 3f 3f 2f", "pos", "nor", "tint", "uv"),
            k == "",
        )
    )
drop = pg(
    common
    + """in vec3 p;in float sz,alpha;out float a;void main(){gl_Position=vp*vec4(p,1);gl_PointSize=clamp(sz*650./gl_Position.w,1.,14.);a=alpha;}""",
    """in float a;out vec4 c;void main(){c=vec4(.93,1,1,a*(1.-length(gl_PointCoord*2.-1.)));}""",
)


def frame(i, shot, stock=False):
    s, patch, drops = data[int(not stock) + 2 * (shot == "beam")][i]
    t, course, amp = s[:3]
    org = s[3:6]
    rot = s[6:15].reshape(3, 3).T

    def point(x, y, z):
        return org + rot @ np.array([x, y, z])

    if shot == "helm":
        eye = point(0.22, 1.63, 2.57)
        target = point(0.1, 0.56, 10)
        fov = 65
    if shot == "rail":
        eye = point(2.65, 0.77, 1.7)
        target = point(3.68, -1.02, 6.7)
        fov = 60
    if shot == "beam":
        eye = point(-16, 2, -4)
        eye[1] = 2.65
        target = point(0, 0.58, 0.65)
        fov = 37
    if shot == "turn":
        eye = point(12, 8, -22)
        eye[1] = 11
        target = point(0, -0.65, -4.2)
        fov = 41
    if shot == "orbit":
        k = min(1, max(0, (i / 25 - 2.4) / 6.8))
        a = 2.14 * (1 - k * k * (3 - 2 * k)) + 0.69
        eye = point(math.sin(a) * 18, 0, -math.cos(a) * 18)
        eye[1] = 3.7 + 6.6 * k
        target = point(0, 0.63 - 1.35 * k, 1.0 - 4.7 * k)
        fov = 39 + 7 * k
    fw = norm(target - eye)
    side = norm(np.cross([0, 1, 0], fw))
    up = np.cross(fw, side)
    y = math.tan(math.radians(fov / 2))
    x = y * w / h
    m = np.vstack((side / x, up / y, fw * 1.00008, fw))
    vp = np.column_stack((m, -m @ eye + [0, 0, -0.07, 0]))
    buf.use()
    buf.clear()
    C.enable_only(gl.BLEND)
    C.blend_func = gl.ONE, gl.ONE
    if len(patch):
        pts = np.column_stack(
            [patch[:, [0, 2]] - org[[0, 2]], patch[:, [3, 5]], patch[:, 6:]]
        )
        va = raw(
            stamp,
            np.column_stack((np.tile(quad, (len(pts), 1)), np.repeat(pts, 6, axis=0))),
            "2f 2f 2f 2f 2f f",
            "q",
            "pt",
            "fw",
            "wh",
            "power",
            "seed",
        )
        va.render()
        va.release()
    out.use()
    out.clear()
    C.enable_only(0)
    C.blend_func = gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA
    sky["rays"].write(np.array([side * x, up * y, fw], "f"))
    skyvao.render()
    for prog in [boat, sea, drop]:
        for k, v in dict(
            vp=vp,
            rot=rot,
            org=org,
            eye=eye,
            t=t,
            course=course,
            amp=amp,
            foam=0,
            skin=1,
        ).items():
            if k in prog:
                if k in ["vp", "rot"]:
                    prog[k].write(v.T.astype("f").tobytes())
                else:
                    prog[k].value = tuple(v) if isinstance(v, np.ndarray) else v
    C.enable_only(gl.DEPTH_TEST)
    field.use(0)
    water.render()
    for tex, vao, g in models:
        if g:
            C.enable(gl.BLEND)
        boat["glass"].value = float(g)
        tex.use(1)
        vao.render()
    C.enable(gl.PROGRAM_POINT_SIZE)
    if len(drops):
        va = raw(drop, drops, "3f f f", "p", "sz", "alpha")
        va.render(gl.POINTS)
        va.release()
    return Image.frombytes("RGB", size, out.read(components=3)).transpose(
        Image.Transpose.FLIP_TOP_BOTTOM
    )


if __name__ == "__main__":
    for i, sh in [
        (15, "orbit"),
        (126, "orbit"),
        (273, "turn"),
        (400, "orbit"),
        (68, "beam"),
        (140, "rail"),
        (25, "helm"),
    ]:
        frame(i, sh).save(sh + str(i) + ".jpg", quality=92)
