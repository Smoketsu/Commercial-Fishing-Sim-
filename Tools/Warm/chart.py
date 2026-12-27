# Squeezes the real Kāneʻohe Bay (Oʻahu, Hawaii) into a 2,000 x 1,500 m game chart, then checks that a boat can sail it.
# python3 chart.py DATA_FOLDER OUT_FOLDER [CODE.cs]
# DATA_FOLDER holds dem.npz (NOAA CUDEM heights) and infrastructure.json, water.json (Overture Maps, OpenStreetMap contributors).
# and ../maps/satellite-2026-06-13.png (Copernicus Sentinel-2), which tells sand from coral.
# OUT_FOLDER receives chart.json (shapes, depths, routes, places) and chart.png (the picture). Stops with an error if a check fails.
# CODE.cs, if given, is Assets/Minnow/Core/NoioBay.Data.cs. It is only written when every check passes.
#
# How it is squeezed: everything within some 150 m of the pier keeps its true size. Farther out, distances shrink smoothly to about
# a quarter. Nothing changes places and the depths stay true, except where DUG lists water that is dredged for the game.
import json,math,os,sys,numpy as np
from scipy.ndimage import distance_transform_edt,gaussian_filter,map_coordinates
from shapely import contains_xy,transform,union_all
from shapely.geometry import LineString,MultiPolygon,Point,Polygon,box,shape
from skimage.graph import route_through_array
from skimage.measure import find_contours
data,out=sys.argv[1:3];code_file=sys.argv[3] if len(sys.argv)>3 else None
W,H=2000,1500                                      # chart size, metres
BE,BN=225,300                                      # the berth on the chart, the same in every region, metres east and north
LA,LO=21.44313,-157.81056                          # origin of the real measurements, degrees north and east
KX,KY=111320*math.cos(math.radians(LA)),110720     # metres in one degree east and north
TURN=math.radians(53)                              # chart east is this true bearing: the pier's long arm and the old boats' way out both lie along it
S,C=math.sin(TURN),math.cos(TURN)
OE,ON=72+58*S,95+58*C                              # the berth in metres east and north of the origin: just past the pier's bent end

# --- The squeeze. u, v: chart metres east and north of the berth. U, V: the same place in real metres. ---
def grow(q,a,ramp,end,far):
    # q: chart distance. Real distance is equal up to a, then grows faster over ramp metres, then steadily, and is far at end.
    k=(far-end)/(end-a-ramp/2)                     # extra real metres for each chart metre once the ramp is over
    return q+k*np.where(q<a,0,np.where(q<a+ramp,(q-a)**2/(2*ramp),q-a-ramp/2))
def real(E,N):
    # E,N: chart metres. Returns U,V.
    u,v=np.asarray(E,float)-BE,np.asarray(N,float)-BN
    V=np.where(v>0,grow(np.maximum(v,0),130,250,H-BN,4000),-grow(np.maximum(-v,0),90,120,BN,1350))
    near=np.where(u>0,grow(np.maximum(u,0),130,350,W-BE,7300),u)          # east-west beside the pier: true size first
    even=np.where(u>0,u*7300/(W-BE),u*4)                                  # east-west far north or south of it: squeezed evenly, so reefs stay round
    t=np.clip((np.abs(V)-150)/900,0,1);t=t*t*(3-2*t)                      # 0 beside the pier, 1 from 1,050 real metres on
    return near*(1-t)+even*t,V
dem=np.load(f'{data}/dem.npz');z=np.where(np.isnan(dem['z']),-900,dem['z']) # heights in metres, sea floor below 0. NaN is deep sea
west,south,east,north=dem['b']                     # edges of dem in degrees
def height(E,N,out='constant'):
    # Real height in metres at chart point E,N. out: 'constant' is deep sea past the edge of the data, 'nearest' the last height there.
    U,V=real(E,N);x,y=OE+U*S-V*C,ON+U*C+V*S        # metres east and north of the origin
    return map_coordinates(z,[(north-(LA+y/KY))/(north-south)*z.shape[0]-.5,(LO+x/KX-west)/(east-west)*z.shape[1]-.5],order=1,mode=out,cval=-900)

# --- Shapes a boat would hit ---
def flat(g):
    # A real shape in degrees as metres east and north of the berth, turned like the chart.
    def f(a):
        x,y=(a[:,0]-LO)*KX-OE,(a[:,1]-LA)*KY-ON
        return np.c_[x*S+y*C,y*S-x*C]
    return transform(shape(g),f)
