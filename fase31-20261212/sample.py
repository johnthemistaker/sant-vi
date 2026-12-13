from replay import *
import math
from collections import defaultdict,Counter
from statistics import median
logs=a/'logs'
def readraw(p):return re.sub(r'\x1b\[[0-9;]*m','',p.read_text(encoding='utf8',errors='replace'))
def stamp(l):return round(datetime.datetime.fromisoformat(l.split()[0].replace('Z','+00:00')).timestamp()*1e6)
def save(k,v):
 (w/'evidence'/k).write_text(json.dumps(v,indent=2))
def union(sp):
 last=n=0
 for x,y in sorted(sp):
  n+=max(0,y-max(x,last));last=max(last,y)
 return n
text=readraw(logs/'play.err')
create={};wait=[];short=[];group=[];queue={};execs={};memory=[];clock=[];hitches=[]
for l in text.splitlines():
 try:t=stamp(l)
 except:continue
 if m:=re.search(r'intervals raw end_unix_us=(\d+) samples_us=(\[.*?\])',l):
  v=json.loads(m[2]);start=int(m[1])-sum(v)
  group.append((start,int(m[1]),v))
 if m:=re.search(r'stall on draw/dispatch ms=(\d+)',l):wait.append((t-int(m[1])*1000,t))
 if m:=re.search(r'S3 wait key=(\w+) frame=\d+ wait_us=(\d+)',l):short.append((t-int(m[2]),t,m[1]))
 if m:=re.search(r'S3 create key=(\w+) base=(\w+) quad=(true|false) compute=false ahead=false us=(\d+) cached_us=(\d+) cold_us=(\d+) rejected=(\d+) ready=true',l):
  u=int(m[4])
  if u>=100000:
   assert int(m[5])==0 and int(m[6])>0 and int(m[7])==0
   create[m[2],int(m[3]=='true')]=(u,t-u,m[1])
 if 'the card\'s time by what ran' in l:queue[t]=l
 if m:=re.search('ExecuteCommandLists ([0-9.]+)',l):execs[t]=float(m[1])
 if m:=re.search("card's own memory in use (\\d+) of a budget of (\\d+)",l):
  z=re.search(r"free in the layer's heaps there (\d+).*?heaps (\d+)",l)
  memory.append([int(m[1]),int(m[2])]+([int(z[1]),int(z[2])]if z else []))
 if 'frame interval: asked' in l:clock.append(int(re.search('clock_us=(\\d+)',l)[1]))
 if 'hitch: frame' in l:hitches.append(l)
menu=next(stamp(l) for l in text.splitlines() if 'the title gets its input' in l)
print('raw',len(group),len(queue),len(execs),len(memory),len(create),len(clock))
blocks=list(csv.DictReader(open(logs/'gpu-blocos.csv',encoding='utf-8-sig')))
gpu=list(csv.DictReader(open(logs/'gpu.csv',encoding='utf-8-sig')))
assert len(gpu)==json.loads((logs/'gpu-fim.json').read_text())['samples']
assert len(blocks)==len(group)
def near(d,t):
 k=min(d,key=lambda k:abs(k-t))
 assert abs(k-t)<1500000,(k,t)
 return d[k]
programs=(w/'programs.txt').read_text().split()
pairs=list(zip(programs[::2],programs[1::2]))
def metrics(z):
 v=[v for b in z for v in b['frames']]
 ss=sorted(v);n=len(ss)
 return dict(blocks=len(z),n=n,t=sum(v)/1e6,fps=n*1e6/sum(v),p=[ss[math.ceil(n*q)-1]/1e3 for q in [.50,.95,.99,1]],counts=[[sum(d>k*1e3 and bool(p)==flag for b in z for d,p in zip(b['frames'],b['wait']))for flag in (True,False)]for k in (100,500,1000)],queue25=sum(b['graphics_ms']>25 for b in z),med={k:median(b[k] for b in z)for k in ['not_sent_ms','behind_copy_wait_ms','execute','graphics_ms','draws_per_frame','median_gpu_pct']},pairs=[dict(observed=len(x),median=median(x)if x else None,maximum=max(x,default=None)) for i in range(3)for x in [[b['pairs'][i]for b in z if b['pairs'][i]!=None]]])
out=[];stalls=[]
for b,(x,y,v) in list(zip(blocks,group))[10:]:
 assert int(b['end_us'])==y and len(v)==int(b['frames'])
 sensors=[z for z in gpu if x<=int(z['unix_us'])<=y]
 focus=all(z['foreground']=='1' for z in sensors) and bool(sensors)
 row={k:float(b[k]) for k in ['not_sent_ms','behind_copy_wait_ms','graphics_ms','draws_per_frame','median_gpu_pct']}
 pos=x;ps=[];line=near(queue,y)
 for d in v:
  p=union((max(pos,l),min(pos+d,r)) for l,r in wait if l<pos+d and r>pos)
  q=union((max(pos,l),min(pos+d,r)) for l,r,_ in short if l<pos+d and r>pos)
  if d>100000:stalls.append([pos,d,p,q,focus])
  ps.append(p);pos+=d
 ptime=[float(m[1]) if(m:=re.search('mesh '+me+r' \+ pixel '+pi+r' ([0-9.]+) ',line))else None for me,pi in pairs]
 out.append(row|dict(start=x,end=y,frames=v,focus=focus,wait=ps,execute=near(execs,y),pairs=ptime))
focus=[b for b in out if b['focus']]
clean=[b for b in focus if max(b['frames'])<=100000 and not any(b['wait'])]
groups=dict(all=out,focus=focus,clean=clean,front=[b for b in clean if b['not_sent_ms']>=5],busy=[b for b in clean if b['not_sent_ms']<2 and len(b['frames'])*1e6/sum(b['frames'])<30])
m={k:metrics(v)for k,v in groups.items()}
hot=[v for v in gpu if group[10][0]<=int(v['unix_us'])<=group[-1][1] and v['foreground']=='1' and float(v['gpu_pct'])>=80]
sensors={k:median(float(v[k])for v in hot) for k in ('gpu_pct','power_instant_w','graphics_mhz','sm_busy_pct','sm_occupancy_pct','dram_bw_pct','fp32_pct','temperature_c')}
print([(k,x['blocks'],round(x['fps'],3),x['counts'])for k,x in m.items()]);print(len(hot),sensors);print('max',sorted(stalls,key=lambda r:-r[1])[:1],len(stalls));print('groups',m['front']['med'],m['busy']['med'])
assert {k:u for k,(u,t,_) in create.items() if group[10][0]<=t+u<=group[-1][1]}==slow
save('sample.json',dict(metrics=m,stalls=stalls,memory=memory,clock=clock,hot=len(hot),sensors=sensors,peak=max(float(v['vram_device_mib'])for v in gpu),hitches=[l for l in hitches if '357.3' in l]))
save('blocks.json',out)


