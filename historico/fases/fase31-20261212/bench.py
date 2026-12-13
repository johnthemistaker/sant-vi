from replay import *
from collections import defaultdict
from statistics import median
raw=(w/'logs/checks-97d2813.log').read_text(encoding='utf-8-sig')
assert raw.count('75 passed; 0 failed')==2 and raw.count('0 failed;')==4
result={}
for name in ['COPIES','BENCH']:
 pairs=defaultdict(dict);hashes=defaultdict(set)
 for x,r,b,t,h in re.findall(r'S31_'+name+r' (\d+) (\d+) (true|false) (\d+)(?: ([a-f0-9]{64}))?',raw):
  pairs[(x,r)][b]=int(t)
  hashes[x].add(h)
 for x,hs in hashes.items():
  assert len(hs)==1
  v=[(p['false'],p['true'])for k,p in pairs.items() if k[0]==x]
  assert len(v)==(6 if name=='COPIES'else 12)
  result[name+x]={'pairs':v,'digest':list(hs)[0],'before':median(a for a,b in v),'after':median(b for a,b in v),'paired_delta_pct':round(100*median(b/a-1 for a,b in v),2),'wins':sum(b<a for a,b in v)}
  print(name,x,*list(result[name+x].values())[2:])
v=[(int(a),int(b))for a,b in re.findall(r'S31_FIT \d+ (\d+) (\d+)',raw)]
assert len(v)==64 and v[:32]==v[32:]
v=v[:32]
print('fit',v)
result['fit']=v
(w/'evidence/bench.json').write_text(json.dumps(result,indent=2))