load=lambda n:[(o['n'] or '',flat(o['g'])) for o in json.load(open(f'{data}/{n}.json'))]
STEP=2;PAD=60                                      # metres between samples for the shoreline, and how far it is traced past the chart's edge
ax,ay=np.arange(-PAD,W+PAD+1,STEP),np.arange(-PAD,H+PAD+1,STEP);hi=gaussian_filter(height(*np.meshgrid(ax,ay)),1.2) # smoothed heights round the chart
chart=box(0,0,W,H)
def traced(level):
    # Outlines of everything higher than level metres.
    hold=np.pad(hi,1,constant_values=-99);p=[]     # a rim of water closes outlines at the edge
    for r in find_contours(hold,level):
        if len(r)>3:p.append(Polygon(np.c_[(r[:,1]-1)*STEP-PAD,(r[:,0]-1)*STEP-PAD]).buffer(0))
    p.sort(key=lambda g:-g.area);g=Polygon()
    for q in p:g=g.difference(q) if g.contains(q.representative_point()) else g.union(q)
    return g
dock=next(g for n,g in load('infrastructure') if 'State Pier' in n)
dock=transform(dock,lambda a:a+[BE,BN])            # true size: it lies wholly inside the unsqueezed part
# The game needs these two in every region: the pier the crew walks on and the quay beside it.
dock=union_all([dock,box(130,283,213.68,317),box(100,326,187,350)]).buffer(0)
land=traced(.45).difference(dock.buffer(3))        # the shore: .45 m above mean sea level, about the highest tide here
# The old fishpond behind its wall is closed water, so for a boat it is land.
gu,gv=np.meshgrid(np.arange(-300,1200,4),np.arange(-60,700,4))              # a grid of chart points, to find where a real point goes
pond=next(g for n,g in load('water') if 'Fishpond' in n and g.area>1e5)
RU,RV=real(gu,gv);inpond=contains_xy(pond.buffer(14),RU,RV)                 # 14: the wall round it, real metres
pondc=union_all([box(a-2,b-2,a+2,b+2) for a,b in zip(gu[inpond],gv[inpond])]).buffer(3).buffer(-3)
parts=lambda g:[p for p in getattr(g,'geoms',[g]) if p.geom_type=='Polygon']
land=[Polygon(p.exterior) for p in parts(union_all([land,pondc]).buffer(1).buffer(-1).simplify(1.2).intersection(chart)) if p.area>60]
solid=union_all(land+[dock])

# --- Depth. DUG: ways made deeper than they are. Points, half width of the bottom in metres, depth in metres. ---
DUG=[([(225,300),(236,365),(262,440),(330,500)],24,6),                      # the harbor's way in. The real one is dredged too
     ([(770,410),(930,455),(1130,440),(1300,395),(1450,400)],34,7)]          # Sampan Channel over the outer reef. Really 3 to 6 m deep
def depth(E,N):
    # Water depth in metres at chart point E,N, away from the shore.
    d=np.maximum(-height(E,N),.35)                 # reef flats keep a foot of water. A boat runs aground on them, it does not hit a wall
    for line,half,deep in DUG:
        g=LineString(line);far=np.array([g.distance(Point(p)) for p in zip(np.ravel(E),np.ravel(N))]).reshape(np.shape(E)) # metres from the middle of the way
        d=np.maximum(d,deep-np.maximum(far-half,0)*.45)                      # .45: how steep its sides are
    return np.minimum(d,250)
D=10                                               # metres between two depths in the table
ex,ny=np.meshgrid(np.arange(0,W+1,D),np.arange(0,H+1,D));floor=depth(ex,ny)
code=np.rint(np.sqrt(floor)*16).astype(int)        # stored as one byte: 16 times the root, fine in the shallows and coarse in the deep
assert code.max()<=255
def sound(E,N):
    # Depth the game will read: the table blended between its four nearest numbers, and a beach that shelves from the natural shore.
    d=map_coordinates((code/16)**2,[[N/D],[E/D]],order=1)[0]
    p=Point(E,N);return 0 if solid.contains(p) else min(d,shelve(E,N,p))
natural=MultiPolygon(land)
shelve=lambda E,N,p:.0393*natural.distance(p)**2+max(0,.5*(75-math.dist((E,N),(BE,BN)))) # the game's own rule, Shoals.Shelve

