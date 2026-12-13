"""Counterfactual PSO scheduling using the 09 first demand timestamps and measured costs.
Not an execution, and not a prediction for another route. No writes to a source session."""
from training import *
from bisect import bisect_right
from itertools import count
from stability import merge,overlap
def main():
 e=root/'evidence'
 run=next((ab.parent/'sessoes').glob('20261212-005039*'))
 raw=(run/'logs/play.err').read_text(encoding='utf8',errors='replace')
 lines=re.sub(r'\x1b\[[0-9;]*m','',raw).splitlines()
 begin=next(ts(l) for l in lines if 'DLSS: feature made' in l)
 end=next(ts(l) for l in lines if 'title: suspending' in l)
 anchor=next(ts(l) for l in lines if 'PSO sparse catalogue selected' in l)
 clock=[];asked={};memory=[];waits=[];intervals=[]
 for l in lines:
  if m:=re.search(r"card's own memory in use (\d+) of a budget of (\d+)",l):
   x,y=map(int,m.groups())
   memory.append((ts(l),2 if x>=y else int(x>=y-y//16)))
  if m:=re.search(r'intervals raw end_unix_us=(\d+) samples_us=(\[.*?\])',l):
   b=int(m[1]);a=b-sum(json.loads(m[2]))
   if a>=begin and b<=end:intervals.append((a,b))
  if ' F2 ' not in l: continue
  f=dict(re.findall(r'(\w+)=([^\s]*)',l.replace('detail=','')))
  u=ts(l);clock.append(u-int(f['time_us']))
  if f['kind']=='"wait"':
   waits.append((u-int(f['wait_us']),u,f['key']))
  if f.get('outcome')=='demand':
   k=f['key'];asked[k]=min(int(f['begin']),asked.get(k,1<<63))
 origin=int(statistics.median(clock))
 data=json.loads((e/'observations09.json').read_text())
 pub={r['key']:r for r in data if 2518<=r['start_frame']<=7755}
 slow={k:r for k,r in pub.items() if r['elapsed_us']>=100000}
 assert len(slow)==39 and all(k in asked for k in slow)
 seen=json.loads((e/'selection.json').read_text())
 files={}
 for id in ['000346','001033','001613','005039']:
  for p in (next((ab.parent/'sessoes').glob('20261212-'+id+'-*'))/'cache/pipelines/blobs').glob('*/*'):
   files[p.parent.name+p.name]=p.stat().st_size-32
 index=table()
 with (store/'created-shaders.bin').open('rb') as sh:
  for r in seen:
   desc=0
   for offset in index[r['base']][3]:
    sh.seek(offset);desc+=struct.unpack('<I',sh.read(4))[0]
   names={k for sig in r['signals'] if sig['blob'] for k in files if k.startswith(sig['blob'])}
   r.update(charge=desc+max([65536]+[files[k] for k in names]),blob_candidates=len(names),
    first=origin+asked[r['key']] if r['key'] in asked else None,
    work=max(r['cost']*1000,pub.get(r['key'],{}).get('elapsed_us',0)))
 items=sorted(seen,key=lambda r:(r['phase'],-r['priority']))
 assert set(slow)<={r['key'] for r in items}
 def simulate(rate,step,limit,policy):
  lanes=[anchor]*2;ops=[];state={};shelf={};peak=0
  for r in items:
   k=r['key'];at=lanes.index(min(lanes));start=lanes[at];first=r['first']
   state[k]=dict(cost_us=r['work'],first_us=first-anchor if first else None,charge=r['charge'],blob_candidates=r['blob_candidates'])
   if first and start>=first:
    state[k]['result']='not_started';continue
   finish=int(start+r['work']*rate)
   lanes[at]=finish
   state[k].update(finish_us=finish-anchor)
   if first and finish>first:
    state[k]['result']='late';continue
   ops.append((finish,'admit',k,r))
   if first:ops.append((first,'demand',k,r))
  for x in range(anchor,end,step*1000000):
   ops.append((x,'trim','',None))
  for t,op,k,r in sorted(ops,key=lambda x:(x[0],x[1])):
   if op=='admit':
    size=sum(x['charge'] for x in shelf.values())+r['charge']
    if size>limit<<20:state[k]['result']='limit';continue
    peak=max(peak,size);shelf[k]=r;state[k]['result']='unused'
   elif op=='demand' and k in shelf:
    shelf.pop(k);state[k]['result']='ready'
   elif op=='trim':
    idx=bisect_right(memory,(t,3))-1;level=memory[idx][1] if idx>=0 else 0
    if not level or policy=='no_trim':continue
    n=len(shelf)
    cut=min(8,max(0,n-24+3)//4) if level==1 else min(16,max(0,n-8+2)//3)
    def value(j):
     x=shelf[j]
     return x['priority']*(1 if x['phase']==0 and t>=begin else 2)*1024//(16+math.ceil(x['charge']/65536))
    ordered=sorted(shelf,key=value)
    if policy=='bytes':
     count_limit,limit_bytes,div,step_limit=(64,16<<20,4,8) if level==1 else (32,8<<20,3,16)
     charge=0;keep=0
     for j in reversed(ordered):
      charge+=shelf[j]['charge']
      if keep==count_limit or charge>limit_bytes:break
      keep+=1
     cut=min(step_limit,(n-keep+div-1)//div)
    for j in ordered[:cut]:
     shelf.pop(j);state[j].update(result='evicted',evicted_us=t-anchor)
  ready={k for k,x in state.items() if x['result']=='ready'}
  allw=merge((a,b) for a,b,k in waits)
  other=merge((a,b) for a,b,k in waits if k not in ready)
  delta=sum(overlap(allw,a,b)-overlap(other,a,b) for a,b in intervals)
  counts={str(ms):sum(k in ready and p['elapsed_us']>=1000*ms for k,p in slow.items()) for ms in [100,500,1000]}
  return dict(speed_factor=rate,trim_interval=step,mib=limit,policy=policy,peak_charge=peak,worker_finish_s=(max(lanes)-anchor)/1e6,ready=counts,counts=dict(collections.Counter(x['result'] for x in state.values())),covered_us=delta,detail=state)
 runs=[simulate(*spec) for spec in [(1,1,48,'no_trim'),(1,1,48,'selective'),(2,1,48,'selective'),(1,2,48,'selective'),(1,1,48,'bytes'),(2,1,48,'bytes'),(1,2,48,'bytes')]]
 for r in runs:print({k:v for k,v in r.items() if k!='detail'})
 dump('shelf-model.json',dict(anchor=anchor,pre_dlss_sec=(begin-anchor)/1e6,unknown=sum(x['blob_candidates']==0 for x in items),runs=runs))
if __name__=='__main__':main()
