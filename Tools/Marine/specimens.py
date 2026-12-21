"""Original parametrically sculpted meshes in metre space. Run from Tools/Marine."""
import struct, math
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.interpolate import PchipInterpolator
from PIL import Image
from math import sin, cos, pi, sqrt
out=Path('../../Assets/Minnow/Marine/Art')
names=['Mackerel','Herring','Pollock','Cod','Halibut']
# stations, dorsal height, ventral depth, beam. Coordinates in fractions of total length.
sections=[
[[0,.045,.13,.25,.39,.58,.72,.84,.9],[.004,.039,.073,.091,.092,.071,.041,.015,.012],[.009,.042,.067,.084,.086,.067,.039,.014,.012],[.002,.023,.048,.061,.065,.047,.028,.012,.007]],
[[0,.04,.12,.24,.38,.57,.70,.82,.87],[.006,.039,.068,.085,.09,.072,.049,.023,.021],[.008,.043,.075,.093,.096,.075,.043,.021,.019],[.002,.018,.033,.044,.046,.035,.023,.012,.008]],
[[0,.038,.12,.235,.35,.52,.69,.83,.90],[.001,.031,.055,.075,.079,.063,.044,.024,.023],[.012,.041,.056,.073,.078,.06,.037,.022,.022],[.003,.021,.043,.056,.054,.041,.028,.016,.009]],
[[0,.04,.125,.22,.335,.49,.66,.8,.87],[.009,.052,.083,.103,.107,.083,.058,.034,.031],[.012,.052,.078,.099,.098,.078,.05,.03,.029],[.005,.035,.063,.076,.079,.061,.041,.021,.014]],
[[0,.05,.14,.25,.39,.54,.69,.82,.87],[.012,.072,.126,.172,.2,.175,.113,.043,.032],[.018,.066,.118,.161,.188,.17,.122,.042,.032],[.004,.022,.035,.048,.054,.047,.031,.013,.009]]]
colors=[('0b2836','147885','9eb9bd','efebdb','4c6570'),('0f2739','2d5a75','bfcfd6','fff9eb','849098'),('302f2b','605e4f','a69f86','e9e3d1','635b46'),('322b24','5b4935','a88f6f','e2d7bd','705638'),('262321','50432e','7e6848','97805b','665037')]
# Atlantic ecotypes use their own sections, markings and paired fin dimensions.
# Width and vertical depth are normalized to a specimen's total length.
atlantic=[
[[0,.045,.13,.25,.39,.58,.72,.84,.90],[.003,.036,.067,.080,.082,.064,.038,.014,.010],[.008,.036,.062,.073,.076,.054,.031,.012,.010],[.002,.021,.044,.056,.057,.042,.024,.011,.006]],
[[0,.04,.12,.24,.38,.57,.70,.82,.87],[.005,.034,.059,.074,.079,.071,.050,.022,.019],[.006,.038,.066,.078,.087,.073,.044,.020,.018],[.002,.016,.030,.041,.042,.032,.022,.012,.008]],
[[0,.04,.12,.235,.35,.52,.69,.83,.90],[.003,.031,.064,.086,.094,.073,.050,.026,.023],[.009,.043,.061,.084,.087,.069,.045,.026,.023],[.003,.023,.048,.062,.061,.046,.031,.018,.009]],
[[0,.035,.119,.226,.33,.49,.66,.8,.87],[.008,.049,.080,.111,.119,.096,.061,.035,.029],[.012,.047,.077,.100,.109,.082,.054,.028,.028],[.004,.033,.059,.074,.085,.068,.042,.025,.013]],
[[0,.05,.14,.25,.39,.54,.69,.82,.87],[.014,.067,.11,.151,.165,.158,.108,.045,.032],[.017,.059,.106,.147,.174,.151,.111,.041,.032],[.004,.021,.033,.047,.048,.043,.031,.013,.009]]]
atlanticColors=[('092c43','188d94','b2c8d3','f7f7eb','475960'),('0e3444','28756c','d1d9cb','fff6da','997f49'),('172e25','385040','839887','ece7d2','3b493e'),('392a15','796034','c69a57','ece2bf','8a6939'),('1a1618','352927','483631','644d3e','3c302a')]
def rgb(s):return np.array(list(bytes.fromhex(s)),float)
def atlas(i):
 rng=np.random.default_rng(1849+i+913*east)
 W,H=1536,768
 y,x=np.mgrid[0:H,0:W];x=x/(W-1);y=y/(H-1)
 v=y*2-1
 def noise(scale):
  a=gaussian_filter(rng.standard_normal(x.shape),scale,mode='wrap');return a/a.std()
 def mix(a,b,f):return a+(b-a)*np.clip(f,0,1)[...,None]
 back,blue,side,belly,fin=map(rgb,colors[i])
 fleck,small,med,cloud=noise(.48),noise(1.7),noise(6),noise(15)
 lateral=.13-.15*x+.045*np.exp(-((x-.25)/.14)**2)
 grain=.05*small+.04*cloud
 p=mix(belly,side,(v+.74)*1.6+grain)
 p=mix(p,blue,(v-.18)*2.6+grain);p=mix(p,back,(v-.62)*2.8+grain)
 if i==0:
  w=x*128+2.3*np.sin(v*7+x*36)+.65*cloud
  if east:w=x*183+1.45*np.sin(7*v+26*x)+.3*cloud
  bars=np.sin(w)+.4*np.sin(w*2-v*3)+.13*small
  p=mix(p,rgb('092434'),(bars+.08)*2.5*np.clip((v-.20)*8,0,1)*np.clip((x-.19)*65,0,1))
 if i in (2,3) and not east:
  marks=(med*.64+cloud*.48+small*.22+fleck*.08)
  p=mix(p,back,(marks-(.36 if i==3 else .58))*1.8*np.clip((v+.45)*3.3,0,1))
  p=mix(p,belly,(marks-1.45)*1.25)
 if i==4:
  p=mix(blue,belly,.47+.25*cloud+.16*med)
  p=mix(p,rgb('241c18'),(med*.5+small*.34+cloud*.53-.21)*1.42)
  p=mix(p,rgb('d6b77d'),(small*.72+med*.26-1.14)*1.6)
  lateral=.18*np.exp(-((x-.29)/.11)**2)-.02
 if east:
  if i==0:p=mix(p,back,np.exp(-((v-.155+.05*x)*37)**2)*.93)
  if i==2:
   p+=3*med[...,None];lateral=.085+.042*np.sin(x*6)
  if i==3:
   mask=(.74*med+.42*small+.41*cloud-.7)*1.58
   p=mix(p,back,mask*np.clip((v+.64)*4,0,1))
   lateral=.035+.12*np.exp(-((x-.32)/.2)**2)
  if i==4:
   p=mix(blue,belly,.45+.09*med+.10*cloud)
   p=mix(p,back,(.72*med+.40*small-.57)*.38)
   lateral=.28*np.exp(-((x-.29)/.115)**2)-.03
 # scalloped rows and countershading
 r=v*(14 if i==1 else 22);a=(x*(99 if i==1 else 158)+.5*(np.floor(r)%2))%1
 scales=np.cos((r%1-.6*a*(1-a))*6.28)
 p+=(scales*(12 if i==1 else 5)*np.clip((x-.16)*30,0,1)+fleck*6+small*4+med*4)[...,None]
 p+=np.sin(x[...,None]*51+v[...,None]*6+np.arange(3)*2+cloud[...,None]*.38)*(8 if i<2 else 3)
 p=mix(p,belly,np.exp(-((v-lateral)*56)**2)*np.clip((x-.215)*50,0,1)*.75)
 if east and i in (2,3,4):
  p=mix(p,rgb('f2e8cf'),np.exp(-((v-lateral)*33)**2)*np.clip((x-.18)*50,0,1)*(.46 if i==4 else .95))
 p=mix(p,back,np.exp(-((x-(.19+.023*np.cos(v*3)))*380)**2)*.65)
 # UV 0..0.75 visible side, 0.75..1 reverse. Separate ventral surface on flatfish.
 result=np.zeros((1024,W,3));result[:768]=p
 result[768:896]=np.clip(np.array([220,213,195])+small[:128,:,None]*5+med[:128,:,None]*4,0,255)
 u=x[:128];v=y[:128]*6
 ray=.33*np.cos(u*37*2*pi)+.18*np.cos(u*74*2*pi)+.07*med[:128]
 f=mix(fin*.58,fin*1.6,.5+ray+.23*v)
 if i==3 and not east:f=mix(f,belly,(v-.86)*9)
 result[896:]=f
 for j,c in enumerate(['0a1014','cba569','fefbdf','49332a','8f7554','21202a','588597','b6b5a2']):
  result[960:,j*64:j*64+64,:]=rgb(c)
 Image.fromarray(np.clip(result[::-1],0,255).astype('uint8')).save(out/(names[i]+'.png'))
