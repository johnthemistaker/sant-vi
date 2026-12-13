from pathlib import Path
import csv,sys,statistics as st,json,contextlib,io
a=Path(__file__).resolve().parent
s=a.parent/'02-pso'
sys.path.insert(0,str(s/'scripts'))
r=list(csv.DictReader(open(s/'evidence/catalog-abba.csv')))
for metric in ('select_sum_ms','wall_ms'):
 x=[float(z[metric]) for z in r if z['arm'].startswith('A_')]
 y=[float(z[metric]) for z in r if z['arm'].startswith('B_')]
 print(metric,st.median(x),st.median(y),sum(i>j for i,j in zip(x,y)),len(x))
import eval_preworld_chain as e
e.OUT_DIR=a/'evidence'
old=e.simulate_workers
def corrected(durations_ms,workers=6,time_budget_ms=None):
 free=[0.]*workers;done=[];late=[]
 for i,d in enumerate(durations_ms):
  j=free.index(min(free))
  if time_budget_ms!=None and free[j]>=time_budget_ms:break
  free[j]+=d
  if time_budget_ms==None or free[j]<=time_budget_ms:done.append(i)
  else:late.append(i)
 if late:print('overrun',len(done),len(late),round(max(free)-time_budget_ms,2))
 return max(free),len(done),done,sum(free)
e.simulate_workers=corrected
p=(s/'scripts/eval_preworld_chain.py').read_text()
b=p[p.index('    scenarios = ['):p.index('    out = {}')]
p=p.replace(b,'    scenarios = [scenarios[4]]\n\n').replace('    scenarios = [scenarios[4]]',b+'    scenarios = [scenarios[4]]')
scope={'__name__':'rerun'}
exec(p,scope)
scope.update(OUT_DIR=e.OUT_DIR,simulate_workers=corrected)
scope['main']()
