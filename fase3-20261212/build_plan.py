"""Create a versioned ranking, never driver objects. Actual use wins over speculative creates."""
from pathlib import Path
from collections import defaultdict,Counter
import json,hashlib,sys
l=Path(__file__).resolve().parent
sys.path.insert(0,str(l.parent/'fase25-20261212'))
from training import digest
def train(exclude=None):
 seen=defaultdict(list)
 for i in (2,3,4):
  if i==exclude:continue
  for v in json.loads((l/f'evidence/costs{i}.json').read_text()):
   if v['frame']>=2**60:continue
   seen[(v['key'],v['quad'])].append(v)
 def priority(k):
  rows=seen[k]
  cost=max(max(x['blocked'],x['cached'],x['cold']) for x in rows)
  return (-(cost>=500000),-(cost>=50000),-len(rows),min(x['frame'] for x in rows),-cost,k)
 return sorted(seen,key=priority)[:4096]
if __name__=='__main__':
 full=train()
 body=''.join(f'{key} {q}\n' for key,q in full)
 (l/'resident.s3').write_bytes((f'SANT3 {digest(body.encode())}\n'+body).encode())
 print('selected',len(full),'quad',sum(q for k,q in full))
 for i in (2,3,4):
  other=set(train(i))
  rows=json.loads((l/f'evidence/costs{i}.json').read_text())
  for minimum in [0,100000,500000,1000000]:
   wanted={(v['key'],v['quad']) for v in rows if v['frame']<2**60 and v['blocked']>=minimum}
   print('holdout',i,minimum,len(wanted&other),len(wanted))

