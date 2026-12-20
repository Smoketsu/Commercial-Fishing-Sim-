"""Commercial Fishing Simulator 1.9. Independent offline model. Python 3.10+ standard library."""
import csv, math, random
from pathlib import Path
from functools import lru_cache
from statistics import fmean as mean
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'results'
OUT.mkdir(exist_ok=True)
N=1000
CREWS=range(2,7)
def read(name):
    with open(ROOT/'inputs'/name,encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def write(name,rows):
    with open(OUT/name,'w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader();w.writerows(rows)
def target(q,n):return [0,1200,1600,2300][q]*[0,0,70,85,100,115,130][n]//100
def rank(xs,p):return sorted(xs)[math.ceil(len(xs)*p/100)-1]
def pct(b):return round(100*mean(b),3) if b else ''
def dollars(cents,late=False):return (cents+100)//200 if late else (cents+50)//100
def grade(age):return 50 if age>=24000 else 80 if age>=12000 else 100
def seed(i):
    x=71001+i
    x=((x^(x>>16))*0x7feb352d)&0xffffffff
    x=((x^(x>>15))*0x846ca68b)&0xffffffff
    return (x^(x>>16))&0x7fffffff
@lru_cache(None)
def draws(i):
    # Seeded System.Random compatibility for the repository's 0.7.1 scenarios.
    m=2147483647;a=[0]*56;z=161803398-seed(i);a[55]=z;v=1
    for j in range(1,55):
        k=(21*j)%55;a[k]=v;v=(z-v)%m;z=a[k]
    for _ in range(4):
        for j in range(1,56):a[j]=(a[j]-a[1+(j+30)%55])%m
    return tuple(((a[j]-a[j+21])%m)*(1.0/m) for j in range(1,35))
def q1day(i,n,trial):
    u=iter(draws(i))
    time=70+80*next(u);home=80+80*next(u);pace=.7+(.65*next(u))
    stop={'EarlyTurn':1080,'LateTurn':1160}.get(trial,1110)
    scale=1.36 if trial=='EqualThroughput' else 1+.18*(n-2)
    interval=60*pace/scale*{'SlowFishing':1.25,'FastFishing':.75}.get(trial,1.)
    boxes=[];tub=[]
    while len(boxes)<6:
        t=time+interval*(.45+1.1*next(u))
        if t>stop:break
        time=t;tub.append(round(t*50))
        if len(tub)<4:continue
        ice=t+5+10*next(u)+(90 if trial=='SlowIce' else 0)
        if ice+10>stop:break
        boxes.append(sum(25*grade(round(ice*50)-x) for x in tub));time=ice+10;tub=[]
    if trial=='OneTow':home=1261 if i%3==1 else min(140,home)
    tick=min(63000,round(((time if len(boxes)==6 else stop)+home)*50))
    late=tick==63000;loose=sum(25*grade(tick-x) for x in tub)
    gross=sum(dollars(b,late) for b in boxes)+(0 if late else dollars(loose))
    count=len(boxes)*4+len(tub)
    return (0 if late else gross),gross,count,late,(2500*count-sum(boxes)-loose)
def q1():
    refs=read('Q1-reference.csv');result=[];base={}
    assert len(set(seed(i) for i in range(N*3)))==3000
    for ref in refs:
        v=ref['scenario'];n=int(ref['crew']);q=target(1,n)
        daily=[q1day(i,n,v) for i in range(3*N)]
        assert all(0<=a<=g<=600 and f<=24 and (not t or not a) for a,g,f,t,_ in daily)
        contracts=[daily[i:i+3] for i in range(0,3*N,3)]
        if v=='Reference':base[n]=contracts
        credit=[sum(d[0] for d in c) for c in contracts]
        clean=[not any(d[3] for d in c) for c in contracts]
        wins=[x>=q for x in credit]
        row=dict(scenario=v,crew=n,quota=q,contracts=N,clears=sum(wins),clear_pct=pct(wins),
            mean_credit=mean(credit),p10_credit=rank(credit,10),p50_credit=rank(credit,50),p90_credit=rank(credit,90),
            mean_sales=sum(d[1] for d in daily)/N,mean_fish=sum(d[2] for d in daily)/N,
            mean_grade_loss=sum(d[4] for d in daily)/(100*N),full_days=sum(d[2]==24 for d in daily),
            tow_days=sum(d[3] for d in daily),no_tow_contracts=sum(clean),no_tow_clears=sum(w and c for w,c in zip(wins,clean)))
        for k,x in row.items():
            if k=='scenario':continue
            assert abs(float(ref[k])-x)<.00501,(v,n,k,ref[k],x)
        result.append(row)
    write('Q1-reproduced.csv',result)
    print('Q1: matched all 40 benchmark rows, 16 numeric columns each within display precision.')
    return base
# Q2/Q3 stress models. A reserved fish can still be lost before sale.
BELL={(int(r['strategy']),int(r['seed'])):int(r['wet']) for r in read('Bell-sets.csv')}
LL={(r['case'],int(r['seed'])):int(r['reserved']) for r in read('Longline-results.csv')}
PACE={int(r['seats']):float(r['sea_elapsed_s']) for r in read('Longline-pace.csv') if r['gesture']=='hold' and r['approach']=='clean'}
assert [sum(BELL[s,i] for i in range(1,101)) for s in range(3)]==[96,431,1142]
assert len(LL)==112 and len(PACE)==5
def batches(k,price):
    # price in dollars per four fish. Each batch is rounded at the buyer.
    return [min(4,k-i)*price*25 for i in range(0,k,4)]
def settle(sec,b,reserved,landed,sets):
    late=round(sec*50)>=63000
    gross=sum(dollars(c,late) for c in b)
    assert 0<=landed<=reserved and all(0<c<=22000 for c in b)
    return (0 if late else gross,gross,landed,late,reserved,sets,1260-sec)
@lru_cache(None)
def day_inputs(q,i):
    g=random.Random(q*100000+i)
    return (g.uniform(.95,1.05),g.uniform(.95,1.05),[
        (g.randint(1,100) if q==2 else g.randint(1600,1615),g.uniform(.85,1.15),[g.random() for _ in range(12)],[g.random() for _ in range(12)]) for _ in range(3)])
def bell(i,n,v):
    out,back,events=day_inputs(2,i)
    transit=428.7 if v=='WestLip' else 355.8
    mode={'Visual':1,'Blind':0}.get(v,2)
    keep={'LowRetention':.65,'PerfectRetention':1.}.get(v,.85)
    sec=out*transit;landed=reserved=sets=0;boxes=[]
    for j,(s,weather,draw,_) in enumerate(events[:1 if v=='OneSet' else 2]):
        # Synthetic deck workload, same paired factor in each variant.
        crew_scale=1 if v=='FixedDeck' else 1+.12*(n-2)
        wet=0 if (v=='EmptyFirst' and i%3==1 and j==0) else BELL[mode,s]
        k=sum(x<keep for x in draw[:wet])
        work=34+(90+6*k)*weather/crew_scale
        if j and v=='Relocate60':work+=60
        # A cautious mate budgets for a full second set, no foreknowledge of actual yield.
        if j and v=='Guard30' and sec+34+162/crew_scale+transit*(1+.014*(landed+12))+15+30>=1260:break
        sec+=work
        if v=='SlowIce':sec+=45
        boxes.extend(batches(k,150))
        landed+=k;reserved+=wet;sets+=1
    sec+=back*transit*(1+.014*landed)+15
    if v=='Front' and i%3==1:sec+=120
    if v=='OneTow' and i%3==1:sec=max(sec,1260)
    if v=='Wipe' and i%3==1:return (0,0,landed,False,reserved,sets,1260-sec)
    assert len(boxes)<=6 and landed<=24
    return settle(sec,boxes,reserved,landed,sets)
def longline(i,n,v):
    out,back,events=day_inputs(3,i)
    sec=240*out+300*back+15
    soak={'LongSoak':180,'ShortSoak':10}.get(v,60)
    key={'LongSoak':'late','ShortSoak':'early'}.get(v,'aligned')
    # Replace 90 s soak in the pace trial with selected soak, reuse the handling allowance.
    work=PACE[n]-240-300-15-90
    cod=flat=reserved=sets=0
    attempt_three=v in ('ThreeSets','ThirdIfTime','Extra30','Extra60','ThreeWhole','ThreePerfect','ThreePump')
    for j,(s,pace,draw,kinds) in enumerate(events[:3 if attempt_three else 2]):
        if j==2 and v=='ThirdIfTime' and sec-300*back+300+work+soak+30>=1260:break
        if j and v in ('Extra30','Extra60'):sec+=int(v[5:])
        if j==1 and v=='ThreePump':sec+=60
        m=LL['barren' if v=='OffContour' and j==0 else key,s]
        reserved+=m;sets+=1
        sec+=work*pace+soak
        if v=='MissPickup' and j==0:sec+=34
        for x,y in zip(draw[:m],kinds[:m]):
            if x>=(1 if v in ('PerfectRetention','ThreePerfect') else .9):continue
            if y<1/3:flat+=1
            else:cod+=1
    if v=='PumpPause':sec+=60
    b=batches(cod,160 if v in ('Whole','ThreeWhole') else 200)+batches(flat,220)
    assert len(b)<=12 and cod+flat<=48
    return settle(sec,b,reserved,cod+flat,sets)
def simulate(n,v,fn):
    return [[fn(i*3+j,n,v) for j in range(3)] for i in range(N)]
def summarize(q,n,v,contracts):
    quota=target(q,n)
    values=[sum(x[0] for x in c) for c in contracts]
    days=[x for c in contracts for x in c]
    assert all(x[0]<=x[1] and (not x[3] or not x[0]) for x in days)
    return dict(contract='Q'+str(q),crew=n,scenario=v,quota=quota,trials=N,clears=sum(x>=quota for x in values),
        clear_pct=pct([x>=quota for x in values]),credit_p10=rank(values,10),credit_p50=rank(values,50),credit_p90=rank(values,90),
        mean_credit=round(mean(values),2),mean_shortfall_all=round(mean([max(0,quota-x) for x in values]),2),
        gross_cash_mean=round(3*mean([x[1] for x in days]),2),late_day_pct=pct([x[3] for x in days]),
        reserved_per_day=round(mean([x[4] for x in days]),2) if q>1 and v!='GullRods' else '',
        landed_per_day=round(mean([x[2] for x in days]),2),attempts_per_day=round(mean([x[5] for x in days]),2) if q>1 and v!='GullRods' else '',
        median_planned_spare_s=round(rank([x[6] for x in days],50),1) if q>1 and v!='GullRods' else '')
def balance(c,opening,fee,pay):
    cash=opening
    for day in c:
        proceeds=day[1];cost=min(proceeds,fee)
        payroll=(proceeds-cost)*pay//100
        cash+=proceeds-cost-payroll
    return cash
def linked(n,a,b,fee,pay):
    count=[0]*5
    for first,second in zip(a,b):
        if sum(d[0] for d in first)<target(1,n):continue
        count[0]+=1;cash=balance(first,200,fee,pay)
        if cash<600:continue
        count[1]+=1;cash-=600
        if sum(d[0] for d in second)<target(2,n):continue
        count[2]+=1;cash=balance(second,cash,fee,pay)
        count[3]+=int(cash>=1800);count[4]+=int(cash>=2250)
    assert count==sorted(count,reverse=True)
    return dict(crew=n,starts=N,daily_cost_cap=fee,pool_pct=pay,q1_clear=count[0],bought_net=count[1],
        q2_clear=count[2],can_buy_heron=count[3],can_buy_heron_and_rack=count[4],both_pct_all=100*count[4]/N,
        both_pct_of_q2_clears=round(100*count[4]/count[2],2) if count[2] else '')
def main():
    assert [grade(x) for x in (11999,12000,23999,24000)]==[100,80,80,50]
    assert dollars(3750)==38 and dollars(15000,True)==75
    assert settle(1260,[15000],4,4,1)[:2]==(0,75)
    assert settle(1259.98,[15000],4,4,1)[:2]==(150,150)
    assert balance([(0,400),(0,450),(0,500)],200,100,0)-250-600==400
    a=q1();summary=[];funnel=[]
    for n in CREWS:
        summary.append(summarize(2,n,'GullRods',a[n]))
        for v in 'Direct Visual Blind OneSet EmptyFirst LowRetention PerfectRetention SlowIce Guard30 Front WestLip OneTow Wipe Relocate60 FixedDeck'.split():
            b=simulate(n,v,bell)
            summary.append(summarize(2,n,v,b))
            if v=='Direct':
                for fee,pay in [(0,0),(100,0),(100,20),(100,40)]:
                    funnel.append(linked(n,a[n],b,fee,pay))
        for v in 'TwoSets ThreeSets Whole PerfectRetention MissPickup PumpPause ShortSoak LongSoak OffContour ThirdIfTime Extra30 Extra60 ThreeWhole ThreePerfect ThreePump'.split():
            summary.append(summarize(3,n,v,simulate(n,v,longline)))
    write('Commercial-scenarios.csv',summary);write('Progression.csv',funnel)
    print('Q2/Q3:',len(summary),'rows including 5 reused Gull rod rows. All bounds passed.')
    for q,v in [(2,'Direct'),(2,'Front'),(2,'OneSet'),(2,'Visual'),(2,'OneTow'),(2,'Guard30'),(3,'TwoSets'),(3,'ThreeSets'),(3,'LongSoak'),(3,'PerfectRetention')]:
        print(q,v,[r['clear_pct'] for r in summary if r['contract']=='Q'+str(q) and r['scenario']==v])
    for phase in ['Q2','Q3']:
        for v in dict.fromkeys(r['scenario'] for r in summary if r['contract']==phase):
            print(phase,v,*(r['clear_pct'] for r in summary if r['contract']==phase and r['scenario']==v))
    print('Q1 start to Heron + rack at $100/20%', [r['both_pct_all'] for r in funnel if r['pool_pct']==20])
if __name__=='__main__':main()
