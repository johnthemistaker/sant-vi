"""Summarize closed local route recordings. Preserve failed passes separately."""
from session import *
from segment import segment
from readgame import plain as lines,analyze,ts
from matrix import capture
from confirm import proof
import csv,statistics
def sample(d):
 logs=d/'logs'
 events=lines(logs/'events.log')
 cfg=read(logs/'config.json')
 e=read(logs/'exit.json')
 check(e['before']==e['after']==w.drs() and e['reason']=='close' and e['exit'] in (0,1),d)
 result=read(logs/'route-result.json')
 report=dict(run=d.name,profile=cfg['env']['LARP_FRAME_RATE'],method=cfg['driver'],vision=cfg['vision'],tape=cfg['route'],sha256=cfg['sha256'],drs=e['after'],min_free=e['free_min'],**result)
 if d.name=='s3-replay04':return report|dict(ok=False,reason='raw_tail_incomplete',partial='s3-replay04-partial.json')
 if not result['ok']:
  assert not any(l.endswith('sample_end') for l in events)
  return report
 r=capture(d.name)
 a=cfg['mode']=='test'
 expected=read(ssd/'sessoes'/('s3-confirm40' if a else 'sant-control-rua')/'inicio.json')
 pre=read(d/'inicio.json')
 assert pre==expected
 report.update(menu=r['menu'],start=r['start'],clock=r['clock'],image=hashlib.sha256(json.dumps(pre,sort_keys=True).encode()).hexdigest(),refused=r['refused'])
 info=[json.loads(l) for l in lines(logs/'route.jsonl')]
 assert info[-1]['event']=='finish' and info[-1]['ok']
 assert all(x['pid']==info[0]['pid'] for x in info)
 held=set()
 for v in info:
  if v['event']=='up':held.remove(v['key'])
  elif v['event']=='down':assert v['key'] not in held;held.add(v['key'])
 assert not held
 points=result['points']
 assert [k[0] for k in points]==['caixa','palmeiras','NW3','pilares','curva']
 start,last=points[0][1],points[-1][1]
 assert all(b[1]>a[1] for a,b in zip(points,points[1:]))
 sc=segment(d.name,start,last)
 assert sc==read(lab/'evidence'/(d.name+'-route.json'))
 assert sc['discontinuities']==0 and sc['drops']==0 and abs(sc['seconds_wall']-sc['seconds'])<1
 for key in ['frames','seconds','fps','p95','p99','worst','gt100','gt500','gt1000','wait','local_median','local_peak','margin','over','samples','drops','notsent','prep','gpu','stalls']:
  report[key]=sc.get(key)
 report['over_target']=sum(u>b*15/16 for _,u,b,*_ in sc['readings'])
 report['tex_range']=[min(p[4] for p in sc['readings']),max(p[4] for p in sc['readings'])]
 report['geo_range']=[min(p[5] for p in sc['readings']),max(p[5] for p in sc['readings'])]
 report['gates']={k:sha(logs/f'rua{i:04}.png') for k,i,j,t in points}
 report['sample_all']=dict((k,r['sample'][k]) for k in ('frames','seconds','fps','worst','gt100','gt500','gt1000'))
 if a:report['keys']=proof(d.name,False)['keys']
 return report
if __name__=='__main__':
 guard()
 rows=[]
 for d in sorted((ssd/'sessoes').glob('*-replay??')):
  if (d/'logs/route-result.json').exists() and (d/'logs/exit.json').exists():
   row=sample(d);rows.append(row)
   print(d.name,row['reason'],*[round(row[k],2)for k in ['seconds','fps','p95','p99','worst','gt100','gt500','gt1000','margin'] if k in row])
 (lab/'evidence/automacao.json').write_text(json.dumps(rows,indent=2))
 with (lab/'evidence/automacao.csv').open('w',newline='',encoding='utf-8-sig') as file:
  wri=csv.DictWriter(file,fieldnames='run profile ok reason frames seconds fps p95 p99 worst gt100 gt500 gt1000 local_median local_peak margin over samples over_target menu'.split(),extrasaction='ignore')
  wri.writeheader();wri.writerows(rows)

