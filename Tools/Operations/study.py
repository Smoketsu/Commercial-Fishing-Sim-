"""Matched planning envelopes. Requires only the standard library and the C# exports."""
from pathlib import Path
import csv,math,gzip,sys,random
from statistics import fmean
from functools import lru_cache
from baseline import run as old
ROOT=Path(__file__).resolve().parent
OUT=ROOT.parent.parent/'Docs'/'Operations'
N=1000
def read(name):
    with (OUT/(name+'.csv')).open() as f:return list(csv.DictReader(f))
def write(name,rows):
    with (OUT/(name+'.csv')).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n');w.writeheader();w.writerows(rows)
prices={(r['species'],int(r['cut']),int(r['grade']),int(r['count'])):tuple(int(r[k]) for k in ['cents','on_time','tow']) for r in read('prices')}
pockets={(r['plan'],int(r['seed'])):r for r in read('pockets')}
lines={(int(r['seed']),int(r['set'])):r for r in read('lines')}
service_runs={(r['load'],int(r['crew']),r['mode']):r for r in read('processing')}
assert len(service_runs)==285
assert len(prices)==60 and len(lines)==48 and len(pockets)==600
def batch(species,cut,age,count):
    grade=old.grade(round(age*50))
    return prices[species,int(cut),grade,count]
def boxes(kind,cut,age,k):return [batch(kind,cut,age,min(4,k-i)) for i in range(0,k,4)]
def day(sec,pack,wet,secured,first,opps,sets,move,delay,work,idle,loss=0,bait=0,snag=0,abort=0,extra=0,grade=0):
    late=int(round(sec*50)>=63000 and not loss)
    cash=0 if loss else sum(b[1+late] for b in pack)
    return dict(credit=0 if late else cash,gross=cash,tow=late,disaster=loss,aborted=abort,
        opportunities=opps,effective_sets=sets,at_pickup=wet,additional_bites=extra,
        secured=secured,empty=int(not secured),first_air_s=first,move_s=move,ice_s=delay,
        work_s=work,idle_crew_s=idle,margin_s=1260-sec,bait_spent=bait,snag_s=snag,grade_loss_cents=grade)
def q1(i,n,v):
    # Same stream and ordering as the frozen Q1. Instrument times without drawing again.
    draw=iter(old.draws(i))
    time=70+80*next(draw)+(120 if v=='LateStart' else 0)
    home=80+80*next(draw);pace=.7+.65*next(draw)
    start=time;stop=1110
    interval=60*pace/(1.36 if v=='Equal' else 1+.18*(n-2))*{'Learning':1.25,'Practiced':.75}.get(v,1)
    box=[];tub=[];delays=[];first=None;hand=0
    while len(box)<6:
        t=time+interval*(.45+1.1*next(draw))
        if t>stop:break
        time=t;tub.append(round(t*50))
        if first is None:first=t
        if len(tub)<4:continue
        ice=t+5+10*next(draw)+(90 if v=='SlowIce' else 0)
        if ice+10>stop:break
        hand+=ice+10-t;delays.extend(ice-x/50 for x in tub)
        box.append(sum(25*old.grade(round(ice*50)-x) for x in tub));time=ice+10;tub=[]
    if v=='Tow':home=1261 if i%3==1 else min(140,home)
    sec=(time if len(box)==6 else stop)+home
    loss=int(v=='Sink' and i%3==1)
    tick=min(63000,round(sec*50));loose=sum(25*old.grade(tick-x) for x in tub)
    pack=[(x,old.dollars(x),old.dollars(x,True)) for x in box]
    pack.append((loose,old.dollars(loose),0))
    k=4*len(box)+len(tub)
    result=day(sec,pack,k,len(box)*4,first,k,len(box),0,fmean(delays) if delays else None,time-start,None,
        loss,grade=2500*k-sum(box)-loose)
    if v not in ('LateStart','Sink'):
        ref=old.q1day(i,n,dict(Learning='SlowFishing',Practiced='FastFishing',Equal='EqualThroughput',Tow='OneTow').get(v,v))
        assert (result['credit'],result['gross'],k,result['tow'],result['grade_loss_cents'])==ref
    result['handoff_s']=hand/len(box) if box else None
    return result
