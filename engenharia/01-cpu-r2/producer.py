"""Read archived event data only. All times below are host microseconds unless marked."""
import re,csv,json,statistics as st,bisect,collections,math,sys
from pathlib import Path
from datetime import datetime
D=Path('../../fase3-20261212/evidence')
def lines(p):return re.sub(r'\x1b\[[0-9;]*m','',p.read_text('utf8',errors='replace')).splitlines()
def ts(l):return round(datetime.fromisoformat(l.split()[0]).timestamp()*1e6)
def stats(x):
 x=sorted(x)
 if not x:return {}
 return dict(n=len(x),mean=st.mean(x),median=st.median(x),p95=x[math.ceil(.95*len(x))-1],p99=x[math.ceil(.99*len(x))-1],max=x[-1])
def merge(r):
 out=[]
 for a,b in sorted(r):
  if a>=b:continue
  if out and a<=out[-1][1]:out[-1]=(out[-1][0],max(b,out[-1][1]))
  else:out.append((a,b))
 return out
def trace(id):
 path=Path('../01-cpu/temp',id)
 base=json.loads((D/(id+'-linked.json')).read_text())
 marks=lines(path/'events.log')
 offset=round(st.median(base['anchors']))
 lo,hi=[next(ts(l) for l in marks if l.endswith(f'capture {i:04}'))-offset for i in base['cut']]
 frames=[];wait=[]
 for l in lines(path/'play.err'):
  if m:=re.search(r'intervals raw end_unix_us=(\d+) samples_us=(\[.*?\])',l):
   data=json.loads(m[2]);a=int(m[1])-offset-sum(data)
   for dt in data:
    if lo<=a and a+dt<=hi and dt<=100000:frames.append((a,a+dt))
    a+=dt
  if m:=re.search(r'S3 wait key=.*?wait_us=(\d+)',l):
   b=ts(l)-offset;wait.append((b-int(m[1]),b))
 frames=[(a,b) for a,b in frames if not any(c<b and d>a for c,d in wait)]
 assert len(frames)==base['steady_count']
 ends=[b for a,b in frames]
 def frame(t):
  i=bisect.bisect_right(ends,t)
  return i if i<len(ends) and frames[i][0]<=t else -1
 return frames
# Explicit frame extraction above follows the original trace.py. No archived code is invoked.
prior=Path('../01-cpu')
def paced(f):
 # Optional very low duty cycle while the local one-job compiler runs.
 import time
 if '--paced' not in sys.argv:
  yield from f
  return
 for batch in iter(lambda:f.readlines(1<<20),[]):
  cpu=time.process_time()
  yield from batch
  time.sleep(max(.045,(time.process_time()-cpu)*9))
