import csv,collections
from pathlib import Path
root=Path(__file__).resolve().parent
for s,n,weak in [('s3-rua',2118,.535),('s3-diag',2168,.428)]:
 frames=collections.defaultdict(list)
 for x in csv.DictReader(open(root.parent/'01-cpu/evidence'/(s+'-calls.csv'))):
  frames[x['frame']].append((int(x['begin']),x['call'],int(x['lists'])))
 idx={c:(i+1,size) for rows in frames.values() for i,(_,c,size) in enumerate(sorted(rows))}
 t=collections.Counter();pos=collections.Counter();hits=collections.Counter()
 for r in csv.DictReader(open(root.parent/'01-cpu-r2/evidence'/(s+'-pre.csv'))):
  i,size=idx[r['call']]; assert size==int(r['lists'])
  ms=(float(r['right'])-float(r['left']))/n/1000
  t[r['class'],size==32]+=ms
  if size==32:pos[i]+=ms;hits[i]+=1
 print(s,dict(t),'min strong zero 32',t['zero',True]-weak)
 print('ordinal 32, total, affected, ms/frame')
 for i,ms in pos.most_common(6):print(i,sum(k==(i,32) for k in idx.values()),hits[i],round(ms,4))
 sub=collections.Counter();counts=collections.Counter()
 for r in csv.DictReader(open(root.parent/'01-cpu-r2/evidence'/(s+'-pre.csv'))):
  if idx[r['call']]!=(3,32):continue
  ms=(float(r['right'])-float(r['left']))/n/1000
  sub[r['class']]+=ms
  sub['final_translation_end_before_execute' if int(r['last_final_end'])<=int(r['execute']) else 'final_translation_end_after_execute']+=ms
 for r in csv.DictReader(open(root.parent/'01-cpu-r2/evidence'/(s+'-competition.csv'))):
  if idx[r['call']]==(3,32):
   for k in ('pre','same','noSame','laterNoSame','sixLater','none'):sub[k]+=float(r[k])/n/1000
 print('third',dict(sub))
