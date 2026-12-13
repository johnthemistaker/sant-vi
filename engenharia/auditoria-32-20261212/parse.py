from base import *
import bisect
def outcsv(name,data):
 if not data:return
 with open(name+'.csv','w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for row in data for k in row)))
  w.writeheader();w.writerows(data)
def pctl(v,p):return sorted(v)[math.ceil(len(v)*p/100)-1]
def med(v):return st.median(v) if v else None
def vals(rows,k):return [x[k] for x in rows if x.get(k)!=None]
def num(x):return round(x,4) if isinstance(x,float) else x
def merged(v):
 result=[]
 for a,z in sorted(v):
  if result and a<=result[-1][1]:result[-1][1]=max(result[-1][1],z)
  else:result.append([a,z])
 return result
def amount(t,z,pairs):
 return sum(max(0,min(b,z)-max(a,t)) for a,b in pairs)
def get(p,l):
 m=re.search(p,l)
 return float(m[1]) if m else None
def fields(l):return dict(re.findall(r'(\w+)=([^ ]+)',l))
def parse(n):
 l=logs(n);cfg=load(root/n/'config.json');env=cfg['env'];ex=load(root/n/'exit.json')
 start=dt.datetime.fromisoformat(ex['start']).timestamp()*1e6
 dur=dt.datetime.fromisoformat(ex['end']).timestamp()-start/1e6
 gpu=[{k:float(v) if v and k!='gpm_errors' else None for k,v in x.items()} for x in csvrows(n,'gpu.csv')]
 gs=[x['unix_us'] for x in gpu]
 assert len(gpu)==load(root/n/'gpu-fim.json')['samples']
 assert all(env[k]==v for k,v in dict(LARP_FRAME_RATE='40',LARP_EVENT_CAP='1',LARP_DLSS_PRESET='K',LARP_S32_FRONTIER='640',LARP_S32_PIN_CACHE='1',LARP_S3_COPY_ORDER='1',LARP_S3_WATCH_SWEEP='1',LARP_S31_REFILL='1',LARP_FRAME_GENERATION='off',LARP_RR='off',LARP_RESOLUTION='1920x1080',LARP_RT_INDEXED='1').items())
 assert 'series-x' in cfg['args']
 assert (root/n/'gpu-errors.log').stat().st_size==0
 ps=[];cre=[];hitches=[];raw=[];memo=[];zones=[];execs=[];h=[];shaders=[];skips=[];driver=[];warps=[];t0=None
 for ix,line in enumerate(l,1):
  if 'DLSS: feature made' in line and t0==None:t0=tm(line);assert 'render=1280x720 output=1920x1080' in line
  if 'S3 wait key=' in line or 'stall on draw/dispatch' in line:
   row=fields(line);z=tm(line);dur_us=int(row['wait_us']) if 'wait_us' in row else int(row['ms'])*1000
   ps.append(dict(n=n,line=ix,t=z-dur_us,z=z,ms=dur_us/1000,frame=row['frame'],key=row.get('key'),kind=row.get('kind')))
  if 'S3 create key=' in line:cre.append(dict(n=n,line=ix,z=tm(line),**fields(line)))
  if 'hitch: frame interval' in line:hitches.append((tm(line),{k:float(v) for k,v in fields(line).items() if k.endswith('_ms')}))
  if 'title present intervals raw' in line:
   x=re.search(r'end_unix_us=(\d+) samples_us=\[([\d, ]+)\]',line);raw.append((int(x[1]),list(map(int,x[2].split(',')))))
  if '::cardzones:' in line and 'time by what ran' in line:zones.append(line)
  if 'ExecuteCommandLists ' in line and 'frame in the layer' in line:execs.append(line)
  if '::host: ' in line and ' fps, ' in line and 'draws/frame' in line:h.append(line)
  if '::hostmem:' in line and 'budget' in line:
   u,bu,sh=map(int,re.search(r"card's own memory in use (\d+) of a budget of (\d+), the PC's shared with the card in use (\d+)",line).groups())
   memo.append(dict(n=n,t=tm(line),time=utc(tm(line)),used=u,budget=bu,head=bu-u,shared=sh,nopool=get(r'descriptor heaps\): (\d+)',line),free=get(r'heaps there (\d+)',line),texfree=get(r"textures' heaps (\d+)",line),geo=get('geometry pieces (\\d+)',line),copies=get('title memory copies (\\d+)',line),rt=get('ray tracing (\\d+)',line)))
  if 'S32 mesh ' in line:shaders.append(dict(n=n,line=ix,**fields(line)))
  if 'stopped speculative' in line:skips.append(int(fields(line)['skips']))
  if 'drivercache:' in line:driver.append(tm(line))
  if 'Reflex 2' in line or 'frame warp:' in line:warps.append(line)
 gend=load(root/n/'gpu-fim.json')
 info=dict(n=n,session=sessions[names.index(n)].name,wall=dur,returns=ex['exit'],rows=cfg['journal_rows'],gpu=len(gpu),partial=gend['partial'],dlss_at=(t0-start)/1e6 if t0 else None,skips_ge=max(skips or [0]),full_cov=len(raw),total_pso_wait_lines=len(ps),warm_slow=sum(x['ahead']=='true' and int(x['us'])>100000 for x in cre),warn=sum(' WARN ' in line for line in l),errors=sum(' ERROR ' in line for line in l),drs=ex['before']==ex['after'],driver=load(root/n/'gpu.json')['driver'],mesh_refused=sum('mesh driver refusal' in line for line in l),process=cfg['variant'],exe=cfg['sha256'],gpuinterval=med(vals(gpu,'gpm_interval_ms')),max_interval=max(vals(gpu,'gpm_interval_ms')),max_sensor_us=max(vals(gpu,'read_us')))
 data=dict(info=info,blocks=[],ps=ps,cre=cre,gpu=gpu,mem=memo,mesh=shaders,warps=warps,hits=[],times=[],t0=t0)
 if not raw:return data
 export=csvrows(n,'gpu-blocos.csv')
 assert len(h)==len(raw)==len(export)==len(zones)==len(execs),(n,len(h),len(raw))
 spans=merged([(x['t'],x['z']) for x in ps]);info['marks_missing']=sum(get(r'([\d.]+) marks not taken',z) or 0 for z in zones)
 info['uncovered_s']=(raw[0][0]-sum(raw[0][1])-start)/1e6
 info['tail_s']=dur-(raw[-1][0]-start)/1e6
 info['uncaptured_s']=sum(raw[i][0]-sum(raw[i][1])-raw[i-1][0] for i in range(1,len(raw)))/1e6
 for i,(end,iv) in enumerate(raw):
  t=end-sum(iv);z=zones[i];exl=execs[i];v=h[i]
  assert int(export[i]['start_us'])==t and int(export[i]['end_us'])==end
  gg=gpu[bisect.bisect_right(gs,t):bisect.bisect_right(gs,end)]
  fg=sum(bool(x['foreground']) for x in gg)/len(gg) if gg else 0
  draw=int(get(r'(\d+) draws/frame',v));assert draw==int(export[i]['draws_per_frame'])
  dropped=get(r'dropped per frame: ([0-9.]+) without',v)
  lag=amount(t,end,spans)
  row=dict(n=n,i=i,local=utc(t),start=t,end=end,after=(t-t0)/1e6,fg=fg,draw=draw,dropped=dropped,frames=len(iv),s=sum(iv)/1e6,fps=len(iv)*1e6/sum(iv),maxms=max(iv)/1000,pso=lag/1000,gt100=sum(x>100000 for x in iv),gfx=get('graphics queue ([0-9.]+)',z),gap=get(r'between lists ([0-9.]+)',z),ns=get('submission not yet sent ([0-9.]+)',z),copy=get('behind a wait for the copy queue ([0-9.]+)',z),exe=get('ExecuteCommandLists ([0-9.]+)',exl),exemax=get(r'ExecuteCommandLists [0-9.]+ \([0-9.]+, ([0-9.]+)',exl),rt=get('ray-tracing structure builds ([0-9.]+)',z),dlss=get('DLSS upscale ([0-9.]+)',z),gpu=med(vals(gg,'gpu_pct')),vram=med(vals(gg,'vram_device_mib')),watts=med(vals(gg,'power_avg_w')),cpu=med(vals(gg,'cpu_cores')),g0=bisect.bisect_right(gs,t),g1=bisect.bisect_right(gs,end))
  for key,pixel in [('df4b2c7798c14c90','d9fcb8a4425fc59b'),('a6a6702e5c2a8ba9','43fc2af1f70920f1'),('adc5c689b0552cc2','64ea0f3428db6a24')]:
   a=re.search(r'draws: mesh '+key+r' \+ pixel '+pixel+r' ([0-9.]+) \(([0-9.]+),',z)
   if a:row[key[:4]]=float(a[1]);row[key[:4]+'_calls']=float(a[2])
  data['blocks'].append(row);data['times'].append(iv)
  for u in iv:
   if u>100000:
    q=t+u;hit=amount(t,q,spans)
    hi=[(abs(k-q),g) for k,g in hitches if abs(k-q)<40000 and abs(g['dt_ms']-u/1000)<.25]
    hh=min(hi,key=lambda x:x[0])[1] if hi else {}
    keys={x['key'] for x in ps if x['key'] and t<x['z'] and q>x['t']}
    data['hits'].append(dict(n=n,i=i,start=t,local=utc(t),ms=u/1000,pso_ms=hit/1000,no_pso_ms=(u-hit)/1000,keys=','.join(sorted(keys)),trim_near=any(t-50000<=k<=q+50000 for k in driver),**hh))
   t+=u
  assert t==end
 return data
if __name__=='__main__':
 allruns={}
 for n in names:
  d=parse(n);allruns[n]=d
  print(n,d['info']['dlss_at'],d['info']['skips_ge'],d['info']['mesh_refused'],d['info'].get('uncaptured_s'))
 for k in ['blocks','ps','cre','mem','mesh','hits']:outcsv(k,[y for d in allruns.values() for y in d[k]])
 outcsv('runs',[d['info'] for d in allruns.values()])
 (root/'parsed.json').write_text(json.dumps(allruns,separators=(',',':')))