def audit(session):
 fs=trace(session); ends=[b for a,b in fs]
 calls={int(r['call']):{k:int(v) for k,v in r.items()} for r in csv.DictReader(open(prior/'evidence'/f'{session}-calls.csv'))}
 gaps=[r for r in csv.DictReader(open(prior/'evidence'/f'{session}-gaps.csv')) if int(r['call']) in calls]
 wanted={int(r['call']) for r in gaps}
 batches=collections.defaultdict(list); chunks={}; close={}; rt=collections.defaultdict(list); ex={}
 lo=fs[0][0]-200000;hi=fs[-1][1]+200000
 kinds=set(b'execute thin_back thin_chunk close rt_record'.split())
 with open(prior/'temp'/session/'timeline.tsv','rb',buffering=4<<20) as f:
  next(f)
  for rownum,row in enumerate(paced(f),1):
   if row[:row.find(b'\t')] not in kinds:continue
   t=row.split(b'\t');k=t[0];a=int(t[4]);b=int(t[5])
   if b<lo or a>hi:continue
   assert int(t[13])==0
   c=int(t[2]);tid=int(t[6]);v=int(t[7])
   if k==b'execute':
    if c in wanted:
     assert c not in ex
     ex[c]=(a,b,tid,int(t[8]))
   elif k==b'rt_record':rt[v].append((a,b))
   elif k==b'close':close[tid]=(a,b,v)
   elif k==b'thin_chunk':
    hist=chunks.setdefault(v,[])
    if hist and hist[-1][3]:hist.clear()
    z=int(t[10]);x,y,l=close.get(tid,(-1,-1,0))
    hist.append((a,b,tid,z,l if z and a<=x<=y<=b else 0))
   elif k==b'thin_back':
    hist=chunks.pop(v,[])
    if c in wanted and hist and hist[-1][3] and hist[-1][1]<=a:
     batches[c].append((int(t[8]),hist))
 assert rownum==json.loads((prior/'evidence'/f'{session}-join.json').read_text())['rows']
 results={}; rows=[];exc=collections.Counter()
 for group in ('named','zero','all'):
  spans=collections.defaultdict(list); samples=collections.Counter();seen=set()
  for r in gaps:
   c=int(r['call']);l=int(r['list']);label='named' if l else 'zero'
   if group not in (label,'all'):continue
   call=calls[c]; n=call['lists'];batch=batches[c]
   if c not in ex or sorted(i for i,h in batch)!=list(range(n)) or not n:
    exc[group+' incomplete']+=1;continue
   enter,exit,tid,count=ex[c];thin=call['begin']
   if not (enter<=thin<=call['end']<=exit and count==n):
    exc[group+' execute']+=1;continue
   last=max(h[-1][1] for i,h in batch)
   assert last==int(r['last_close_us'])
   ids={h[-1][4] for i,h in batch if h[-1][4]}
   latest=max(h[-1][0] for i,h in batch)
   x=int(r['end'])-float(r['gap_us']);y=int(r['start'])
   if x>=y:continue
   if l and l not in ids:exc[group+' list not in final close']+=1
   events=sorted((v,d) for i,h in batch for a,b,t,_,_ in h for v,d in [(a,1),(b,-1)] if a<b and b>x and a<enter)
   for idx in range(bisect.bisect_right(ends,x),len(fs)):
    left,right=fs[idx]
    if left>=y:break
    a=max(x,left);b=min(y,right)
    if b<=a:continue
    spans['gap'].append((a,b))
    if a<min(thin,b):spans['preThin'].append((a,min(thin,b)))
    if max(a,enter)<min(thin,b):spans['entry'].append((max(a,enter),min(thin,b)))
    b=min(b,enter)
    if b<=a:continue
    seen.add(c);samples[c]+=b-a
    def put(k,u,v):
     if v>a and u<b:spans[k].append((max(u,a),min(v,b)))
    put('pre',a,b)
    put('allFinalStarted',latest,b);put('allTranslationEnded',last,b)
    if l in ids:put('listConfirmed',a,b)
    if len(ids)==n:put('everyCloseMapped',a,b)
    for lid in ids:
     for u,v in rt.get(lid,()):
      put('rtBatch',u,v)
      if lid==l:put('rtList',u,v)
    for i,h in batch:
     for u,v,t,_,_ in h:
      if t==tid:put('submitterTranslating',u,v)
      if h[-1][1]==last:put('lastWorkerList',u,v)
    p=a;active=0
    for v,delta in events+[(b,0)]:
     if p<min(b,v):
      put('busy'+str(min(active,6)),p,v)
      if active:put('sameTranslation',p,v)
      if active==0 and p<latest:put('unexplainedBeforeFinal',p,min(v,latest))
     if v>=b:break
     p=max(p,v);active+=delta
    if group!='all':rows.append([label,c,r['submission'],l,idx,a,b,enter,thin,latest,last,n,len(ids),int(l in ids)])
  times={k:round(sum(b-a for a,b in merge(r))/1000/len(fs),6) for k,r in spans.items()}
  results[group]=dict(ms_frame=times,calls=len(seen),pre_per_call_us=stats(samples.values()))
  assert abs(sum(times.get('busy'+str(i),0) for i in range(7))-times['pre'])<0.01
  print(session,group,times,flush=True)
 with open(f'evidence/{session}-pre.csv','w',newline='') as f:
  w=csv.writer(f);w.writerow('class call submission list frame left right execute thin last_final_start last_final_end lists mapped list_match'.split());w.writerows(rows)
 return dict(frames=len(fs),rows=rownum,exceptions=exc,groups=results)
if __name__=='__main__':
 for session in ('s3-diag','s3-rua'):
  j=audit(session);Path('evidence/'+session+'-producer.json').write_text(json.dumps(j,indent=2))
