from action import *
oil=col('efa82d');sun=col('fcb62c');char=col('212e37');reflect=col('e0f1cd');coat=col('f0651b');skin=col('a9613d')
def sleeve(s,elbow,wrist,cl):
 e,w=elbow,wrist
 def on(u):return mix(e,w,u)
 s.cyl(e,on(.69),.08,cl,14,.88)
 for l,h,r,c in [(.07,.14,.079,cl*.8),(.52,.65,.076,reflect),(.675,.71,.072,cl*.75),(.71,.8,.071,cl),(.8,.84,.069,rub),(.84,.99,.061,blue)]:
  s.cyl(on(l),on(h),r,c,14,.95)
 s.ell(e,[.079,.078,.078],cl)
def grip(s,w,p,dir,c=blue):
 ax=unit(dir);fw=unit(p-w)
 u=unit(np.cross(ax,fw));f=np.cross(u,ax)
 b=np.array([ax,u,f],'f')
 s.ell(mix(w,p,.54),[.052,.038,.065],c,b)
 for j in range(4):
  o=p+(j-1.5)*.022*ax
  q=o-.038*f-.027*u
  s.cyl(q,o+.026*f-.035*u,.013,c*1.12,8)
  s.ell(o+.026*f-.035*u,[.014,.014,.014],c)
  s.cyl(o+.026*f-.035*u,o+.038*f+.006*u,.012,rub,8)
 s.cyl(w-.043*ax+.023*u,p+.028*u-.02*ax,.022,c,10,.74)
def arm(s,shoulder,target,pole,dir,signal=0):
 wrist=target-unit(target-shoulder)*.096
 mid=(shoulder+wrist)*.5;ax=unit(wrist-shoulder)
 elbow=mid+unit(pole-ax*(pole@ax))*sqrt(max(0,.315**2-.25*np.linalg.norm(shoulder-wrist)**2))
 s.ell(shoulder,[.105,.098,.105],sun)
 s.cyl(shoulder,elbow,.096,oil,14,.88)
 s.cyl(mix(shoulder,elbow,.26),mix(shoulder,elbow,.39),.098,reflect)
 sleeve(s,elbow,wrist,sun)
 if signal<.18:grip(s,wrist,target,dir)
 else:
  palm=wrist+Y*.066
  u=unit(X+.42*Z)
  s.ell(wrist,[.052,.05,.045],blue)
  s.ell(palm,[.066,.069,.038],blue,rot(Y,-.45))
  for i in range(4):
   end=palm+(.125+.015*sin(i*1.44))*Y+(i-1.5)*.041*u
   s.cyl(palm+.036*Y+(i-1.5)*.025*u,end,.015,blue,10,.76)
   s.ell(end,[.011,.013,.012],blue)
  s.cyl(palm+.035*u,palm+.093*u+.036*Y,.023,blue,10,.65)
  s.ell(palm+.093*u+.036*Y,[.016,.017,.016],blue)
