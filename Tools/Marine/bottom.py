"""Offline bottom camera. Run the Marine.csproj trace generator before this script."""
from review import *
from PIL import ImageFilter,ImageChops
import math
traces={}
rigs={}
for k in (3,4):
 traces[k]=np.loadtxt(f'bottom{k}.csv',delimiter=',').reshape(-1,3 if k==3 else 1,20)
def bind(k,low=False):
 stem=('Atlantic' if k>=5 else '')+names[k%5]+('Shoal' if low else '')
 with open(art/(stem+'.bytes'),'rb') as f:
  n,m=struct.unpack('<ii',f.read(8));b=np.fromfile(f,'<f4',42).reshape(14,3)
  verts=np.fromfile(f,'<f4',n*9).reshape(n,9)
  faces=np.fromfile(f,'<i4',m*4).reshape(m,4)
  vbo=ctx.buffer(verts.tobytes())
  vaos=[(j,ctx.vertex_array(prog,[(vbo,'3f 3f 2f 1f','pos','nor','tex','bone')],ctx.buffer(faces[faces[:,3]==j,:3].tobytes()))) for j in range(3) if np.any(faces[:,3]==j)]
  x=verts[:,0];ix=np.clip(np.searchsorted(b[:8,0],x)-1,0,6)
  weight=np.clip((x-b[ix,0])/(b[ix+1,0]-b[ix,0]),0,1)
  spec=verts[:,8]>=0
  ix[spec]=verts[spec,8];weight[spec]=0
  rigs[k,low]=b,verts,vbo,ix,np.minimum(ix+1,13),weight[:,None,None]
  models[k,low]=models[k,low][0],vaos
for k in (3,4):bind(k)
def pose(k,row,low=False):
 b,v,buf,ix,ix2,w=rigs[k,low]
 t,i,L,x,y,z,fx,fy,fz,bank,beat,ph=row[:12]
 flat=k%5==4
 R=RY(atan2(-fz,-fx))@RZ(-math.asin(fy))@RX(math.radians(bank))
 # Match the 14 joint skeleton and the two influences in the Unity prefab.
 breath=(1+sin(ph*.46))*(.23+.46*min(1,beat) if flat else min(1,2*beat))
 fan=(.46 if k%5>=3 else 1)*(6+6*cos(ph*.46))*beat
 rot=[(RZ if flat else RY)(np.deg2rad(a)) for a in row[12:20]]
 rad=math.radians
 rot+=[RZ(rad(1.8*breath)),RY(rad(-2.5*breath)),RY(rad(2.5*breath)),
       (RZ if flat else RY)(-rad(fan)),(RZ if flat else RY)(rad(fan*(.08 if flat else 1))),
       RX(rad(6*sin(ph*.55)))@RZ(rad(6*beat))]
 mats=np.zeros((14,3,4),'f4')
 for j,r in enumerate(rot):
  parent=max(0,j-1) if j<8 else 0
  rr=mats[parent,:,:3] if j else np.eye(3)
  p=rr@b[j]+mats[parent,:,3]
  mats[j,:,:3]=rr@r
  mats[j,:,3]=p-mats[j,:,:3]@b[j]
 tr=mats[ix]*(1-w)+mats[ix2]*w
 out=v.copy()
 for c in (0,3):out[:,c:c+3]=np.einsum('ijk,ik->ij',tr[:,:,:3],v[:,c:c+3])
 out[:,:3]+=tr[:,:,3]
 buf.write(out.tobytes())
 pts=(out[:,:3]-[.5,0,0])@R.T*L
 return R,pts
def clearance():
 for k in (3,4):
  worst=(99,0,0)
  for rows in traces[k]:
   for row in rows:
    r,pts=pose(k,row)
    worst=min(worst,(pts[:,1].min()+row[4],int(row[0]),int(row[1])))
  print(names[k],worst,flush=True)
  assert worst[0]>0
if __name__=='__main__' and 'test' in sys.argv:
 clearance();sys.exit()
