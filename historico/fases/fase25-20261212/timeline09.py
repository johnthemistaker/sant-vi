from pathlib import Path
from collections import Counter,defaultdict
import json,statistics,math,hashlib
base=Path(__file__).resolve().parent
d=base/'evidence'
p=Path('C:/Sant-VI-dev/fase2-20261212/sessoes/20261212-005039-135fbe1ec9c4/logs/timeline.tsv')
sample={2716,2768,2917,4958,7034,7036,7038}
counts=Counter();bins=Counter();critical=defaultdict(list);summary=defaultdict(Counter);chunks=[];deltas=Counter()
last=0;h=hashlib.sha256();seen=Counter()
with p.open('rb') as f,(d/'thin09.tsv').open('w') as export:
 head=next(f);h.update(head)
 for raw in f:
  h.update(raw)
  fields=raw.rstrip().split(b'\t')
  assert len(fields)==14
  ev=fields[0].decode();counts[ev]+=1
  drop=int(fields[13]);end=int(fields[5]);frame=int(fields[1])
  if drop>last:deltas[ev]+=drop-last
  last=drop
  bins[end//10000]+=1
  if ev in ('thin_pending','submit','thin_chunk','execute','copy_send','rt_record','gpu_list','gap','heapfeed','present'):
   begin=int(fields[4]);us=end-begin
   if ev=='thin_chunk':
    seen[int(fields[7])]+=1
    if frame in sample or (2518<=frame<=7755 and us>2000):
     export.write(raw.decode())
   if ev=='submit':
    locked=int(fields[9]);registered=int(fields[10])
    for phase,t in (('lock',locked-begin),('before',registered-locked),('after',end-registered)):
     summary[frame][phase]+=t
   summary[frame][ev]+=us if ev!='gap' else int(fields[9])
   if (frame in sample and (us>=500 or ev in ('gap','present','thin_pending'))) or (us>=100000 and ev in ('thin_chunk','submit','thin_pending')):
    critical[frame].append([ev]+[int(i) for i in fields[1:]])
assert last==140366 and sum(counts.values())==9251509
result=dict(digest=h.hexdigest(),events=counts,lost=last,peak10ms=max(bins.values()),p99_10ms=sorted(bins.values())[math.ceil(len(bins)*.99)-1],worst=sorted(bins.items(),key=lambda x:-x[1])[:10],chunk_a=seen.most_common(24),critical=critical,loss_at_writer=deltas)
(d/'timeline09.json').write_text(json.dumps(result))
(d/'frames09.json').write_text(json.dumps(summary))
print(counts,last,'peak10ms',result['peak10ms'],'p99',result['p99_10ms'])
for frame in sorted(sample):print(frame,dict(summary[frame]))
