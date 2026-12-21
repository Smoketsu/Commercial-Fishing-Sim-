"""Summarize participant calls from the optional Unity observer. No player IDs."""
import csv,sys
from collections import defaultdict,Counter
groups=defaultdict(list)
with open(sys.argv[1]) as f:
 for a,g,k,c,e,t,b,s in csv.reader(f):
  groups[(int(a)>=2,b,s,e)].append(tuple(map(int,(a,g,k,c,t))))
for (haul,control,swell,experience),rows in sorted(groups.items()):
 labels=['Mackerel','Pollock','Cod','Halibut','Snag']
 ids=range(2,5) if haul else range(2)
 n=len(rows)
 print('Haul' if haul else 'Rod','control',control,'swell',swell,'experience',experience,'N',n,
       'accuracy',sum(a==g for a,g,*_ in rows)/n,'chance',1/len(ids),'mean confidence',sum(r[3] for r in rows)/n)
 print('Actual / guess',*[labels[j] for j in ids])
 for i in ids:print(labels[i],*[sum(a==i and g==j for a,g,*_ in rows) for j in ids])
 print('Actions',Counter(r[2] for r in rows))