# --- Ways out. The grid search stays in water deep enough for the biggest boat, and off shallows. ---
G=4;gx,gy=np.arange(G/2,W,G),np.arange(G/2,H,G);XX,YY=np.meshgrid(gx,gy)    # search grid, metres
wet=map_coordinates((code/16)**2,[YY/D,XX/D],order=1)
free=(wet>4.6)&~contains_xy(solid,XX,YY)            # 4.6: more than twice the draft of the Northbound, the deepest boat
gap=np.minimum(distance_transform_edt(free)*G,np.minimum(np.minimum(XX,W-XX),np.minimum(YY,H-YY))) # metres to the nearest thing to avoid
def route(goal):
    cost=1+np.where(gap<16,1e4,0)+700/np.maximum(gap,1)**1.6                # keep well off, but do not wander
    p,_=route_through_array(cost,(int(BN/G),int(BE/G)),(int(goal[1]/G),int(goal[0]/G)),geometric=True)
    p=[(BE,BN)]+[(gx[j],gy[i]) for i,j in p[2:]]+[goal];keep=[p[0]];i=0
    at=lambda q:gap[min(int(q[1]/G),len(gy)-1),min(int(q[0]/G),len(gx)-1)]   # room at a point
    while i<len(p)-1:                              # fewest turns that keep the distance
        j=len(p)-1
        while j>i+1:
            n=int(math.dist(p[i],p[j])/3)+2;l=[(p[i][0]+(p[j][0]-p[i][0])*t,p[i][1]+(p[j][1]-p[i][1])*t) for t in np.linspace(0,1,n)]
            if min(map(at,l[3:] if i==0 else l))>=min(12,min(map(at,p[max(i,3):j+1]))-3):break
            j-=1
        keep.append(p[j]);i=j
    return keep
# Fishing places: what is caught, chart point, and the depth it needs in metres.
PLACES={'Sandbar edge':('nehu',(455,980),8),'Pier lagoon':('nehu',(480,560),8),
    'Channel mouth':('aku',(1690,520),35),'North birds':('aku',(1760,1150),50),'Blue water':('aku',(1880,800),80),
    'Reef edge':('mahi',(1540,860),20),'Point ledge':('ahi',(1880,330),90),
    'First ledge':('opakapaka',(1840,1010),75),'Deep ledge':('onaga',(1930,590),120)}
routes={n:route(p) for n,(k,p,d) in PLACES.items()}
os.makedirs(out,exist_ok=True)
rim=np.array([(e,0) for e in range(0,W,50)]+[(W,n) for n in range(0,H,50)]+[(e,H) for e in range(W,0,-50)]+[(0,n) for n in range(H,0,-50)]) # the chart's edge
frame=np.c_[real(rim[:,0],rim[:,1])].round().tolist()                      # the same edge in real metres from the berth, to show what fits on the chart
rings=lambda gs:[[[round(a,1),round(b,1)] for a,b in p.exterior.coords[:-1]] for p in gs]
json.dump(dict(frame=frame,land=rings(land),dock=rings(parts(dock)),step=D,cols=code.shape[1],floor=code.ravel().tolist(),routes=routes,places={n:[k,*p] for n,(k,p,d) in PLACES.items()}),open(f'{out}/chart.json','w'))

# --- Picture ---
import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
fig,a=plt.subplots(figsize=(14,10.5));fx,fy=np.meshgrid(np.arange(0,W+1,4),np.arange(0,H+1,4))
a.contourf(fx,fy,map_coordinates((code/16)**2,[fy/D,fx/D],order=1),levels=[0,.8,2,4,6,10,15,25,40,60,100,251],colors=['#f2efc8','#dff2e4','#bfe6de','#9ad7d8','#78c6d2','#57b2cc','#3b9ac2','#2480b2','#14649c','#0b4a80','#06305e'])
for p in land:a.fill(*p.exterior.xy,'#8ea06b')
for p in parts(dock):a.fill(*p.exterior.xy,'#4a3a2a')
for n,r in routes.items():a.plot(*zip(*r),lw=1.4,color='#c02020',alpha=.7)
for n,(k,p,d) in PLACES.items():a.plot(*p,'o',color='#c02020');a.annotate(f'{n} ({k})',p,xytext=(5,5),textcoords='offset points',fontsize=8)
a.plot(BE,BN,'r*',ms=12);a.set_xlim(0,W);a.set_ylim(0,H);a.set_aspect('equal');fig.savefig(f'{out}/chart.png',dpi=80,bbox_inches='tight')

