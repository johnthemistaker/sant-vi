"""Read finished F2.5 A/B sessions. Never starts the launcher or the title."""
import math,re,json,datetime
from pathlib import Path
from training import ts,sha
from stability import merge,overlap
lab=Path(__file__).parent
ssd=Path('C:/Sant-VI-dev/fase25-20261212')
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def metrics(t):
 a=sorted(t)
 return dict(intervals=len(t),fps=len(t)*1e6/sum(t),**{'p'+str(k):a[math.ceil(len(t)*k/100)-1]/1000 for k in (50,95,99)},max_ms=max(t)/1000,over100=sum(v>100000 for v in t),over500=sum(v>500000 for v in t),over1s=sum(v>1000000 for v in t))
def analyze(d, historical=False):
 from telemetria import inspect_trace
 if historical:
  assert d.parent==Path('C:/Sant-VI-dev/fase2-20261212/sessoes')
 else:
  assert d.parent==ssd/'sessoes'
 base=d.parent.parent/'AB'
 logs=d/'logs'
 cfg=read(logs/'config.json');end=read(logs/'exit.json')
 if cfg['dry'] or end['exit'] or not (d/'fim.json').exists():raise ValueError('incompleta, falha ou em curso')
 env=cfg['environment']
 manifest=read(base/'candidata/manifest.json')
 assert cfg['image']==sha(base/'estado.json') and cfg['state']['blobs']==3736 and read(d/'inicio.json')==read(base/'estado.json')
 assert cfg['revision']==manifest['revisions'][manifest['profiles'][cfg['profile']]['arm']]
 assert env['LARP_UPSCALER']=='dlss' and env['LARP_FRAME_GENERATION']==env['LARP_RR']=='off' and env['LARP_XESS_FG']=='0'
 assert env['LARP_DLSS_PRESET']=='K' and env['LARP_RESOLUTION']=='1920x1080'
 assert cfg['drs']==end['drs']
 arm=manifest['profiles'][cfg['profile']]['arm']
 assert cfg['state']['mode']=='copiar' and Path(cfg['cwd'])==d
 assert cfg['arguments']==['run',manifest['title']['file'],'--execute','--console','series-x','--stream-budget','2800']
 expected={k:v.replace('{base}',str(base/arm)).replace('{run}',str(d)).replace(chr(92),'/') for k,v in (manifest['common']|manifest[arm]|manifest['profiles'][cfg['profile']]['env']).items() if v is not None}
 assert expected=={k:v.replace(chr(92),'/') for k,v in env.items() if k not in ['LARP_GAME_DIR','LARP_CACHE_DIR','LARP_DATA_DIR','TEMP','TMP']}
 assert Path(env['LARP_CACHE_DIR'])==d/'cache' and Path(env['LARP_DATA_DIR'])==d/'data'
 if not historical:
  assert cfg['driver']==manifest['policy']['driver']
  assert Path(cfg['exe'])==base/arm/'bin/vodka.exe'
  assert env.get('LARP_UPSCALER_SCALE')=='0.6666666666666666'
 lines=re.sub(r'\x1b\[[0-9;]*m','',(logs/'play.err').read_text(encoding='utf8',errors='replace')).splitlines()
 begin=next(ts(l) for l in lines if 'DLSS: feature made' in l and 'render=1280x720 output=1920x1080' in l and 'preset="K"' in l and 'ray_reconstruction=false' in l)
 finish=next(ts(l) for l in lines if 'title: suspending' in l and ts(l)>begin)
 ids=[];next_id=2
 readings=[];frames=[];w=[];cadence=[];blocks=[]
 for l in lines:
  if 'frame interval: asked by' in l:cadence.append(l)
  if m:=re.search(r'intervals raw end_unix_us=(\d+) samples_us=(\[.*?\])',l):
   b=int(m[1]);samples=json.loads(m[2]);a=b-sum(samples)
   offset=next_id;next_id+=len(samples)
   if a<begin or b>finish:continue
   ids.extend(range(offset,next_id))
   blocks.append(dict(start_us=a,end_us=b,**metrics(samples)))
   for dt in samples:frames.append((a,a+dt));a+=dt
  if 'kind="wait"' in l and (m:=re.search(r'wait_us=(\d+)',l)):
   t=ts(l);w.append((t-int(m[1]),t))
  if m:=re.search(r"card's own memory in use (\d+) of a budget of (\d+).*?shared with the card in use (\d+)",l):
   if begin<=ts(l)<=finish+100000:
    local,budget,shared=map(int,m.groups())
    readings.append(dict(local=local,budget=budget,shared=shared,excess=local-budget,time=ts(l)))
 assert frames and readings
 times=[y-x for x,y in frames]
 result=dict(session=d.name,profile=cfg['profile'],revision=cfg['revision'],image=cfg['image'],driver=cfg.get('driver'),summary=metrics(times),frame_events=cadence,peak_mib=max(readings,key=lambda r:r['local']),over_budget=sum(x['excess']>0 for x in readings),sample_count=len(readings),blocks=blocks)
 summary=result['summary']
 summary['per_min']={k:summary[k]*60e6/sum(times) for k in ('over100','over500','over1s')}
 result.update(worst_excess_mib=max(x['excess'] for x in readings),peak_shared_mib=max(x['shared'] for x in readings),
  max_discontinuity_us=max((abs(b-c) for (_,b),(c,_) in zip(frames,frames[1:])),default=0),
  boot_to_dlss_s=(begin-round(datetime.datetime.fromisoformat(end['start']).timestamp()*1e6))/1e6)
 if env.get('LARP_F2_TRACE')=='1':
  union=merge(w)
  covered=[overlap(union,a,b) for a,b in frames]
  if w and sum(covered)<sum(times):
   result.update(wait_union_ms=sum(covered)/1000,fixed_time_ceiling=len(times)*1e6/(sum(times)-sum(covered)),no_pso_over_100=sum(v>100000 and not c for v,c in zip(times,covered)))
  result['trace']=inspect_trace(logs,lines,frames,ids,covered)
 return result
if __name__=='__main__':
 for d in sorted((ssd/'sessoes').glob('20*')):
  if d.is_junction() or d.is_symlink():continue
  try:
   out=analyze(d)
   dest=lab/'resultados-reais';dest.mkdir(exist_ok=True)
   (dest/(d.name+'.json')).write_text(json.dumps(out,indent=2),encoding='utf8')
   print(d.name,out['profile'],out['summary'],out['peak_mib'])
  except Exception as err:print(d.name,'fora da amostra',repr(err))
