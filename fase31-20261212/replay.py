import sys,csv,json,zipfile,statistics,re,datetime,hashlib
from pathlib import Path
w=Path(__file__).parent
s=w.parent/'fase3-20261212'
a=w.parent/'analises/20261212-141039-090117-gpu-opt-02'
sys.path.insert(0,str(w.parent/'auditoria-upstreams-20261212-0022Z/deps'))
from blake3 import blake3
def rows(p):
 h,b=p.read_bytes().split(b'\n',1)
 assert h.split()[-1].decode()==blake3(b).hexdigest()
 return [x.split() for x in b.decode().splitlines()]
P={(k,int(q)) for k,q in rows(a/'resident.s3')}
cost={(k,int(q)):(max(int(x),int(y),int(z))*(4+min(4,int(n))),int(x),int(y),int(z))for k,q,x,y,z,n in rows(next(a.glob('s3-cost-*.txt')))}
order=sorted([k for k,v in cost.items()if v[0]>=200000],key=lambda k:(-cost[k][0],k))
slow={(v['base'],int(v['quad']=='true')):int(v['us']) for v in csv.DictReader(open(a/'pso-lentos.csv',encoding='utf-8-sig'))}
def closure(p):return p|{(k,0)for k,q in p}
def pick(o,p,budget):
 selected=p.copy();room=budget
 for k in o:
  charge=len(closure({k})-closure(selected))
  if charge<=room:selected.add(k);room-=charge
 return selected,room
if __name__=='__main__':
 for n in [96,len(order)]:
  sel,r=pick(order[:n],P,96)
  print(n,len(cost),len(P),len(closure(P)),len(set(order[:n])&P),len(sel),r,len(sel&slow.keys()),len({k for k in sel&slow.keys() if slow[k]>500000}),sum(slow[k]for k in sel&slow.keys()))
 print([(order.index(k)+1 if k in order else '-',t)for k,t in slow.items()])
 print('clock',json.load(open(a/'logs/gpu-fim.json')))
 with zipfile.ZipFile(s/'arquivo-bancada/s3-replay08.zip')as z:
  for n in ['drawn-pipelines.txt','quad-pipelines.txt']:
   (w/n).write_bytes(z.read('cache/pipelines/'+n))