# --- Checks: what the game's own test asks of every region ---
room=min(solid.distance(Point(BE,BN)),BE,BN);print('land',len(land),'berth room',round(room,1),'berth depth',round(sound(BE,BN),1),'table bytes',code.size)
bad=[]                                             # everything that is wrong, so one run shows it all
if room<=10:bad.append('berth is tight')
for n,r in routes.items():
    q=[(p[0]+(o[0]-p[0])*t,p[1]+(o[1]-p[1])*t) for p,o in zip(r,r[1:]) for t in np.linspace(0,1,int(math.dist(p,o))+2)] # a point every metre
    g=min(solid.distance(Point(p)) for p in q);d=min((sound(*p),p) for p in q);k,p,need=PLACES[n]
    print(f'{n}: {len(r)-1} legs, {len(q)} m, tightest {g:.1f} m, shallowest {d[0]:.1f} m at {d[1][0]:.0f},{d[1][1]:.0f}, depth there {sound(*p):.0f} m')
    if g<=9:bad.append(n+' is blocked')
    if d[0]<=4:bad.append(n+' is too shallow on the way')
    if sound(*p)<need:bad.append(n+' is not deep enough')
E=np.arange(0,W+1,20.);N=np.arange(0,H+1,20.);U,V=real(*np.meshgrid(E,N))
if (np.diff(U,axis=1)<=0).any() or (np.diff(V,axis=0)<=0).any():bad.append('the squeeze folds the map')
if bad:sys.exit('FAILED: '+'; '.join(bad))
print('all checks passed')

