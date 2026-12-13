"""Bench metrics for predeclared photographed landmarks. Preserve PSO overlaps and streaming."""
from segment import *
from collections import Counter
import csv,hashlib
from matrix import capture,root
def score(n,a,b,label):
 z=segment(n,a,b)
 logs=root/n/'logs'
 ev=plain(logs/'events.log')
 def cap(i):return next(round(ts(x)*1e6) for x in ev if x.endswith('capture %04d'%i))
 lo,hi=cap(a),cap(b)
 z['label']=label
 z['screens']={}
 for i in range(a,b+1):
  p=logs/('rua%04d.png'%i)
  z['screens'][i]=[cap(i),hashlib.sha256(p.read_bytes()).hexdigest()]
 assert not any('focus_lost' in x for x in z['events'])
 assert z['discontinuities']==0 and abs(z['seconds']-z['seconds_wall'])<1
 frames=[];wait=[];backlog=[];reads=[];work=[]
 for l in plain(logs/'play.err'):
  if m:=re.search(r'intervals raw end_unix_us=(\d+) samples_us=(\[.*?\])',l):
   v=json.loads(m[2]);pos=int(m[1])-sum(v)
   for x in v:
    if pos>=lo and pos+x<=hi:frames.append((pos,pos+x))
    pos+=x
  if m:=re.search(r'stall on draw/dispatch ms=(\d+).*?frame=(\d+)',l):
   y=round(ts(l)*1e6);wait.append((y-int(m[1])*1000,y,int(m[2])))
  if "card's own memory in use" in l and lo<ts(l)*1e6<hi:reads.append(l)
  if 'ms preparing:' in l and lo<ts(l)*1e6<hi:work.append(l)
 z['streamed_texture_range']=[min(r[4] for r in z['readings']),max(r[4] for r in z['readings'])] if reads else []
 z['geometry_range']=[min(r[5] for r in z['readings']),max(r[5] for r in z['readings'])] if reads else []
 z['raw_memory']=reads;z['raw_work']=work
 assert z['frames']==len(frames)
 z['long']=[]
 with Path('evidence',n+'-'+label+'.csv').open('w',newline='') as fd:
  f=csv.writer(fd);f.writerow(['start_us','elapsed_s','ms','wait_ms','wait_frame'])
  for x,y in frames:
   spans=sorted((max(l,x),min(h,y),i) for l,h,i in wait if l<y and h>x)
   end=dur=0
   for l,h,i in spans:
    dur+=max(0,h-max(l,end));end=max(h,end)
   r=[x,round((x-lo)/1e6,4),(y-x)/1000,dur/1000,' '.join(map(str,sorted({i for l,h,i in spans})))]
   f.writerow(r)
   if y-x>100000:z['long'].append(r)
 z['stall_with_wait']=sum(v[3]>0 for v in z['long'])
 z['residual_fps_arithmetic']=z['frames']/(z['seconds']-z['wait'])
 z['over_target']=sum(u>b*15/16 for t,u,b,*_ in z['readings'])
 return z
if __name__=='__main__':
 specs=[('sant-control-rua',48,109,'rua'),('s3-diag',41,95,'rua')]
 for spec in sys.argv[1:]:
  n,a,b,label=spec.split(',');specs.append((n,int(a),int(b),label))
 rows=[]
 for n,a,b,label in specs:
  z=score(n,a,b,label)
  rows.append(z)
  print(n,label,' '.join(str(round(z[k],3)) for k in ('seconds','fps','p95','p99','worst','gt100','gt500','gt1000','stall_with_wait','wait','local_median','local_peak','margin','over','over_target','samples','prep','gpu','notsent','residual_fps_arithmetic')),z['streamed_texture_range'],z['geometry_range'])
  print(sorted(z['long'],key=lambda r:-r[2])[:2])
 Path('evidence/routes.json').write_text(json.dumps(rows,indent=2))
