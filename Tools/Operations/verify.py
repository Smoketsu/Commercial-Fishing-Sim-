"""Fail on altered baselines, mismatched rollups, impossible retention or a broken timeline comparator."""
import csv,gzip,tempfile,subprocess,sys
from collections import defaultdict
from pathlib import Path
from study import read,ROOT,OUT
def geometry():
    with (ROOT/'b3.csv').open(encoding='utf-8-sig') as f:rows={r['Station']:r for r in csv.DictReader(f)}
    def span(a,b,key,dim):
        return max(0,(float(a[dim])+float(b[dim]))/2-abs(float(a[key])-float(b[key])))
    a=rows['Longline']
    for name in ('Sort','Cut','Ice'):
        b=rows[name]
        l=span(a,b,'Forward (m)','Length (m)');w=span(a,b,'Starboard (m)','Width (m)')
        print('B3 rack against',name, 'plan overlap m2',round(l*w,4))
        assert abs(l*w-(.7056 if name=='Sort' else 0))<.0001
def timeline():
    with tempfile.TemporaryDirectory() as temp:
        folder=Path(temp)
        a,b,out=map(lambda n:folder/n,('a','b','out'))
        end='[OPS19] world,100,1,9,9,4,Settlement,Desk,500,300,1,300,-1,\n'
        a.write_text(end)
        b.write_text('[OPS19] report,90,1,8,9,4,Settlement,Waiting,500,300,1,300,-1,\n'+end)
        def run():return subprocess.run([sys.executable,str(ROOT/'compare.py'),a,b,out],capture_output=True).returncode
        assert run()==0
        b.write_text(end.replace('500','501'));assert run()!=0
        b.write_text(end.replace('1,9,9','1,8,9'));assert run()!=0
        print('PASS trace parser, synthetic report ahead, divergence and stale desk')
def main():
    geometry();timeline()
    for f in (ROOT/'baseline/reference').glob('*.csv'):
        assert (ROOT/'baseline/results'/f.name).read_bytes()==f.read_bytes()
    s=read('study');c=read('cohort')
    assert len(s)==170 and len(c)==30
    sums=defaultdict(lambda:[0,0,0,0])
    with gzip.open(OUT/'days.csv.gz','rt') as f:
        total=0
        for i,row in enumerate(csv.DictReader(f)):
            k=row['crew'],row['q'],row['plan']
            v=sums[k];v[0]+=1;v[1]+=int(row['tow']);v[2]+=int(row['credit'])
            assert int(row['secured'])<=int(row['at_pickup'])+int(row['additional_bites'])
            assert v[0]-1==int(row['contract'])*3+int(row['day'])-1
            if row['day']=='3':
                v[3]+=v[2]>=int(s[i//3000]['target']);v[2]=0
            total+=1
    assert total==510000
    for r in s:
        assert sums[r['crew'],r['q'],r['plan']]==[3000,int(r['tow_days']),0,int(r['clears'])]
    for r in c:
        assert 1000>=int(r['q1'])>=int(r['net'])>=int(r['q2'])>=int(r['hull'])>=int(r['rack'])>=int(r['icer_also'])
        assert int(r['q3_adaptive'])==int(r['q3_after_deferral'])+int(r['q3_clear'])
    print('PASS 3 frozen CSVs, 510000 days, 170 contract summaries, 30 cohorts')
if __name__=='__main__':main()
