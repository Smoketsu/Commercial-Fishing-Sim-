# Writes Assets/Minnow/Core/SoundingWater.cs from Seward's real shoreline, docks and sea floor.
# python3 chart.py DATA_FOLDER OUTPUT.cs
# DATA_FOLDER holds water.json and infrastructure.json (Overture Maps, OpenStreetMap contributors)
# and survey.npz (USGS Data Series 374: G heights in metres from mean high water, X and Y model metres, bad = no data).
import json,math,sys,numpy as np
from scipy.ndimage import distance_transform_edt,gaussian_filter,map_coordinates
from shapely import contains_xy,transform,union_all
from shapely.geometry import LineString,Point,box,shape
from skimage.graph import route_through_array
data,out=sys.argv[1:3]
LA,LO=60.108,-149.44                               # origin of the data in degrees
kx=111320*math.cos(math.radians(LA));ky=111400     # metres in one degree east and north
W,H=2000,1500                                      # chart size, metres
# The chart is turned: its east is Seward's south and its north is Seward's east.
# That puts the fish plant's long dock exactly where every region has its pier, with open sea to the chart's east.
TURN_E,TURN_N=1531,5                               # chart east = TURN_E - y, chart north = x + TURN_N
to=lambda g:transform(g,lambda a:np.c_[TURN_E-(a[:,1]-LA)*ky,(a[:,0]-LO)*kx+TURN_N])
load=lambda n:[(o,to(shape(o['g']))) for o in json.load(open(f'{data}/{n}.json'))]
chart=box(0,0,W,H)
ocean=union_all([g.buffer(0) for o,g in load('water') if o['sub']=='ocean'])
infra=load('infrastructure')
walls=[g.buffer(0) for o,g in infra if o['cls']=='breakwater']            # rock walls, part of the shore
near=[(o,g) for o,g in infra if o['cls']=='pier' and g.intersects(chart)]
docks=[g.buffer(0) for o,g in near if g.geom_type=='Polygon' and g.area>120 and o['n']!='Fuel Float']
docks+=[g.buffer(4.5,cap_style='flat') for o,g in near if o['n']=='Seward Coal Terminal Dock']
marks=[(g.centroid.x,g.centroid.y,round(math.sqrt(g.area/math.pi)+1.2,1)) for o,g in near if g.geom_type=='Polygon' and g.area<=60 and 460<g.centroid.x<1000]
side={'X Float','Z Float','G Float','Q Float'}                            # boats lie along these; on the others they lie across
known=lambda o:(o['n'] or '').endswith('Float') and o['n'] not in('Fuel Float',)
floats=[g.buffer(4 if o['n']=='G Float' else 8 if o['n'] in side else 10,cap_style='flat') for o,g in near if g.geom_type=='LineString' and known(o)]
floats+=[g.buffer(3,cap_style='flat') for o,g in near if g.geom_type=='LineString' and not known(o) and o['n']!='Seward Coal Terminal Dock']
floats+=[g.buffer(1) for o,g in near if o['n']=='Fuel Float']
parts=lambda g:[p for p in getattr(g,'geoms',[g]) if p.geom_type=='Polygon']
land=[p for p in parts(union_all([chart.difference(ocean)]+walls).buffer(.5).buffer(-.5).simplify(1.5).intersection(chart)) if p.area>30]
land=[p.exterior for p in land]                                          # ponds inside the land do not matter to a boat
dock=[p.exterior for p in parts(union_all(docks).simplify(1).intersection(chart)) if p.area>30]
flo=[p.exterior for p in parts(union_all(floats).simplify(1).intersection(chart)) if p.area>10]
solid=union_all([shape({'type':'Polygon','coordinates':[list(r.coords)]}) for r in land+dock+flo]+[Point(m[0],m[1]).buffer(m[2]) for m in marks])
S=4;gx=np.arange(S/2,W,S);gy=np.arange(S/2,H,S);XX,YY=np.meshgrid(gx,gy)  # search grid for the routes
gap=np.minimum(distance_transform_edt(~contains_xy(solid,XX,YY))*S,np.minimum(np.minimum(XX,W-XX),np.minimum(YY,H-YY)))
clear=lambda x,y:min(solid.distance(Point(x,y)),x,W-x,y,H-y)
def route(goal):
    c=1+np.where(gap<16,1e4,0)+900/np.maximum(gap,1)**1.6                 # stay well off, but do not wander
    p,_=route_through_array(c,(int(300/S),int(225/S)),(int(goal[1]/S),int(goal[0]/S)),geometric=True)
    p=[(225,300)]+[(gx[j],gy[i]) for i,j in p[2:]]+[goal]
    keep=[p[0]];i=0
    while i<len(p)-1:                                                      # fewest turns that keep the distance
        j=len(p)-1
        while j>i+1:
            l=LineString([p[i],p[j]]);need=min(min(clear(*q) for q in p[i:j+1])-3,45)
            if solid.distance(l)>=max(need,11):break
            j-=1
        keep.append(p[j]);i=j
    return keep
