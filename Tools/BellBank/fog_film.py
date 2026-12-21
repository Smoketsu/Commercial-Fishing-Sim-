"""Screen the mate's real Plotter between helm shots. One second of film per second of sea time."""
# second, duration, then start and end of gaze, pitch, vertical FoV, lean. Short rows are chart cuts.
cuts=[
    (6,5,(0,0),(-5,-4),(58,54),(0,0)),
    (48,6,(48,79),(-4,-4),(51,47),(.4,.4)),
    (130,11,(-33,-41),(1,1),(41,38),(-.43,-.30)),
    (142,4),
    (213,6,(-86,-94),(1,0),(41,41),(0,0)),
    (246,6,(67,90),(-3,-3),(44,42),(.17,.11)),
    (381,7,(-9,0),(-6,-4),(53,50),(0,0)),
    (390,6),
    (396,4,(0,5),(-4,-3),(51,46),(0,0)),
    (400,5),
    (405,5,(6,17),(-1,-2),(40,36),(0,0))
]
if __name__=='__main__':
    import passage as p
    import numpy as np
    from PIL import Image
    frames=p.root/'film';frames.mkdir(exist_ok=True)
    log=np.loadtxt(p.root/'fog.csv',skiprows=1,delimiter=',')
    def shot(n,i,clear=False):
        t,d,*pose=cuts[n]
        k=t*25+i
        if not pose:
            chart=Image.frombytes('RGBA',(1200,700),(p.root/'mate'/f'{k//5}.rgba').read_bytes()).transpose(Image.Transpose.FLIP_TOP_BOTTOM).convert('RGB').resize((round(p.h*12/7),p.h),Image.Resampling.LANCZOS)
            page=Image.new("RGB",(p.w,p.h),"#081922")
            page.paste(chart,((p.w-chart.width)//2,0));return page
        args=[a+(b-a)*i/(25*d) for a,b in pose]
        return p.camera(k,*args,bank=0 if clear else log[k,6])
    if '--proof' in p.sys.argv:
        for n,cut in enumerate(cuts):
            for sec in ([1,4,8] if n==2 else [cut[1]//2]):
                shot(n,sec*25).save(p.root/f'view{n}-{sec}.jpg',quality=95)
        raise SystemExit()
    cursor=0
    for n,cut in enumerate(cuts):
        for i in range(25*cut[1]):
            path=frames/f'{cursor:04d}.jpg'
            if not path.exists():shot(n,i).save(path,quality=95,subsampling=0)
            cursor+=1
            if cursor%100==0:print(cursor,flush=True)
    print('complete',cursor)
