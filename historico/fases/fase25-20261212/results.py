"""Summarize only the release commit's captured A/B test rows."""
from metrics import *
import csv,contextlib,io
from pack25 import rev
def read(name):return json.loads((e/name).read_text('utf8'))
def numeric(v):
 return {k:round(v[k],4) for k in v if isinstance(v[k],float)}
def medians(r,cols):
 return {k:median(x[k] for x in r) for k in cols.split()}
def checks(logname='rc25',include_pso=True):
 lines=log(logname)
 assert rev in lines and not any('test result: FAILED' in l for l in lines)
 geom=[];guests=[];clock=[];tx=[];returned=[]
 for l in lines:
  if l.startswith(('FENCE_CASE','MAIN_GEOMETRY')):heaps='split' if l.startswith('FENCE_CASE') else 'off'
  if l.startswith('PLACEMENT '):
   r=fields(l)
   assert r['verified']==64<<20 and r['va_same']=='true' and r['size']==4<<20
   geom.append(dict(**r,heaps=heaps))
  if 'EVENT rate=' in l:
   r=fields(l);assert r['ticks']==5 and r['period']==max(r['ask'],round(1e6/r['rate']))
   clock.append(r)
  if l.startswith('PROFILE_GUEST '):pair,mode=map(int,l.split()[1:])
  if 'GUEST n=' in l:
   r=fields(l);assert r['writes']==98*r['n']
   guests.append(dict(**r,pair=pair,mode=mode))
  if l.startswith('TEX '):
   r=fields(l);fmt=r['fmt'];tx.append(r)
  if l.startswith('TEX_RETURN '):returned.append(fields(l)|dict(fmt=fmt))
 assert len(geom)==24 and len(guests)==288 and len(clock)==15 and len(tx)==18 and len(returned)==64,tuple(map(len,[geom,guests,clock,tx,returned]))
 assert sum('CATALOG_COUNT 88 ' in l or 'CATALOG_COUNT 89 ' in l for l in lines)==2
 dump('rc25-raw.json',dict(geometry=geom,guest=guests,clock=clock,tex=tx,tex_return=returned))
 data=dict(commit=rev,active=next(l for l in lines if 'test result: ok. 319 passed' in l),
  ignored_checks=sum(int(m[1]) for l in lines if (m:=re.match(r'test result: ok. ([0-9]+) passed',l)) and int(m[1])<100),
  geometry=group(geom,['heaps','mode'],'initial expired final held choose_us map_us copy_us'.split(),True),
  guest=group(guests,['mode','n'],'returned_us total_us'.split(),True),
  steady=group([x for x in guests if x['rep']!=0],['mode','n'],'returned_us total_us'.split(),True),
  clock=clock,
  textures=group(tx,['arm','fmt'],'local0 local1 reserved0 reserved1 placement_us copy_readback_us'.split(),True),
  churn=group(returned,['arm','fmt'],'local total_us reserved_peak reserved_tail'.split(),True))
 cpu(logname)
 data['cpu']=read(logname+'-cpu.json')
 data['timeline']={str(i):medians([x for x in read('clock25.json') if x['mode']==i],'wall_us lost rows worker_median_us worker_p99_us') for i in range(2)}
 if include_pso:
  for label in ('bindrc25','fullrc25'):
   pso(label)
   data[label]=read(label+'-result.json')
  extra={}
  for label,prefix,n in [('laterc25','late',3),('laterc25','stairs',2),('turnrc25','expire',3)]:
   row=[]
   for i in range(n):
    a,b=[fields(next(l for l in (e/label/(prefix+str(i)+arm+'.log')).read_text().splitlines() if l.startswith('RESULT '))) for arm in 'AB']
    assert a['hash']==b['hash']
    row.append([a,b])
   extra[prefix]=[medians([v[i] for v in row],'wait_us submit_us before made loaded calls') for i in [0,1]]
  data['pressure']=extra
  assert lines[-1].startswith('[fila-cmd] código 0') or any(l.startswith('[fila-cmd] código 0') for l in lines[-3:])
  assert sum('HINT_ROTATION_OK' in l for l in lines)==3 and sum('STEPS_OK' in l for l in lines)==2
  dump('results.json',data)
  with (e/'pares.csv').open('w',encoding='utf-8-sig',newline='') as out:
   w=csv.writer(out)
   w.writerow(['grupo','caso','métrica','unidade','mediana A','mediana B','pares','menor em B'])
   for k,x in data['cpu'].items():
    w.writerow(['CPU',k.rsplit('/',1)[0],k.rsplit('/',1)[1].replace('_ns',''),'us',*x['median_us'],12,x['wins']])
   for case in ('bindrc25','fullrc25'):
    for k,row in data[case].items():
     for metric in ['wait_us','p99','submit_us','work_us','fence_us']:
      a,b,wins=row[metric];w.writerow([case,k,metric,'us',a,b,6,wins])
 return data
if __name__=='__main__':
 x=checks(include_pso='--early' not in sys.argv)
 for k in ['geometry','guest','steady','churn','pressure','timeline','ignored_checks']:
  if k in x:print(k,x[k])

