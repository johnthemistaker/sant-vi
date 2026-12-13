from pathlib import Path
from collections import Counter,defaultdict
from statistics import median
import sys,json,re,bisect
lab=Path(__file__).parent
s=Path('C:/Sant-VI-dev/fase25-20261212')
sys.path.insert(0,str(lab.parent/'fase25-20261212'))
from training import ts,identity,digest
from stability import merge,overlap
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
out={}
new=[]
for ix,k in enumerate(sorted((s/'sessoes').glob('20261212-02*')),1):
 d=k/'logs'; r=read(lab/'evidence/sessoes'/(k.name+'.json'));cfg=read(d/'config.json')
 cat={(w[2],int(w[3])) for w in (a.split() for a in Path(cfg['environment']['LARP_PSO_CATALOG']).read_text().splitlines()[1:])}
 inv=[read(k/n) for n in ['inicio.json','fim.json']]
 delta=set(inv[1])-set(inv[0]); added={p.replace('cache/pipelines/blobs/','').replace('/','') for p in delta if '/blobs/' in p};new.append(added)
 q=out[ix]=dict(profile=cfg['profile'],totals=r['summary'],vram=r['peak_mib'],over=r['over_budget'],samples=r['sample_count'],boot=r['boot_to_dlss_s'],blobs=len(added),shaders=sum(p.startswith('cache/shaders/') for p in delta),catalog=len(cat))
 lines=re.sub(r'\x1b\[[0-9;]*m','',(d/'play.err').read_text(encoding='utf8',errors='replace')).splitlines()
 waits=[];frames=[];mark=[];created=[];discard={};mapping={};tcost=[];memory=[]
 starts={x['start_us'] for x in r['blocks']}
 for j,l in enumerate(lines,1):
  if m:=re.search(r'intervals raw end_unix_us=(\d+) samples_us=(\[.*?\])',l):
   times=json.loads(m[2]);start=int(m[1])-sum(times)
   if start in starts:
    for dt in times:frames.append((start,start+dt));start+=dt
  if ix!=4 and (m:=re.search(r'stall on draw/dispatch ms=(\d+) kind="(.*?)".*?frame=(\d+)',l)):
   t=ts(l);waits.append((t-int(m[1])*1000,t,m[2],int(m[3]),j))
  if ' F2 ' in l:
   f=dict(re.findall(r'(\w+)=([^\s]*)',l.replace('detail=','')))
   if 'time_us' in f:mark.append(ts(l)-int(f['time_us']))
   kind=f['kind'].strip('"')
   if kind=='discard':discard[f['key']]=f['reason']
   if kind=='wait':
    t=ts(l);waits.append((t-int(f['wait_us']),t,f['key'],int(f['frame']),j))
   if kind=='pso' and f['outcome'] in ['retained','published','handoff','retention_limit']:
    f.update(line=j,catalog=(f['base'],int(f['variant']=='quad')) in cat,discarded=discard.get(f['key']),end=ts(l))
    created.append(f)
    if f['blob'] in added: mapping.setdefault(f['blob'],f['outcome'])
  if m:=re.search(r"card's own memory in use (\d+) of a budget of (\d+).*?shared with the card in use (\d+)",l):memory.append([ts(l),*map(int,m.groups())])
 assert len(frames)==r['summary']['intervals']
 merged=merge([(x,y)for x,y,*_ in waits])
 spans=[overlap(merged,x,y) for x,y in frames]
 q.update(waits_s=sum(spans)/1e6,unexplained=sum(y-x>100000 and not w for (x,y),w in zip(frames,spans)),over25=sum(y-x>25000 for x,y in frames),duration=sum(y-x for x,y in frames)/1e6)
 if (d/'costs.s25').exists():
  h,body=(d/'costs.s25').read_bytes().split(b'\n',1);assert h.decode().split()[2]==digest(body)
  for line in body.decode().splitlines():
   key,*v=line.split()
   row=dict(zip(('quad','frame','attempts','cached','cold','dxil','blocked','hit'),map(int,v)))
   row.update(key=key,catalog=(key,row['quad']) in cat)
   tcost.append(row)
  q['costs']=dict(n=len(tcost),new_cold=sum(u['cold']>0 for u in tcost),cold_in_cat=sum(u['cold']>0 and u['catalog'] for u in tcost),slow=sorted([u for u in tcost if u['blocked']>=100000],key=lambda v:-v['blocked']))
  (lab/f'evidence/costs{ix}.json').write_text(json.dumps(tcost))
 stalls=[]
 for i,((x,y),wait) in enumerate(zip(frames,spans)):
  if y-x<=100000:continue
  active=[(max(0,min(y,b)-max(x,a)),key,frame,j) for a,b,key,frame,j in waits if x<b and y>a]
  stalls.append(dict(i=i,begin=x,end=y,ms=(y-x)/1000,wait=wait/1000,top=sorted(active,reverse=True)[:3],mem=min(memory,key=lambda v:abs(v[0]-y))))
 q['stalls']=stalls
 if ix==4:
  slow=[u for u in created if frames[0][0]<u['end']<=frames[-1][1] and int(u['elapsed_us'])>=100000]
  q['slow']=slow;q['map']=Counter(mapping.values());q['unmapped']=len(added-set(mapping));q['clock']=median(mark);q['count']=len(merged)
  (lab/'evidence/publications.json').write_text(json.dumps(created))
 print(ix,{k:v for k,v in q.items() if k not in ['totals','stalls','costs','slow','vram']},'worst',[(a['ms'],a['wait'])for a in sorted(stalls,key=lambda z:-z['ms'])[:4]])
 if tcost:
  print('costs',len(tcost),q['costs']['new_cold'],q['costs']['cold_in_cat'],'slow by catalog/cached/quad',Counter((t['catalog'],t['cached']>0,t['quad'])for t in q['costs']['slow']))
  print(q['costs']['slow'][:2])
 if ix==4: print('publications',Counter((u['source'],u['catalog'],u['discarded'])for u in slow))
