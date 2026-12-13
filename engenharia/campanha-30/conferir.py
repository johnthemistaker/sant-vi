from score import *
from collections import Counter
import hashlib,os
h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
c=Path('C:/Sant-VI-dev/AB-30-f8ebe4b')
dest=Path('resultados');m=load(c/'suporte/seed.json')
v=list(csv.DictReader(open('resultados.csv',encoding='utf-8-sig')))
assert len(v)==8
alltimes={r['arm']:[] for r in v}
runs=[]
for folder in sorted((c/'sessoes').iterdir()):
 log=dest/folder.name
 for item in (folder/'logs').rglob('*'):
  if item.is_file():assert h(item)==h(log/item.relative_to(folder/'logs')),item
 ex=load(log/'exit.json');assert ex['before']==ex['after'] and ex['reason']=='close'
 assert h(folder/'inicio.json')==h(c/'suporte/seed.json') or load(folder/'inicio.json')==m
 routefile=log/'route-result.json'
 why=load(routefile)['reason'] if routefile.exists() else 'menu'
 row=next((x for x in v if x['session']==folder.name),None)
 meta=load(log/'config.json')
 assert meta['seed']==v[0]['seed']
 elapsed=(dt.datetime.fromisoformat(ex['end'])-dt.datetime.fromisoformat(ex['start'])).total_seconds()
 lines=read(log/'play.err')
 phase=[x for x in lines if 'the title gets its input' in x]
 warm=[x for x in lines if 'S3 create' in x and 'ahead=true' in x]
 hz=load(log/'gpu-fim.json')
 runs.append(dict(session=folder.name,seq=row['seq'] if row else '-',reason=why,exit=ex['exit'],end_reason=ex['reason'],sec=elapsed,partial=hz['partial'],boot=max([round(dt.datetime.fromisoformat(x.split()[0]).timestamp()-dt.datetime.fromisoformat(ex['start']).timestamp(),2)for x in phase]or [0]),cached_gt1=sum(int(re.search(r'cached_us=(\d+)',x)[1])>1000000 for x in warm)))
 if not row:continue
 arm=row['arm']
 points=load(routefile)['points'];ev=read(log/'events.log')
 get=lambda k:next(dt.datetime.fromisoformat(x.split()[0]).timestamp()*1e6 for x in ev if x.endswith('capture %04d'%points[k][1]))
 a,b=get(0),get(-1)
 ts=[]
 for start,raw in rows(lines):
  for delta in raw:
   if a<=start and start+delta<=b:ts.append(delta)
   start+=delta
 assert len(ts)==int(row['frames']) and abs(sum(ts)-(b-a))<200000
 alltimes[arm].extend(ts)
 print(row['seq'],arm,round(elapsed/60,2),row['min_margin'],row['points'],row['p95'],row['p99'],row['late_pct'][:5],row['incl_gt100'],row['worst_incl'],row['notSent'])
with open('tentativas.csv','w',encoding='utf-8-sig',newline='')as f:
 w=csv.DictWriter(f,fieldnames=list(runs[0]));w.writeheader();w.writerows(runs)
print(len(runs),Counter(x['reason']for x in runs),sum(int(x['incl_gt100'])for x in v))
for k,x in alltimes.items():
 z=score(x);print(k,*[round(z[j],3) for j in ['frames','fps','late_pct','p95','p99','gt100','max_ms','seconds']])
print('cold',[(x['seq'],x['boot'],x['cached_gt1'])for x in runs])
print('disk')
for path in ['A','B','seed','sessoes','suporte']:
 print(path,sum(y.stat().st_size for y in (c/path).rglob('*') if y.is_file()))
print(sum(f.stat().st_size for f in dest.glob('*/cache-dstorage/*')))


