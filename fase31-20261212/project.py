from sample import *
def project(prefix,d):
 native=d
 cat={}
 for line in (w/f'evidence/{prefix}catalog.tsv').read_text().splitlines():
  k,ok,stage=line.split()
  if ok=='1':cat[k]=stage
 draws=set((native/'drawn-pipelines.txt').read_text().splitlines())
 quads=set((native/'quad-pipelines.txt').read_text().splitlines())
 fallback={(k,0)for k,t in cat.items()if k in draws or k in quads or t=='compute'}|{(k,1)for k in quads if k in cat}
 arm=defaultdict(dict)
 for line in (w/f'evidence/{prefix}selection.tsv').read_text().splitlines():
  name,k,q,rank=line.split()
  arm[name][k,int(q)]=int(rank)
 baseline=arm['control'];nextplan=arm['refill']
 before=closure(P)
 assert before<=baseline.keys()<=nextplan.keys() and all(baseline[k]==nextplan[k] for k in baseline)
 assert len(nextplan)-len(before)<=96
 stats={};ranks={}
 for name,r in arm.items():
  exact=set(r)
  selected={k for k in exact if k[0]in cat and (not k[1] or cat[k[0]]!='compute')}
  promoted=(selected-before)&fallback
  ordered=sorted(selected,key=lambda z:(r[z],z))
  stats[name]=dict(plan=len(exact),eligible=len(selected),native=len(fallback),total=len(fallback|selected),duplicates=len(selected&fallback),promoted=len(promoted),extra=len(selected-before-fallback),cost_known=sum(cost[k][1] for k in selected-before if k in cost),cold_known=sum(cost[k][2] for k in selected-before if k in cost),direct=len(exact&slow.keys()),resolved=len(selected&slow.keys()),with_native=len((selected|fallback)&slow.keys()),captured_driver_us=sum(slow[k]for k in selected&slow.keys()),over500=sum(slow[k]>500000 for k in selected&slow.keys()))
  ranks[name]={k:i for i,k in enumerate(ordered,1)}
 detail=[]
 for k in slow:
  u,t,key=create[k]
  demands=[x for x,y,ident in short if ident==key]
  latest=min(demands,default=t)
  detail.append(dict(base=k[0],quad=k[1],object=key,recorded_us=u,measured_demand_estimate_ms_from_menu=(latest-menu)/1e3 if demands else None,create_start_ms_from_menu=(t-menu)/1e3,journal_rank=order.index(k)+1,shader=cat.get(k[0]),native=k in fallback,control=ranks['control'].get(k),refill=ranks['refill'].get(k)))
 print(prefix,stats)
 save(prefix+'selector.json',dict(stats=stats,ids=detail,rows=len(cat),saved_static=len(before),eligible=len(order),static_top=len(P&set(order[:96])),added=sorted(nextplan.keys()-baseline.keys())))
 return cat
cat=project('',w)
arch=project('archived-',w/'archived/offline-plan')
def temporal():
 # Sequential split. Evaluate demand strictly before updating historical cost.
 # The early sets are censored historical misses only. Do not use the static
 # plan produced later or current journal during this evaluation.
 hist={};out=[]
 obs=json.load(open(s/'evidence/p0-temporal.json'))
 obs.append(dict(session='opt04',observations=[dict(base=k,quad=bool(q),us=u)for (k,q),u in slow.items()]))
 for b in obs:
  ranked=sorted((k for k,(u,n)in hist.items()if u*(4+min(n,4))>=200000),key=lambda k:(-hist[k][0]*(4+min(hist[k][1],4)),k))
  now={(r['base'],int(r['quad'])):r['us']for r in b['observations']}
  prior,_=pick(ranked[:96],set(),96)
  new,_=pick(ranked,set(),96)
  out.append(dict(session=b['session'],n=len(now),train=len(hist),legacy=len(closure(prior)&now.keys()),refill=len(closure(new)&now.keys())))
  hist={k:((u*7//8,max(1,n-1))if k not in now else (max(u,now[k]),n+1))for k,(u,n)in hist.items()}
  for k,u in now.items():hist.setdefault(k,(u,1))
 # Within the manual session, freeze one snapshot only at each split.
 # Demand already covered by the later startup plan must not be credited.
 tests=[]
 for i in [11,22,33]:
  split=group[10+i][0]
  past={k for k,(u,t,_)in create.items()if t+u<split}
  future={k for k,(u,t,_)in create.items()if t>=split}
  tests.append(dict(prefix=i,past=len(past),future=len(future),seen=len(closure(past)&future)))
 print('temporal',out,tests);save('temporal.json',dict(runs=out,rolling=tests))
temporal()
