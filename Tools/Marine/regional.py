"""Offline comparison from the same host poses and 14-joint rigs as the practice scene."""
from bottom import *
from scipy.spatial import ConvexHull
from PIL import ImageFilter
samples={}
for k in range(10):
 n=k%5
 if k not in (3,4):bind(k)
 if n<3:bind(k,True)
 samples[k]=np.loadtxt(f'region{n}-{k//5}.csv',delimiter=',').reshape(-1,[16,16,16,3,1][n],21)
def check():
 for k in (9,8,4,3):
  minimum=10
  for rows in samples[k]:
   for row in rows:
    _,v=pose(k,row)
    minimum=min(minimum,v[:,1].min()+row[4])
  print(k,minimum,flush=True)
  assert minimum>0
if __name__=='__main__' and 'test' in sys.argv:
 check();sys.exit()

sea='#071e28';aqua='#83e0d1';amber='#ffc17a'
titles=['Mackerel','Herring','Pollock','Cod','Halibut']
marks=[
 ('Blue-green bars and a dark side stripe','Deep blue back and broad waves'),
 ('Green sheen and amber fins','Blue sheen and a deeper silver flank'),
 ('Olive back and a bold pale line','Speckled sides and a narrow tail base'),
 ('Golden flanks and a shorter barbel','Pale fin edges and a long barbel'),
 ('Dark oval and a deeply curved tail','Mottled diamond and a broader tail')]
calls=[
 ('Long formation. Follow the wide sweep.','Tighter school. Watch for the cut back.'),
 ('A rolling flash passes along the school.','The school dips and tests the hem.'),
 ('A stronger first dive loads the rod.','Keep line in reserve for the next dive.'),
 ('Glide, then push. Feel the slower knocks.','Steadier pace with quicker taps.'),
 ('Longer rest, then a low, short glide.','Earlier lift and a wider pull on the line.')]
places=[('Gull Inlet','Pacific coast study'),('Bell Bank','Ice Strait'),('Gull Inlet','Ice Strait'),('Needle Sound','White Shelf'),('Needle Sound','White Shelf')]
lengths=[340,222,510,660,1070,370,260,610,720,1155]
def name(i,side):
 return ('Atlantic ' if side==0 else 'Alaska ' if i==2 else 'Pacific ')+titles[i].lower()
def specimen(k,y,w,t=0,tilt=1.03):
 # A stationary measurement pose uses the undeformed buffer.
 n=k%5
 b,v,buf,*_=rigs[k,False];buf.write(v.tobytes())
 fish(k,640,y,w,RX(tilt if n==4 else .08+.055*sin(t))@RY(.22*sin(t)),0,0,0)
def guide():
 im=Image.new('RGB',(W,H),'#f5f0dd')
 d=ImageDraw.Draw(im);d.rectangle((0,0,W,68),sea)
 for side in range(2):
  x=side*640
  label(im,x+26,33,['ATLANTIC','PACIFIC'][side]+'     /     FIELD MARKS',21,[aqua,amber][side],True)
  label(im,x+611,34,'TYPICAL LENGTH',13,cream,True,'rm')
  for i in range(5):
   k=i+5*(1-side);y=129+i*129
   d.line((x+22,y+64,x+616,y+64),'#c1c6b9')
   fb.clear();specimen(k,360,231,0,.89);cut=Image.new('RGB',(W,H),'#f5f0dd');read(cut)
   im.paste(cut.crop((516,306,764,414)),(x+13,y-54))
   label(im,x+278,y-26,name(i,side),21,ink,True)
   label(im,x+612,y-26,'%g cm'%(lengths[k]/10),17,'#18615f',True,'rm')
   label(im,x+278,y+3,marks[i][side],15,ink)
   label(im,x+278,y+30,places[i][side],15,'#77501c',True)
 d.line((639,0,639,H),'#adb7ae',2)
 im.save(art/'Wheelhouse.png')
