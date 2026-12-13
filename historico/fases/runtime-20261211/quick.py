from pathlib import Path
import sys, statistics as st, collections as c
m=st.median
D=c.defaultdict(list)
for arg in sys.argv[1:]:
 for p in sorted(Path("logs").glob(arg+"-*.log")):
  mode="-"
  for l in p.read_text(encoding="utf-8-sig").splitlines():
   if l.startswith(('HEAPMODE','COMBMODE')):mode=l.split('"')[1]
   if l.startswith('HEAPROW'):
    _,label,phase,i,b,t,s,l,v,h,u,d=l.split()
    D[(mode,label,phase)].append((int(b)/2**20,int(v)/2**20,float(u)))
   if l.startswith('COMBROW'):
    _,i,a,prep,table,locks,n,cpu,gpu,wall,local,shared,digest=l.split()
    D[(mode,a)].append((float(prep),float(table),float(locks),int(n)/1024,float(cpu),float(gpu),float(wall),int(local)/2**20))
   if l.startswith('RTROW'):
    _,label,i,a,t,n,b,cpu,gpu,read,wall,h=l.split()
    D[(label,a)].append((int(b)/2**20,float(cpu),float(gpu),float(read),float(read)+float(gpu),float(wall)))
for k,v in sorted(D.items()):
 if k[-1] in ['idle','drained','mapped','retired']:continue
 print(*k, len(v), ' '.join(f'{m(col):.2f}' for col in zip(*v)))

