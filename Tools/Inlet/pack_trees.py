"""Bake Quaternius Textured Stylized Trees (May 2020, CC0) into the Inlet art bank.
Pass the extracted folder containing OBJ and Textures. Requires numpy, Pillow and moderngl/EGL.
"""
from pathlib import Path
import sys, struct, gzip, io
import numpy as np
import moderngl as gl
from PIL import Image

source = Path(sys.argv[1])
out = Path(__file__).resolve().parents[2]/"Assets/Minnow/Art"
names = "Pine_1 Pine_3 Pine_4 Pine_5 Birch_2 Birch_4 Tree_1 Tree_8".split()
tiles = [
    ("Tree_Bark.jpg", (1,1,1)), ("Birch_Bark.png", (.90,.87,.78)),
    ("Pine_Leaves.png", (.48,.68,.77)), ("Pine_Leaves.png", (.60,.73,.62)),
    ("Birch_Leaves_Green.png", (.97,1.10,.76)), ("Birch_Leaves_Yellow.png", (.99,.78,1)),
    ("Tree_Leaves.png", (.69,.74,.53)), ("Tree_Leaves.png", (.50,.63,.61))]
size = 256
atlas = np.zeros((size*4,size*4,4), 'u1')
def tile(k):
    x,y = k%4*size,k//4*size
    return atlas[y:y+size,x:x+size]
for k,(name,hue) in enumerate(tiles):
    tex = Image.open(source/'Textures'/name).convert('RGBA')
    rgba = np.asarray(tex.resize((size-8,size-8),Image.Resampling.LANCZOS))[::-1]
    tile(k)[:] = np.pad(np.clip(rgba*(*hue,1),0,255),((4,4),(4,4),(0,0)),mode='edge')

def model(k,name):
    points,normal,uv,edges,ids = [],[],[],{},[]
    for line in (source/'OBJ'/(name+'.obj')).read_text().splitlines():
        tag,*args = line.split() or ['']
        if tag in ('v','vn','vt'):
            {'v':points, 'vn':normal, 'vt':uv}[tag].append(list(map(float,args)))
        elif tag=='usemtl':
            mat = {'Bark':0,'Birch_Bark':1}.get(args[0],2+k%2 if k<4 else k)
        elif tag=='f':
            face=[]
            for corner in args:
                a,b,c=(int(v)-1 for v in corner.split('/'))
                face.append(edges.setdefault((a,b,c,mat),len(edges)))
            for j in range(2,len(face)):
                ids.extend([face[0],face[j-1],face[j]])
    p = np.array(points)
    p[:,1] -= p[:,1].min()
    p /= p[:,1].max()
    width = (.74 if k<4 else .80 if k==7 else .99)
    p[:,[0,2]] *= width
    p[:,1] -= .018
    vertices=[]
    uv=np.array(uv)
    low,span=uv.min(0),np.ptp(uv,axis=0)
    for a,b,c,m in edges:
        n=normal[c]*np.array([1,width,1])
        q=uv[b]
        if m<2: q=(q-low)/span
        coord=(np.array([m%4,m//4])+(4+np.clip(q,0,1)*(size-8))/size)/4
        vertices.append([*p[a],*list(n/np.linalg.norm(n)),*coord])
    return np.array(vertices,'<f4'),np.array(ids,'<u2')

ctx=gl.create_standalone_context(backend='egl')
shader=ctx.program(vertex_shader="""#version 330
in vec3 p,n;in vec2 uv;out vec2 st;out vec3 N;
void main(){gl_Position=vec4(p.x/.63,(p.y-.48)/.54,p.z,1);st=uv;N=n;}
""",fragment_shader="""#version 330
uniform sampler2D tex;in vec2 st;in vec3 N;out vec4 color;
void main(){color=texture(tex,st);if(color.a<.38)discard;
color=vec4(color.rgb*(.88+.27*abs(dot(normalize(N),normalize(vec3(.45,.82,.25))))),1.);}
""")
target=ctx.simple_framebuffer((size*2,size*2),components=4)
target.use()
tex=ctx.texture((size*4,size*4),4,atlas.tobytes())
tex.use()
ctx.enable(gl.DEPTH_TEST)
data=io.BytesIO()
for i,name in enumerate(names):
    vertices,indices=model(i,name)
    print(name,len(vertices),len(indices)//3,vertices[:,:3].min(0),vertices[:,:3].max(0))
    assert np.isfinite(vertices).all() and len(vertices)<65536
    target.clear()
    mesh=ctx.vertex_array(shader,[(ctx.buffer(vertices),'3f 3f 2f','p','n','uv')],ctx.buffer(indices),index_element_size=2)
    mesh.render()
    pixels=Image.frombytes('RGBA',target.size,target.read(components=4))
    tile(8+i)[:]=np.asarray(pixels.resize((size,size),Image.Resampling.LANCZOS))
    # Two crossed planes. The card's UV framing is identical to the projection above.
    card=[]
    for x,z in [(1,0),(0,1)]:
        for u,v in [(0,0),(1,0),(1,1),(0,1)]:
            r=.63*.968*(2*u-1)
            card.append([x*r,1.08*(.016+.968*v)-.06,z*r,0,1,0,(i%4+.016+.968*u)/4,(2+i//4+.016+.968*v)/4])
    for v,f in [(vertices,indices),(np.array(card,'<f4'),np.array([0,1,2,0,2,3,4,5,6,4,6,7],'<u2'))]:
        data.write(struct.pack('<ii',len(v),len(f))+v.tobytes()+f.tobytes())
(out/'InletTrees.bytes').write_bytes(gzip.compress(data.getvalue(),mtime=0))
Image.fromarray(atlas[::-1]).save(out/'InletCanopy.bytes',format='PNG',optimize=True)
