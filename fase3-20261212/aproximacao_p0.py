"""Separate approach from the validated street gate. No game, input, driver or window."""
from pathlib import Path
from readgame import plain,ts
import json,math,re
lab=Path(__file__).resolve().parent
ev=lab/'evidence'
out={}
for tag in ['s3-replay07','s3-replay08']:
 logs=Path('C:/Sant-VI-dev/fase3-20261212/sessoes')/tag/'logs'
 events=plain(logs/'events.log')
 marks=json.loads((logs/'route-result.json').read_text(encoding='utf8'))['points']
 def time(label):return round(1e6*next(ts(l) for l in events if l.endswith(label)))
 start=time('sample_start')
 first=time(f'capture {marks[0][1]:04}')
 last=time(f'capture {marks[-1][1]:04}')
 stop=time('sample_end')
 assert start<first<last<stop
 frames=[]; waits=[]; crea=[]
 for line in plain(logs/'play.err'):
  if m:=re.search(r'intervals raw end_unix_us=(\d+) samples_us=(\[.*?\])',line):
   data=json.loads(m[2]);x=int(m[1])-sum(data)
   for y in data:
    if x>=start and x+y<=stop:frames.append((x,x+y))
    x+=y
  if m:=re.search(r'S3 wait key=(\w+).*?wait_us=(\d+)',line):
   b=round(ts(line)*1e6);waits.append((b-int(m[2]),b,m[1]))
  if 'S3 create' in line and 'ahead=false' in line:crea.append(line)
 def cut(a,b):
  rows=[(x,y) for x,y in frames if a<=x and y<=b]
  vals=sorted(y-x for x,y in rows)
  assert len(rows)>0
  worst=max(rows,key=lambda r:r[1]-r[0])
  w=[(max(x,worst[0]),min(y,worst[1]),k) for x,y,k in sorted(waits) if x<worst[1] and y>worst[0]]
  edge=0;duration=0
  for x,y,k in w:
   duration+=max(0,y-max(edge,x));edge=max(edge,y)
  return dict(frames=len(rows),seconds=sum(vals)/1e6,wall=(b-a)/1e6,raw_gap=max(abs(x[1]-y[0]) for x,y in zip(rows,rows[1:])),fps=len(vals)*1e6/sum(vals),p95=vals[math.ceil(.95*len(vals))-1]/1000,p99=vals[math.ceil(.99*len(vals))-1]/1000,worst_ms=vals[-1]/1000,worst_s3_overlap_ms=duration/1000,worst_keys=sorted({k for x,y,k in w}),over100=sum(x>100000 for x in vals),over500=sum(x>500000 for x in vals),over1s=sum(x>1000000 for x in vals))
 d=out[tag]=dict(approach=cut(start,first),street=cut(first,last),sample=cut(start,stop),published_on_demand=crea)
 ref=json.loads((ev/(tag+'-route.json')).read_text())
 assert d['street']['frames']==ref['frames'] and abs(d['street']['fps']-ref['fps'])<1e-8
 print(tag,d['approach'],d['sample'])
(ev/'p0-aproximacao.json').write_text(json.dumps(out,indent=1),encoding='utf8')