def person(s,t,h):
 j,v=clock(t);sway=sin(1.37*t)*.024
 check=step(v,4.6,7.2)
 foot=a(-1.815,0,-2.59)
 ang=3.48+.92*check+.26*sin(t*.7)
 # front faces the outboard load, then the hopper
 fw=a(cos(ang),0,sin(ang));side=unit(np.cross(fw,Y))
 hip=foot+Y*(.87+.016*sin(2.6*t))+side*sway
 chest=hip+.458*Y+.098*fw
 for k in [-1,1]:
  ankle=foot+side*.16*k+fw*k*.058+.104*Y
  knee=mix(ankle,hip+.106*k*side,.5)+fw*.12
  s.ell(ankle+fw*.064,[.088,.077,.172],rub,basis(fw))
  s.cyl(ankle,ankle+.215*Y,.091,char,14)
  s.cyl(ankle+.167*Y,ankle+.22*Y,.095,yellow)
  s.cyl(ankle+.209*Y,knee,.097,oil,12,1.12)
  s.ell(knee,[.107,.102,.102],oil)
  s.cyl(knee,hip+.105*side*k,.113,sun,14,1.04)
 orient=np.array([side,Y,fw])
 s.ell(hip,[.231,.16,.175],oil,orient)
 def torso(h0,h1,r,w,c):
  q=mix(hip,chest,h0);p=mix(hip,chest,h1)
  s.obj(pipe(18,w),(q+p)/2,a(r,r*.755,np.linalg.norm(p-q)),c,np.array([side,unit(np.cross(Y+.2*fw,side)),unit(p-q)]))
 torso(.03,.22,.246,.92,oil);torso(.2,.91,.227,1.1,coat);torso(.88,1.11,.244,.85,coat)
 for a0,a1,c in [(.21,.29,rub),(.48,.55,char),(.73,.82,reflect)]:torso(a0,a1,.262,1,c)
 for sign in [1,-1]:
  s.box(chest+fw*.15+side*.103*sign-Y*.062,[.13,.277,.082],orange,orient)
  s.box(chest+fw*.196+side*.103*sign-Y*.023,[.076,.09,.008],reflect,orient)
 s.box(chest+fw*.191+side*.08-Y*.142,[.086,.156,.065],char,orient)
 s.cyl(chest+.079*side+.201*fw-.078*Y,chest+.079*side+.201*fw+.083*Y,.008,rub)
 head=chest+.235*Y+.029*fw
 front=unit(h-head+1.44*Y) if v>2 and v<6 else unit(fw-.34*Y)
 turn=step(v,2,4)*(1-step(v,5.3,6.6))
 front=unit(mix(unit(fw-.32*Y),front,turn))
 signal=step(t,18.2,18.8)*(1-step(t,19.36,20))
 front=unit(mix(front,unit(a(.61,.03,-1)),signal*.79))
 face=basis(front);sx,uy,_=face
 s.ell(head-.051*front,[.159,.195,.16],sun,face,10)
 s.ell(head+.028*front,[.138,.169,.121],char,face,9)
 s.ell(head+.064*front,[.111,.134,.099],skin,face)
 s.ell(head-.015*uy+.16*front,[.025,.033,.024],skin*1.07,face)
 s.ell(head+.124*front-.068*uy,[.095,.063,.052],char,face)
 for sign in [-1,1]:
  s.ell(head+front*.152+sign*sx*.049+uy*.031,[.056,.035,.027],navy,face)
  s.ell(head+front*.168+sign*sx*.049+uy*.04,[.042,.013,.015],steel,face)
  s.ell(head+sign*sx*.148,[.036,.071,.06],rub,face)
  s.ell(head+sign*sx*.164,[.032,.06,.051],orange,face)
 s.ell(head+.128*uy,[.163,.107,.165],ivory,face,9)
 s.ell(head+.09*uy+.024*front,[.183,.017,.221],ivory,face,9)
 s.ell(head+.128*uy+front*.157,[.065,.031,.023],paint,face)
 # Forward hand stays on the pole while the free hand signals.
 root,dst,d=handle(t,h)
 hand0=dst+d*.223
 arm(s,chest-.221*side,hand0,-side-.75*Y,d)
 arm(s,chest+.221*side,mix(dst-d*.058,chest+.49*side+.25*Y+.22*fw,signal),side-.72*Y,d,signal)
def hand(s,loc,direction,offset,forearm,cl):
 w=loc+vec(offset)
 sleeve(s,w+vec(forearm),w,cl)
 grip(s,w,loc,direction)
def controls(s,t,lever,eye,ratchet,h):
 if t<1.8:hand(s,lever+.01*Y,Z,[.075,.018,.082],[.235,-.181,.22],coat)
 elif t<5.5:
  hand(s,ratchet,Z,[.077,-.035,.035],[.234,-.168,.155],sun)
  hand(s,a(-2.24,1.016,-3.014),Z,[.095,.038,.034],[.218,-.126,.187],sun)
 elif t<14.4:
  root,dst,d=handle(t,h)
  hand(s,dst-.058*d,d,[.084,-.026,-.038],[.283,-.117,.012],sun)
  hand(s,dst+.224*d,d,[.098,.01,.053],[.284,-.157,.135],sun)
 else:
  # Deckhand at release station reaches for the physical ring, then pulls.
  u=step(t,16.32,18.29)
  hand(s,mix(a(-1,1.01,-4.12),ring(t)-.073*Y,u),Z,[.098,-.042,-.016],[.23,-.14,-.075],coat)
def camera(t):
 j,v,h,axis=state(t)
 if t<1.8:
  eye=a(-.86,1.624,-4.108)
  aim=a(-1.88,1.036,-4.89);fov=61
 elif t<5.5:
  u=step(t,3.68,5.6)
  eye=a(-1.812-.245*u,1.606,-2.757)
  aim=mix(a(-2.24,1.025,-3.241),a(-2.659,.463,-3.516),u);fov=68
 elif t<14.4:
  lean=step(t,6.5,8.59)*(1-step(t,11.6,13.5))
  eye=a(-2.196-.22*lean,1.63,-2.644-.28*lean)
  fov=69
  blend=.5+.09*step(t,7.4,9.9)+.22*step(t,11.7,13.8)+.21*lean
  aim=mix(held(t),h-.164*Y,blend)
  aim+=a(.098-.097*lean,-.012,-.018-.1*lean)
 else:
  eye=a(-.811,1.629,-4.01)
  dump=step(t,20.17,22.32)
  aim=mix(h-.217*Y,H+.826*Y,.12+.84*dump)
  aim+=a(.108,-.062,-.068)*step(t,16.4,17.89)
  fov=63+2*step(t,16.45,18.2)
 eye+=a(.012*sin(t*3.4),.014*sin(t*2.7),.012*cos(t*2.52))
 aim+=a(.02*sin(t*2),.012*sin(t*2.37),.017*cos(t*1.75))
 fw=unit(aim-eye);right=unit(np.cross(Y,fw));up=np.cross(fw,right)
 return eye,fw,right,up,fov