def model(i,low=False):
 profile=sections[i];end=profile[0][-1]
 height,depth,beam=[PchipInterpolator(profile[0],ar) for ar in profile[1:]]
 def surf(x,v,d=1):
  x=min(end,max(0,x));return np.array([x,float(height(x) if v>0 else depth(x))*v,d*float(beam(x))*sqrt(max(0,1-v*v))])
 verts=[];faces=[];groups=[]
 def mesh(grid,flip=False,mat=0):
  offset=len(verts);n=len(grid[0])
  for j,row in enumerate(grid):
   for k,(p,uv,b) in enumerate(row):
    verts.append([*p,*uv,b])
    if j*k:
     t=offset+j*n+k
     for a in [(t-n-1,t-1,t),(t-n-1,t,t-n)]:
      faces.append(a[::-1] if flip else a);groups.append(mat)
 def color(j):return ((j*64+32)/1536,.968)
 # Two hemispheres, nose to peduncle.
 for d in (-1,1):
  grid=[]
  for x in np.linspace(0,end,20 if low else 86):
   row=[]
   for a in np.linspace(-pi/2,pi/2,8 if low else 36):
    v=sin(a);p=surf(x,v,d)
    if i<4:p[2]*=max(.015,min(1,(end-x)/.048))**.68
    if i==2:p[0]+=.015*max(0,(v+.25))*max(0,1-x/.06)
    uv=(x,.754+.11*(v+1)*.5 if i==4 and d<0 else .007+.73*(v+1)/2)
    row.append((p,uv,-1))
   grid.append(row)
  mesh(grid,d<0)
 def sheet(fn,n=22,m=6,b=-1):
  grid=[]
  for a in np.linspace(0,1,5 if low else n):
   row=[]
   for t in np.linspace(0,1,2 if low else m):
    p=fn(a,t);row.append((p,(.38+.6*a,.879+.117*t),b))
   grid.append(row)
  mesh(grid,False,1)
 def fan(x1,x2,h,sweep,d,arch=.7,n=43):
  def pt(a,t):
   x=x1+(x2-x1)*a
   y=surf(x,d)[1]
   l=(sin(pi*a)**arch)*(1.32-.8*a) if i!=4 else sin(pi*a)**.52
   return [x+t*sweep*l,y+d*(-.003+t*(.003+h*l*(1+.028*sin(a*126)))),.002*sin(a*22)*t]
  sheet(pt,n,6)
 dorsal=[[(.265,.413,.065,.053),(.56,.646,.035,.038)],[(.39,.526,.069,.067)],[(.245,.369,.049,.047),(.415,.574,.047,.057),(.616,.788,.042,.055)],[(.251,.374,.058,.049),(.397,.581,.055,.062),(.612,.79,.046,.052)],[(.074,.819,.054,.053)]][i]
 ventral=[[(.565,.65,.033,.03)],[(.625,.775,.031,.024)],[(.378,.572,.048,.042),(.604,.782,.041,.051)],[(.405,.565,.052,.047),(.606,.782,.049,.048)],[(.14,.82,.05,.05)]][i]
 for d,arr in [(1,dorsal),(-1,ventral)]:
  for a,b,h,sweep in arr:
   if east:
    h*=[.94,1.13,1.08,.93,.88][i]
    sweep*=[1.25,.85,.92,1.09,.95][i]
   fan(a,b,h,sweep,d,n=145 if i==4 else 44)
  if i==0:
   for j in range(5):fan(.674+j*.039,.699+j*.039,.017-j*.001,.018,d,.6,12)
 # paired caudal lobes with individual ray corrugation
 def tail(a,t):
  y=a*2-1;alpha=abs(y)
  root=surf(end-.034,y);root[1]*=1.12;root[2]=0
  notch=([.091,.102,.061,.018,.051] if east else [.078,.093,.048,.011,.032])[i]
  tip=np.array([1-notch*(1-alpha**1.75),y*[.112,.114,.09,.09,.112][i],.0018*sin(a*113)])
  return root*(1-t)+tip*t
 sheet(tail,57,9)
 def sphere(p,r,j,b=-1,mat=0):
  grid=[]
  for a in np.linspace(-1.566,1.566,12):
   grid.append([(p+r*np.array([cos(a)*cos(u),sin(a),cos(a)*sin(u)]),color(j),b) for u in np.linspace(0,2*pi,24)])
  mesh(grid,False,mat)
 def tube(points,r,j,b=-1):
  grid=[]
  for k,p in enumerate(points):
   axis=np.array(points[min(k+1,len(points)-1)])-points[max(0,k-1)];axis/=np.linalg.norm(axis)+1e-8
   l=np.cross(axis,[0,0,1]);l/=np.linalg.norm(l)+1e-8;u=np.cross(l,axis)
   grid.append([(p+r*(cos(a)*l+sin(a)*u),color(j),b) for a in np.linspace(0,2*pi,8)])
  mesh(grid,True)
 if not low:
  for d in (1,-1):
   def pec(a,t):
    v=-.03-.29*a
    p=surf(.213+.009*a,v,d)
    p[0]+=(.164 if east and i==2 else .14)*t*(.62+.38*sin(a*pi));p[1]+=t*(.004-a*.055)
    p[2]+=d*(.003+t*(.038+.014*sin(pi*a)))
    if i==4 and d<0:p[2]=-.047-.004*t-.001*sin(pi*a)  # folded blind-side fin
    return p
   sheet(pec,22,6,11 if d>0 else 12)
   if i!=4:
    def pelvic(a,t):
     p=surf((.413 if i<2 else .20)+.021*a,-.91,d)
     return p+[t*(.09-.03*a),-t*(.031+.023*a),d*t*.024]
    sheet(pelvic,13,5)
   # articulated opercular seam, lip and raised collar
   for j in range(2):
    pts=[]
    for v in np.linspace(-.82,.69,30):
     p=surf(.167+.038*cos(v*2.26)+.008*v+j*.004,v,d);p[2]+=d*.0016;pts.append(p)
    tube(pts,.00175,3 if j==0 else 7,9 if d>0 else 10)
   for j in range(2):
    pts=[]
    for a in np.linspace(0,1,22):
     p=surf(.004+a*(.093 if i!=4 else .076),-.05-.40*a+.13*a*a-.1*j,d);p[2]+=d*.0019;pts.append(p)
    tube(pts,.0027 if j else .0025,4 if j else 0,8)
   eye=surf([.091,.097,.096,.106,.087 if d>0 else .139][i],.32 if i!=4 else (.41 if d>0 else .34),1 if i==4 else d)
   e=1 if i==4 else d
   r=[.016,.019,.017,.016,.012][i]
   for dz,sc,j in [(0,1.19,0),(.35,1.04,1),(.63,.78,0),(.78,.6,0)]:
    sphere(eye+[0,0,e*r*dz*(.45 if i==4 else .85)],np.array([r*sc,r*sc,r*.52]),j,mat=2)
   sphere(eye+[-.25*r,.28*r,e*(.83 if i==4 else 1.13)*r],np.ones(3)*r*.155,2,mat=2)
   sphere(surf(.047,.19,d)+[0,0,d*.001],np.array([.005,.003,.002]),3)
  if i==3 or (i==2 and east):
   whisker=.093 if not east else .072 if i==3 else .022
   tube([np.array([.044-.011*sin(a*pi)+.025*a*a,-.045-a*whisker,.001]) for a in np.linspace(0,1,22)],.0037,4,13)
 # recalculate smooth normal vectors
 vs=np.array(verts);fa=np.array(faces);g=np.array(groups)
 pos=vs[:,:3];tri=pos[fa];norm=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
 keep=np.linalg.norm(norm,axis=1)>1e-12;norm=norm[keep];fa=fa[keep];g=g[keep]
 N=np.zeros_like(pos)
 for j in range(3):np.add.at(N,fa[:,j],norm)
 N/=np.maximum(1.e-15,np.linalg.norm(N,axis=1)[:,None])
 if i==4:
  for l in (pos,N):l[:,1],l[:,2]=l[:,2].copy(),-l[:,1].copy()
 # 8 vertebrae and 6 attachments
 bones=np.array([[x,0,0] for x in [.17,.295,.412,.526,.638,.74,.835,.895]]+[[.105,-.027,0],[.15,0,.037],[.15,0,-.037],[.213,0,.044],[.213,0,-.044],[.044,-.045,0]])
 if i==4:bones[:,1],bones[:,2]=bones[:,2].copy(),-bones[:,1].copy()
 with open(out/(names[i]+('Shoal' if low else '')+'.bytes'),'wb') as f:
  f.write(struct.pack('<ii',len(vs),len(fa)));bones.astype('<f4').tofile(f)
  np.column_stack((pos,N,vs[:,3:])).astype('<f4').tofile(f)
  np.column_stack((fa,g)).astype('<i4').tofile(f)
 print(names[i],len(vs),len(fa))
for east in (False,True):
 if east:
  names=['Atlantic'+s for s in names]
  sections,colors=atlantic,atlanticColors
 for i in range(5):
  atlas(i);model(i);model(i,True)
