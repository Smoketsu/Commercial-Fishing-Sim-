"""Build the S1 trial kit. World units are metres, X starboard, Y up, Z forward."""
from math import sin,cos,pi
from pathlib import Path
import csv
art={}
steel='8B9C9D'; blue='21516D'; rust='A9532B'; dark='182C35'; brass='E5AA49'; grip='E06425'; cream='DFDBBD'; rope='D3BE83'
def piece(name):global parts;parts=art[name]=[]
def box(p,d,c):parts.append(('box',*p,*d,c))
def ball(p,d,c):parts.append(('ball',*p,*d,c))
def rod(a,b,r,c):parts.append(('rod',*a,*b,r,c))
def loop(x,y,z,r,w,c,n=18):
 for i in range(n):
  def p(a):return (x+r*cos(a*2*pi/n),y,z+r*sin(a*2*pi/n))
  rod(p(i),p(i+1),w,c)
piece('Rack')
for z in (4.52,5.82):
 for x in (-1.64,-2.39):
  box((x,.46,z),(.067,.92,.067),steel)
  box((x,.05,z),(.12,.1,.12),rust)
box((-2.02,.85,5.17),(.89,.07,1.44),blue)
box((-2.02,.89,5.17),(.86,.025,1.41),steel)
box((-1.7,.933,5.17),(.055,.075,1.34),dark)
for i in range(13):box((-1.7,.975,4.52+i*.1),(.06,.025,.012),brass if i%4==0 else steel)
for z in (4.87,5.55):
 box((-2.02,.27,z),(.53,.38,.59),blue)
 for i in range(3):loop(-2.02,.48+.035*i,z,.205,.021,rope,13)
for z in (5.09,5.39):box((-2.03,.945,z),(.38,.09,.024),grip)
for x in (-2.22,-1.84):box((x,.945,5.24),(.024,.09,.32),grip)
box((-2.03,.91,5.24),(.38,.024,.32),cream)
box((-1.59,1,4.69),(.13,.22,.33),blue)
for i,c in enumerate(['A3281D',brass,'66B89D']):rod((-1.53,1,4.59+i*.1),(-1.499,1,4.59+i*.1),.036,c)
piece('Lead')
for z in (5.02,5.42):
 rod((-2.45,1.01,z),(-3.56,1.23,z),.047,steel)
 rod((-2.41,.54,z),(-3.32,1.17,z),.035,blue)
 rod((-3.52,1.23,z),(-3.52,1.52,z),.058,steel)
 rod((-3.52,1.52,z),(-3.52,1.55,z),.069,brass)
rod((-3.53,1.22,5.03),(-3.53,1.22,5.41),.092,steel)
for x in (-2.84,-2.54):
 rod((x,1.14,4.96),(x,1.14,5.48),.038,dark)
for z in (4.97,5.47):box((-2.69,1.17,z),(.47,.36,.038),blue)
for j in range(2):
 rod((-2.6+j*.1,1,5.5),(-2.5,.55,5.74+j*.06),.022,dark)
 rod((-2.5,.55,5.74+j*.06),(-2.29,.42,5.6),.022,dark)
piece('Wheel')
rod((0,0,-.2),(0,0,.2),.192,dark)
for z in (-.19,.19):
 rod((0,0,z-.02),(0,0,z+.02),.228,steel)
 rod((0,0,z-.055),(0,0,z+.055),.09,blue)
 for i in range(6):
  a=i*pi/3
  rod((.13*cos(a),.13*sin(a),z-.03),(.13*cos(a),.13*sin(a),z+.03),.014,brass)
for i in range(12):
 a=i*pi/6
 box((.192*cos(a),.192*sin(a),0),(.016,.016,.35),brass if i==0 else steel)
piece('Sling')
for z in (-.31,0,.31):
 rod((-.18,.15,z),(0,0,z),.022,brass);rod((0,0,z),(.18,.15,z),.022,brass)
for x in (-.18,.18,0):rod((x,.15 if x else 0,-.37),(x,.15 if x else 0,.37),.028,dark)
piece('Hook')
rod((0,.113,0),(0,.038,0),.005,steel)
for i in range(10):
 def p(a):return (0,.038-.031*sin(a*.37),.031-.031*cos(a*.37))
 rod(p(i),p(i+1),.005,cream)