# --- The game's file ---
if code_file:
    import base64,zlib
    from PIL import Image
    from scipy.ndimage import distance_transform_edt as nearest
    GE,GN,GS,GC,GR=-1000,-900,20,201,166           # the drawn ground: west and south edge, metres between numbers, columns and rows. Wider than the chart, or the sea floor would end at its edge
    E2,N2=np.meshgrid(GE+GS*np.arange(GC),GN+GS*np.arange(GR));lie=gaussian_filter(height(E2,N2,'nearest'),.8)
    lie=np.clip(lie,-250,400);U2,V2=real(E2,N2)
    # Satellite picture: green light over shallow water is strong on sand and weak on coral. Clouds are filled from beside them.
    sat=np.asarray(Image.open(f'{data}/../maps/satellite-2026-06-13.png').convert('RGB')).astype(float)
    SW,SS,SE,SN=-157.88,21.40,-157.75,21.54        # its edges, degrees
    x,y=OE+U2*S-V2*C,ON+U2*C+V2*S
    row,col=(SN-(LA+y/KY))/(SN-SS)*sat.shape[0],((LO+x/KX)-SW)/(SE-SW)*sat.shape[1]
    r,g,b=(map_coordinates(gaussian_filter(sat[:,:,i],1),[row,col],order=1,cval=-1) for i in range(3))
    cloud=(r>150)|(g<0)                             # no shallow water here is that red. Below 0: outside the picture. exp: light lost in the water over the bottom
    sand=np.clip((g*np.exp(.06*np.clip(-lie,0,9))-75)/110,0,1);i,j=nearest(cloud,return_distances=False,return_indices=True) if cloud.any() else np.indices(cloud.shape)
    sand=sand[i,j]
    deep=np.clip((-lie-4)/5,0,1);sand=sand*(1-deep)+.55*deep # below some 9 m the picture shows no bottom, so it is half and half
    # Mud: the lagoon floor, which is deep water with the sandbar between it and the open sea. Real metres east of the berth.
    bar=np.interp(V2,[-1500,0,1500,3000,5000],[2300,2000,1700,1300,900]);mud=np.clip((-lie-3)/4,0,1)*np.clip((bar-U2)/300,0,1)
    # The Koʻolau ridge at true size, some 5 km behind the pier. It is not squeezed, so it stands as high in the sky as it does from the real pier.
    RE,RN,RS,RC,RR=-5550,-4700,50,92,351            # its west and south edge in chart metres, metres between numbers, columns and rows. It ends at GE, where the drawn ground begins
    RU,RV=np.meshgrid(RE-BE+RS*np.arange(RC),RN-BN+RS*np.arange(RR)) # real metres east and north of the berth, turned like the chart
    x,y=OE+RU*S-RV*C,ON+RU*C+RV*S
    ridge=map_coordinates(gaussian_filter(z,1.5),[(north-(LA+y/KY))/(north-south)*z.shape[0]-.5,(LO+x/KX-west)/(east-west)*z.shape[1]-.5],order=1,cval=-900)
    ridge=ridge*np.interp(RV,[-5000,-3500],[.25,1])  # the survey ends in the south, so the ridge dies away there
    crest=np.argmax(ridge,axis=1)[:,None]           # column of the highest place in each row
    ridge=np.where(np.arange(RC)[None]<crest-8,0,np.clip(ridge+10,1,None)) # heights plus 10 m. 0: behind the crest, where nobody at sea can look
    # Breakers: where the swell from the open sea first meets a shallow reef. Traced along three depths, facing the sea, off the ways out, and in pieces with gaps.
    soft=gaussian_filter((code/16)**2,1.5);ways=[LineString([(BE,BN)]+list(r[1:])) for r in routes.values()];breakers=[];rng=np.random.default_rng(8)
    fn,fe=np.gradient(soft)                         # which way it gets deeper: north and east
    for level in (1.4,2.2,3.2):
        for r in find_contours(soft,level):
            line=LineString(np.c_[r[:,1]*D,r[:,0]*D]).simplify(3);run=[]
            q=[line.interpolate(s) for s in np.arange(0,line.length,8)]
            stop=line.length+1;left=rng.uniform(5,12)               # points of 8 m until the next gap
            for k,p in enumerate(q+[None]):
                ok=False
                if p is not None and k+1<len(q):
                    gn,ge=(map_coordinates(g,[[p.y/D],[p.x/D]],order=1)[0] for g in (fn,fe))
                    ok=520<p.x<1440 and 40<p.y<1440 and ge>.35*math.hypot(ge,gn) and min(w.distance(p) for w in ways)>70 and min(l.distance(p) for l in land)>12 and .8<map_coordinates((code/16)**2,[[p.y/D],[p.x/D]],order=1)[0]<4.2
                left-=1
                if ok and left>0:run.append((p.x,p.y));continue
                if left<=0:left=rng.uniform(5,12)
                if len(run)>=4:
                    a,b=np.array(run[0]),np.array(run[1]);m=run[0];gn,ge=(map_coordinates(g,[[m[1]/D],[m[0]/D]],order=1)[0] for g in (fn,fe))
                    d=b-a
                    if d[1]*ge-d[0]*gn<0:run.reverse()               # the sea on the right, as Surf.Trace wants it
                    breakers.append(run[1:] if level>2 else run)
                run=[]
    print('breakers',len(breakers))
    def pack(a,kind):
        t=base64.b64encode(zlib.compress(np.asarray(a).astype(kind).tobytes(),9)[2:-4]).decode() # raw deflate, as DeflateStream reads it
        return t
    num=lambda v:('%.1f'%v).rstrip('0').rstrip('.')+('f' if '.' in ('%.1f'%v).rstrip('0').rstrip('.') else '')
    pt=lambda q:f'P({num(q[0])},{num(q[1])})'
    def ring(p):
        c=[pt(q) for q in list(p.exterior.coords)[:-1]];c=[a for a,b in zip(c,c[1:]+c[:1]) if a!=b] # rounding can make two corners one
        return '            new[]{'+(',\n                '.join(','.join(c[i:i+9]) for i in range(0,len(c),9)))+'}'
    text=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'NoioBay.template')).read()
    for k,v in dict(LAND=',\n'.join(map(ring,land)),DOCKS=',\n'.join(map(ring,parts(dock))),
        NAMES=','.join(f'"{n}"' for n in routes),ROUTES=',\n'.join('            new[]{Harbor.Berth,'+','.join(pt(q) for q in r[1:])+'}' for r in routes.values()),
        BREAKERS=',\n'.join('            new[]{'+','.join(pt(q) for q in r)+'}' for r in breakers),
        STEP=str(D),COLS=str(code.shape[1]),FLOOR=pack(code,'u1'),GE=str(GE),GN=str(GN),GS=str(GS),GC=str(GC),
        LIE=pack(np.rint((lie+300)*20),'<u2'),SAND=pack(np.rint(sand*15),'u1'),MUD=pack(np.rint(mud*15),'u1'),RE=str(RE),RN=str(RN),RS=str(RS),RC=str(RC),RIDGE=pack(np.rint(ridge),'<u2')).items():text=text.replace('@'+k+'@',v)
    open(code_file,'w',newline='\n').write(text);print('wrote',code_file,len(text),'characters')
