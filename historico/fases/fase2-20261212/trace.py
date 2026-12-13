"""Decode the optional Sant-VI submission TSV without treating GPU ticks as host times."""
from pathlib import Path
from collections import defaultdict,Counter
import csv,math,json,sys
def decode(path):
 hz={}
 frames=defaultdict(Counter);events=Counter(); contexts=defaultdict(set)
 previous=0; pending=[];drops=0
 with Path(path).open(encoding='utf8') as f:
  for i,r in enumerate(csv.DictReader(f,delimiter='\t'),2):
   assert None not in r and r.get('dropped') is not None,('truncated',i)
   e=r.pop('event');v={k:int(n) for k,n in r.items()}
   a,b,c,d,x,y=[v[k] for k in 'abcdef']
   duration=v['end_us']-v['start_us']
   assert duration>=0
   drops=max(drops,v['dropped'])
   t=frames[v['frame']];events[e]+=1
   if v['submission'] and v['call']:contexts[v['submission']].add(v['call'])
   if e=='frequency':hz[a]=b
   elif e=='gap':
    if y:
     t['notSent_us']+=c*1e6/y
     t['sent_us']+=d*1e6/y
     if x&1:t['behind_COPY_us']+=d*1e6/y
    else:t['unknown_frequency']+=1
   elif e=='gpu_zone':pending.append((v['frame'],b,c,x-d))
   elif e=='list':t['lists']+=1
   elif e=='group':t['list_group_links']+=1
   elif e=='copy_wait':t['queue_waits']+=1
   elif e=='interval':t['asked_us']=a
   elif e=='submit':
    t['submission_count']+=1
    t['submit_wall_us']+=duration
    t['submit_lock_us']+=max(0,c-v['start_us'])
   elif e in ('execute','thin','thin_pending','heapfeed','rt_record','present','sendprep','copy_send','close','thin_chunk','title_wait','title_signal','fifo_wait'):
    t[e+'_sum_us']+=duration
    t[e+'_max_us']=max(t[e+'_max_us'],duration)
 for frame,q,code,ticks in pending:
  if ticks<0 or not hz.get(q):frames[frame]['unknown_frequency']+=1;continue
  label={1:'positions',2:'build',3:'tex_move',4:'geom_move'}[code]
  frames[frame][label+'_gpu_us']+=ticks*1e6/hz[q]
 return dict(dropped=drops,events=events,ambiguous_submissions=[k for k,v in contexts.items() if len(v)>1],frames=frames)
if __name__=='__main__':
 data=decode(sys.argv[1])
 if len(sys.argv)>2:
  with open(sys.argv[2],'x',newline='',encoding='utf-8-sig') as f:
   w=csv.DictWriter(f,fieldnames=['frame']+sorted({k for v in data['frames'].values() for k in v}));w.writeheader()
   for i,v in sorted(data['frames'].items()):w.writerow(dict(frame=i,**v))
 data.pop('frames')
 print(json.dumps(data))