def q2(i,n,v):
    out,back,events=old.day_inputs(2,i)
    plan=v if v in ('Visual','WestLip','Shelter','Rods','Mixed') else 'Direct'
    r=pockets[plan,events[0][0]];leg=float(r['leg_s']);move=float(r['move_s'])
    sec=out*leg;k=wet=work=opps=made=0;pack=[];first=None;delays=[];handoff=0
    for j in (0,1):
        if j and round(sec*50)>=63000:move=0;break
        if j and v=='Guard30' and sec+move+34+162/(1+.12*(n-2))+leg*(1+.014*(k+12))+15+30>=1260:
            move=0;break
        if j:sec+=move
        count=int(r[['first','second'][j]])
        rods=int(r['rod'])
        # Use the actual per-window cast totals. Cap commercial boxes downstream.
        count+=int(r['rod_first']) if j==0 else rods-int(r['rod_first'])
        opps+=int(count>0);wet+=count
        _,pace,u,z=events[j]
        keep={'Low':.65,'Perfect':1.}.get(v,.85)
        raw=sum(x<keep for x in (u+z)[:count])
        saved=min(raw,4*(6-len(pack)))
        sec+=34
        if first is None and raw:first=sec
        handle=(90+6*raw)*pace/(1+.12*(n-2))
        if plan=='Rods':handle=60*count*pace/(1+.18*(n-2))
        if plan=='Mixed':handle=max(handle,60*min(4,count)*pace/max(1,n-2))
        if v=='SlowIce':handle+=45
        sec+=handle;work+=handle+34
        if round(sec*50)>=63000: saved=0
        if saved:delays.append(handle);handoff+=handle
        k+=saved;made+=int(saved>0)
        pack.extend(boxes('Mackerel' if plan=='Shelter' else 'Herring',False,handle,saved))
    sec+=back*leg*(1+.014*k)+15
    if i%3==1:
        if v=='Front':sec+=120
        if v=='Tow':sec=max(sec,1260)
    assert int(r['legal']) and k<=wet and len(pack)<=6
    result=day(sec,pack,wet,k,first,opps,made,move,fmean(delays) if delays else None,work,None,
            int(v=='Sink' and i%3==1),grade=k*(2500 if plan=='Shelter' else 3750)-sum(x[0] for x in pack))
    result['handoff_s']=handoff/len(pack) if pack else None
    result['aborted']=int(move==0)
    return result
