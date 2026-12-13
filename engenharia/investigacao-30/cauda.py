from pathlib import Path
import re,csv,collections
w=Path(__file__).resolve().parent
a=w.parent/'auditoria-32-20261212'
def read(p):return list(csv.DictReader(open(a/p,encoding='utf-8-sig')))
b={};allgpu={}
for n in ['B','I','U','UIW','UI2']:
 z=[l for l in open(a/n/'play.err',encoding='utf8',errors='replace') if "the card's time by what ran" in l]
 gpu=read(n+'/gpu.csv')
 allgpu[n]=[]
 for x in read('blocos.csv'):
  if x['n']!=n or x['primary']!='True': continue
  m=re.search(r'ray-tracing structure builds [\d.]+ \([\d.]+, ([\d.]+)\)',z[int(x['i'])])
  av=float(m[1]) if m else 0
  gg=gpu[int(x['g0']):int(x['g1'])]
  b[n,x['i']]=(av, max(float(t['pcie_tx_mib_s']) for t in gg))
  allgpu[n]+=gg
print('blocks',len(b),sum(v[0]>100/3 for v in b.values()),'peaks',[(k,v) for k,v in b.items() if v[1]>1000])
rows=[]
for p in read('pausas.csv'):
 n=p['n']
 if n not in allgpu or float(p['pso_ms']) or float(p['ms'])<=100:continue
 start=int(p['start']);end=start+round(float(p['ms'])*1000)
 tx=max([float(t['pcie_tx_mib_s']) for t in allgpu[n] if int(t['gpm_start_us'])<end and int(t['unix_us'])>start],default=0)
 k=max('prep_ms pre_prep_ms thin_wait_ms gpu_wait_ms present_ms frame_wait_ms reflex_ms heapfeed_ms'.split(),key=lambda k:float(p[k]))
 rows.append([n,p['i'],p['local'],p['ms'],k,p[k],p['gpu_wait_ms'],tx,b[n,p['i']][0]])
with open(w/'cauda.csv','w',newline='') as f:
 out=csv.writer(f);out.writerow('perfil bloco hora pausa_ms maior_contador valor_ms gpu_wait_ms tx_sobreposto_MiBs max_AS_bloco_ms'.split());out.writerows(rows)
print(len(rows),collections.Counter(r[4] for r in rows),collections.Counter((r[7]>1000,r[8]>100/3,float(r[6])>0) for r in rows))
for r in rows:
 if r[7]>1000 or float(r[3])>180:print(r)
