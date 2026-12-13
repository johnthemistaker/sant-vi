from pathlib import Path
import json,re,math,csv,sys,hashlib,datetime as dt,statistics as st
from collections import Counter,defaultdict
root=Path(__file__).parent
lab=root.parent.parent/'fase31-20261212'
sys.path.insert(0,str(lab.parent/'auditoria-upstreams-20261212-0022Z/deps'))
from blake3 import blake3
def read(f):return json.loads(f.read_text(encoding='utf-8-sig'))
def parse(f):return re.sub(r'\x1b\[[0-9;]*m','',f.read_text(encoding='utf8',errors='replace')).splitlines()
def ts(s):return round(dt.datetime.fromisoformat(s.split()[0]).timestamp()*1e6)
def local(t):return dt.datetime.fromtimestamp(t/1e6).strftime('%H:%M:%S.%f')[:-3]
def csvread(f):return list(csv.DictReader(f.open(encoding='utf-8-sig')))
def union(ranges):
 end=n=0
 for a,b in sorted(ranges):
  n+=max(0,b-max(a,end));end=max(b,end)
 return n
def save(n,d):(root/n).write_text(json.dumps(d,indent=2,ensure_ascii=False),encoding='utf8')
def verified(f):
 h,b=f.read_bytes().split(b'\n',1)
 assert blake3(b).hexdigest()==h.split()[-1].decode()
 return [r.split() for r in b.decode().splitlines()]
