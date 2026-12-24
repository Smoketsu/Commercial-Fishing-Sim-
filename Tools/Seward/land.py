# Writes Assets/Minnow/Core/SoundingLand.Data.cs: Seward's land, mountains, shore, homes and trees, for SoundingLand.cs.
# python3 land.py DATA_FOLDER OUTPUT.cs      DATA_FOLDER as for chart.py. Reads open elevation tiles from the network.
# All positions are chart metres (see chart.py: chart east is Seward's south), heights are metres from mean high water.
import base64,io,json,math,sys,urllib.request,zlib,numpy as np
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
from pydelatin import Delatin
from scipy.ndimage import grey_opening,median_filter,distance_transform_edt as edt,gaussian_filter,map_coordinates,maximum_filter
from shapely import contains_xy,transform,union_all
from shapely.geometry import Point,Polygon,shape
from shapely.strtree import STRtree
data,out=sys.argv[1:3]
LA,LO=60.108,-149.44;kx=111320*math.cos(math.radians(LA));ky=111400 # origin in degrees, metres in one degree
TURN_E,TURN_N=1531,5                               # as in chart.py
to=lambda g:transform(g,lambda a:np.c_[TURN_E-(a[:,1]-LA)*ky,(a[:,0]-LO)*kx+TURN_N])
load=lambda n:[(o,to(shape(o['g']))) for o in json.load(open(f'{data}/{n}.json'))]
rng=np.random.default_rng(5)
def tiles(Z,w,s,e,n):
    """Open elevation tiles: heights with their columns' longitudes and rows' latitudes."""
    N=2**Z;tx=lambda lo:int((lo+180)/360*N);ty=lambda la:int((1-math.asinh(math.tan(math.radians(la)))/math.pi)/2*N)
    x0,x1,y0,y1=tx(w),tx(e),ty(n),ty(s);D=np.zeros(((y1-y0+1)*256,(x1-x0+1)*256))
    def g(t):return t,np.array(Image.open(io.BytesIO(urllib.request.urlopen(f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{Z}/{t[0]}/{t[1]}.png',timeout=30).read())).convert('RGB')).astype(float)
    with ThreadPoolExecutor(8) as p:
        for (x,y),a in p.map(g,[(x,y) for x in range(x0,x1+1) for y in range(y0,y1+1)]):D[(y-y0)*256:(y-y0+1)*256,(x-x0)*256:(x-x0+1)*256]=a[...,0]*256+a[...,1]+a[...,2]/256-32768
    return D,(x0+(np.arange(D.shape[1])+.5)/256)/N*360-180,np.degrees(np.arctan(np.sinh(np.pi*(1-2*(y0+(np.arange(D.shape[0])+.5)/256)/N))))
ocean=union_all([g.buffer(0) for o,g in load('water') if o['sub']=='ocean'])
infra=load('infrastructure')
arms=[g.buffer(1) for o,g in infra if o['cls']=='breakwater' and (g.centroid.x<900 and g.centroid.y>330)] # the two rock arms, built by SoundingArt
arm=union_all(arms)
sv=np.load(f'{data}/survey.npz')
def height(E,N,t,blur):
    """Height at chart points: the survey where it reaches, fading into the open tiles t."""
    x,y=N-TURN_N,TURN_E-E;D,lo,la=t
    far=map_coordinates(gaussian_filter(D,blur),[np.interp(y/ky+LA,la[::-1],np.arange(len(la))[::-1]),np.interp(x/kx+LO,lo,np.arange(len(lo)))],order=1)-2.9
    i=np.interp(y,sv['Y'],np.arange(len(sv['Y'])));j=np.interp(x,sv['X'],np.arange(len(sv['X'])))
    ok=(x>sv['X'][0])&(x<sv['X'][-1])&(y>sv['Y'][0])&(y<sv['Y'][-1])&(map_coordinates(sv['bad'].astype(float),[i,j],order=0)<.5)
    S=abs(E[0,1]-E[0,0]);w=np.clip(edt(np.pad(ok,1,mode='edge'))[1:-1,1:-1]*S/300,0,1)
    return w*map_coordinates(gaussian_filter(sv['G'],max(.6,S/12)),[i,j],order=1)+(1-w)*far,ok
# Ground kinds, in the order of SoundingLand.Tint.
FOREST,BRUSH,RUST,ROCK,SNOW,GRASS,YARD,ROAD,MUD,LAKE=range(10)
def kinds(H,S,sea):
    """Kind of ground by height and steepness, as on Seward's mountains in summer."""
    a,b=np.gradient(gaussian_filter(H,max(1,20/S)),S);sl=np.hypot(a,b)
    n=sum(gaussian_filter(rng.normal(size=H.shape),max(.6,k/S))*(k/S if k/S>1 else 1)*w for k,w in((250,1.6),(90,1),(35,.6)));up=H+n/n.std()*55
    K=np.full(H.shape,FOREST);K[up>330]=BRUSH;K[up>560]=RUST;K[(up>700)|((sl>1.05)&(up>260))]=ROCK
    K[(up-sl*330>640)]=SNOW;K[sea]=MUD;return K,sl
def tin(H,x0,y0,S,err,keep):
    """Few triangles that follow H within err metres; keep says which corners matter."""
    t=Delatin(H.astype('f4')[::-1].copy(),max_error=err);v=t.vertices;f=t.triangles
    f=f[keep(v[f].mean(1))];u=np.unique(f);k=np.zeros(len(v),int);k[u]=np.arange(len(u));v=v[u];f=k[f]
    p=v[:,:2]*S+[x0,y0];a,b,c=(p[f[:,i]] for i in range(3))
    u_,w_=b-a,c-a;down=u_[:,0]*w_[:,1]-u_[:,1]*w_[:,0]>0                       # clockwise from above is the visible side in the game
    f[down]=f[down][:,[0,2,1]];return p,v[:,2],f
pack=lambda a,t:base64.b64encode(zlib.compress(np.asarray(a).astype(t).tobytes(),9)[2:-4]).decode()
delta=lambda f:np.diff(f.ravel(),prepend=0)
# --- near: the harbor, town and first slopes
NE,NN,NS=-1200,-1700,4160                           # west edge, south edge and size of the near square, metres
FE,FN,FS=-11000,-13000,26000                          # the same for the far square
S=8;E,N=np.meshgrid(np.arange(NE,NE+NS+1,S),np.arange(NN,NN+NS+1,S))
t14=tiles(13,-149.475,60.068,-149.365,60.145);H,ok=height(E,N,t14,1)
sea=contains_xy(ocean,E,N)|contains_xy(arm,E,N)
inl=edt(~sea)*S;off=edt(sea)*S
H=np.where(sea,np.clip(np.minimum(H,-3.2-np.minimum(off,30)*.05),-60,0),np.maximum(H,1.7));H=np.where(~sea&(inl<18),np.minimum(H,2.2),H)
K,sl=kinds(H,S,sea)
W=load('water');lakes=contains_xy(union_all([g.buffer(0) for o,g in W if o['sub'] in('water','lake','pond') and 'Polygon' in g.geom_type]),E,N)&~sea
flat=(H<45)&~sea&(sl<.35);town=flat&(N>-330)
K[flat]=GRASS;K[town&(E<750)&(E>-1100)&(N>-60)&(N<900)]=YARD
wet=contains_xy(union_all([g.buffer(0) for o,g in load('land') if o['cls']=='wetland']),E,N);K[wet&~sea&(N>900)]=GRASS
roads=[(o,g) for o,g in load('segment') if o['sub']=='road' and g.geom_type=='LineString']
hard=union_all([g.buffer(5) for o,g in roads if o['cls'] not in('path','footway','track','steps')]);K[contains_xy(hard,E,N)&~sea]=ROAD;K[lakes]=LAKE
wood=(K==FOREST)&(inl>20);H+=np.where(wood,np.minimum(inl/12,7)+gaussian_filter(rng.normal(size=H.shape),1.2)*7,0) # treetops
rim=np.minimum(np.minimum(E-NE,NE+NS-E),np.minimum(N-NN,NN+NS-N)) # metres to the edge of the near square
H-=np.clip((130-rim)/130,0,1)*60*np.clip((H-40)/60,0,1)       # its hills sink under the far mountains there, so no corner sticks out
np_,nh,nf=tin(H,NE,NN,S,2.6,lambda c:(c[:,2]>-3000))
# --- far: the bay's mountains
S2=104;E2,N2=np.meshgrid(np.arange(FE,FE+FS+1,S2),np.arange(FN,FN+FS+1,S2))
t10=tiles(11,-149.70,60.00,-149.18,60.24);H2,_=height(E2,N2,t10,1)
calm=grey_opening(H2,7)                            # H2 without anything narrower than 700 m
H2=np.where((H2-calm>25)&(calm<np.where(H2-calm>60,130,40)),calm,H2)         # the open tiles hold false towers on the bay and the river flats; they go
mid=median_filter(H2,9);H2=np.where((mid<330)&(H2-mid>45),mid,H2) # the same for false towers on the low hills up the valley
box=(E2>-2300)&(E2<13000)&(N2>-1500)&(N2<8400);sea2=np.where(box,contains_xy(ocean,E2,N2),H2<12)
H2=np.where(sea2,-30,np.maximum(H2,2));K2,_=kinds(H2,S2,sea2)
rim=np.minimum(np.minimum(E2-FE,FE+FS-E2),np.minimum(N2-FN,FN+FS-N2)) # metres to the edge of the map, where the land sinks out of sight
H2=np.where(sea2,H2,np.where(rim<4000,-30+(H2+30)*np.clip(rim/4000,0,1)**.7,H2))
inside=(E2>NE+90)&(E2<NE+NS-90)&(N2>NN+90)&(N2<NN+NS-90);deep=(E2>NE+260)&(E2<NE+NS-260)&(N2>NN+260)&(N2<NN+NS-260)
H2=np.where(deep,np.minimum(H2-60,-20),np.where(inside,H2-15,H2)) # hides under the near square; just inside its edge only a little, or a dark cliff shows behind the near hills
fp,fh,ff=tin(H2,FE,FN,S2,11,lambda c:c[:,2]>-29.9)
# --- shore line, with rock or beach, clockwise pieces
line=[]
for q in getattr(ocean.boundary,'geoms',[ocean.boundary]):
    q=q.simplify(1).segmentize(11);c=np.array(q.coords);use=(c[:,0]>-1100)&(c[:,0]<2900)&(c[:,1]>-1600)&(c[:,1]<2400);run=[]
    for p,u in zip(c,use):
        if u and arm.distance(Point(p))>3:run.append(p)
        else:
            if len(run)>1:line.append(np.array(run))
            run=[]
    if len(run)>1:line.append(np.array(run))
side=[]                                            # every piece runs with the land on its left
for r in line:
    k=len(r)//2;d=r[k]-r[k-1];d=d/(np.hypot(*d)+1e-9);m=(r[k]+r[k-1])/2;side.append(r if not ocean.contains(Point(m[0]-d[1]*1.5,m[1]+d[0]*1.5)) else r[::-1])
rocky=lambda p:0 if(p[0]>815 or p[1]>930) else 1
SH=np.concatenate([np.c_[r,[rocky(p) for p in r],[1]+[0]*(len(r)-1)] for r in side])
# --- homes on real residential streets; each home is a guess, the map has only a few
have=[(o,g) for o,g in load('building') if g.geom_type=='Polygon'];block=[g.buffer(3) for o,g in have]+[hard]+[g for o,g in infra if o['cls']=='parking' and g.geom_type=='Polygon']
tree=STRtree(block);homes=[];at=lambda x,y:(int(round((y-NN)/S)),int(round((x-NE)/S)))
ins=lambda x,y,m=20:NE+m<x<NE+NS-m and NN+m<y<NN+NS-m
for o,g in have:
    c=g.centroid
    if not ins(c.x,c.y) or ocean.distance(g)<90:continue
    q=np.array(g.minimum_rotated_rectangle.exterior.coords)[:4];l,w=math.dist(q[0],q[1]),math.dist(q[1],q[2]);a=math.atan2(*(q[1]-q[0])[::-1])
    homes.append((c.x,c.y,H[at(c.x,c.y)],a,l,w,5 if g.area<500 else 7))
cell={}
for o,g in roads:
    if o['cls']!='residential':continue
    s=9.
    while s<g.length-6:
        p=g.interpolate(s);q=g.interpolate(min(s+1,g.length));dx,dy=q.x-p.x,q.y-p.y;m=math.hypot(dx,dy) or 1;dx/=m;dy/=m
        for d in(-1,1):
            if rng.random()>.84:continue
            b=rng.uniform(13,17);x,y=p.x-dy*d*b,p.y+dx*d*b;l,w=rng.uniform(9.6,14.4),rng.uniform(7.2,9.6)
            if not ins(x,y):continue
            i=at(x,y)
            if sea[i] or lakes[i] or inl[i]<25 or sl[i]>.4 or H[i]>60:continue
            P=Point(x,y).buffer(6.5);k=(int(x//16),int(y//16))
            if any(math.dist((x,y),z)<15.5 for a in(-1,0,1) for c in(-1,0,1) for z in cell.get((k[0]+a,k[1]+c),[])) or any(block[z].intersects(P) for z in tree.query(P)):continue
            cell.setdefault(k,[]).append((x,y));homes.append((x,y,H[i],math.atan2(dy,dx)+(math.pi/2 if rng.random()<.35 else 0),l,w,3 if rng.random()<.65 else 5.6))
        s+=rng.uniform(15,19)
homes=np.array(homes)
# --- single trees: thick along the forest's lower edge and near the water, a few between the homes
trees=[];edge=edt(wood)*S
cand=np.argwhere(wood&(edge<70)&(H<260)&(E>-900)&(E<2700)&(N>-900));rng.shuffle(cand);cand=cand[:5200]
for i,j in cand:trees.append((E[i,j]+rng.uniform(-4,4),N[i,j]+rng.uniform(-4,4),H[i,j]-6,rng.uniform(13,24)))
cand=np.argwhere((K==GRASS)&(inl>25)&(H>2.4)&(N<350)&(E>-1000));rng.shuffle(cand)
for i,j in cand:
    x,y=E[i,j]+rng.uniform(-4,4),N[i,j]+rng.uniform(-4,4);k=(int(x//16),int(y//16))
    if len(trees)>=6400:break
    if N[i,j]>40 and E[i,j]<800 or hard.contains(Point(x,y)) or any(math.dist((x,y),z)<8 for a in(-1,0,1) for c in(-1,0,1) for z in cell.get((k[0]+a,k[1]+c),[])):continue
    trees.append((x,y,H[i,j]-.3,rng.uniform(6,15)))
trees=np.array(trees)
q=lambda v,lo,st:np.clip(np.rint((v-lo)/st),0,65535)
D={'NearPoint':pack(np.c_[q(np_[:,0],NE,.1),q(np_[:,1],NN,.1),q(nh,-100,.05)].ravel(),'<u2'),'NearFace':pack(delta(nf),'<i4'),
 'FarPoint':pack(np.c_[q(fp[:,0],FE,.5),q(fp[:,1],FN,.5),q(fh,-100,.05)].ravel(),'<u2'),'FarFace':pack(delta(ff),'<i4'),
 'Shore':pack(np.c_[q(SH[:,0],NE,.1),q(SH[:,1],NN,.1),SH[:,2]+2*SH[:,3]].ravel(),'<u2'),
 'Homes':pack(np.c_[q(homes[:,0],NE,.1),q(homes[:,1],NN,.1),q(homes[:,2],-100,.05),q(homes[:,3]%(2*math.pi),0,.0001),homes[:,4]*10,homes[:,5]*10,homes[:,6]*10].ravel(),'<u2'),
 'Trees':pack(np.c_[q(trees[:,0],NE,.1),q(trees[:,1],NN,.1),q(trees[:,2],-100,.05),trees[:,3]*10].ravel(),'<u2'),
 'NearKind':pack(K[:520,:520],'u1'),'FarKind':pack(K2[:250,:250],'u1')}
text='''// Generated by Tools/Seward/land.py. Change that script, not this file.
// Heights: USGS Data Series 374 and Terrain Tiles on AWS. Shore, streets and buildings: Overture Maps, OpenStreetMap contributors.
namespace Minnow
{
    public sealed partial class SoundingLand
    {
        // Squares the two maps cover: west edge, south edge and size, chart metres.
        const float NearE=%d,NearN=%d,NearSize=%d,FarE=%d,FarN=%d,FarSize=%d;
        const int NearCells=520,FarCells=250; // Numbers along one side of NearKind and FarKind.
        // Packed tables: whole numbers, deflated, as base 64 text. SoundingLand.cs unpacks them.
%s
    }
}
'''%(NE,NN,NS,FE,FN,FS,'\n'.join(f'        const string {k}="{v}";' for k,v in D.items()))
open(out,'w').write(text)
print('near',len(nf),'far',len(ff),'shore points',len(SH),'homes',len(homes),'trees',len(trees),'file kB',len(text)//1024,{k:len(v)//1024 for k,v in D.items()})
