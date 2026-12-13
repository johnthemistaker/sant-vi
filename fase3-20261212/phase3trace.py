from collections import Counter,defaultdict
import json,sys
from pathlib import Path
d=Path('C:/Sant-VI-dev/fase3-20261212/sessoes')/sys.argv[1]/'logs'
kinds=Counter();bad=Counter();byframe=defaultdict(Counter);submits=set();waits=set();drop=0;malformed=0
phases=(b'submit_plan',b'submit_dependencies',b'submit_sweep',b'submit_slots',b'submit_order')
with (d/'timeline.tsv').open('rb',buffering=4<<20) as f:
 header=next(f);assert header.startswith(b'event\tframe\tcall\tsubmission\tstart_us\tend_us')
 for row in f:
  c=row.split(b'\t')
  if len(c)!=14 or not row.endswith(b'\n'):
   malformed+=1;continue
  drop=max(drop,int(c[-1]))
  k=c[0];kinds[k]+=1
  if k in phases:
   if c[3]==b'0':bad[k]+=1
   waits.add(c[3])
  if k==b'submit':submits.add(c[3])
  if k.startswith((b'submit',b'thin_',b'sync_',b'rt_',b'copy_',b'object_',b'texture_',b'mips_')):
   t=int(c[5])-int(c[4])
   byframe[int(c[1])][k.decode()]+=t
out=dict(rows=sum(kinds.values()),counts={k.decode():v for k,v in kinds.items()},dropped=drop,partial=malformed,no_submission={k.decode():v for k,v in bad.items()},unpaired=len(waits-submits),submits=len(submits),peaks={k:sorted(((v[k],i) for i,v in byframe.items() if v[k]>0),reverse=True)[:8] for k in set().union(*byframe.values())})
(Path('evidence')/(sys.argv[1]+'-timeline.json')).write_text(json.dumps(out,indent=2))
print({k:v for k,v in out.items() if k not in ('counts','peaks')})
