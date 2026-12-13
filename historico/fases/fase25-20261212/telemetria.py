"""Offline session diagnostics. CPU spans are inclusive and never added to GPU gaps."""
from collections import defaultdict,Counter
from pathlib import Path
from training import ts
from statistics import median
import re,math

def pctl(x,p):
 return sorted(x)[max(0,math.ceil(len(x)*p)-1)] if x else None

def inspect_trace(logs,lines,frames,ids,overlaps):
 anchor=[]
 asks={};made={};expired={};slow=[];discard=Counter();outcomes=Counter()
 losses=[];flushed=None;takeovers=[];refused=[];windows=[]
 for line in lines:
  if 'timeline end lost=' in line:
   losses.append(int(re.search('lost=([0-9]+)',line)[1]))
   if 'flushed=' in line:flushed='flushed=true' in line
  if ' F2 ' not in line:continue
  f=dict(re.findall(r'(\w+)=([^\s]*)',line.replace('detail=','')))
  if 'time_us' in f:anchor.append(ts(line)-int(f['time_us']))
  stage=f['kind'].strip('"')
  if stage=='window_takeover':takeovers.append(line)
  if stage=='window':windows.append(line)
  if stage=='catalog':asks[f['key']]=f.get('phase')
  if stage=='discard':
   expired[f['key']]=f['reason'];discard[f['reason']]+=1
  if stage!='pso':continue
  out=f['outcome'];k=f['key'];outcomes[out]+=1
  if f.get('hr','0x0') not in ('0','0x0'):refused.append(line)
  if out=='retained':made[k]=int(f['elapsed_us'])
  if out!='published' or not ids[0]<=int(f['start_frame'])<=ids[-1]:continue
  if int(f['elapsed_us'])>=100000:
   slow.append({key:f[key] for key in ['key','base','variant','blob','source','start_frame','elapsed_us','translate_us','cached_create_us','cold_create_us']}|dict(catalog=k in asks,previously_discarded=expired.get(k)))
 out=dict(catalog=len(asks),outcomes=dict(outcomes),retained_keys=len(made),discards=dict(discard),
   slow_publications=slow,overlap_warnings=windows,takeovers=takeovers,hresults=refused)
 path=logs/'timeline.tsv'
 if not path.exists():
  out['timeline_status']='missing'
  return out
 assert anchor
 offset=median(anchor)
 stats=defaultdict(Counter);counts=Counter();present={};lost=rows=0
 selected={b'thin_pending',b'thin_chunk',b'execute',b'submit',b'copy_send',b'heapfeed',b'rt_record',b'present',b'gap',b'thin_promote',b'thin_seek',b'thin_assist',b'thin_wait',b'thin_ready_lock',b'thin_table_lock',b'thin_close'}
 with path.open('rb') as f:
  assert next(f).split()==b'event frame call submission start_us end_us tid a b c d e f dropped'.split()
  for line in f:
   a=line.rstrip().split(b'\t')
   if len(a)!=14 or not line.endswith(b'\n'):raise ValueError('incomplete timeline at row '+str(rows+2))
   rows+=1;lost=max(lost,int(a[13]));event=a[0]
   if event not in selected and not event.startswith((b'submit_',b'relay_',b'feed_')):continue
   frame=int(a[1])
   if not ids[0]<=frame<=ids[-1]:continue
   name=event.decode('ascii');counts[name]+=1
   if event==b'gap':
    hz=int(a[12]);assert hz>0
    queue=a[8].decode('ascii')
    for j,field in [(9,'notSent'),(10,'queued')]:
     stats[frame][field+'_q'+queue]+=int(a[j])*1e6/hz
   else:
    stats[frame][name]+=int(a[5])-int(a[4])
    if event==b'present':present[frame]=[int(a[4])+offset,int(a[5])+offset]
 # Compare the raw interval endpoints with the corresponding present calls.
 # The runtime records a present's timestamp during processing of that call.
 def errors(shift):
  result=[]
  for idx,(x,y) in zip(ids,frames):
   if idx+shift in present:
    lo,hi=present[idx+shift]
    result.append(max(0,lo-y,y-hi))
  return result
 alignment={str(s):pctl(errors(s),.5) for s in range(-2,3)}
 ok=len(errors(0))>=len(ids)*.9 and alignment["0"] is not None and alignment["0"]<5000 and all(alignment["0"]<v for k,v in alignment.items() if k!='0' and v is not None)
 out.update(rows=rows,lost=lost,flushed=flushed,final_lost=losses[-1] if losses else None,footer_matches=bool(losses and lost==losses[-1]),alignment_median_us=alignment,alignment_ok=ok,presents=len(present),events=counts)
 if not ok:return out
 groups={'all':ids,'gt100_no_wait':[i for i,(a,b),w in zip(ids,frames,overlaps) if b-a>100000 and w==0],'up_to_100_no_wait':[i for i,(a,b),w in zip(ids,frames,overlaps) if b-a<=100000 and w==0]}
 def describe(group):
  result={}
  for name in sorted(set().union(*(stats[i].keys() for i in group))):
   x=[stats[i][name] for i in group if name in stats[i]]
   result[name]=dict(present_frames=len(x),sum_us=sum(x),p95_observed_us=pctl(x,.95),max_us=max(x))
  return result
 out['groups']={k:dict(frames=len(g),inclusive_or_partial=describe(g)) for k,g in groups.items()}
 out['stalls']=[dict(frame=i,interval_us=b-a,wait_union_us=w,observed_us=stats[i]) for i,(a,b),w in zip(ids,frames,overlaps) if b-a>100000]
 return out