goals={'Down the town shore':(1900,520),'Middle of the bay':(1900,1050),'Off the mud flats':(1000,1330)}
routes={n:route(g) for n,g in goals.items()}
sv=np.load(f'{data}/survey.npz');D=25                                     # sea floor table step, metres
ex,ny=np.meshgrid(np.arange(0,W+1,D),np.arange(0,H+1,D));x,y=ny-TURN_N,TURN_E-ex
z=-map_coordinates(gaussian_filter(sv['G'],1),[np.interp(y,sv['Y'],np.arange(len(sv['Y']))),np.interp(x,sv['X'],np.arange(len(sv['X'])))],order=1)
z=np.clip(np.rint(z),0,250).astype(int)
f=lambda v:('%.1f'%v).rstrip('0').rstrip('.')+('f' if '.' in ('%.1f'%v).rstrip('0').rstrip('.') else '')
pt=lambda q:f'P({f(q[0])},{f(q[1])})'
def rows(rings):
    o=[]
    for r in rings:
        c=[pt(q) for q in list(r.coords)[:-1]]
        o.append('            new[]{'+(',\n                '.join(','.join(c[i:i+9]) for i in range(0,len(c),9)))+'}')
    return ',\n'.join(o)
body=open(__file__.replace('chart.py','SoundingWater.template')).read()
for k,v in dict(LAND=rows(land),DOCKS=rows(dock),FLOATS=rows(flo),MARKS=',\n            '.join(','.join(f'new Mark({f(a)},{f(b)},{f(c)})' for a,b,c in marks[i:i+5]) for i in range(0,len(marks),5)),
    NAMES=','.join(f'"{n}"' for n in routes),ROUTES=',\n'.join('            new[]{Harbor.Berth,'+','.join(pt(q) for q in r[1:])+'}' for r in routes.values()),
    FLOOR=',\n            '.join(','.join(map(str,r)) for r in z),STEP=str(D),COLS=str(z.shape[1])).items():body=body.replace('@'+k+'@',v)
open(out,'w').write(body)
print('shore pieces',len(land),'points',sum(len(r.coords) for r in land),'docks',len(dock),'floats',len(flo),'marks',len(marks),'berth gap',round(clear(225,300),1))
for n,r in routes.items():print(n,len(r),'turns, tightest',round(min(solid.distance(LineString(r[i:i+2])) for i in range(len(r)-1)),1),'depth',[int(z[round(q[1]/D),round(q[0]/D)]) for q in r])
if len(sys.argv)>3:
    import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
    fig,a=plt.subplots(figsize=(14,10.5));a.contourf(ex,ny,z,levels=[0,3,8,20,50,100,150,250],cmap='Blues')
    for rs,c in((land,'#7a8a5a'),(dock,'#5a4a3a'),(flo,'#c9b98f')):
        for r in rs:a.fill(*r.xy,c)
    for m in marks:a.add_patch(plt.Circle(m[:2],m[2],color='k'))
    for n,r in routes.items():a.plot(*zip(*r),lw=2,label=n)
    a.plot(225,300,'r*',ms=14,label='Berth');a.add_patch(plt.Rectangle((130,283),83.7,34,fill=False,ec='r'));a.legend();a.set_xlim(0,W);a.set_ylim(0,H);a.set_aspect('equal');fig.savefig(sys.argv[3],dpi=80,bbox_inches='tight')
