from motion import *
def machine(s,t):
 d=np.interp(t,times,dist);p=d/dist[-1];radius=.157+.134*p
 angle=-np.log(radius/.157)*dist[-1]/.134
 # broad flanges and mesh windings
 for sign in [-1,1]:
  q=D+Z*.238*sign;s.cyl(q,q+.032*Z*sign,.346,brass,40)
  s.hoop(q+.036*Z*sign,Z,.324,.017,yellow)
  for i in range(8):
   m=angle+i*pi/4;v=X*cos(m)+Y*sin(m)
   s.cyl(q+Z*sign*.041+.147*v,q+Z*sign*.041+.302*v,.02,rub,8)
   s.cyl(q+Z*sign*.037+.274*v,q+Z*sign*.062+.274*v,.018,chrome,6)
 s.cyl(D-Z*.237,D+Z*.237,radius,web,48)
 for i in range(15):
  o=D+Z*(-.209+.0295*i)
  s.hoop(o,Z,radius+.003*sin(i*4),.014,web*(1.1+.3*cos(i*4)),32)
 for i in range(12):
  m=angle+i*pi/6
  s.cyl(D-Z*.216+radius*(cos(m)*X+sin(m)*Y),D+Z*.216+radius*(cos(m+.14)*X+sin(m+.14)*Y),.011,rope if i%4==0 else base)
 # path over the roller and into the power drum
 trail=[R+.091*(cos(m)*X+sin(m)*Y) for m in np.linspace(2.78,1.25,9)]
 trail.extend(D+(radius+.013)*(cos(m)*X+sin(m)*Y) for m in np.linspace(1.26,-.62,12))
 for i in range(15):
  q=np.array(trail)+Z*(i-7)*.027
  q[:,1]+=.012*np.sin(np.arange(len(q))*.3+i*4+d*7)
  s.tube(q,.015,rope if i in (0,14) else web*(1.24+.34*sin(i)),5)
 q=a(-1.27,1.001,-4.413);end=q+a(.066-.16*power(t),.143,0)
 s.cyl(q,end,.016,chrome);s.ell(end,[.041,.044,.041],rub)
 return end
def pocket(s,t):
 d=np.interp(t,times,dist);k=d/dist[-1]
 r=.783+2.767*(1-k);cen=a(-3.178-4.90*(1-k),0,-4.21-.62*(1-k))
 ang=np.linspace(0,2*pi,113)
 # headline follows surface as the pocket comes up
 def points(ang):
  off=r*(1+.037*np.sin(6*ang+2*t)+.02*np.sin(13*ang-3*t))
  q=cen+np.cos(ang)[...,None]*off[...,None]*X+np.sin(ang)[...,None]*off[...,None]*Z
  q[...,1]=level(q[...,0],q[...,2],t)+.075+.12*k+.027*np.sin(ang*14+t*3)
  # Gather a local fold toward the rail eye. Load on the strap stays after the pull.
  tension=secure(t)*np.exp(-5.5*(1-np.cos(ang-1.07)))
  q=mix(q,a(-2.395,.846,-3.265),tension[...,None]*.83)
  return q
 rim=points(ang)
 f=np.linspace(0,1,14)[None,:,None];wall=rim[:,None,:].copy()
 wall=wall+(cen-wall)*(f**4.6)*a(1,0,1)-f*(1.78+1.74*(1-k)+np.maximum(0,rim[:,None,1:2]+.61))*Y
 s.net(wall,ang[:,None]*5.5,f[0,:,0]*10)
 s.tube(rim,.025,rope)
 s.tube(rim-Y*.054,.017,web)
 for i in range(8):
  s.tube(wall[14*i],.012,web)
 for i in range(42):
  b=2*pi*i/42-.12*k;q=points(np.array(b))
  s.ell(q,[.058,.062,min(.13,.047*r+.011)],orange if i%5!=0 else yellow,basis(a(-sin(b),0,cos(b))),4)
 # gathered moving fan, reinforced selvedges and wet floats crossing roller
 u=np.linspace(-1,1,27)[:,None];v=np.linspace(0,1,27)[None,:]
 lip=points((-1.04+u*1.14)*(.72+.28*k))
 apex=R-.087*X+.032*Y+.19*u[...,None]*Z
 fan=mix(lip,apex,v[...,None])
 fan[:,:,1]-=(.47-.26*k)*np.sin(pi*v)
 fan[:,:,0]+=(.045+.022*k)*np.sin(19*u+v*6+t*3)*np.sin(pi*v)
 fan[:,:,1]+=.041*np.sin(u*23+v*9-7*d)*np.sin(pi*v)
 s.net(fan,u*11,v*20-d*7,1)
 for i in [0,3,7,11,14,19,23,26]:s.tube(fan[i],.014 if i in [0,26] else .009,rope if i in [0,26] else web)
 for i in range(6):
  w=(i/6+d/3.52)%1;f0=w*26;n=int(f0);p=mix(fan[-1,n],fan[-1,n+1],f0-n)
  s.ell(p,[.045,.045,.078],orange,basis(fan[-1,n+1]-fan[-1,n]),4)
 # Rail strap is routed up the gathered web through the fairlead.
 eye=a(-2.276,1.037,-3.228)
 pick=points(np.array(1.07))
 length=np.linspace(0,1,13)
 path=mix(pick,eye,length[:,None])-.137*(1-secure(t))*np.sin(pi*length)[:,None]*Y
 s.tube(path,.019,yellow,8)
 for side in [-1,1]:s.tube(path+(.014*side)*Z,.006,orange)
 s.hoop(pick,X,.064,.016,brass)
 s.cyl(eye-.102*Z,eye+.102*Z,.056,navy,14)
 s.cyl(eye-.068*Z,eye+.068*Z,.039,yellow,14)
 s.box(eye+.096*X,[.2,.074,.166],navy)
 for side in [-1,1]:
  o=eye+.083*Z*side+.082*X
  s.box(o,[.259,.128,.019],brass)
  s.cyl(o,o+side*Z*.027,.023,chrome,6)
 # Double-stroke ratchet, with a visible keeper.
 s.cyl(eye+.068*Y,eye+.068*Y+.173*X,.013,yellow)
 q=eye+.16*X+.036*Y
 ang=.22+1.1*(1-step(t,2,2.89)+step(t,2.94,3.22)-step(t,3.25,4.55))
 end=q+.252*(X*cos(ang)+Y*sin(ang))
 for sign in [-1,1]:
  s.cyl(q+.067*sign*Z,end+.067*sign*Z,.014,steel,8)
 s.cyl(end-.095*Z,end+.095*Z,.03,orange)
 s.cyl(eye+.176*X+.039*Y,eye+.176*X+.062*Y,.027,lime if t>4.48 else red)
 return cen,r,end
