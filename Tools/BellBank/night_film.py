"""Inbound helm cuts in real time. Source samples and output frames both run at 25 Hz."""
# start, duration, head turn, elevation, field of view and lean
cuts=[
 (170,7,(67,80),(2,2),(45,43),(.12,.09)),
 (272,7,(0,4),(-6,-4),(58,53),(0,0)),
 (323,6,(28,36),(-1,0),(42,40),(.43,.42)),
 (346,8,(46,54),(-1,1),(48,45),(.31,.34)),
 (370,7,(22,5),(-2,-4),(51,54),(.15,0)),
 (392,19,(3,-6),(-5,-2),(59,60),(0,0))
]
def gaze(c,i):
    u=i/(25*c[1])
    if c[0]==392:u=min(1,u*1.45)
    if c[0] in (392,370,272):u=u*u*(3-2*u)
    return [a+(b-a)*u for a,b in c[2:]]
if __name__=='__main__':
    import sys
    sys.argv.append('--night')
    import passage as p
    frames=p.root/'film';frames.mkdir(exist_ok=True)
    index=0
    for cut in cuts:
        for i in range(cut[1]*25):
            file=frames/f'{index:04d}.jpg'
            if not file.exists():
                p.camera(25*cut[0]+i,*gaze(cut,i)).save(file,quality=95,subsampling=0)
            index+=1
            if index%100==0:print(index,flush=True)
    print('complete',index)
