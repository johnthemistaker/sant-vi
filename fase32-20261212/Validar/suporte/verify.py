"""Offline by default. Only an explicit local, supervised run can start the title."""
from session import *
import zipfile,csv,statistics
base=lab.parent
profile=read(lab/'profile.json')
inventory=read(lab/'seed.json')
def flags(arm):
 check(arm in ['A','B0','B','PSO','CPU','Mem','Trace'],'arm')
 opts=profile['env'].copy()
 opts.update(LARP_S31_REFILL='1',LARP_S31_COPY_ISLANDS='0',LARP_S31_WATCH_BATCH='0',LARP_S31_FIT='0',LARP_S31_FIRST_USE='0',LARP_S31_PASSES='0',LARP_S31_SUBMIT_US='0')
 if arm!='A':
  opts.update(LARP_S32_FRONTIER='640' if arm in ('B','PSO','Trace') else '0',LARP_S32_PIN_CACHE='1' if arm in ('CPU','B','Trace') else '0',LARP_S32_EMPTY_BLOCK='1' if arm=='Mem' else '0')
 if arm=='Trace':opts.update(LARP_S31_FIRST_USE='1',LARP_S31_SUBMIT_US='2000',LARP_S31_PASSES='1',LARP_TIMELINE_V2='1')
 return opts
def verify():
 chain(base)
 guard()
 expected=read(base/'integridade.json')
 for k,h in expected.items():
  f=base/k
  check(f.resolve().is_relative_to(base),'scope');chain(f)
  check(sha(f)==h,k)
 for role in ('A','B','suporte','seed'):
  check({p.relative_to(base).as_posix()for p in tree(base/role)}=={k for k in expected if k.startswith(role+'/')},role)
 check(expected['seed/cache.zip']==inventory['archive_sha256'],'cache')
 check(expected['A/resident.s3']==expected['B/resident.s3'],'plan')
 check(expected['A/bin/vodka.exe']=='2f94a2c06eb90a36412cdcb3f456aed33a37422616878de39f5f403b1ae0d8ad','control')
 check(expected['B/bin/vodka.exe']=='22e7a3e1fb666e6e975e583c3eb1b14aaf3d6633c82846cf88b43546a6c3dddf','candidate')
 check(profile['env']['LARP_FRAME_RATE']=='40' and profile['env']['LARP_FRAME_GENERATION']=='off','rate')
 check(profile['argv'][1]==profile['title']['file'],'title')
 verify_data(base/'seed')
def extract(folder):
 check(shutil.disk_usage(folder).free>9*2**30,'space')
 seen=set()
 with zipfile.ZipFile(base/'seed/cache.zip') as z:
  for item in z.infolist():
   k=item.filename
   dst=folder/k
   check(k in inventory['files'] and k not in seen and k.startswith('cache/') and ':' not in k and dst.resolve().is_relative_to(folder/'cache'),k)
   dst.parent.mkdir(parents=True,exist_ok=True);chain(dst.parent)
   with dst.open('xb') as out,z.open(item) as src:shutil.copyfileobj(src,out)
   seen.add(k)
 for k,h in inventory['files'].items():
  if k not in seen:copy(base/'seed'/k,folder/k)
  check(sha(folder/k)==h,k)
 verify_data(folder)
 put(folder/'inicio.json',inventory)
def summarize(logs,session,begin,end):
 from segment import segment
 from readgame import ts,plain
 report=segment(session,begin,end)
 events=plain(logs/'events.log')
 def at(i):return next(ts(x)*1e6 for x in events if x.endswith('capture %04d'%i))
 lo,hi=at(begin),at(end)
 report['logs']=str(logs)
 game=plain(logs/'play.err')
 stalls=[]
 for line in game:
  if m:=re.search('stall on draw/dispatch ms=(\\d+)',line):
   t=ts(line)*1e6;stalls.append((t-1000*int(m[1]),t))
 labels={'approach':[],'route':[]}
 # Use the first verified street sample after leaving the deck, never the menu.
 meta=[json.loads(l) for l in (logs/'route.jsonl').read_text().splitlines()]
 crossing=next((d['unix_us']for d in meta if d['event']=='scene' and 31<=d['ref']<=35 and d['score']>=11),None)
 for l in game:
  if m:=re.search(r'intervals raw end_unix_us=(\d+) samples_us=(\[.*?\])',l):
   v=json.loads(m[2]);x=int(m[1])-sum(v)
   for dt in v:
    a='route' if lo<=x and x+dt<=hi else 'approach' if crossing and crossing<=x and x+dt<=lo else ''
    if a:labels[a].append((dt,any(t<x+dt and u>x for t,u in stalls)))
    x+=dt
 from readgame import metrics
 for k,lst in labels.items():
  report[k+'_metrics']=metrics([x for x,_ in lst])|dict(without_and_with_pso={str(j):[sum(x>j*1000 and wait==b for x,wait in lst)for b in (False,True)] for j in (100,500,1000)})
 rows=[r for r in csv.DictReader(open(logs/'gpu.csv',encoding='utf-8-sig')) if lo<=int(r['unix_us'])<=hi]
 check(rows and all(r['foreground']=='1' for r in rows),'focus')
 times=[lo]+[int(r['unix_us'])for r in rows]+[hi]
 check(max(b-a for a,b in zip(times,times[1:]))<1000000,'sensor gap')
 report['sensors']={k:statistics.median(float(r[k])for r in rows if r[k])for k in ('gpu_pct','power_instant_w','graphics_mhz','vram_device_mib','temperature_c')}
 report['boot_menu_s']=next(ts(x)for x in game if 'the title gets its input' in x)-next(ts(x) for x in events if 'pid=' in x)
 report['boot_dlss_s']=next(ts(x) for x in events if 'DLSS OK' in x)-next(ts(x) for x in events if 'pid=' in x)
 check(report['frames']==report['route_metrics']['frames'] and not any('device removed' in line.lower() or 'panicked at' in line for line in game),'host fault')
 check(not report['discontinuities'] and abs(report['seconds_wall']-report['seconds'])<1 and report['samples']>=3 and report['drops']==0 and not report['errors'],'incomplete')
 check(max(x[4] for x in report['readings'])>min(x[4] for x in report['readings']),'streaming')
 put(logs/'medicao.json',report)
 print(session,report['route_metrics'],flush=True)
