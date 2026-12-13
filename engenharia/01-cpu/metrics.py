from trace import *
import hashlib
allrows={}
for name in ('raw-0','raw-1','slots','alternate'):
 g=collections.defaultdict(list)
 for r in csv.DictReader(open('evidence/'+name+'.csv',encoding='utf-8-sig')):
  key=':'.join(r[k] for k in 'session stage workers shape ratio test'.split())
  g[key].append((float(r['a_us']),float(r['b_us']),int(r['order']),float(r.get('a_drain',0)),float(r.get('b_drain',0))))
 assert len(g)==(96 if name=='slots' else 84 if name=='alternate' else 190),(name,len(g))
 for k,v in g.items():
  assert len(v)==24
  stages=[stats(q) for q in zip(*v)]
  diff=[x-y for x,y,*_ in v]
  med=st.median(diff)
  result={'a_us':stages[0],'b_us':stages[1],'paired_us':stats(diff),'mad_us':st.median(abs(d-med) for d in diff),'wins':sum(d>0 for d in diff),'order_medians':[st.median(x-y for x,y,o,*_ in v if o==i) for i in range(2)]}
  if name=='slots':result.update(a_drain=stages[3],b_drain=stages[4])
  allrows[name+':'+k]=result
Path('evidence/metrics.json').write_text(json.dumps(allrows,indent=1))
with open('evidence/pairs.csv','w',newline='') as out:
 w=csv.writer(out);w.writerow('run session stage workers shape ratio test median_a median_b delta mad wins p95a p95b p99a p99b worst_a worst_b ab ba'.split())
 for k,x in allrows.items():
  a=x['a_us'];b=x['b_us']
  w.writerow([*k.split(':'),*[round(r,3) for r in (a['median'],b['median'],x['paired_us']['median'],x['mad_us'],x['wins'],a['p95'],b['p95'],a['p99'],b['p99'],a['max'],b['max'],*x['order_medians'])]])
print('pairs',sum(x['paired_us']['n'] for x in allrows.values()))

writers=list(csv.DictReader(open('evidence/writers.csv')))
out={}
for delay in ('0','10','100','2000'):
 r=[x for x in writers if x['delay_us']==delay]
 assert len(r)==48
 out[delay]={}
 for p in ('true','false'):
  out[delay][p]={k:stats(int(t[k]) for t in r if t['park']==p) for k in ('last_reader_ns','cycles','waits')}
Path('evidence/writers.json').write_text(json.dumps(out,indent=2))
