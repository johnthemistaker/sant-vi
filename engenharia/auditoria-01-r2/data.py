import os,sys,csv,statistics as st,collections,json
from pathlib import Path
A=Path(__file__).resolve().parent
os.chdir(A.parent/'01-cpu-r2')
sys.path.insert(0,os.getcwd())
def read(name):return list(csv.DictReader(open('evidence/'+name+'.csv')))
for s,n in [('s3-rua',2118),('s3-diag',2168)]:
 p=read(s+'-pre');c=read(s+'-competition')
 assert len(p)==len(c)
 for k in ['named','zero']:
  q=sorted((float(r['left']),float(r['right']),r['call']) for r in p if r['class']==k)
  v=sorted((float(r['start']),float(r['end']),r['call']) for r in c if r['group']==k)
  assert q==v and all(b<=x for (_,b,_),(x,_,_) in zip(q,q[1:]))
  assert all(abs(float(r['noSame'])+float(r['same'])-float(r['pre']))<.001 for r in c)
  print(s,k,len(q),{key:round(sum(float(r[key]) for r in c if r['group']==k)/n/1000,6) for key in ['pre','noSame','laterNoSame','sixLater']})
for f in ['cross','stride']:
 groups=collections.defaultdict(list);cols=['session','stride','unique','variant']+(['workers','ratio'] if f=='cross' else ['record_step'])
 def key(r):return tuple(r[t] for t in cols)
 for r in read(f):groups[key(r)].append(r)
 sums={key(r):r for r in read('pairs' if f=='cross' else 'stride-summary')}
 assert groups.keys()==sums.keys()
 for k,v in groups.items():
  d=[float(r['a_us'])-float(r['b_us']) for r in v]
  assert len(set(r['pair'] for r in v))==len(v) and len(set(r['order'] for r in v))==2
  assert abs(st.median(d)-float(sums[k]['delta50']))<.001 and sum(i>0 for i in d)==int(sums[k]['wins'])
  if f=='stride' and k[:4]==('s3-rua','64','3072','both'):print(k,st.median(d),sum(i>0 for i in d))
 print(f,len(groups),sum(map(len,groups.values())))
exec(Path('blocking.py').read_text().split("print(out['outliers']")[0])
print(len(out['outliers']),out['sensitivity'])
