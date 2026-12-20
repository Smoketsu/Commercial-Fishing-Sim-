from deck import *
# The input trace ends in one lift. Elapsed seconds are also the render clock.
def clock(t):
 return 0,float(np.interp(t,[0,6,8.7,11.52,14.96,17.8,20.58,21.1,24],[-10,-3,.03,1.72,5,6.5,7.74,8.12,11.02]))
def level(x,z,t):
 return -.8+.073*np.sin(1.08*x-.67*z+t*1.83)+.045*np.sin(.5*x+1.89*z+t*2.34)+.085*np.sin(t*1.32)
def secure(t):
 return .45*step(t,2,2.89)+.55*step(t,3.25,4.55)
def sweep(t):
 return step(t,8.46,10.99)*(1-step(t,11.3,14.87))
def power(t):return (1-step(t,1,1.75))*.96
times=np.arange(0,25,.005)
dist=10.84+np.cumsum([power(t) for t in times])*.005*1.28
def motor(t):
 slew=step(t,15,17.93)
 ang=mix(pi-.216,atan2(.71,.32),slew)
 z=.78*sin(ang)
 x=.78*cos(ang)
 return a(x,0,z)
# Short suspended load. Small-angle pendulum driven by horizontal boom acceleration,
# horizontal effective gravity and a lateral guide force on the handle.
def suspended(assist=True):
 d=.005
 ts=times
 anchor=np.array([motor(t) for t in ts],dtype='d')
 dd=np.gradient(np.gradient(anchor,d,axis=0),d,axis=0)
 pos=np.zeros(3);vel=np.zeros(3);vals=[]
 for k,t in enumerate(ts):
  guide=step(t,17.62,19.22) if assist else 0
  wave=a(.28*sin(2.36*t),0,.11*sin(t*2.63))*(1-.71*guide)
  acc=-dd[k]+wave-(9.81/.82+guide*16)*pos-(1.03+guide*6.3)*vel
  vel+=acc*d;pos+=vel*d
  vals.append(pos.copy()*step(t,14,15.2))
 return np.array(vals)
swing=suspended()
def state(t):
 j,v=clock(t)
 arm=motor(t);axis=arm/.78
 y=1.66-2.696*step(t,5.54,8.82)+2.803*step(t,11.4,14.9)
 u=sweep(t)
 guide=a(-.06-.274*u,0,-.02-.263*u)*step(t,6.6,8.48)*(1-step(t,12.5,14.8))
 sway=vec([np.interp(t,times,q) for q in swing.T])
 h=P+arm+Y*(y+.59*np.dot(sway,sway))+guide+sway
 return j,v,h,axis
def trip(t):return step(t,20.58,21.1)
def ring(t):
 # Hand takes slack while waiting for centre, then pulls the release ring inboard.
 take=step(t,18.3,18.88)
 return a(-1.506,1.242,-3.854)+take*a(.066,.026,-.023)+trip(t)*a(.326,-.119,-.09)
def held(t):
 return a(-2.432+.075*sin(1.7*t),1.212+.084*cos(2*t)-.121*step(t,6.6,8.3)*(1-step(t,11.7,13.5)),-2.975-.157*sweep(t))
def handle(t,h):
 # A joint at the rim and three telescoping sections for the cramped deck.
 dst=mix(held(t),a(-1.73,1.25,-2.925),step(t,14.8,18.3))
 radial=unit((dst-h)*a(1,0,1))
 start=h+radial*.267
 return start,dst,unit(dst-start)
