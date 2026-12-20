from action import *
import csv
# Observer for the cinematic. Numerical checks refer to sampled paths, not to a physics solver.
with open('Underwater-set.csv') as fd:
    incoming=[int(q['tag']) for q in csv.DictReader(fd) if float(q['seconds'])==29.50 and q['route']=='Inside']
assert len(set(incoming))==len(incoming)==9
print('Carried over from A',incoming)
def ok(dx,dz,speed,ready,space,n):
    # .34 m and .35 m half-clearances of interior for a .28 m envelope
    return abs(dx)+.28<=.34 and abs(dz)+.28<=.35 and speed<.30 and ready and space>=n
assert not ok(.07,0,0,True,4,4)
assert not ok(0,0,.3,True,4,4)
assert not ok(0,0,.05,False,4,4)
assert not ok(0,0,.01,True,3,4)
print('Trip guard refused an offset basket, high speed, missing ready signal and insufficient room.')
def speed(t):return np.linalg.norm(state(t+.001)[2]-state(t-.001)[2])/.002
free=suspended(False)
guided=[];untouched=[];rail=[];lip=[];speeds=[]
with open('crew-path.csv','w') as fp:
    w=csv.writer(fp,lineterminator="\n")
    w.writerow(['film_s','haul_m','takeup','hoop_x','hoop_y','hoop_z','speed_mps','ready_signal','trip_pull','aboard','offset_m','unguided_offset_m','travel_m'])
    prev=0
    for k in range(2401):
        t=k*.01
        j,v,h,axis=state(t)
        dx,dy,dz=h-H
        m=np.interp(t,times,dist)
        cnt=sum(v>8.55+.13*i for i in range(4))
        ready=t>=20 and t<21.12
        if abs(dx+.47)<=.319:rail.append(h[1]-.51-1.019)
        a1=np.linalg.norm((h-H)*a(1,0,1))
        a2=np.linalg.norm((h-H-swing[2*k]+free[2*k])*a(1,0,1))
        travel=np.linalg.norm(ring(t)-ring(20.58)) if t>=20.58 else 0
        sp=speed(t)
        w.writerow([f'{t:.2f}',*[round(float(x),6) for x in (m,secure(t),*h,sp)],int(ready),round(trip(t),6),cnt,*[round(float(x),6) for x in (a1,a2,travel)]])
        if 2058<=k<=2110:
            assert ok(dx,dz,sp,ready,4,4)
            lip.append(min(.34-.28-abs(dx),.35-.28-abs(dz)))
            speeds.append(sp)
        if 1900<=k<=2110:
            guided.append(a1);untouched.append(a2)
        if t<=21.1:assert cnt==0
        assert prev<=cnt<=prev+1 and (cnt==0 or trip(t)==1)
        prev=cnt
assert min(rail)>0 and min(lip)>0 and cnt==4
assert np.mean(guided)<np.mean(untouched)
print(f'Four tags {incoming[:4]} aboard, {incoming[4:]} still wet.')
print(f'Over rail {min(rail):.3f} m minimum vertical clearance. During pull {max(speeds):.4f} m/s peak, {min(lip):.3f} m minimum side margin.')
print(f'19.00 to 21.10 s mean centre offset guided {np.mean(guided)*100:.2f} cm, free {np.mean(untouched)*100:.2f} cm.')
print(f'Ring travel {travel:.3f} m')
# Check the first filmed dip against the actual tessellated pocket's lower boundary.
# Test horizontal circular sections of the brail against the corresponding perimeter.
def margin(t):
    _,v,h,_=state(t);s=Build();cen,r,_=pocket(s,t)
    verts=s.web[0][:,:3].reshape(112,13,6,3)
    rim=verts[:,0,0]
    clearance=[]
    for u in np.linspace(0,1,11):
        y=h[1]-.51*u
        if y>max(rim[:,1]):continue
        f=np.clip((rim[:,1]-y)/(1.78+np.maximum(0,rim[:,1]+.61)),0,1)
        fac=np.interp(f,np.linspace(0,1,14),np.linspace(0,1,14)**4.6)
        vertices=(rim+(cen-rim)*fac[:,None]-h)[:,[0,2]]
        seg=np.roll(vertices,-1,0)-vertices
        k=np.clip((-vertices*seg).sum(1)/(seg**2).sum(1),0,1)
        d=np.linalg.norm(vertices+k[:,None]*seg,axis=1)
        clearance.append(min(d)-(.28-.045*u-.177*u**10))
        assert y>min(rim[:,1])-1.78
    return min(clearance+[10])
margin1=min(margin(t) for t in np.arange(7.5,13.2,.05))
print(f'First dip, estimated minimum side clearance {margin1:.3f} m')
assert margin1>0
print('PASS. Scripted lift, 100 Hz transfer observations, 20 Hz web samples.')
