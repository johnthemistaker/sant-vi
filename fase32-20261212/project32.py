"""Counterfactual selection. Never access live cache or mutate recorded observations."""
from catalog32 import *
from pathlib import Path
from datetime import datetime
import re,statistics
out=Path('evidence')
def stamp(line):return round(datetime.fromisoformat(line.split()[0]).timestamp()*1e6)
def union(xs):
 end=total=0
 for a,b in sorted(xs):total+=max(0,b-max(end,a));end=max(end,b)
 return total
def cost(projection,delay,observed,spent):
 # Sensitivity only. Six workers become free after the existing queue.
 workers=[spent]*6;ready=set();begun=0
 for key in projection:
  lane=workers.index(min(workers))
  if workers[lane]>=60_000_000:break
  workers[lane]+=observed.get(key,delay)
  ready.add(key);begun+=1
 return begun,max(0,max(workers)-spent)/1e6,ready
prior=json.loads((d/'resultados.json').read_text())
summary={}
compiled=Path("logs/checks-5c6e86d.log").read_text(encoding="utf8")
trials={(int(i),int(n)):int(us) for i,n,us in re.findall(r"S32 SELECT (\d+) 88579 19050 (\d+) (\d+)",compiled)}
assert len(trials)==18
for i,n in enumerate(['B1','B2','CPU']):
 m=prior[n]['primary']
 logs=re.sub(r'\x1b\[[0-9;]*m','',(d/n/'play.err').read_text(errors='replace')).splitlines()
 spans=[]
 blocks=list(csv.DictReader((d/n/'gpu-blocos.csv').open()))
 windows=[(int(blocks[j]['start_us']),int(blocks[j]['end_us'])) for j in m['blocks']]
 for l in logs:
  r=re.search(r'S3 wait key=(\w+) frame=\d+ wait_us=(\d+)',l)
  if r:
   y=stamp(l);x=y-int(r[2])
   for a,b in windows:
    if y>a and x<b:spans.append((max(a,x),min(b,y),r[1]))
 announce=next(l for l in logs if "resident work issued before menu release" in l)
 mandatory=stamp(next(l for l in logs if "the title gets its input" in l))-stamp(announce)+int(re.search(r" ms=(\d+)",announce)[1])*1000
 full=union((x,y)for x,y,k in spans)
 assert abs(full/1e6-m['pso2_s'])<.000001
 truth={r['key']:r['us'] for r in prior[n]['miss']}
 data=[l.split() for l in Path('offline-plan',f'selected-{i}.txt').read_text().splitlines()]
 original=[l.split()[0] for l in (out/'first-rank'/f'selected-{i}.txt').read_text().splitlines()]
 assert len(data)==768 and len(set(row[0] for row in data))==768
 item=dict(queue_us_proxy=mandatory,all_us=full,slow=len(truth),slow_above500=sum(x>500000 for x in truth.values()),first_order=len(set(original)&truth.keys()),arms={})
 for limit in [96,192,384,512,640,768]:
  # Reconstruct the two quotas from the 768 selection. The shorter
  # cap requires the native dump for its actual seed/large-group split.
  file=Path('offline-plan',f'selected-{i}-{limit}.txt')
  if not file.exists() and limit!=768:continue
  sel=[r.split()[0] for r in file.read_text().splitlines()]if file.exists() else [r[0]for r in data]
  def describe(ids):
   saved=full-union((x,y)for x,y,k in spans if k not in ids)
   return dict(hits=len(truth.keys()&ids),hits_above500=sum(truth[k]>500000 for k in truth.keys()&ids),saved_at_most_s=saved/1e6,keys=sorted(truth.keys()&ids))
  assert len(sel)==limit==len(set(sel))
  v=describe(set(sel));v['offered']=len(sel)
  v['selector_us']=trials[i,limit]
  v['input_bytes_with_repetition']=sum(int(row.split()[2]) for row in file.read_text().splitlines())
  v['max_fraction_of_blocked_time']=v['saved_at_most_s']*1e6/full
  v['remaining_before_cap_s']=max(0,(60_000_000-mandatory-trials[i,limit])/1e6)
  v['sensitivity']=[]
  for ms in [20,200,1000]:
   a,b,c=cost(sel,ms*1000,truth,mandatory+trials[i,limit]);v['sensitivity'].append(dict(unknown_ms=ms,started=a,additional_finish_s=b,**describe(c)))
  item['arms'][limit]=v
  print(n,limit,v['hits'],v['hits_above500'],v['saved_at_most_s'],[(a['started'],round(a['additional_finish_s'],1),a['hits']) for a in v['sensitivity']])
 summary[n]=item
(out/'projection.json').write_text(json.dumps(summary,indent=2))

