from pathlib import Path
import csv,datetime as dt,math,statistics as st,re,json
v=Path(__file__).parent
folder=Path('C:/Users/joaop/Projetos/Lancador/sessoes/sant-vi-next')
rows=[]; totals=[]
for d in sorted(folder.glob('20261214-*')):
 log=(d/'play.log').read_text('utf8',errors='replace')
 if not re.search(r'console +Xbox Series S',log):continue
 code=json.loads((d/'sessao-resultado.json').read_text(encoding='utf-8-sig'))['codigo_de_saida']
 raw=re.sub(r'\x1b\[[\d;]*m','',(d/'play.log.err').read_text(encoding='utf8',errors='replace'))
 res=re.search(r'DLSS: feature made render=(\S+) output=(\S+)',raw)
 a=[];disp=[]
 for no,line in enumerate(raw.splitlines(),1):
  if 'pictures shown;' in line and (xf:=re.search(r'(\d+) without inputs, (\d+) paused',line)):disp.append(int(xf[2]))
  if '::hostmem:' not in line or 'of a budget' not in line:continue
  def n(regex,df=0):
   m=re.search(regex,line)
   return int(m[1]) if m else df
  use=n("card's own memory in use (\\d+)")
  budget=n("own memory in use \\d+ of a budget of (\\d+)")
  assert use and budget
  allFree=n("free in the layer's heaps there (\\d+)")
  tex=n("of it in the streamed textures' heaps (\\d+)")
  other=n(r'in no pool .*?\): (\d+)')
  row=dict(run=d.name,line=no,local=dt.datetime.fromisoformat(line.split()[0]).astimezone().strftime('%H:%M:%S'),use=use,budget=budget,over=use-budget,free=allFree,texFree=tex,otherFree=allFree-tex,geometry=n(r'geometry pieces (\d+)'),stream=n(r'streamed textures (\d+)'),kept=n(r'kept mip textures (\d+)'),objects=n(r'texture objects (\d+)'),copies=n(r'title memory copies (\d+)'),rt=n(r'ray tracing (\d+)'),noPool=other,compacted=n(r'compacted since the start: (\d+)'))
  rows.append(row);a.append(row)
 over=[r for r in a if r['over']>0]
 peak=max(a,key=lambda x:x['over'])
 def med(key):return round(st.median(x[key] for x in over)) if over else None
 stats=dict(run=d.name,render=res[1],output=res[2],exit=code,samples=len(a),over=len(over),worst=peak['over'],peak=peak,overAfterAllFree=sum(x['over']>x['free'] for x in over),medianOver=med('over'),medianTexFree=med('texFree'),medianFree=med('free'),medianGeom=med('geometry'),medianKept=med('kept'),medianNoPool=med('noPool'),paused=sum(disp))
 totals.append(stats)
 print(d.name[9:15],res[1],res[2],code, len(a),len(over),peak['over'],stats['overAfterAllFree'],[med(k) for k in ('over','texFree','free','geometry','kept','noPool')],sum(disp))
with (v/'dxgi.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
(v/'sessions.json').write_text(json.dumps(totals,indent=2))
for scenario in ('warp','wide'):
 def data(b):
  return [tuple(map(int,x.split()[1:])) for x in (v/f'{scenario}-{b}.log').read_text(encoding='utf-8-sig').splitlines() if x.startswith("sample ")]
 a,b=data(64),data(32)
 assert len(a)==len(b)==120 and all((x[0],x[2])==(y[0],y[2]) for x,y in zip(a,b))
 print(scenario,'mean held, peak, p95 slack, median live MiB')
 for series in (a,b):
  print([round(x/2**20,2) for x in (st.mean(r[1] for r in series),max(r[1] for r in series),sorted(r[1]-r[2] for r in series)[113],st.median(r[2] for r in series))])