pace={int(r['seats']):r for r in old.read('Longline-pace.csv') if r['gesture']=='hold' and r['approach']=='clean'}
def q3(i,n,v):
    out,back,events=old.day_inputs(3,i)
    seed=events[0][0];sec=240*out;home=300*back+15
    wet=k=made=opps=work=spent=snag=extra=abort=0
    first=None;delay=[];pack=[];grade=0;handoff=0;idle=0
    # 36 portions is the unlimited control. Unspent hooks carry. No shop price is assumed.
    available=12 if v=='Only12' else 36
    move={'Move60':60,'NoMove':0}.get(v,30)
    for j in range(2 if v=='Two' else 3):
        r=lines[seed,j+1]
        if available<12 or (j==2 and v=='Guard' and sec+move+210+315+30>=1260):
            abort=1;break
        if j:sec+=move
        _,handling,u,z=events[j]
        landed=int(r['landed']);reserved=int(r['reserved'])
        # Same physical catch for every processing variant. Apply the same post-support loss draws.
        cod=int(r['cod']);c=sum(x<.9 for x in u[:cod]);h=sum(x<.9 for x in u[cod:landed])
        if first is None and landed:first=sec+float(r['first_air_s'])
        wet+=reserved;extra+=landed-reserved;opps+=int(landed>0)
        bait=int(r['spent']);available-=bait;spent+=bait;snag+=float(r['snag_s'])
        # The carriage trace includes the soak, snag, and a table visit. Remove the scripted 90-tick
        # visit for every landed fish before adding replacement work. Do not charge transit twice.
        base=float(r['seconds'])-1.8*landed
        prep=float(pace[n]['prep_s']) if j else 0
        # Idle crew-seconds from the actual cod scheduler, not a whole-voyage estimate.
        mode=v if v in ('Manual','Whole','Hybrid') else 'Powered'
        cut=mode!='Whole'
        service=0
        if c and cut:
            rec=service_runs['cod'+str(c),n,dict(Manual='manual',Hybrid='mixed',Powered='powered')[mode]]
            idle+=sum(map(float,rec['idle_by_seat_s'].split('|')))
            assert int(rec['cents'])==c*5000
        for kind,num in [('Cod',c),('Halibut',h)]:
            for a in range(0,num,4):
                qty=min(4,num-a);process=cut and kind=='Cod'
                # Use the full scripted 1.2 service window once per cod run. Whole / halibut are proxies.
                task=float(rec['last_s'])/math.ceil(c/4) if process else 10
                if v=='Pump' and j==1 and process and a==0:task+=6
                if v=='Jam' and j==1 and process and a==0:task+=240
                service+=task*handling
                if len(pack)>=12 or round((sec+base+prep+service+(34 if v=='Miss' and j==0 else 0))*50)>=63000:continue
                age=(base-float(r['first_air_s']))*.5+service
                delay.append(age)
                box=batch(kind,process,age,qty);pack.append(box)
                grade+=batch(kind,process,0,qty)[0]-box[0];k+=qty
        made+=int(c+h>0)
        dur=base+prep+service
        if v=='Miss' and j==0:dur+=34
        sec+=dur;work+=dur;handoff+=service
    sec+=home
    assert k<=wet+extra and len(pack)<=12 and available>=0
    result=day(sec,pack,wet,k,first,opps,made,move if j else 0,fmean(delay) if delay else None,work,idle if idle else None,
        bait=spent,snag=snag,abort=abort,extra=extra,grade=grade)
    result['handoff_s']=handoff/len(pack) if pack else None
    return result
def stats(row,name,values):
    data=sorted(x for x in values if x is not None)
    row[name+'_n']=len(data)
    for p in (10,50,90):row[name+'_p'+str(p)]=round(data[math.ceil(len(data)*p/100)-1],3) if data else ''
def pay(days,opening,cost,pool):
    wages=fees=0
    for d in days:
        fee=min(d['gross'],cost);fees+=fee;wages+=(d['gross']-fee)*pool//100
    return opening+sum(d['gross'] for d in days)-fees-wages,fees,wages
