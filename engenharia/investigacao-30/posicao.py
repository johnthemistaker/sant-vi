from pathlib import Path
from collections import defaultdict,Counter
import csv,statistics as st
d=Path(__file__).resolve().parent
for s in ['s3-rua','s3-diag']:
 frames=defaultdict(list);pre=Counter();groups=defaultdict(list)
 for r in csv.DictReader(open(d.parent/'01-cpu/evidence'/(s+'-calls.csv'))):frames[int(r['frame'])].append({k:int(v) for k,v in r.items()})
 for r in csv.DictReader(open(d.parent/'01-cpu-r2/evidence'/(s+'-pre.csv'))):pre[int(r['call'])]+=float(r['right'])-float(r['left'])
 for rows in frames.values():
  a=sorted(rows,key=lambda x:x['begin'])
  for j,r in enumerate(a):
   if r['lists']!=32:continue
   t=pre[r['call']]
   groups[(j+1 if j<4 else 5,t>0)].append((r['calls'],r['chunks'],r['pending'],r['end']-r['begin'],t,r['begin']-a[j-1]['end'] if j else 0))
 print(s,'pos,pre,n,median(calls,chunks,pending,thin_us,pre_us,prev_end_to_thin_us)')
 for k,v in sorted(groups.items()):print(k,len(v),[round(st.median(x),1) for x in zip(*v)])
 strata=defaultdict(list)
 for rows in frames.values():
  a=sorted(rows,key=lambda x:x['begin'])
  if len(a)<3 or a[2]['lists']!=32:continue
  x,y,z=a[:3]
  strata[y['lists'],pre[z['call']]>0].append((y['end']-x['end'],z['begin']-y['end'],z['begin']-x['end'],z['calls'],pre[z['call']]))
 for k,v in sorted(strata.items()):
  if len(v)>10:print('second',k,len(v),[round(st.median(x),1) for x in zip(*v)])
