from view import *
import subprocess
from functools import lru_cache
FPS=20
# start, camera rail, aim, vertical fov, deck, title, activity
shots=[
(0,(-1.4,2.66,13.03),(-.29,2.68,13.11),(.15,2.38,14.9),71,1,'Take the helm','The mate plots the fishing course.'),
(3.91,(1.5,-.74,3.95),(.97,-.78,4.11),(1.37,-1.18,5.6),69,2,'Below deck','The engineer heads past the diesel to the hold.'),
(6.22,(-16,10,-10),(-20,16,0),(-5,.4,6.4),55,0,'Set the net','The skipper holds a slow turn as the winch pays out.'),
(11.57,(2.11,1.78,.51),(1.75,1.75,.51),(-1.54,1.03,2.04),61,0,'Haul alongside','The winch operator starts the haul.'),
(14.23,(-11,8,-6),(-6,6,-4),(-6,.64,2),61,0,'Close the ring','The crew stands by at the port benches.'),
(18,(.79,1.86,3.58),(.67,1.76,4.45),(-1.79,1.05,5.94),63,0,'Sort four lots','The processor sorts the catch and moves up the line.'),
(21.12,(.08,1.66,6.05),(-.19,1.68,6.31),(.06,.98,8.57),72,0,'Across the deck','The packer takes each iced crate to the chute.'),
(24.03,(.04,-.79,10.68),(.12,-.89,10.51),(-.19,-1.2,8.54),70,2,'First crate into P3','The engineer opens the gate, stacks and latches.'),
(26.17,(-.18,1.9,10.22),(-.22,1.83,10.42),(.13,1.04,8.38),71,0,'Last delivery','The packer feeds the last two crates.'),
(28.77,(.14,-.81,11.26),(.01,-.74,11.91),(.10,-1.21,9.1),70,2,'Trim the load','The engineer alternates port and starboard racks.'),
(34.64,(-.21,2.59,13.08),(.19,2.58,13.21),(0,2.36,15.25),73,1,'Return course','The mate marks the return leg. The skipper turns.'),
(36.5,(15,6,22),(12,8,27),(0,1,9),52,0,'Catch secured','Four crates stowed. Both gates latched.'),
(39.0,)]
@lru_cache(None)
def font(s,cond=False):
 path='barlow-condensed/BarlowCondensed_700Bold.ttf' if cond else 'inter/Inter_700Bold.ttf'
 size=round(s*W/1280)
 try:return ImageFont.truetype(os.path.join(os.environ.get('B31_FONTS','/usr/share/fonts/truetype/artifacts'),path),size)
 except OSError:return ImageFont.truetype('DejaVuSans-Bold.ttf',size)
def draw(t):
 index=max(i for i,row in enumerate(shots[:-1]) if row[0]<=t)
 a,o,p,target,fov,room,head,body=shots[index]
 u=(t-a)/(shots[index+1][0]-a)
 eye=V(*o)*(1-u)+V(*p)*u
 w=state(t)
 im=scene(t,eye,target,fov,room)
 d=ImageDraw.Draw(im,'RGBA')
 k=W/1280
 def rect(x,y,x1,y1,c):d.rectangle((x*k,y*k,x1*k,y1*k),fill=c)
 def txt(x,y,label,size=19,c='#f7f4eb',cond=False,anchor='lm'):
  d.text((x*k,y*k),label,font=font(size,cond),fill=c,anchor=anchor)
 mint='#87ecda';gold='#ffca6e';ink=(5,22,33,225)
 rect(0,0,1280,59,ink)
 rect(23,16,28,42,mint)
 txt(42,28,'BLUE HERON',32,'#faf9f1',True);txt(191,30,'B3.1',19,mint)
 txt(276,30,'6 / 6   •   AUTOMATED CREW',18)
 txt(700,30,'C# SIMULATION REPLAY',16,'#aac0ca')
 txt(1062,30,f"{w['Knots']:.1f} kn",19,gold,False,'rm')
 txt(1164,30,f"{round(w['Heading'])%360:03}°",19,'#ffffff',False,'rm')
 txt(1255,30,f"00:{int(t):02}",19,mint,False,'rm')
 rect(0,611,1280,720,ink);rect(0,714,1280*t/39,720,mint)
 txt(26,645,head.upper(),37,'#ffffff',True)
 txt(26,686,body,19,'#e6eeee')
 for j,(lab,val) in enumerate([('CATCH',str(w['CatchKg'])+' kg'),('CHUTE',str(w['Waiting'])+' / 2'),('P3   PORT',str(w['Count'][2])),('S3   STBD',str(w['Count'][8]))]):
  x=749+j*133
  rect(x-16,631,x-15,691,'#445963')
  txt(x,642,lab,15,'#abc1c9')
  txt(x,678,val,32,mint if j>1 else '#ffffff',True)
  if j>1:
   shut=w['Shut'][2 if j==2 else 8]
   txt(x+26,680,'SHUT' if shut else 'OPEN',13,mint if shut else gold)
 return im
if __name__=='__main__':
 if len(sys.argv)==1:
  out=Image.new('RGB',(W*3,H*4))
  for i,s in enumerate(shots[:-1]):out.paste(draw((s[0]+shots[i+1][0])*.5),(i%3*W,i//3*H))
  out.save('sheet.jpg',quality=92)
 else:
  a,b=map(int,sys.argv[1:3])
  with subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-framerate',str(FPS),'-i','-','-an','-c:v','libx264','-threads','2','-crf','17','-preset','veryfast','-pix_fmt','yuv420p',f'part{a}.mp4'],stdin=subprocess.PIPE) as pipe:
   for j in range(a,b):
    im=draw(j/FPS)
    if j%40==0:print(j,flush=True)
    pipe.stdin.write(im.tobytes())
   pipe.stdin.close()