rod(p(10),(0,.048,.043),.004,steel)
ball((0,.113,0),(.016,.016,.016),brass)
for side,c in [('A',brass),('B',grip)]:
 piece(side)
 ball((0,.055,0),(.49,.59,.49),c)
 rod((0,-.13,0),(0,.88,0),.036,dark)
 rod((0,.30,0),(0,.42,0),.05,cream)
 box((0,.76,.21),(.024,.24,.39),c)
 box((0,.76,.29),(.027,.24,.055),cream)
 if side=='B':box((0,.76,.14),(.027,.24,.055),cream)
piece('Weight')
rod((0,-.1,0),(0,.1,0),.145,dark);rod((0,.1,0),(0,.15,0),.054,rust)
piece('Hull')
box((0,-.74,8.23),(6.8,1.45,16.46),blue)
box((0,-.035,8.23),(6.77,.07,16.46),'536664')
for x in (-3.35,3.35):
 box((x,-.3,8.23),(.16,.19,16.45),dark)
 box((x,.49,8.23),(.098,.98,16.45),blue)
 rod((x,1,0),(x,1,16.46),.064,steel)
 for i in range(12):box((x*.98,.5,.38+1.39*i),(.09,1,.12),steel)
for i in range(9):
 box((0,-.74,16.55+i*.225),(6.74-.6*i,1.42,.24),blue)
box((0,.35,14.64),(6.3,.72,5.2),steel)
for i in range(4):box((0,.09*(i+1),11.63+i*.26),(4,.18*(i+1),.26),dark)
for x,z in [(-.86,15.34),(.91,15.34)]:box((x,1.2,z),(1.55,1,.75),blue)
for x in (-2.1,2.1):
 box((x,1.62,14.9),(.13,1.8,4.6),cream)
 for z in (12.64,14.6,17.15):box((x,2.88,z),(.13,.93,.15),cream)
box((0,3.35,14.9),(4.8,.24,5.1),cream)
for x in (-2,-.1,2):box((x,2.85,17.12),(.11,.95,.11),cream)
rod((0,3.45,14),(0,6.9,14),.072,dark)
rod((-1.3,5,14),(1.3,5,14),.05,steel)
box((0,5.65,14),(1.47,.16,.25),cream)
box((-2.43,2.47,7.32),(1.76,.12,5.44),blue)
for z in (4.71,7.32,9.93):
 box((-2.47,2.31,z),(.12,.29,.12),steel)
 box((-2.47,2.15,z),(.25,.035,.34),'FFD695')
for z in (6.04,6.84,7.64,8.46,9.45):
 box((1.57,.42,z),(.78,.84,.76),blue)
 box((1.57,.875,z),(.78,.05,.76),cream if z==6.04 else steel)
box((1.57,.012,4.9),(.78,.024,1.02),dark)
box((-1.44,.4,3.55),(.72,.8,.78),blue)
rod((-3,.93,1.07),(-1.15,.93,1.07),.7,'244742')
for x in (-3,-1.16):rod((x,.93,1.07),(x+.04,.93,1.07),.765,steel)
for i in range(14):rod((-2.91+i*.12,.93,1.07),(-2.89+i*.12,.93,1.07),.715,dark)
rod((-3,0,2.04),(-3,2.44,2.04),.12,brass)
rod((-3,2.35,2.04),(-1.56,2.44,1.16),.095,brass)
loop(1.71,.96,.16,.28,.065,grip)
for x in (2.22,3.04):rod((x,0,-.21),(x,-1.96,-.21),.03,steel)
for i in range(6):rod((2.22,-.25-i*.32,-.21),(3.04,-.25-i*.32,-.21),.028,steel)
if __name__=='__main__':
 out=Path(__file__).resolve().parents[2]/'Assets/Minnow/Longline/Kit.csv'
 with out.open('w') as f:
  for name,rows in art.items():
   for row in rows:f.write(','.join([name]+[str(round(a,5)) if isinstance(a,float) else str(a) for a in row])+'\n')
