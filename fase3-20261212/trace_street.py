"""Align the trace to Present wall times using observed interval changes.
Report union inside each frame, never sum nested or parallel phases."""
import bisect, json, re, sys
from collections import defaultdict, Counter
from readgame import *
name=sys.argv[1]
logs=Path('C:/Sant-VI-dev/fase3-20261212/sessoes')/name/'logs'
lines=plain(logs/'play.err')
events=plain(logs/'events.log')
def mark(i):return round(next(ts(x) for x in events if x.endswith('capture %04d'%i))*1e6)
lo,hi=map(lambda x:mark(int(x)),sys.argv[2:4])
anchors=[];frames=[];waits=[]
for line in lines:
 if 'frame interval: asked by the title' in line:
  anchors.append((int(re.search(r'frame=(\d+)',line)[1]),round(ts(line)*1e6)))
 if m:=re.search(r'intervals raw end_unix_us=(\d+) samples_us=(\[.*?\])',line):
  v=json.loads(m[2]);pos=int(m[1])-sum(v)
  for x in v:
   if pos>=lo and pos+x<=hi:frames.append((pos,pos+x))
   pos+=x
 if m:=re.search(r'stall on draw/dispatch ms=(\d+)',line):
  y=round(ts(line)*1e6);waits.append((y-int(m[1])*1000,y))
assert frames and all(abs(b-c)<3000 for (a,b),(c,d) in zip(frames,frames[1:]))
starts=[a for a,b in frames]; ends=[b for a,b in frames]
parts=[defaultdict(list) for _ in frames]
def split(k,a,b):
 i=bisect.bisect_right(ends,a)
 while i<len(frames) and starts[i]<b:
  parts[i][k].append((max(a,starts[i]),min(b,ends[i])))
  i+=1
for a,b in waits:split('pso_wait',a,b)
def union(items):
 out=0;last=0
 for a,b in sorted(items):
  out+=max(0,b-max(a,last));last=max(last,b)
 return round(out/1000,3)
spans=set(b'submit submit_slots submit_send submit_uploads submit_sweep submit_dependencies submit_order submit_plan submit_card_before submit_ask thin thin_wait rt_record heapfeed object_send mips_send pieces_send texture_send texture_drain copy_send copy_wait execute sync_wait'.split())
offsets=[];present=[];drop=bad=rows=0;freq={};zones=defaultdict(Counter);sub=set();req=set();missing=0
with (logs/'timeline.tsv').open('rb',buffering=4<<20) as f:
 assert next(f).startswith(b'event\tframe')
 for row in f:
  rows+=1
  if not row.endswith(b'\n') or row.count(b'\t')!=13:bad+=1;continue
  if not row.endswith(b'\t0\n'):drop=max(drop,int(row.rsplit(b'\t',1)[1]))
  k=row[:row.find(b'\t')]
  if k not in spans and k not in (b'interval',b'present',b'gap',b'frequency',b'gpu_zone'):continue
  r=row.split(b'\t')
  if k==b'interval':
   fid,unix=anchors[len(offsets)];assert fid==int(r[1])
   offsets.append(unix-int(r[4]));off=round(median(offsets))
  if k in (b'submit_slots',b'submit_sweep',b'submit_order',b'submit_dependencies',b'submit_plan'):
   req.add(r[3]);missing+=r[3]==b'0'
  if k==b'submit':sub.add(r[3])
  if not offsets:continue
  a=int(r[4])+off;b=int(r[5])+off
  if k==b'present':present.append((b,a,int(r[1])))
  elif k==b'frequency':freq[r[7]]=int(r[8])
  elif k==b'gap' and int(r[12]):
   zones[int(r[1])]['notSent']+=int(r[9])*1000/int(r[12])
   if int(r[11])&1:zones[int(r[1])]['behindCopy']+=int(r[10])*1000/int(r[12])
  elif k==b'gpu_zone' and freq.get(r[8]):
   zones[int(r[1])]['gpu'+r[9].decode()]+=(int(r[11])-int(r[10]))*1000/freq[r[8]]
  elif b>lo and a<hi and b>a:split(k.decode(),a,b)
assert len(anchors)==len(offsets)
present.sort();times=[p[0]for p in present]
details=[];data=defaultdict(list);err=[];matched=set()
for (x,y),p in zip(frames,parts):
 j=bisect.bisect_left(times,y)
 b,a,frame=min(present[max(0,j-2):j+2],key=lambda r:max(r[1]-y,y-r[0],0))
 err.append(max(0,a-y,y-b));matched.add(frame)
 row={k:union(v) for k,v in p.items()}
 row.update({k:round(v,3)for k,v in zones[frame].items()})
 for k in row:data[k].append(row[k])
 if y-x>100000:details.append(dict(frame=frame,ms=(y-x)/1000,**row))
def stats(vals):
 vals=sorted(vals+[0.]*(len(frames)-len(vals)))
 return [round(v,3) for v in (median(vals),vals[math.ceil(.95*len(vals))-1],vals[math.ceil(.99*len(vals))-1],max(vals),sum(vals)/len(vals))]
result=dict(rows=rows,malformed=bad,drop=drop,zero_id=missing,unpaired=len(req-sub),anchors=offsets,frames=len(frames),matched=len(matched),alignment_us=stats(err),metrics_ms={k:stats(v)for k,v in data.items()},stalls=details)
Path('evidence',name+'-spans.json').write_text(json.dumps(result,indent=2))
print(result)