def scoop(s,t):
 j,v,h,axis=state(t);side=np.cross(Y,axis)
 end=P+axis*.78+2.61*Y
 s.cyl(P+2.61*Y,end,.071,paint,8)
 s.cyl(P+2.16*Y,end-axis*.19,.033,steel)
 s.cyl(end-.079*side,end+.079*side,.104,brass,20)
 for sign in [-1,1]:
  s.cyl(end+.08*sign*side,end+.096*sign*side,.055,rub)
  s.cyl(end+.096*sign*side,end+.111*sign*side,.028,chrome,6)
 s.cyl(end-.04*Y,h+.49*Y,.015,rub)
 s.cyl(h+.56*Y,h+.442*Y,.042,yellow)
 s.hoop(h+.416*Y,Z,.047,.012,steel)
 for b in np.arange(3)*2*pi/3+.14:
  n=X*cos(b)+Z*sin(b)
  s.cyl(h+n*.267,h+.413*Y,.008,rope)
 s.hoop(h,Y,.266,.017,chrome,36)
 s.hoop(h-.027*Y,Y,.264,.012,orange,36)
 theta=np.linspace(0,2*pi,41)[:,None]
 f=np.linspace(0,1,11)[None,:];open=trip(t)
 radius=.26-.045*f-(.177-.165*open)*(f**10)
 bag=h+(np.sin(theta)[...,None]*X+np.cos(theta)[...,None]*Z)*radius[...,None]-(.51-.11*open)*f[...,None]*Y
 s.net(bag,theta*3.15,f*6.2,2)
 s.tube(bag[:,-1,:],.011,orange)
 for k in range(0,40,8):s.tube(bag[k,:,:],.007,rope)
 # ripcord routed via rim and hook
 for i in range(0,40,5):s.hoop(bag[i,-1],Y,.014,.004,brass,10)
 # High-visibility trip cord runs from the drawstring via a rim block.
 o=h+.288*X-.092*Z
 s.hoop(o,Z,.028,.008,brass,16)
 s.tube([bag[10,-1],o-.05*Y,o],.008,orange)
 pull=ring(t)
 u=np.linspace(0,1,20)[:,None]
 if t<16.9:
  # Keeper takes up the slack until handoff.
  handoff=step(t,15.23,16.9)
  mid=mix(P+1.93*Y,mix(o,pull,.54),handoff)
  path=np.vstack([mix(o,mid,u)[:-1],mix(mid,pull,u)])
 else:path=mix(o,pull,u)
 l=np.linspace(0,pi,len(path))[:,None]
 path-=.146*(1-trip(t))*np.sin(l)*Y
 s.tube(path,.0095,orange,8)
 s.hoop(pull,X+.29*Z,.079,.014,orange,22)
 # Steerable brailer pole and grip.
 root,dst,d=handle(t,h)
 s.ell(root,[.04]*3,brass)
 s.cyl(root,dst+d*.317,.024,brass,14,.86)
 length=np.linalg.norm(dst-root)
 for k in [0,.33,.66]:
  start=root+d*k*length
  s.cyl(start,start+d*length*.33,.031-.007*k,ivory if k<.5 else yellow,14)
  s.cyl(start,start+d*.062,.036-.007*k,paint,14)
 for offset in [-.12,.165]:
  s.cyl(dst+offset*d,dst+(offset+.134)*d,.029,rub,14)
 s.cyl(dst+.301*d,dst+.328*d,.033,orange)

 return h
