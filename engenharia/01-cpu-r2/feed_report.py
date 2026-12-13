"""Read one offline S01R2 capture at a time. Reject missing blocks and heap overflow."""
from collections import defaultdict,Counter
import re,json,sys
from pathlib import Path
gap='hits pre drain tail prep error pending promoted stolen slept thin before_last_close closed_to_enter unplaced missing_us misses'.split()
totals='frames attempts_approx made_ns contended heaps omitted'.split()
heap='marks drains distinct_sum frame_sum'.split()
def analyse(lines):
 blocks=defaultdict(dict)
 for l in lines:
  l=re.sub(r'\x1b\[[0-9;]*m','',l)
  tag=re.search(r'S01R2 (gap|totals|heap)\b',l)
  if not tag:continue
  f=dict(re.findall(r'\b([a-z_]+)="?(\w+(?:\.\d+)?)',l))
  kind=tag[1];k=int(f['block'])
  key=f['class'] if kind=='gap' else 'totals' if kind=='totals' else int(f['heap'])
  if kind=='gap' and key not in ('zero','named'):raise ValueError('class')
  if key in blocks[k]:raise ValueError('duplicate')
  req={'gap':gap+['frames'],'heap':heap,'totals':totals}[kind]
  blocks[k][key]={x:int(float(f[x])) if x=='frames' else int(f[x]) for x in req}
 if not blocks or sorted(blocks)!=list(range(min(blocks),max(blocks)+1)):raise ValueError('missing blocks')
 t=Counter();out=defaultdict(Counter);heaps=defaultdict(Counter)
 for b in blocks.values():
  row=b['totals']
  if row['omitted'] or len(b)!=3+row['heaps'] or row['frames']<=0:raise ValueError('incomplete')
  t.update(row)
  for c in ('zero','named'):
   g=b[c]
   if g['frames']!=row['frames'] or g['pre']!=g['before_last_close']+g['closed_to_enter']+g['unplaced']:raise ValueError('split')
   out[c].update(g)
  for k,v in b.items():
   if type(k)==int:
    if k<=0 or v['marks']<v['distinct_sum'] or v['distinct_sum']<v['frame_sum']:raise ValueError('heap')
    heaps[k].update(v)
 frames=t['frames']
 return dict(blocks=len(blocks),totals=t,cohorts=out,
  ms_frame={c:{k:v[k]/1000/frames for k in 'pre drain tail prep error before_last_close closed_to_enter unplaced missing_us'.split()} for c,v in out.items()},
  unlinked_ms_frame=sum(x['missing_us'] for x in out.values())/1000/frames,heaps=heaps,
  heap_frame={k:{x:v[x]/frames for x in heap} for k,v in heaps.items()})
if __name__=='__main__':
 if len(sys.argv)>1:
  with open(sys.argv[1],encoding='utf8',errors='replace') as f:print(json.dumps(analyse(f),indent=2))
 else:
  def row(kind,keys,**kwargs):
   return 'S01R2 '+kind+' block=1 '+' '.join(f'{x}={y}' for x,y in (dict.fromkeys(keys,0)|kwargs).items())
  a=[row('totals',totals,heaps=2,frames=10),row('heap',heap,heap=1,marks=8,distinct_sum=7,frame_sum=3,drains=4),row('heap',heap,heap=2,marks=8,distinct_sum=5,frame_sum=4,drains=2)]
  for c in ['zero','named']:a.append(row('gap',gap,frames=10,pre=2500,before_last_close=1400,unplaced=100,closed_to_enter=1000,missing_us=1000,**{'class':'"'+c+'"'}))
  r=analyse(a);assert r['unlinked_ms_frame']==.2 and r['heap_frame'][2]['frame_sum']==.4 and r['ms_frame']['zero']['pre']==.25
  for bad in [[],a[1:],a[:-1],a+a,[a[0].replace('omitted=0','omitted=3')]+a[1:],a[:-1]+[a[-1].replace('pre=2500','pre=2300')]]:
   try:analyse(bad)
   except (ValueError,KeyError):continue
   raise AssertionError
  print('S01R2 parser synthetic tests passed')
