from pathlib import Path
import re, csv, json, itertools
from history import stats, read, root, d
rows=[r for r in read(d/'01-cpu/evidence/population.csv') if r['clean']=='True' and float(r['draw'])>=8000]
data={}; all_dt=[];runs=[]
for arm in sorted({r['n'] for r in rows}):
    samples={}
    with (d/'auditoria-32-20261212'/arm/'play.err').open(encoding='utf8',errors='replace') as f:
        for line in f:
            line=re.sub(r'\x1b\[[0-9;]*m','',line)
            m=re.search(r'end_unix_us=(\d+) samples_us=(\[[0-9, ]+\])',line)
            if not m:continue
            samples[int(m[1])]=json.loads(m[2])
    prev=None;dt=[];streak=0;worst=0
    for r in sorted((r for r in rows if r['n']==arm),key=lambda r:int(r['start'])):
        t=int(r['end']);a=samples[t]
        assert len(a)==int(r['frames']) and sum(a)==t-int(r['start']) and max(a)==round(float(r['maxms'])*1000)
        if prev is None or int(r['i'])!=prev+1:streak=0
        for us in a:
            streak=streak+1 if us*30>1000000 else 0
            worst=max(worst,streak)
        dt.extend(a);prev=int(r['i'])
    data[arm]=dict(us=stats(dt),above=sum(t*30>1e6 for t in dt),longest=worst)
    all_dt+=dt
assert len(rows)==88 and len(all_dt)==11767
data['all']=dict(us=stats(all_dt),fps=len(all_dt)*1e6/sum(all_dt),over30=sum(t*30>1e6 for t in all_dt),
    over40=sum(t>25000 for t in all_dt),longest=max(x['longest'] for x in data.values()),
    over100=sum(t>100000 for t in all_dt),over500=sum(t>500000 for t in all_dt),
    over1000=sum(t>1000000 for t in all_dt))
print(data['all'])
(root/'evidence/dense.json').write_text(json.dumps(data,indent=2))
