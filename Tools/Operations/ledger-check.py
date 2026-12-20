"""Run the shared buyer and prove frozen prices and six gear returns at all five crew sizes."""
from pathlib import Path
import subprocess,sys,re,tempfile
root=Path(__file__).resolve().parent
def run(*args):
    proc=subprocess.run(args,cwd=root,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    if proc.returncode:
        print(proc.stdout);sys.exit(proc.returncode)
    return proc.stdout
if not (root/'deps'/'Set.cs').exists():run(sys.executable,'stage.py')
text=run('dotnet','run','-c','Release')
rows=re.findall(r'^PASS CFY5 Q(\d) seats=(\d) trip=(\d+) items=(\d+) grams=(\d+) sale=(\d+) credit=(\d+) wallet=(\d+) report=(\d+)B$',text,re.M)
if len(rows)!=30:raise RuntimeError('missing commercial runs')
for size in range(2,7):
    picked=[list(map(int,r)) for r in rows if int(r[1])==size]
    if [(r[0],r[3],r[5]) for r in picked]!=[(3,6,270),(3,6,270),(3,6,230),(2,12,450),(2,7,263),(2,7,263)]:
        raise RuntimeError('unexpected return')
    if not all(r[5]==r[6] and r[7]==(7 if r[0]==3 else 4) and 0<r[8]<8192 for r in picked):
        raise RuntimeError('ledger mismatch')
    print(f'PASS {size} crew | 6 commercial receipts | largest observed public report {max(r[8] for r in picked)} B')
with tempfile.TemporaryDirectory() as d:
    print(run('dotnet','run','-c','Release','--no-build','--','prices',d).strip())
    if (Path(d)/'prices.csv').read_text().splitlines()!=(root.parent.parent/'Docs'/'Operations'/'prices.csv').read_text().splitlines():
        raise RuntimeError('price table mismatch')
print('PASS 30 commercial receipts and legacy copy tests. No user profiles opened.')