@lru_cache(None)
def bed(k):
 rng=np.random.default_rng(234)
 F=2860
 y,x=np.mgrid[0:H,0:F].astype('f4')
 def field(w,h):
  arr=rng.standard_normal((h,w)).astype('f4')
  return np.asarray(Image.fromarray(arr).resize((F,H),Image.Resampling.BICUBIC))
 v=field(64,16)
 sand=10*field(31,8)+5*field(220,80)+5*field(900,500)+7*field(F,H)
 ripple=np.cos(.068*y+v*.62+np.sin(x*.013)*.5+.005*x)
 sand+=ripple*6+13*np.maximum(0,ripple)**12
 rgb=np.stack([sand+104,sand*.92+128,sand*.76+112],2)
 im=Image.fromarray(np.clip(rgb,0,255).astype('uint8'))
 d=ImageDraw.Draw(im,'RGBA')
 for _ in range(3800):
  a,b=rng.integers(0,F),rng.integers(0,H)
  w=1+rng.power(.39)*12
  if rng.random()<.021:w+=rng.random()*45
  h=w*rng.uniform(.19,.54)
  c=int(rng.uniform(45,125))
  d.ellipse((a-w,b-h*.6,a+w*1.5,b+h*1.62),(13,36,35,115))
  d.ellipse((a-w,b-h,a+w,b+h),(c-20,c,c-6,232))
  d.ellipse((a-w*.8,b-h,a+w*.42,b+h*.1),(215,228,179,64))
 fog=np.clip((y-(90 if k==4 else 308))/(380 if k==4 else 248),0,1)
 fog=fog*fog*(3-2*fog)
 mist=gradient([27,105,116],[6,44,52]).resize((F,H))
 return Image.composite(im,mist,Image.fromarray((fog*202).astype('uint8')))
def shot(k,t):
 flat=k==4
 rows=traces[k][round(t*50)]
 slope=.63 if flat else .215
 scale=566 if flat else 426
 pan=rows[0,3]*(.79 if flat else .73)
 start=round(790+pan*scale)
 im=bed(k).crop((start,0,start+W,H))
 d=ImageDraw.Draw(im,'RGBA')
 for i in range(11):
  a=155*i+sin(.45*t+i)*27
  d.polygon([(a,0),(a+46,0),(a-138,627),(a-350,627)],(138,219,206,7))
 fb.clear()
 for row in rows[::-1]:
  _,i,L,x,y,z,fx,fy,fz,bank,beat,ph=row[:12]
  R,pts=pose(k,row)
  px=640+(x-pan)*scale
  ground=(601 if flat else 593)-scale*z*sin(slope)
  py=ground-scale*y*cos(slope)
  # Shadow from the posed geometry projected onto the bottom.
  mask=Image.new('L',(640,360),0)
  from scipy.spatial import ConvexHull
  proj=pts[:,[0,2]]
  hull=proj[ConvexHull(proj).vertices]
  off=(max(0,y-.055*L)*.28 if flat else y*.13)*scale
  ImageDraw.Draw(mask).polygon([((px+u*scale+off)*.5,(ground+v*scale*sin(slope)+off*.65-(.036*L*scale if flat else 0))*.5) for u,v in hull],round(196/(1+y*3)))
  mask=mask.filter(ImageFilter.GaussianBlur(float(1.5+y*38))).resize((W,H))
  im.paste((5,29,31),(0,0,W,H),mask)
  fish(k,px,py,L*scale,RX(slope)@R,t,0,.055+.21*i,z=-z*scale)
 read(im)
 d=ImageDraw.Draw(im,'RGBA')
 for a,b,c in dust:
  x=(a*W-t*8*c-pan*95*c)%W;y=(b*H-c*t*6)%H
  d.ellipse((x,y,x+c*2,y+c*2),(218,242,223,round(110*c)))
 if flat:
  head(im,'Pacific halibut','Needle Sound    /    137 cm     •     Bottom camera','02')
  footer(im,'A short push lifts the fish. The tail quiets as it glides down.', 'REST' if t<1.25 else 'PUSH' if t<3.8 else 'GLIDE' if t<5.45 else 'SETTLE' if t<7.5 else 'REST')
 else:
  head(im,'Pacific cod','Needle Sound    /    64–75 cm     •     Bottom camera','01')
  footer(im,'Watch the tail pick up speed while the head stays steady.', 'LOOSE GROUP')
 return im
if __name__=='__main__':
 if 'stills' in sys.argv:
  sheet=Image.new('RGB',(1080,912))
  for i in range(6):
   im=shot(3+i//3,[0,3.5,7,0,4.4,7.5][i])
   sheet.paste(im.resize((540,304)),(i%2*540,i//2*304))
  sheet.save('../../../pass.jpg',quality=94)
 else:reel('../../../Minnow-1.8-Bottom-Swimming.mp4',[(lambda t:shot(3,t),7.5),(lambda t:shot(4,t),9.5)])
