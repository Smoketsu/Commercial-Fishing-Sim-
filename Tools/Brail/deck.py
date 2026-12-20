from shapes import *
P=a(-2.1,0,-4.20);H=a(-1.78,0,-3.49);R=a(-2.38,1.24,-5.12);D=a(-1.68,.84,-4.96)
def deck():
 s=Build();box=s.box;cy=s.cyl
 # Deck, transom, plating, stanchions and scuppers
 box([0,-.06,-2.5],[4.6,.12,6.1],base)
 for j in range(13):
  z=-5.3+.45*j
  box([0,.002,z],[4.49,.006,.443],col('456369')*(.94+.05*sin(j*12)))
  for x in [-2,-1.17,1.17,2]:
   cy([x,.002,z+.19],[x,.01,z+.19],.016,steel,6)
 for side in [-1,1]:
  x=2.25*side
  box([x,-.28,-2.5],[.099,1.67,5.99],paint)
  box([x,.535,-2.5],[.136,.07,5.98],ivory)
  cy([x,.98,-5.45],[x,.98,1],.039,ivory,14)
  for j in range(8):
   z=-5.45+10.9*j/12
   box([x-side*.06,.29,z],[.085,.55,.084],base)
   cy([x,.52,z],[x,.98,z],.029,steel)
   cy([x,.91,z],[x,.96,z],.036,chrome)
   box([x-side*.07,.054,z+.33],[.034,.078,.22],rub)
   for y in [.08,.46]:cy([x-.09*side,y,z],[x-.109*side,y,z],.018,chrome,6)
  x=side*1.45
  box([x,-.26,-5.45],[1.7,1.64,.105],paint)
  box([x,.55,-5.45],[1.73,.09,.148],ivory)
  cy([side*.61,.98,-5.45],[2.25*side,.98,-5.45],.038,steel)
  for x in [.61,1.26,2.25]:cy([side*x,.52,-5.45],[side*x,.98,-5.45],.03,ivory)
 for x in [-.41,.41]:cy([x,.02,-5.29],[x,.83,-5.29],.038,steel)
 # aft deck service grating
 box([0,.012,-3.33],[.89,.025,1],rub)
 for j in range(-5,6):box([j*.079,.029,-3.33],[.02,.015,.94],steel)
 for j in [-1,1]:box([0,.029,-3.33+j*.47],[.83,.02,.04],chrome)
 # machined winch frame and rails
 box(D-.775*Y,[.96,.13,.74],navy)
 for side in [-1,1]:
  v=D+side*.327*Z
  for j in [-1,1]:
   cy(v+j*.34*X-.69*Y,v+.045*j*X,.063,paint,8)
   cy(v+j*.4*X-.73*Y,v+j*.4*X-.67*Y,.038,chrome,6)
  cy(v-.049*Z,v+.049*Z,.145,paint,24)
  q=v+.058*Z*side
  cy(q-.012*Z*side,q+.024*Z*side,.096,steel,24)
  for j in range(6):
   o=q+.11*(X*cos(j*pi/3)+Y*sin(j*pi/3));cy(o,o+.017*side*Z,.015,chrome,6)
  q=R+.29*Z*side
  cy(q-.7*Y,q+.07*Y,.043,paint)
  cy(q-.046*Z,q+.046*Z,.098,steel,16)
  cy(q,q+.06*side*Z,.05,navy)
 cy(R-.26*Z,R+.26*Z,.088,chrome,32)
 for j in [-1,1]:cy(R+j*.226*Z,R+j*.252*Z,.124,yellow,24)
 # hydraulic power head and hoses
 for j in range(7):
  p=D+Z*.295-.42*Y+X*(.032*j-.14)
  cy(p,p+.025*X,.154,base if j%2==0 else steel,16)
 for i in range(3):
  s.tube([D+a(.1+i*.05+.08*sin(u*pi),-.45+.4*u,.31+.08*sin(pi*u)) for u in np.linspace(0,1,14)],.014,rub)
 # operator controls
 q=a(-1.27,.91,-4.413)
 cy(q-.86*Y,q,.055,paint);box(q,[.38,.135,.212],navy);box(q+.074*Y,[.36,.02,.19],steel)
 for j,c in enumerate([lime,yellow,red]):
  o=q+.10*X+(j-1)*.051*Z
  cy(o+.081*Y,o+.1*Y,.017,c)
 cy(q-.105*X+.085*Y,q-.105*X+.11*Y,.052,yellow)
 cy(q-.105*X+.11*Y,q-.105*X+.15*Y,.033,red)
 box(q+.087*Y,[.135,.016,.046],rub)
 # crane and intake
 for y,h,r,c in [(0,.12,.16,navy),(.12,.22,.129,brass),(.22,2.57,.081,paint),(.68,.765,.105,steel),(1.65,1.77,.095,brass),(2.4,2.64,.112,steel),(2.64,2.77,.091,navy)]:
  cy(P+y*Y,P+h*Y,r,c,20)
 for y in [1.01,1.13,1.25,1.37]:cy(P+Y*y,P+Y*(y+.057),.088,yellow,20)
 for side in [-1,1]:
  p=H+.342*X*side
  box(p+.415*Y,[.038,.83,.78],paint)
  box(p+.851*Y,[.046,.052,.81],chrome)
  p=H+.37*Z*side
  box(p+.417*Y,[.70,.83,.04],base)
  box(p+.85*Y,[.71,.052,.045],brass)
  for h in [.12,.625]:box(H+Y*h+.367*X,[.014,.036,.755],steel)
 for j in range(7):
  p=H+.376*X+.728*Y+Z*(j-3)*.098
  box(p,[.012,.082,.09],yellow if j%2==0 else rub)
 box(H+.565*Y,[.67,.06,.75],dark)
 # hydraulic hoist pendant on receiver corner
 p=H+.374*X-.31*Z
 cy(p+.38*Y,p+.953*Y,.027,chrome)
 box(p+.973*Y,[.105,.18,.108],brass)
 for i,c in enumerate([lime,red]):cy(p+a(.048,.935+i*.078,0),p+a(.067,.935+i*.078,0),.025,c)
 # cabin aft bulkhead
 box([0,1.17,1],[2.84,2.34,.16],ivory)
 for x in [-.96,.96]:
  box([x,1.52,.91],[.7,.84,.062],navy);box([x,1.52,.872],[.62,.75,.04],col('34606b'))
 return s.end()
