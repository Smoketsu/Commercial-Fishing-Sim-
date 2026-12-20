"""Compare two matched sessions by authoritative revision. Keep each process's receive order."""
import csv,sys,re
def parse(path):
    rows=[]
    with open(path,errors='replace') as f:
        for line in f:
            if '[OPS19] ' not in line: continue
            row=line.split('[OPS19] ',1)[1].strip().split(',')
            if len(row)!=14:raise ValueError(line)
            rows.append(row)
    if not rows:raise ValueError('No OPS19 records in '+path)
    return rows
def board(rows):
    out={}
    for r in rows:
        if r[7]=='Desk' and r[3]!=r[4]:raise ValueError('stale desk '+str(r))
        key=tuple(r[4:6])
        state=tuple([r[6]]+r[8:])
        if key in out and out[key]!=state:raise ValueError('revision changed '+str(key))
        out[key]=state
    return out
if __name__=='__main__':
    a,b=map(parse,sys.argv[1:3]);x,y=board(a),board(b)
    with open(sys.argv[3],'w',newline='') as f:
        w=csv.writer(f);w.writerow('peer,sequence,channel,world_tick,epoch,snapshot_rev,report_rev,generation,stage,screen,cash,credit,day,gross,signer,wages'.split(','))
        for role,rows in [('host',a),('guest',b)]:
            for i,r in enumerate(rows):w.writerow([role,i,*r])
    common=x.keys()&y.keys();diff=[k for k in common if x[k]!=y[k]]
    print('shared revisions',len(common),'host only',len(x)-len(common),'guest only',len(y)-len(common),'disagreements',diff)
    if not common or diff or a[-1][4:]!=b[-1][4:] or any(r[3]!=r[4] or r[7]=='Waiting' for r in (a[-1],b[-1])):
        sys.exit('Unmatched or unconverged session')
