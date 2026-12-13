"""Only recorded telemetry and isolated CPU measurements, units in microseconds."""
import json,math,statistics as st,sys,re,csv
from pathlib import Path
root=Path(__file__).resolve().parent
ev=root/'evidence'
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def write(p,x):p.write_text(json.dumps(x,indent=1,ensure_ascii=False),encoding='utf8')
def q(a,n):return sorted(a)[math.ceil(len(a)*n/100)-1]
def linked():
 result={}
 for f in sorted(ev.glob('s3-*-linked.json')):
  row=read(f);name=row['session'];out={}
  for k in ['min','max']:
   v=row['steady'][k]
   out[k]=[v['ms'],v['exclusive']['thin_chunk'],v['same_call_thin_ms'],v['same_call_after_execute_removed'],v['exclusive']['submit_ask'],v['exclusive']['submit_slots'],v['exclusive']['copy_send'],v['exclusive']['heapfeed']]
  with (ev/(name+'-shapes.csv')).open() as stream:shapes=list(csv.DictReader(stream))
  chunks=sum(int(x['count']) for x in shapes)
  calls=sum(int(x['calls'])*int(x['count']) for x in shapes)
  with (ev/(name+'-work.csv')).open() as stream:work=[(int(x['n']),int(x['elapsed'])) for x in csv.DictReader(stream) if x['event']=='copy_send']
  out.update(frames=row['steady_count'],chunks=chunks,calls=calls,
             copy_batches=len(work),eligible_size=sum(n>=32 for n,t in work),copy_entries=sum(n for n,t in work),
             calls_per_frame=round(calls/row['frames'],2),rows=row['rows'],lost=row['lost'],feed=row['feed_ready'])
  result[name]=out
  print(name,out['frames'],out['min'],out['max'],out['calls_per_frame'],out['copy_batches'],out['eligible_size'])
 write(ev/'p0-link-summary.json',result)
def bench(file):
 data={};rep=0
 for l in file.read_text(encoding='utf-8-sig',errors='replace').splitlines():
  if l.startswith('PAIR '):rep=int(l.split()[1])
  r=re.search(r'\b(BIND_RUN|COPY_REPLAY|COMPONENT|WATCH) (.*)',l)
  if not r:continue
  kind=r[1];a=r[2].split()
  if kind=='BIND_RUN':w,i,on,t,h=a;key=kind+'-'+w;iters=12000
  elif kind=='COMPONENT':shape,n,i,on,t,*h=a;key=kind+'-'+shape+'-'+n;iters=1
  elif kind=='COPY_REPLAY':
   on,pattern,n,t,tail,maximum,h=a;key=kind+'-'+pattern;iters=int(n);i=rep
  else:shape,n,i,on,t,iters,h=a;key=kind+'-'+shape+'-'+n
  group=data.setdefault(key,{}).setdefault(int(i),{})
  assert on not in group,(file,key,i)
  group[on]=dict(us=int(t)/int(iters)/1000,check=h,n=int(iters))
  if kind=='COPY_REPLAY':group[on].update(p99=int(tail)/1000,worst=int(maximum)/1000)
 output={}
 for k,group in data.items():
  assert len(group)==(6 if k.startswith('COPY') else 10 if k.startswith('COMPONENT') else 12)
  assert all(x['false']['check']==x['true']['check'] for x in group.values()),k
  a,b=[[x[m]['us'] for x in group.values()] for m in ['false','true']]
  ma,mb=map(st.median,[a,b])
  d=dict(pairs=len(group),median=[ma,mb],delta_us=mb-ma,change_pct=100*(mb/ma-1) if ma else None,won=sum(y<x for x,y in zip(a,b)),samples=group)
  if k.startswith('COPY'):d['p99']=[st.median(x[m]['p99'] for x in group.values()) for m in ['false','true']]
  output[k]=d
  print(k,*[round(v,4) for v in (ma,mb,d['change_pct'] or 0)],d['won'],d.get('p99',''))
 assert len(output)>0
 write(ev/(file.stem+'-metrics.json'),output)
if __name__=='__main__':
 linked()
 for arg in sys.argv[1:]:bench(root/'logs'/arg)
