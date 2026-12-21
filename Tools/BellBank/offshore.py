"""25 fps real-time extracts of the same outward run. No time scaling."""
# start / duration in seconds, then look left-right, elevation, field of view, lean in m
cuts=[
 (0,10,(-100,0),(0,-6),(61,59),(0,0)),
 (50,5,(56,88),(-4,-4),(53,49),(.39,.39)),
 (88,6,(0,-9),(-6,-3),(56,53),(0,0)),
 (133,7,(-34,-40),(1.6,2.1),(39,36),(-.43,-.29)),
 (170,10,(-74,-90),(3.7,4.1),(37,35),(.04,.0)),
 (195,6,(63,97),(-2,-3),(47,45),(.22,.12)),
 (329,7,(0,-14),(-7,-4),(56,54),(0,0)),
 (360,9,(-56,-85),(0,0),(43,38),(0,0))
]
def view(n,u):
    def tween(a,b,x):return a+(b-a)*x
    def ease(x):
        x=max(0,min(1,x));return x*x*(3-2*x)
    if n==0:u=ease((u-.17)/.45)
    if n in [2,6]:u=ease((u-.19)/.79)
    return [tween(a,b,u) for a,b in cuts[n][2:]]
if __name__=='__main__':
    import passage as p
    frames=p.root/'frames';frames.mkdir(exist_ok=True)
    f=0
    for n,(t,d,*_) in enumerate(cuts):
        for i in range(d*25):
            file=frames/f'{f:04}.jpg'
            if not file.exists():
                p.camera(t*25+i,*view(n,i/(d*25))).save(file,quality=96,subsampling=0)
            f+=1
            if f%100==0:print(f,flush=True)
