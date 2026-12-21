"""Matched visibility pairs share the exact vessel pose, camera, sea and traffic."""
import passage as p
from fog_film import cuts
import numpy as np
log=np.loadtxt(p.root/'fog.csv',skiprows=1,delimiter=',')
for n,elapsed in [(1,3),(2,9),(4,3),(5,3),(6,2),(10,3)]:
    t,d,*pose=cuts[n]
    k=(t+elapsed)*25
    args=[a+(b-a)*elapsed/d for a,b in pose]
    for name,density in [('clear',0),('mist',log[k,6])]:
        im=p.camera(k,*args,bank=density)
        im.save(p.root/f'{name}{n}.jpg',quality=93)
