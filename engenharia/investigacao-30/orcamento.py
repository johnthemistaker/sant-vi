import csv
from pathlib import Path
root=Path(__file__).resolve().parent
r=list(csv.DictReader(open(root.parent/"01-cpu/evidence/population.csv")))
assert len(r)==138 and all(x['clean']=='True' for x in r)
with open(root/'orcamento.csv','w',newline='') as f:
 w=csv.writer(f);w.writerow(['recorte','blocos','frames','fps','ms_excesso_medio','blocos_30','acima_33ms_sem_ns','gfx_acima_33ms'])
 for name,a in [('limpos',r),('8000+', [x for x in r if float(x['draw'])>=8000]),('10000+',[x for x in r if float(x['draw'])>=10000])]+[(n,[x for x in r if x['n']==n]) for n in sorted(set(x['n'] for x in r))]:
  frames=sum(int(x['frames']) for x in a)
  fps=frames/sum(float(x['s']) for x in a)
  w.writerow([name,len(a),frames,round(fps,3),round(1000/fps-1000/30,3),sum(float(x['fps'])>=30 for x in a),sum(1000/float(x['fps'])-float(x['ns'])>1000/30 for x in a),sum(float(x['gfx'])>1000/30 for x in a)])