def plate_pair():
 im=Image.new('RGB',(1280,1560),sea)
 d=ImageDraw.Draw(im)
 label(im,38,40,'Two oceans, five catches',33,cream,True)
 label(im,1242,40,'MINNOW    /    1.8     •     OFFLINE 3D',17,amber,True,'rm')
 label(im,39,82,'Profiles sized to fit each panel. Lengths and behavior reflect the practice build.',19,'#b5cad0')
 for i in range(5):
  y=[113,371,629,887,1156][i]
  height=[252,252,252,263,386][i]
  for side in (0,1):
   k=i+5*(1-side);x=side*640
   color=[aqua,amber][side]
   d.rectangle((x+12,y,x+628,y+height),fill=['#143743','#12303e'][side])
   label(im,x+33,y+29,name(i,side),24,color,True)
   label(im,x+605,y+29,'%g cm'%(lengths[k]/10),19,cream,True,'rm')
   fb.clear();specimen(k,360,515 if i!=4 else 499,0,1.08)
   cut=Image.new('RGB',(W,H),['#143743','#12303e'][side]);read(cut)
   h=height-118
   im.paste(cut.crop((350,360-h//2,930,360+h//2)),(x+30,y+49))
   label(im,x+33,y+height-48,marks[i][side],19,'#bed5d8')
   label(im,x+33,y+height-20,calls[i][side],19,cream,True)
 im.save('../../../Minnow-1.8-Two-Oceans.jpg',quality=96,subsampling=0)
def plot(im,left,i,k,t,color):
 d=ImageDraw.Draw(im)
 values=samples[k][:,0,-1]
 amount=min(len(values),int(t*50)+1)
 limit=[6,8,5.5,8,9][i]
 caption=['Rod pull    /    left to right','Shallow net    /    escaped','Hook depth    /    metres','Longline pull    /    newtons','Longline pull    /    newtons'][i]
 v=values[amount-1]
 tag=[f'{v:+.2f}',f'{int(v)} of 12',f'{v:.1f} m',f'{v:.0f} N',f'{v:.0f} N'][i]
 label(im,left+30,584,caption,17,color,True);label(im,left+609,584,tag,17,cream,True,'rm')
 def pt(j):
  y=[(1-values[j])*.5,1-values[j]/12,values[j]/5,1-values[j]/1000,1-values[j]/1400][i]
  return (left+31+574*j/(limit*50),607+50*y)
 for z in range(3):d.line((left+31,607+25*z,left+605,607+25*z),'#284653',1)
 d.line([pt(j) for j in range(int(limit*50))],'#435d65',2)
 if amount>=2:d.line([pt(j) for j in range(amount)],color,3)
 x,y=pt(amount-1);d.ellipse((x-4,y-4,x+4,y+4),color)
def panel(k,t):
 i=k%5
 rows=samples[k][min(len(samples[k])-1,round(t*50))]
 cx,cy,cz=rows[:,3:6].mean(axis=0)
 scale=[206,250,176,244,326][i]
 angle=[.12,.115,.095,.23,.67][i]
 base=under(t)
 if i>=3:
  pan=round(790+cx*scale)
  base=bed(i).crop((pan,0,pan+W,H))
 fb.clear()
 for row in rows:
  idx=int(row[1]);L,x,y,z=row[2:6]
  low=idx>=4
  R,pts=pose(k,row,low)
  px=640+(x-cx)*scale
  ground=(467 if i==3 else 503)-scale*z*sin(angle)
  py=ground-scale*y*cos(angle) if i>=3 else 338-scale*((y-cy)*cos(angle)+(z-cz)*sin(angle))
  if i>=3:
   mask=Image.new('L',(W,H),0)
   proj=pts[:,[0,2]]
   hull=proj[ConvexHull(proj).vertices]
   off=max(0,y-.055*L)*scale*.22
   ImageDraw.Draw(mask).polygon([(px+u*scale+off,ground+v*scale*sin(angle)+off*.65-(.036*L*scale if i==4 else 0)) for u,v in hull],round(176/(1+y*3)))
   mask=mask.filter(ImageFilter.GaussianBlur(float(2+y*24)))
   base.paste((5,29,31),(0,0,W,H),mask)
  fish(k,px,py,L*scale,RX(angle)@R,t,0,.045+.13*(z-cz+.4),z=-z*scale,low=low)
 read(base)
 return base.crop((320,139,960,531))
def frame(i,time):
 hero=time<2.5
 t=max(0,time-2.5)
 im=Image.new('RGB',(W,H),sea)
 d=ImageDraw.Draw(im)
 label(im,30,28,f'0{i+1}    /    '+titles[i].upper(),22,cream,True)
 label(im,1250,28,'MINNOW    1.8      /      OFFLINE 3D     •     NOT UNITY',16,'#bfd2d6',True,'rm')
 for side in (0,1):
  x=side*640;k=i+5*(1-side);color=[aqua,amber][side]
  d.rectangle((x,56,x+639,134),'#123441')
  label(im,x+29,82,name(i,side),26,color,True)
  label(im,x+30,115,places[i][side],17,'#dce5e0')
  if hero:
   bg=gradient([27,66,76],[9,37,49])
   fb.clear();specimen(k,336,550,(time-1.25)*1.6,1.14)
   read(bg)
   im.paste(bg.crop((320,139,960,531)),(x,135))
   label(im,x+320,563,marks[i][side],21,cream,True,'mm')
   label(im,x+320,621,'Typical length    /    %g cm'%(lengths[k]/10),20,color,True,'mm')
  else:
   im.paste(panel(k,t),(x,135))
   label(im,x+30,550,calls[i][side],20,cream,True)
   plot(im,x,i,k,t,color)
 d.line((640,56,640,670),'#799698',2)
 label(im,640,690,'FIELD MARKS     /     Profiles scaled to fit' if hero else 'SUMMER    /    Swimming above     •     Separate gear trial below     /     '+f'{t:04.1f} s',16,'#adc6cb',True,'mm')
 return im
if __name__=='__main__':
 if 'guide' in sys.argv:guide()
 elif 'stills' in sys.argv:
  guide();plate_pair()
  sheet=Image.new('RGB',(1280,1800))
  for i in range(5):
   for j,t in enumerate([1.25,6.1]):
    sheet.paste(frame(i,t).resize((640,360)),(640*j,360*i))
  sheet.save('../../../regional-check.jpg',quality=96)
 else:reel('../../../Minnow-1.8-Two-Oceans.mp4',[(lambda t,i=i:frame(i,t),duration) for i,duration in enumerate([8.5,10.5,8,10.5,11.5])])
