"""Author the opaque Livery atlas for the Loft bake. Needs Pillow and DejaVu fonts.
Tile edges extend into gutters. The lower right 256x128 feeds TackleBake."""
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
from random import Random
rng=Random(714)
out=Image.new('RGB',(1024,512),'#173545')
navy='#15445c';cream='#fff0cc';dark='#142b39';ochre='#ecab49'
def tile(x,y,w,h,label,bg=navy,fg=cream,fw=.81,fh=.64,border=False,oy=.5):
 img=Image.new('RGB',(w,h),bg)
 d=ImageDraw.Draw(img)
 if border:
  r=max(1,h//45)
  d.rounded_rectangle((r*2,r*2,w-2*r-1,h-2*r-1),r*2,outline=fg,width=r)
 font=ImageFont.truetype("DejaVuSansCondensed-Bold.ttf",140)
 a,b,c,e=font.getbbox(label)
 stencil=Image.new('L',(c-a,e-b))
 ImageDraw.Draw(stencil).text((-a,-b),label,255,font)
 W,H=int(w*fw),int(h*fh)
 img.paste(fg,((w-W)//2,int(oy*h)-H//2,(w-W)//2+W,int(oy*h)-H//2+H),stencil.resize((W,H),Image.Resampling.LANCZOS))
 if x<768 or y<384:
  for _ in range(w*h//55):
   i=rng.randrange(w);j=rng.randrange(h)
   img.putpixel((i,j),tuple(int(c*rng.uniform(.73,1)) for c in img.getpixel((i,j))))
 g=4 if x>=768 and y>=384 else 8
 out.paste(img.resize((w+2*g,h+2*g),box=None),(x-g,y-g))
 for i in range(g,0,-1):
  for dx,dy in ((i,0),(-i,0),(0,i),(0,-i)):
   out.paste(img,(x+dx,y+dy))
 out.paste(img,(x,y))
tile(8,8,1008,100,'TIN MINNOW','#dfdac6',dark,.927,.72,True)
tile(8,124,1008,110,'TIN MINNOW',navy,cream,.86,.65,True)
for i in range(6):
 tile(8+i*112,250,96,92,str(i+1),navy,cream,.46,.64,True)
tile(680,250,136,92,'TM',dark,cream,.60,.34)
tile(832,250,184,92,'16','#80ba91',dark,.38,.69)
tile(8,358,180,64,'TM',navy,cream,.55,.67,True)
tile(8,438,180,64,'ICE',navy,cream,.77,.70,True)
tile(204,358,92,144,'ICE',navy,cream,.79,.245,True)
tile(312,358,112,144,'DECK',dark,cream,.75,.135,False,.832)
tile(440,358,128,144,'PWR    COM',navy,cream,.82,.084,False,.453)
tile(584,358,176,64,'PIER 07',dark,cream,.9,.54,True)
# Bottom 16 rows are reserved for the tackle palette.
for i in range(6):
 tile(772+42*i,388,34,32,str(i+1),dark,cream,.44,.68)
tile(772,428,110,42,'ICE','#256860',cream,.32,.42)
tile(891,428,84,60,'ICE','#98b2ad',dark,.34,.115)
# Same small painted plate edges can share the lettering material.
ImageDraw.Draw(out).rectangle((584,438,671,511),fill='#164F66')
ImageDraw.Draw(out).rectangle((672,438,759,511),fill='#80BA91')
out.save(Path(__file__).resolve().parents[2]/'Assets/Minnow/Art/Livery.png',optimize=True)
