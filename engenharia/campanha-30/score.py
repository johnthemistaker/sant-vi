import json,csv,sys,math,statistics as st,re,datetime as dt
from pathlib import Path
def read(file):return re.sub(r'\x1b\[[\d;]*m','',file.read_text(encoding='utf8',errors='replace')).splitlines()
def rows(lines):
 for line in lines:
  m=re.search(r'intervals raw end_unix_us=(\d+) samples_us=(\[.*?\])',line)
  if m:
   v=json.loads(m[2]);yield int(m[1])-sum(v),v
def score(v, *, extended=False):
 if not v:raise ValueError('sem intervalos')
 t=sum(v);z=sorted(v);q=lambda p:z[math.ceil(p*len(v))-1]/1000
 # Complete one-second windows, measured every 100 ms from first interval.
 import bisect,itertools
 times=list(itertools.accumulate(v))
 windows=range(1000000,t+1,100000)
 low=sum(bisect.bisect_right(times,end)-bisect.bisect_right(times,end-1000000)<30 for end in windows)
 return dict(**({'over25_pct':100*sum(u>25000 for u in v)/len(v)} if extended else {}),window_under30_pct=100*low/len(windows) if windows else None,longest_late_run=max((sum(1 for _ in g) for slow,g in itertools.groupby(v,key=lambda x:x*30>1000000) if slow),default=0),frames=len(v),seconds=t/1e6,fps=len(v)*1e6/t,late=sum(u*30>1000000 for u in v),late_pct=100*sum(u*30>1000000 for u in v)/len(v),slow_time_pct=100*sum(u for u in v if u*30>1000000)/t,p50=st.median(z)/1000,p95=q(.95),p99=q(.99),gt100=sum(u>100000 for u in v),gt500=sum(u>500000 for u in v),gt1000=sum(u>1000000 for u in v),max_ms=max(v)/1000)
def route(log, *, extended=False):
 report=json.loads((log/'medicao.json').read_text())
 assert json.loads((log/'route-result.json').read_text())['ok']
 ev=read(log/'events.log')
 def at(i):return next(dt.datetime.fromisoformat(l.split()[0]).timestamp()*1e6 for l in ev if l.endswith('capture %04d'%i))
 lo,hi=at(report['first']),at(report['last'])
 lines=read(log/'play.err')
 def part(a,b):
  vs=[]
  for t,iv in rows(lines):
   for v in iv:
    if a<=t and t+v<=b:vs.append(v)
    t+=v
  return score(vs,extended=extended) if vs else None
 metrics=part(lo,hi)
 assert metrics['frames']==report['frames']
 start=next((dt.datetime.fromisoformat(l.split()[0]).timestamp()*1e6 for l in lines if 'DLSS: feature made' in l),None)
 assert start and start<lo
 return dict(route=metrics,with_approach=part(start,hi),approach=part(start,lo),sensors=report['sensors'],notSent=report.get('notsent'),gpu=report.get('gpu'),draws=report.get('draws'),min_margin=report.get('margin'),boot=report.get('boot_dlss_s'))
if __name__=='__main__':
 result=route(Path(sys.argv[1]))
 print(json.dumps(result,indent=1))