def credit(days):return sum(d['credit'] for d in days)
def linked(n,sets):
    for fee in [0,100]:
        for pool in [0,20,40]:
            row=dict(crew=n,cost_cap=fee,pool_pct=pool,starts=N)
            paths={k:0 for k in 'q1 net q2 hull rack icer_also q3_ready q3_clear q3_inherited_net q3_adaptive q3_after_deferral'.split()}
            wallet=[];gross=[];wages=[];fees=[];closing=[]
            for ix in range(N):
                a,b,c,net=[sets[key][3*ix:3*ix+3] for key in ('Reference','Direct','Three','Inherited')]
                cash,f,w=pay(a,200,fee,pool)
                if credit(a)<old.target(1,n):continue
                paths['q1']+=1
                if cash<600:continue
                paths['net']+=1
                cash,f2,w2=pay(b,cash-600,fee,pool)
                if credit(b)<old.target(2,n):continue
                paths['q2']+=1;wallet.append(cash);gross.append(sum(d['gross'] for d in a+b));wages.append(w+w2);fees.append(f+f2)
                paths['hull']+=cash>=1800;paths['rack']+=cash>=2250;paths['icer_also']+=cash>=2600
                paths['q3_inherited_net']+=credit(net)>=old.target(3,n)
                # Immediate manual route requires just the hull and rack. Powered is separate.
                manual=sets['Manual'][3*ix:3*ix+3]
                if cash>=2250:
                    paths['q3_ready']+=1
                    paths['q3_clear']+=credit(manual)>=old.target(3,n)
                # Buy immediately when possible, otherwise fish Bell again until affordable.
                balance=cash;acquired=False;book=[]
                for j in range(3):
                    if not acquired and balance>=2250:acquired=True;balance-=2250
                    today=(manual if acquired else net)[j];book.append(today)
                    balance=pay([today],balance,fee,pool)[0]
                won=credit(book)>=old.target(3,n)
                paths['q3_adaptive']+=won
                paths['q3_after_deferral']+=won and cash<2250
                closing.append(balance)
            row.update(paths)
            row['q2_given_net_pct']=round(100*paths['q2']/paths['net'],2) if paths['net'] else ''
            row['q3_given_q2_adaptive_pct']=round(100*paths['q3_adaptive']/paths['q2'],2) if paths['q2'] else ''
            row['q3_original_cohort_pct']=paths['q3_adaptive']/10
            for k,vals in [('cash',wallet),('wages',wages),('costs',fees),('sales',gross),('end',closing)]:stats(row,k,vals)
            yield row
def main():
    summary=[];cohort=[]
    cases=[(1,q1,'Reference Learning Practiced Equal SlowIce LateStart Tow Sink'),
           (2,q2,'Direct Guard30 Visual Low Perfect Front WestLip Shelter SlowIce Rods Mixed Tow Sink'),
           (3,q3,'Two Three Guard Move60 NoMove Manual Whole Hybrid Pump Jam Miss Only12 Inherited')]
    import io
    stream=io.TextIOWrapper(gzip.GzipFile(OUT/'days.csv.gz','wb',compresslevel=5,mtime=0),newline='');writer=csv.writer(stream,lineterminator='\n')
    for n in range(2,7):
        paths={}
        for q,fn,names in cases:
            target=old.target(q,n)
            for name in names.split():
                if name=='Inherited':days=[q2(i+3000,n,'Direct') for i in range(3*N)]
                else:days=[fn(i,n,name) for i in range(3*N)]
                if name in ('Reference','Direct','Three','Inherited','Manual'):paths[name]=days
                if not summary:writer.writerow(['crew','q','plan','contract','day',*days[0]])
                for i,d in enumerate(days):
                    assert 0<=d['credit']<=d['gross'] and not (d['credit'] and (d['tow'] or d['disaster']))
                    writer.writerow([n,q,name,i//3,i%3+1,*[round(x,3) if type(x)==float else x for x in d.values()]])
                values=[credit(days[i:i+3]) for i in range(0,len(days),3)]
                row=dict(crew=n,q=q,plan=name,target=target,contracts=N,clears=sum(x>=target for x in values),
                    tow_days=sum(d['tow'] for d in days),disasters=sum(d['disaster'] for d in days),
                    empty_days=sum(d['empty'] for d in days),aborts=sum(d['aborted'] for d in days),
                    mean_credit=round(fmean(values),2),mean_secured=round(fmean(d['secured'] for d in days),2))
                stats(row,'contract',values);stats(row,'shortfall',[max(0,target-x) for x in values])
                for key in days[0]:stats(row,key,[d[key] for d in days])
                summary.append(row)
        cohort.extend(linked(n,paths))
        print('crew',n,flush=True)
    stream.close();write('study',summary);write('cohort',cohort)
if __name__=='__main__':main()
