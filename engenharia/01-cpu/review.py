"""Independent arithmetic checks of the paired CSV and of historical inputs."""
from pathlib import Path
from statistics import median
import csv,json,math,collections
E=Path('evidence')
raw={}
for name in ('raw-0','raw-1','slots','alternate'):
 g=collections.defaultdict(list)
 for r in csv.DictReader((E/(name+'.csv')).open()):
  key=tuple([name]+[r[k] for k in ('session','stage','workers','shape','ratio','test')])
  g[key].append((float(r['a_us']),float(r['b_us']),int(r['order']),int(r['pair'])))
 raw.update(g)
for k,v in raw.items():
 assert len(v)==len(set(p[3] for p in v))==24
 assert sum(t[2] for t in v)==12 and all(i[2]!=j[2] for i,j in zip(v,v[1:]))
summary=list(csv.DictReader((E/'pairs.csv').open()))
assert len(summary)==len(raw)
for row in summary:
 k=tuple(row[f] for f in ('run','session','stage','workers','shape','ratio','test'))
 r=raw[k]
 delta=sorted(a-b for a,b,_,_ in r)
 assert abs((delta[11]+delta[12])/2-float(row['delta']))<=.000501
 assert int(row['wins'])==sum(d>0 for d in delta)
 assert abs(sorted(a for a,b,*_ in r)[22]-float(row['p95a']))<.000501
 assert abs(max(b for a,b,*_ in r)-float(row['p99b']))<.000501
for id in ('s3-diag','s3-rua'):
 rows=(E/(id+'.txt')).read_text().splitlines()
 want=[0,0,0];got=[0,0,0]
 for line in rows:
  if line[0]=='#':
   a=line.split()
   want=[v+int(float(c)) for v,c in zip(want,a[-3:])]
  else:
   a=list(map(int,line.split()));got[0]+=a[2];got[1]+=a[3]
 got[2]=sum(int(r['calls']) for r in csv.DictReader((E/(id+'-sample.csv')).open()))
 assert want==got
 original=json.loads(Path('../../fase3-20261212/evidence',id+'-linked.json').read_text())
 rec=json.loads((E/(id+'-join.json')).read_text())
 for side in ('min','max'):
  assert abs(rec['ms_per_frame'][side]['sameBatch']-original['steady'][side]['same_call_thin_ms'])<.0001
  assert abs(rec['ms_per_frame'][side]['gap']-original['steady'][side]['ms'])<.0001
 print(id,got)
checks=json.loads((E/'verified.json').read_text())
assert len(checks['shaders'])==177
assert not any(v==0 for v in checks['tests'].values())
print(len(raw),'scenario groups',len(raw)*24,'pairs','CPU log passes',sum(checks['tests'].values()))