plan={(r[0],int(r[1]))for r in verified(root/'resident.s3')}
catalog={k:t for k,v,t in [x.split()for x in (lab/'manual-1519/catalog-B.tsv').read_text().splitlines()] if v=='1'}
sel={(k,int(q))for g,k,q,o in [x.split()for x in (lab/'manual-1519/selection-B.tsv').read_text().splitlines()]if g=='refill'}
prior={(r[0],int(r[1]))for r in verified(next(root.glob('s3-cost-be81*.txt')))}
med=st.median
totals={}
def analyze(n):
 d=root/n
 cfg=read(d/'config.json');env=cfg['env'];end=read(d/'exit.json')
 assert cfg['sha256']==read(lab/'evidence/audit.json')['exe']
 assert end['exit']==0 and end['before']==end['after']
 assert all(env[k]==v for k,v in {'LARP_FRAME_RATE':'40','LARP_S31_REFILL':'1','LARP_S31_WATCH_BATCH':'1' if n=='CPU' else '0','LARP_FRAME_GENERATION':'off','LARP_RR':'off','LARP_DLSS_PRESET':'K','LARP_S3_COPY_ORDER':'1','LARP_S3_WATCH_SWEEP':'1','LARP_ALIAS_TILED':'1','LARP_RT_INDEXED':'1','LARP_TEX_BLOCK_MB':'64'}.items())
 journal={(r[0],int(r[1]))for r in verified(root/('s3-cost-'+env['LARP_S3_COST_EPOCH']+'.txt'))}
 gpu=csvread(d/'gpu.csv');stats=read(d/'gpu-fim.json');assert len(gpu)==stats['samples'] and not stats['partial'] and not (d/'gpu-errors.log').stat().st_size
 raw={};wait=[];long=[];creates=[];mem=[];exe={};prep={};lines=parse(d/'play.err');hitches=[];clock=[];ahead=[];errors=[]
 for l in lines:
  try:t=ts(l)
  except:continue
  if 'the title gets its input' in l:menu=t;made=l
  if 'DLSS: feature made' in l:
   assert 'render=1280x720 output=1920x1080' in l and 'preset="K"' in l and 'ray_reconstruction=false' in l
   dlss=t
  if 'S31 supplemental' in l:refill=l
  if 'frame interval: asked' in l:clock.append(int(re.search('clock_us=(\\d+)',l)[1]))
  if ' ERROR ' in l:errors.append(l[:300])
  if m:=re.search(r'intervals raw end_unix_us=(\d+) samples_us=(\[.*?\])',l):raw[int(m[1])]=json.loads(m[2])
  if m:=re.search(r'S3 wait key=(\w+) frame=(\d+) wait_us=(\d+)',l):wait.append((t-int(m[3]),t,m[1]))
  if m:=re.search(r'stall on draw/dispatch ms=(\d+)',l):long.append((t-int(m[1])*1000,t,'long'))
  if m:=re.search(r'S3 create key=(\w+) base=(\w+) quad=(true|false) compute=(true|false) ahead=(true|false) us=(\d+) cached_us=(\d+) cold_us=(\d+) rejected=(\d+) ready=(true|false) frame=(\d+)',l):
   ident=(m[2],int(m[3]=='true'));r=dict(key=m[1],base=m[2],quad=ident[1],compute=m[4]=='true',ahead=m[5]=='true',us=int(m[6]),cached=int(m[7]),cold=int(m[8]),rejected=int(m[9]),ready=m[10]=='true',frame=int(m[11]),end=t,origin=catalog.get(m[2]),static=ident in plan,previous=ident in prior,first_selection=ident in sel,journal_end=ident in journal)
   (ahead if r['ahead']else creates).append(r)
  if m:=re.search(r'ExecuteCommandLists ([\d.]+)',l):exe[t]=float(m[1])
  if m:=re.search(r'ms/frame \(([\d.]+) ms preparing:.*?dropped per frame: (\d+).*?, (\d+) indirect',l):prep[t]=(float(m[1]),int(m[2])+int(m[3]))
  if m:=re.search(r"card's own memory in use (\d+) of a budget of (\d+).*?shared with the card in use (\d+)",l):mem.append([t,*map(int,m.groups())])
  if 'hitch: frame interval' in l:hitches.append((t,l))
 blocks=[];issues=[];data=csvread(d/'gpu-blocos.csv')
 assert len(raw)==len(data)
 for i,b in enumerate(data):
  x,y=int(b['start_us']),int(b['end_us'])
  if x<dlss:continue
  v=raw[y];assert sum(v)==y-x
  gg=[g for g in gpu if x<int(g['unix_us'])<=y]
  focus=bool(gg) and all(g['foreground']=='1'for g in gg)
  dr=int(b['draws_per_frame'])
  p=x;frames=[]
  for u in v:
   spans=[(max(a,p),min(b1,p+u),key)for a,b1,key in wait if a<p+u and b1>p]
   wl=union((max(a,p),min(b1,p+u)) for a,b1,k in long if a<p+u and b1>p)
   dup=union((a,b1)for a,b1,key in spans)
   frames.append([u,dup,wl])
   if u>100000:
    cr=[r for r in creates if r['end']>p and r['end']-r['us']<p+u]
    z=min(hitches,key=lambda a:abs(a[0]-p-u),default=(0,''))
    issues.append(dict(block=i,start=local(p),finish=local(p+u),ms=u/1000,draws=dr,focus=focus,wait_ms=dup/1000,long_ms=wl/1000,create_count=len(cr),create_ms=union((max(p,r['end']-r['us']),min(p+u,r['end']))for r in cr)/1e3,keys=sorted(set(k for a,b1,k in spans)),creates=cr,hitch=z[1] if abs(z[0]-p-u)<100000 else ''))
   p+=u
  near=lambda di:di[min(di,key=lambda r:abs(r-y))]
  blocks.append(dict(idx=i,share=sum(g["foreground"]=="1" for g in gg)/len(gg),focus=focus,start=x,end=y,frames=frames,gpu=gg,draw=dr,exec=near(exe),prep=near(prep)[0],drops=near(prep)[1],**{k:float(b[k]or 0)for k in ('graphics_ms','not_sent_ms','behind_copy_wait_ms','gap_ms')}))
 def metrics(bs):
  v=[a for b in bs for a in b['frames']];f=sorted(q[0]for q in v);tt=sum(f);eg=[g for b in bs for g in b['gpu']]
  mm=[r for r in mem if any(b['start']<r[0]<=b['end']for b in bs)]
  if not f:return {}
  stalls=[r for r in issues if any(b['idx']==r['block'] for b in bs)]
  dur=sum(q[2]for q in v)
  streak=best=0;last=-1
  for b in bs:
   if b['idx']!=last+1:streak=0
   for q in b['frames']:
    streak=streak+q[0] if q[0]<=100000 else 0
    best=max(best,streak)
   last=b['idx']
  return dict(blocks=[b['idx']for b in bs],seconds=tt/1e6,frames=len(f),fps=1e6*len(f)/tt,pct=[f[math.ceil(k*len(f))-1]/1e3 for k in [.5,.95,.99,1]],pauses=[sum(x>j*1000 for x in f)for j in [100,500,1000]],pso50=[sum(r['ms']>j and r['long_ms']>0 for r in stalls)for j in [100,500,1000]],pso2=[sum(r['ms']>j and r['wait_ms']>0 for r in stalls)for j in [100,500,1000]],pso50_s=dur/1e6,pso2_s=sum(q[1]for q in v)/1e6,hypothetical_fps=len(f)*1e6/(tt-dur),best_s=best/1e6,med={k:med(b[k]for b in bs)for k in ['draw','exec','prep','graphics_ms','not_sent_ms','behind_copy_wait_ms','gap_ms']},sensors={k:med(float(g[k])for g in eg if g[k])for k in ('gpu_pct','temperature_c','power_instant_w','graphics_mhz','vram_device_mib','sm_occupancy_pct','sm_busy_pct','dram_bw_pct')},mem=mm,peak=max(r[1]for r in mm)if mm else None,margin=min(r[2]-r[1] for r in mm) if mm else None,over=sum(r[1]>r[2]for r in mm),drop=max(b['drops']for b in bs))
 print("mixed",[(b["idx"],round(b["share"],2))for b in blocks if b["share"]<1]);selb=[b for b in blocks if b["share"]>=0.5 and b['draw']>=2000]
 clean=[b for b in selb if not any(x>100000 or w for x,q,w in b['frames'])]
 primary=metrics(selb);miss=[r for r in creates if r['us']>=100000 and any(b['start']<r['end']<=b['end'] for b in selb)]
 save(n+'/pausas.json',issues);save(n+'/criacoes.json',creates);save(n+'/preload.json',ahead)
 val=dict(profile=cfg['profile'],start=local(ts(end['start'])),menu=(menu-ts(end['start']))/1e6,dlss=(dlss-ts(end['start']))/1e6,clock=clock,errors=errors,made=made,refill=refill,journal=cfg['journal_rows'],last_journal=len(journal),raw=metrics(blocks),focus=metrics([b for b in blocks if b['focus']]),primary=primary,strict=metrics([b for b in selb if b['focus']]),all2=metrics([b for b in blocks if b['draw']>=2000]),cut3=metrics([b for b in selb if b['draw']>=3000]),clean=metrics(clean),light=metrics([b for b in selb if b['draw']<4500]),lightclean=metrics([b for b in clean if b['draw']<4500]),strong=metrics([b for b in selb if b['draw']>=7000]),strongclean=metrics([b for b in clean if b['draw']>=7000]),peak_device=max(float(g['vram_device_mib']) for g in gpu),allmem=mem,miss=miss,pre_rejected=sum(r['rejected']for r in ahead),stats=stats)
 print(n,round(val['menu'],1),val['journal'],val['last_journal'],len(miss),Counter((r['origin'],r['first_selection'],r['static'],r['journal_end'],bool(r['cached']))for r in miss))
 for z in ['primary','clean','light','lightclean','strong','strongclean','raw','cut3']:
  r=val[z]
  if r:print(z,len(r['blocks']),r['frames'],round(r['seconds'],2),round(r['fps'],2),r['pct'],r['pauses'],r['pso50'],round(r['pso50_s'],2),round(r['hypothetical_fps'],2),r['peak'],r['margin'],r['over'],r['drop'])
 print('worst',[(r['block'],r['ms'],r['wait_ms'],r['long_ms'],r['create_count'],r['create_ms'],r['focus'])for r in issues if r['ms']>500])
 print('med',primary['med'],primary['sensors'])
 return val
for n in ('B1','B2','CPU'):totals[n]=analyze(n)
save('resultados.json',totals)
