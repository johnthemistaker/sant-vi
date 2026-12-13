"""A second pass on exported rows, without the stream analyzer or Rust runner."""
from pathlib import Path
import csv,collections,statistics as st,math,json,sys
def read(name):
 return list(csv.DictReader(open(Path('evidence')/(name+'.csv'))))
def union(spans):
 total=bound=0
 for a,b in sorted(spans):
  total+=max(0,b-max(bound,a));bound=max(bound,b)
 return total
out={}
for k in ('s3-diag','s3-rua'):
 pre=read(k+'-pre');comp=read(k+'-competition')
 report=json.loads(Path('evidence/'+k+'-producer.json').read_text())
 assert not report['exceptions']
 frames=report['frames']
 cuts=collections.defaultdict(list)
 for r in pre:
  assert int(r['lists'])==int(r['mapped'])
  assert (int(r['list'])!=0)==(r['class']=='named')==bool(int(r['list_match']))
  assert float(r['right'])<=int(r['execute'])<=int(r['thin'])
  cuts[r['class']].append((float(r['left']),float(r['right'])))
 assert len(pre)==len(comp)
 for label,v in cuts.items():
  assert abs(union(v)/1000/frames-report['groups'][label]['ms_frame']['pre'])<1e-6
 for r in comp:
  pre_us=float(r['end'])-float(r['start'])
  assert abs(pre_us-float(r['pre']))<1e-5
  d=lambda k:float(r.get(k,0))
  assert abs(pre_us-d('same')-d('none')-d('laterNoSame')-d('earlierNoSame')-d('unlinkedOnly'))<1e-5
  assert d('sixLater')<=d('laterNoSame')+1e-5
 out[k]={'segments':len(comp),'frames':frames,'positive_ms':union(cuts['named'])/1000/frames,'zero_ms':union(cuts['zero'])/1000/frames}
if '--trace' not in sys.argv:
 rows=read('cross');table=read('pairs')
 assert len(rows)==2048 and len(table)==128
 groups=collections.defaultdict(list)
 for r in rows:
  key=tuple(r[x] for x in list(r)[:6])
  groups[key].append(r)
 counts={}
 for session in ('s3-diag','s3-rua'):
  lanes=[0,0,0]
  for line in Path('../01-cpu/evidence',session+'.txt').read_text().splitlines():
   if not line.startswith('#'):
    _,lane,rd,wr,*_=map(int,line.split())
    lanes[lane+1]+=rd;lanes[0]+=wr
  for every in (32,128):
   counts[session,str(every)]=sum(math.ceil(t/(every if i else every/4)) for i,t in enumerate(lanes))
 for t in table:
  key=tuple(t[x] for x in list(t)[:6])
  pair=groups.pop(key)
  assert len(pair)==16 and sum(int(r['order']) for r in pair)==8
  assert all(int(r['updates'])==counts[key[0],key[4]] for r in pair)
  diffs=[float(r['a_us'])-float(r['b_us']) for r in pair]
  assert abs(st.median(diffs)-float(t['delta50']))<.00051
  assert sum(x>0 for x in diffs)==int(t['wins'])
  for col in 'ab':
   assert abs(max(float(r[col+'_us']) for r in pair)-float(t[col+'95']))<.00051
 assert not groups
 out['timings']={'pairs':len(rows),'cells':len(table)}
 stress=read('stride');summary=read('stride-summary')
 assert len(stress)==1024 and len(summary)==64
 group=collections.defaultdict(list)
 for row in stress:
  k=tuple(row[x] for x in ('record_step','session','stride','unique','variant'))
  assert row['ratio']=='32' and row['workers']=='3'
  group[k].append(float(row['a_us'])-float(row['b_us']))
 for row in summary:
  k=tuple(row[x] for x in ('record_step','session','stride','unique','variant'))
  d=group.pop(k)
  assert len(d)==16 and abs(st.median(d)-float(row['delta50']))<.00051
  assert sum(x>0 for x in d)==int(row['wins'])
 assert not group
 out['stress']={'pairs':len(stress),'cells':len(summary)}
 Path('evidence/review.json').write_text(json.dumps(out,indent=2))
print(out)
