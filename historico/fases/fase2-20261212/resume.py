from pathlib import Path
from collections import defaultdict
import json,statistics as st,math
root=Path(__file__).resolve().parent
def group(rows,keys,fields):
 groups=defaultdict(list)
 for row in rows:groups['/'.join(str(row[k]) for k in keys)].append(row)
 def distribution(v):
  m=st.median(v)
  return [m,st.median(abs(x-m) for x in v),min(v),max(v),sorted(v)[math.ceil(.95*len(v))-1]]
 return {k:dict(n=len(g),**{f:distribution([float(r[f]) for r in g]) for f in fields}) for k,g in sorted(groups.items())}
def lines(name,prefix):
 f,=(root/'logs').glob(name+'-*.log')
 s=f.read_text(encoding='utf-8-sig')
 assert 'código 0 em' in s
 s=s.replace(' ... '+prefix+' ','\n'+prefix+' ')
 return [dict(item.split('=',1) for item in l.split()[1:]) for l in s.splitlines() if l.startswith(prefix+' ')]
def results():
 g=lines('move2','GEOM')
 assert len(g)==24
 for v in g:
  assert v['va_same']=='true' and int(v['verified'])==80<<20
  v['saving']=(int(v['local_before'])-int(v['local_after']))/2**20
  v['on']=int(v['moved']!='0')
 t=lines('move2','TWIN')
 assert len(t)==12 and all(r['verified']=='16' for r in t)
 h=json.loads((root/'evidence/heap1/rows.json').read_text())
 ps=[json.loads(l) for l in (root/'evidence/p0b-matrix1/pairs.jsonl').read_text().splitlines()]
 assert len(ps)==18 and all(p['A']['hash']==p['B']['hash'] for p in ps)
 pso=[dict(mode=p['mode'],arm=a,**p[a]) for p in ps for a in 'AB']
 return dict(geometry=group(g,['chunk','on'],['us','saving','local_after','shared_after']),stencil=group(t,['buffers'],['delta','shared','after_drop']),
  heaps=group(h,['case','arm','phase'],['us','capacity','used','spare','largest','local','shared']),
  psos=group(pso,['mode','arm'],['wait_us','submit_us','before','calls','max','p95','wall_ms','local3','shared3']))
if __name__=='__main__':
 d=results()
 (root/'evidence/baseline-results.json').write_text(json.dumps(d,indent=2))
 for key in ('geometry','psos'):
  for name,row in d[key].items():print(name,{f:v[:2] for f,v in row.items() if f in ('us','saving','submit_us','max','cpu_ms')})


