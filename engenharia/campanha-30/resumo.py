"""Recontagem exclusiva das oito sessões históricas. Sem execução do jogo."""
from score import *
import hashlib,collections as co
dir=Path('resultados')
out=[]
def digest(f):
 with f.open('rb') as s:return hashlib.file_digest(s,'sha256').digest()
def vals(lines,p):
 return [float(m[1])for l in lines if (m:=re.search(p,l))]
def med(v):return round(st.median(v),2) if v else None
for log in sorted(dir.glob('*/prazos.json')):
 folder=log.parent;n=folder.name;meta=json.loads(log.read_text())
 cfg=json.loads((folder/'config.json').read_text());arm=meta['arm']
 meta['boot_menu']=json.loads((folder/'medicao.json').read_text())['boot_menu_s'];r=json.loads((folder/'route-result.json').read_text());events=read(folder/'events.log')
 def at(i):return next(dt.datetime.fromisoformat(l.split()[0]).timestamp()*1e6 for l in events if l.endswith('capture %04d'%i))
 a,x,z=[at(p[1])for p in r['points']]
 assert r['ok']
 rowsc=list(csv.DictReader((folder/'gpu.csv').open(encoding='utf-8-sig')))
 g=[y for y in rowsc if a<=int(y['unix_us'])<=z]
 assert all(y['foreground']=='1' and not y['gpm_errors'] and y['power_instant_w'] for y in g)
 lines=read(folder/'play.err')
 logs=[]
 for l in lines:
  try:t=dt.datetime.fromisoformat(l.split()[0]).timestamp()*1e6
  except:continue
  if a<t<z:logs.append(l)
 assert 'threads='+cfg['env']['LARP_THIN_THREADS']+' priority=' in '\n'.join(lines)
 assert any('DLSS: feature made' in l and 'output=1920x1080' in l for l in lines) if meta['diagnostic'] else 'render=1280x720 output=1920x1080' in '\n'.join(lines)
 assert cfg['env']['LARP_FRAME_GENERATION']=='off'
 t0=next(dt.datetime.fromisoformat(l.split()[0]).timestamp()*1e6 for l in lines if 'DLSS: feature made'in l)
 intervals=[]
 for t,vs in rows(lines):
  for v in vs:
   if t>=t0 and t+v<=z:intervals.append((t,t+v,v))
   t+=v
 ps=[]
 for l in lines:
  if 'S3 wait key=' in l:
   end=dt.datetime.fromisoformat(l.split()[0]).timestamp()*1e6
   ps.append((end-int(re.search('wait_us=(\\d+)',l)[1]),end))
 spikes=[(round(v/1e3),any(t<e and u>start for start,e in ps))for t,u,v in intervals if v>100000]
 create=[l for l in lines if 'S3 create' in l]
 def count(early):
  y=[l for l in create if ('ahead='+early) in l and vals([l],' us=(\\d+)')[0]>100000]
  return [len(y),sum('cached_us=0 'in l for l in y)]
 v=score([dt0 for t,u,dt0 in intervals if t>=a])
 assert v==meta['route']
 row=dict(seq=meta['sequence'],arm=arm,session=n,**v,leg1=score([q for t,e,q in intervals if t>=a and e<=x])['fps'],leg2=score([q for t,e,q in intervals if t>=x])['fps'],**{k:meta[k]for k in ('gpu','notSent','min_margin','draws','boot','boot_menu')},execute=med(vals(logs,r'ExecuteCommandLists ([\d.]+)')),gap=med(vals(logs,r'between lists ([\d.]+)')),copy=med(vals(logs,r'behind a wait for the copy queue ([\d.]+)')),incl_fps=meta['with_approach']['fps'],incl_gt100=len(spikes),pso_gt100=sum(y for _,y in spikes),worst_incl=max([v for v,_ in spikes]or[0]),ahead=count('true'),demand=count('false'),correction=r['correction'],points=[p[2]for p in r['points']],nsamples=len(g),seed=cfg['seed'])
 for k in ['gpu_pct','sm_occupancy_pct','power_avg_w','graphics_mhz','dram_bw_pct','vram_device_mib','cpu_cores','temperature_c']:row[k]=med([float(y[k]) for y in g if y[k]])
 out.append(row)
 print(row['seq'],arm, *[round(row[k],2)for k in ('leg1','leg2','gpu','notSent','execute','gap','gpu_pct','cpu_cores','vram_device_mib','power_avg_w','temperature_c','boot','boot_menu')],row['points'],row['correction'],row['ahead'],row['demand'],spikes)
assert len(out)==8 and [r['seq'] for r in out]==list(range(1,9)) and [r['arm'] for r in out]==[r['arm'] for r in reversed(out)] and len(set(x['seed'] for x in out))==1
with open('resultados.csv','w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,list(out[0]));w.writeheader();w.writerows(out)
for arm in dict.fromkeys(r['arm'] for r in out):
 pair=[r for r in out if r['arm']==arm]
 print(arm,round(sum(x['frames']for x in pair)/sum(x['seconds']for x in pair),3),round(sum(x['late']for x in pair)/sum(x['frames']for x in pair)*100,2),*[round(st.mean(x[k]for x in pair),2) for k in ['p95','p99','gpu','notSent','execute','draws','min_margin','gpu_pct','power_avg_w','cpu_cores']])