for i,v in enumerate(new): print('common',i+1,[len(v&w)for w in new])
(lab/'evidence/autopsy.json').write_text(json.dumps(out,indent=2))
if 'timeline' not in sys.argv:sys.exit()
# Match CPU spans by clock intersection, without adding nested intervals.
off=q['clock']; starts=[v['begin']-off for v in stalls];ends=[v['end']-off for v in stalls]
parts=defaultdict(list);present={};profile=Counter();tops={};hz={};zones=defaultdict(Counter);gaps=defaultdict(Counter);events=Counter()
with (d/'timeline.tsv').open('rb') as src:
 next(src)
 for l in src:
  a=l.rstrip().split(b'\t')
  name=a[0]
  events[name]+=1
  if name==b'present':present[int(a[1])]=[int(a[4])+off,int(a[5])+off]
  if name==b'frequency': hz[int(a[7])]=int(a[8])
  if name==b'gpu_zone':zones[int(a[1])][(int(a[8]),int(a[9]))]+=int(a[11])-int(a[10])
  if name==b'gap':
   fr=int(a[1]);rate=int(a[12]);gaps[fr]['notSent']+=int(a[9])*1000/rate
   if int(a[11])&1:gaps[fr]['queued_copy']+=int(a[10])*1000/rate
  if name not in [b'execute',b'present',b'submit',b'rt_record',b'heapfeed',b'copy_send'] and not name.startswith((b'thin',b'submit_',b'relay_',b'feed_')):continue
  start,end=int(a[4]),int(a[5])
  if end==start: continue
  i=bisect.bisect_right(ends,start)
  while i<len(stalls) and starts[i]<end:
   parts[(i,name.decode())].append((max(start,starts[i]),min(end,ends[i])))
   i+=1
labels=sorted(present,key=lambda k:present[k][1]);pts=[present[k][1] for k in labels]
for i,row in enumerate(stalls):
 j=bisect.bisect_left(pts,row['end'])
 k=min(labels[max(0,j-2):j+2],key=lambda k:max(present[k][0]-row['end'],row['end']-present[k][1],0))
 row.update(frame=k,misalign=max(0,present[k][0]-row['end'],row['end']-present[k][1]),spans={name:round(sum(b-a for a,b in merge(v))/1000,3)for (j,name),v in parts.items() if i==j},gpu={str(code):round(t*1000/hz[z],2)for (z,code),t in zones[k].items() if hz.get(z)},gaps=dict(gaps[k]))
 if not row['wait'] or row['ms']>500:print(k,row['ms'],row['wait'],row['misalign'],sorted(row['spans'].items(),key=lambda t:-t[1])[:8],row['gpu'],row['gaps'])
q['events']={k.decode():n for k,n in events.items()}
(lab/'evidence/timeline.json').write_text(json.dumps(q,indent=2))