def catch(s,t,cen,r,h):
 j,v=clock(t)
 for i in range(9):
  batch=i//4;l=i%4
  roll=.15*sin(t*9+i);length=.339+.026*cos(i*5)
  if batch<j or (batch==j and v>8.18+.13*l):
   # captured fish tip through the gathered bag's open end
   delay=v-8.18-.13*l if batch==j else 8
   th=min(1,delay/.43)
   bottom=H+X*((l%2-.5)*.24)+Z*((l//2-.5)*.296)+Y*(.661+batch*.073)
   if i==8:bottom=H+Y*.81
   p0=h*a(1,0,1)+Y*(1.343+.093*(l//2))+X*((l%2-.5)*.151)+Z*((l//2-.5)*.038)
   p=mix(p0,bottom,step(th,.12,1));p[1]=max(bottom[1],p0[1]-.14*delay-4.905*delay**2)
   bounce=max(0,delay-.394);p[1]+=.085*abs(sin(bounce*16))*np.exp(-3*bounce)
   fl=.65+.19*sin(i*4+13*t)
   b=fl*(2*(i%2)-1)
   fw=unit(a(cos(b)*.57*th,-.79*sin(pi*th),sin(b)*.29+(.95 if b>0 else -.95)))
   fw=unit(fw@rot(Y,th*(.42*sin(2.34*i)+.14*sin(7*t+i)*np.exp(-bounce*1.4))))
   roll=1.13+.23*sin(17*t+i)
  else:
   ang=i*2.399+t*1.56
   p=cen+r*(.26+.39*((i*7)%9)/9)*(X*cos(ang)+Z*sin(ang))
   if batch>j:
    dx=p-h;dx[1]=0
    p+=unit(dx)*max(0,.49-np.linalg.norm(dx))*step(v,-.25,.98)*(1-step(v,2.74,3.56))
   w=level(p[0],p[2],t)
   p[1]=w-.013+.079*kick(t,i)+.064*sin(5*t+i*2)
   roll=.74*sin(i*2.15+t*6.2)
   fw=unit(a(-sin(ang),.23*cos(t*7+i),cos(ang)))
   if batch==j:
    # Gather across the open hoop before it breaks the surface.
    k=step(v,.45,2.07)
    local=X*((l%2-.5)*.153)+Z*.012*sin(i*3+t*4)-Y*(.337-.093*(l//2))
    q=h+local-Y*.085*step(v,7.9+.13*l,8.18+.13*l)
    q[1]=max(q[1],w-.1+.055*sin(i+t*8))
    p=mix(p,q,k)
    fw=unit(mix(fw,unit(a(.26*sin(t*4+i),.26*sin(14*t+i),1 if l%2==0 else -1)),k))
    roll+=k*.91
  s.fish(p,fw,t,i,length,roll)
def kick(t,i):return max(0,sin(t*5.5+i*12.2))**7*2.6
def spray(s,t,cen,r,h):
 j,v=clock(t)
 # Drops cast off the web and drain from the lifting bag.
 rng=np.random.default_rng(13)
 def drops(p,speed,size):
  if not len(p):return
  mesh=sphere(2)
  xyz=mesh[:,:3]*size
  obj=np.empty((len(p),len(mesh),9),'f')
  obj[:,:,:3]=xyz[None]+p[:,None,:]
  obj[:,:,3:6]=mesh[None,:,3:]
  obj[:,:,6:]=a(.73,.903,.93)
  s.sol.append(obj.reshape(-1,9))
 if t<2.33:
  u,b,d=rng.random((3,116))
  age=(u+t*1.34)%1
  pp=R+.21*(2*d-1)[:,None]*Z-.39*b[:,None]*X-((.135+.061*b)+2.18*age**2)[:,None]*Y
  drops(pp,None,a(.0035,.013,.0035))
 if .1<v<6.66:
  u,b,d=rng.random((3,192))
  age=(u+v*1.43)%1
  slew=step(v,2.4,3.38)*(1-step(v,4.2,6.58))
  pp=h+(.09+.13*b)[:,None]*(np.sin(6.28*d)[:,None]*Z+np.cos(6.28*d)[:,None]*X)-(.17+.319*b+2.33*age**2)[:,None]*Y
  pp=pp[(pp[:,1]>-.76)&(d<slew)]
  drops(pp,None,a(.0041,.022,.0041))
 u,b,d=rng.random((3,175))
 age=(u+t*2.56)%1
 splash=step(t,1,3)*(1-step(t,30,32))
 ang=(d*2*pi+t*.77)
 pp=cen+((.34+.57*b)*r+age*.14)[:,None]*(np.sin(ang)[:,None]*X+np.cos(ang)[:,None]*Z)
 pp[:,1]=level(pp[:,0],pp[:,2],t)+.63*age*(1-age)*(b+.45)
 pp=pp[(np.sin(d*53+timephase(t))>.57)&(u<splash)]
 drops(pp,None,a(.008,.014,.008))
def timephase(t):return t*5.0
