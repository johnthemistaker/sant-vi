"""Recompute all figures from immutable release measurements. Does not run a title."""
import csv, math, statistics as st, collections, json, sys
from pathlib import Path
root=Path(__file__).parent
m=st.median
MB=2**20
def read(path):
 s=path.read_text(encoding='utf-8-sig')
 assert 'DRS unchanged' in s and 'código 0 em' in s and 'FAILED' not in s
 return s.splitlines()
def stats(v):
 med=m(v)
 return dict(n=len(v),median=med,mad=m(abs(z-med) for z in v),p95=sorted(v)[math.ceil(.95*len(v))-1],p99=sorted(v)[math.ceil(.99*len(v))-1],max=max(v),minimum=min(v))
def delta(a,b):
 return dict(a=stats(a),b=stats(b),delta=m(b)-m(a),pct=100*(m(b)/m(a)-1) if m(a) else None,
    pair_delta=m(y-x for x,y in zip(a,b)),lower=sum(y<x for x,y in zip(a,b)))
def collect(qa,heap):
 d=collections.defaultdict(dict)
 def add(key,k,values):
  assert k not in d[key],(key,k)
  d[key][k]=values
 hashes=collections.defaultdict(set)
 for line in read(qa):
  if line.startswith("TABLEHOST "):host='GPU_UPLOAD' if 'rebar=true' in line else 'UPLOAD'
  if line.startswith('WORK '):w='interleaved' if 'busy=true' in line else 'plain'
  if line.startswith('COMBMODE '):mode=line.split('"')[1]
  if line.startswith('COMBROW '):
   _,k,a,alloc,table,locks,room,cpu,rt,wall,local,shared,h=line.split()
   hashes['COMB'].add(h)
   add(('combined',mode,host,w,a),int(k),dict(reserve_us=float(alloc),tables_us=float(table),locks=int(locks),scratch_KiB=int(room)/1024,cpu_us=float(cpu),gpu_rt_us=float(rt),fence_us=float(wall),local_MiB=int(local)/MB,shared_MiB=int(shared)/MB))
  if line.startswith('RTROW '):
   _,label,k,a,t,n,b,cpu,gpu,reader,wall,h=line.split()
   hashes[label].add(h)
   add(('rt',label,a),int(k),dict(triangles=int(t),reads=int(n),bytes=int(b),record_us=float(cpu),write_us=float(gpu),read_us=float(reader),total_us=float(gpu)+float(reader),fence_us=float(wall)))
  if line.startswith('RESROW '):
   _,k,a,phase,b,chunks,cap,local,shared,time,wall,left,h=line.split()
   hashes['RES'].add(h)
   add(('sparse',phase,a),int(k),dict(payload_MiB=int(b)/MB,tiles_MiB=int(chunks)*(1+int(phase)),reserved_MiB=int(cap)/MB,local_MiB=int(local)/MB,shared_MiB=int(shared)/MB,gpu_us=float(time),cycle_us=float(wall),spare_MiB=int(left)/MB))
 assert all(len(v)==1 for v in hashes.values()) and len(hashes)==12,hashes.keys()
 assert sum(len(v) for k,v in d.items() if k[0]=='combined')==972
 assert sum(len(v) for k,v in d.items() if k[0]=='rt')==456
 assert sum(len(v) for k,v in d.items() if k[0]=='sparse')==32
 for line in read(heap):
  if line.startswith('ROUND '):rnd=int(line.split()[-1])
  if line.startswith('HEAPMODE '):mode=line.split('"')[1]
  if line.startswith('HEAPROW '):
   _,label,phase,i,b,t,s,l,v,h,u,freed=line.split()
   add(('heap',label,phase,mode),(rnd,int(i)),dict(reserved_MiB=int(b)/MB,taken_MiB=int(t)/MB,spare_MiB=int(s)/MB,largest_MiB=int(l)/MB,local_MiB=int(v)/MB,shared_MiB=int(h)/MB,reserve_us=float(u),frees=int(freed)))
 assert sum(len(v) for k,v in d.items() if k[0]=='heap')==4*8*5*15
 out={}
 def pair(label,a,b):
  x,y=d[a],d[b]
  assert x and x.keys()==y.keys(),(a,b)
  out[label]={name:delta(*[[arm[k][name] for k in sorted(arm)] for arm in (x,y)]) for name in next(iter(x.values()))}
 for label in ['formats','limit','small','geo256','geo512','geo1024','geo2048','dense','large','all']:
  for a in ['1','2']: pair('rt/'+label+'/'+a,('rt',label,'0'),('rt',label,a))
 for phase in ['0','1']:pair('sparse/'+phase,('sparse',phase,'0'),('sparse',phase,'1'))
 for mode in ['mixed128','ends128','ends64']:
  for host,w in [('GPU_UPLOAD','interleaved'),('GPU_UPLOAD','plain'),('UPLOAD','interleaved')]:
   for a in '12345':
    pair('/'.join([mode,host,w,a]),('combined',mode,host,w,'0'),('combined',mode,host,w,a))
   pair('/'.join(['total',mode,host,w]),('combined','mixed128',host,w,'0'),('combined',mode,host,w,'5'))
 for label in ['pins','dense','small','mixed','tiles']:
  for phase in ['mapped','retired','reuse','idle','drained']:
   for a in ['mixed64','ends128','ends64']:pair('/'.join(['heap',label,phase,a]),('heap',label,phase,'mixed128'),('heap',label,phase,a))
 return out
if __name__=='__main__':
 qa=Path(sys.argv[1]) if len(sys.argv)>1 else next((root/'logs').glob('runtime-qa1-*.log'))
 heap=Path(sys.argv[2]) if len(sys.argv)>2 else next((root/'logs').glob('run-Heaps-20261211-185525-588-*.log'))
 out=collect(qa,heap)
 dest=root/'evidence' if len(sys.argv)==1 else root/'evidence'/qa.stem
 dest.mkdir(exist_ok=True)
 (dest/'results.json').write_text(json.dumps(out,indent=2),encoding='utf8')
 with (dest/'results.csv').open('w',encoding='utf-8-sig',newline='') as csvfile:
  writer=csv.writer(csvfile)
  writer.writerow(['case','metric','n','A','MAD_A','p95_A','p99_A','max_A','B','MAD_B','p95_B','p99_B','max_B','B_minus_A','pct','median_pair_delta','B_lower'])
  for key,cols in out.items():
   for field,x in cols.items():
    writer.writerow([key,field,x['a']['n']]+[x[arm][stat] for arm in 'ab' for stat in ['median','mad','p95','p99','max']]+[x[f] for f in ['delta','pct','pair_delta','lower']])
 for key,cols in out.items():
  if (key.startswith('rt/') and key.endswith('/2')) or key.startswith(('sparse/','ends128/GPU_UPLOAD/interleaved','total/ends128/')):
   print(key, ' '.join(f"{name} {x['a']['median']:.2f}>{x['b']['median']:.2f}" for name,x in cols.items() if name in ('tables_us','cpu_us','write_us','read_us','total_us','gpu_us','gpu_rt_us','fence_us','local_MiB')))