def run_once(arm,auto):
 processcheck()
 title=Path(profile['title']['file'])
 chain(title);check(title.drive=='C:' and sha(title)==profile['title']['sha256'].lower(),'title')
 pkg=base/('A' if arm=='A' else 'B')
 folder=base/'sessoes'/(dt.datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'-'+arm)
 mkdir(folder);logs=folder/'logs';logs.mkdir();tmp=folder/'temp';tmp.mkdir()
 extract(folder)
 env={k:v for k,v in os.environ.items() if not k.upper().startswith(('LARP_','CLANCY_','DARNER_','SANT_','VKD3D_','F3_'))}
 opts=flags(arm)
 opts.update(LARP_GAME_DIR=str(title.parent),LARP_S3_PLAN=str(pkg/'resident.s3'),LARP_CACHE_DIR=str(folder/'cache'),LARP_DATA_DIR=str(folder/'data'),LARP_DLSS_PATH=str(pkg/'bin/dlss'),LARP_SHADER_REPLACE=str(pkg/'bin/shader-replace'),LARP_STREAMLINE_DIR=str(pkg/'bin/streamline'),TEMP=str(tmp),TMP=str(tmp))
 if arm=='Trace':opts['LARP_TIMELINE_PATH']=str(logs/'timeline.tsv')
 from sensors import Monitor
 driver=None
 if auto:
  from route import Route
  driver=Route()
 exe=pkg/'bin/vodka.exe'
 put(logs/'config.json',dict(env=opts,arm=arm,auto=auto,args=profile['argv'],exe=str(exe),sha256=sha(exe),seed=sha(lab/'seed.json'),sample_ms=250))
 with Monitor(logs) as mon:
  def observe(pid,log,t):
   mon(pid,log,t)
   return mon.failed or (driver is not None and driver(pid,log,t))
  observe.interval_ms=50 if auto else 250
  try:rc=w.run(exe,profile['argv'],folder,env|opts,logs,820 if auto else 14400,observe,240)
  finally:
   if driver:driver.cleanup()
 guard()
 end=read(logs/'exit.json')
 check(end['before']==end['after'] and rc in (0,1) and end['reason'] in ('close','exited'),'exit')
 check(read(logs/'gpu.json')['period_ms']==250 and read(logs/'gpu.json')['driver']=='621.40','GPU or driver changed')
 check(not mon.failed and not read(logs/'gpu-fim.json')['partial'] and not (logs/'gpu-errors.log').stat().st_size,'gpu')
 if auto:
  check(driver.result and driver.result['ok'],'invalid route')
  summarize(logs,folder.name,driver.track.points[0][1],driver.track.points[-1][1])
def main():
 verify()
 if sys.argv[1:]==['--offline']:
  from route import Route
  from sensors import Monitor
  import percurso
  percurso.offline()
  check(len(Route().steps)==12,'actions')
  for mode in ['A','B0','B','PSO','CPU','Mem','Trace']:
   e=flags(mode)
   check(e['LARP_RT_INDEXED']=='1' and e['LARP_TEX_BLOCK_MB']=='64' and e['LARP_ALIAS_TILED']=='1' and e['LARP_TABLE_PAGES']=='staged','parity')
   check(e['LARP_UPSCALER']=='dlss' and e['LARP_DLSS_PRESET']=='K' and e['LARP_RR']=='off' and e['LARP_FRAME_GENERATION']=='off' and e['LARP_FRAME_RATE']=='40','profile')
   check(e['LARP_WAIT_PIPELINES']=='1' and e['LARP_QUAD_VARIANT_WAIT']=='1','wait')
   print('OFFLINE',mode,e.get('LARP_S32_FRONTIER','0'),e.get('LARP_S32_PIN_CACHE','0'),e.get('LARP_S32_EMPTY_BLOCK','0'))
  print('offline ok');return
 check(base==Path('C:/Sant-VI-dev/Validar-5c6e86d'),'kit location')
 check(len(sys.argv)==3 and sys.argv[1] in ['--manual','--replay'] and sys.argv[2] in ['A', 'B0', 'B', 'PSO', 'CPU', 'Mem', 'Trace'],'arguments')
 processcheck()
 run_once(sys.argv[2],sys.argv[1]=='--replay')
if __name__=='__main__':main()
