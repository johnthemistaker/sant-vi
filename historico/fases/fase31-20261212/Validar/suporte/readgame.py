from pathlib import Path
from datetime import datetime
from statistics import median
import json,re,math,sys
def ts(s):return datetime.fromisoformat(s.split()[0].replace('Z','+00:00')).timestamp()
def plain(p):
 return re.sub(r'\x1b\[[0-9;]*m','',p.read_text(encoding='utf8',errors='replace')).splitlines()
def metrics(v):
 x=sorted(v)
 if not x:return {}
 pct=lambda p:x[math.ceil(len(x)*p)-1]/1000
 return dict(frames=len(x),seconds=sum(x)/1e6,fps=len(x)*1e6/sum(x),p50=pct(.5),p95=pct(.95),p99=pct(.99),worst=pct(1),gt100=sum(n>100000 for n in x),gt500=sum(n>500000 for n in x),gt1000=sum(n>1000000 for n in x))
def analyze(session):
 logs=session/'logs'
 events=plain(logs/'events.log')
 lines=plain(logs/'play.err')
 exit_info=json.loads((logs/'exit.json').read_text()) if (logs/'exit.json').exists() else {}
 mark=lambda msg:next((ts(x) for x in events if msg in x),None)
 a=mark('sample_start');b=mark('sample_end')
 start=mark('pid='); dlss=mark('DLSS OK')
 memory=[];frames=[];groups=[];waits=[];prep=[];zones=[];clock=[];issues=[];last=0
 for idx,l in enumerate(lines,1):
  try:t=ts(l)
  except ValueError:continue
  last=max(last,t)
  if m:=re.search(r'intervals raw end_unix_us=(\d+) samples_us=(\[.*?\])',l):
   v=json.loads(m[2]);pos=int(m[1])-sum(v)
   for x in v:
    frames.append((pos/1e6,(pos+x)/1e6,x));pos+=x
  if m:=re.search(r"card's own memory in use (\d+) of a budget of (\d+).*?shared with the card in use (\d+)",l):memory.append((t,*map(int,m.groups())))
  if m:=re.search(r'ms/frame \(([\d.]+) ms preparing:.*?(\d+) draws/frame; dropped per frame: (\d+).*?, (\d+) indirect',l):groups.append((t,float(m[1]),*map(int,m.groups()[1:])))
  if m:=re.search(r'stall on draw/dispatch ms=(\d+)',l):waits.append((t-int(m[1])/1e3,t))
  if m:=re.search(r'graphics queue ([\d.]+) ms in .*?a submission not yet sent ([\d.]+)',l):zones.append((t,float(m[1]),float(m[2])))
  if 'frame interval: asked' in l:clock.append(l)
  if ' ERROR ' in l or 'device removed' in l.lower() or 'FAILED' in l:issues.append((idx,l[:256]))
  if 'S3 create' in l:prep.append((t,l))
 out=dict(name=session.name,start=start,world_s=dlss-start if dlss else None,sample_s=a-start if a else None,actions=[l.split('motion ')[-1] for l in events if 'motion ' in l],exit=exit_info,errors=issues[:16],clock=clock,creates=len(prep),complete=bool(a and b))
 for label,lo,hi in [('world',dlss,last),('sample',a,b or last)]:
  if not lo:continue
  f=[n for x,y,n in frames if x>=lo and y<=hi]
  m=[(u,budget,v) for t,u,budget,v in memory if lo<=t<=hi]
  g=[r[1:] for r in groups if lo<=r[0]<=hi]
  z=[r[1:] for r in zones if lo<=r[0]<=hi]
  w=[]
  for x,y in sorted(waits):
   x=max(x,lo);y=min(y,hi)
   if y<=x:continue
   if w and w[-1][1]>=x:w[-1][1]=max(w[-1][1],y)
   else:w.append([x,y])
  out[label]=metrics(f)|dict(pso50_s=sum(y-x for x,y in w),pso_longest=max([0]+[y-x for x,y in w]),memory=m,blocks=g,zones=z)
  if m:out[label].update(local_peak=max(m),over=sum(u>v for u,v,_ in m),local_median=median(u for u,_,_ in m),shared_peak=max(v for _,_,v in m))
  if g:out[label].update(draws=median(r[1] for r in g),prepare=median(r[0] for r in g),drops=max(r[2]+r[3] for r in g))
  if z:out[label].update(graphics=median(r[0] for r in z),notSent=median(r[1]for r in z))
 return out
if __name__=='__main__':
 for path in sys.argv[1:]:
  a=analyze(Path(path))
  dst=Path(__file__).resolve().parent/'evidence'/(a['name']+'.json')
  dst.write_text(json.dumps(a,indent=2))
  print(a['name'],a['sample_s'],a['complete'],a['actions'],a['exit'].get('reason'),len(a['errors']))
  for k in ['sample','world']:
   if k in a:print(k,{x:round(v,3) if isinstance(v,float) else v for x,v in a[k].items() if x not in ('memory','blocks','zones')})

