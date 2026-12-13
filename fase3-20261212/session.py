"""Windows-only private runtime harness. Game and personal data never used as writable directories."""
import os,sys,subprocess as sp,shutil,ctypes as C,ctypes.wintypes as W,msvcrt,_winapi as win,datetime as dt,time,json,re,hashlib,stat,threading
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import watch as w
from watch import sha,mark,guard
lab=Path(__file__).resolve().parent
ssd=Path('C:/Sant-VI-dev/fase3-20261212')
f25=Path('C:/Sant-VI-dev/fase25-20261212')
control=Path('C:/Sant-VI-dev/runtime-20261211/partida')
frozen=f25/'AB/estado.json'
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def put(p,obj):
 with p.open('x',encoding='utf8') as f:json.dump(obj,f,indent=2,ensure_ascii=False)
def check(ok,msg):
 if not ok:raise RuntimeError(str(msg))
def plain(p):
 if p.lstat().st_file_attributes&1024:raise RuntimeError('link '+str(p))
def chain(p):
 for item in [*reversed(p.parents),p]:plain(item)
def copy(src,dest):
 chain(src);dest.parent.mkdir(exist_ok=True,parents=True);chain(dest.parent)
 m=hashlib.sha256()
 with src.open('rb') as inp,dest.open('xb') as out:
  while b:=inp.read(1<<20):m.update(b);out.write(b)
 check(not src.samefile(dest) and sha(dest)==m.hexdigest(),dest)
 shutil.copystat(src,dest);return m.hexdigest()
def tree(p):
 chain(p)
 for r,dirs,files in os.walk(p,onerror=lambda e:(_ for _ in ()).throw(e)):
  for n in dirs+files:plain(Path(r)/n)
  for n in files:yield Path(r)/n
def clone(root,dest,dirs,ref=None):
 files={p.relative_to(root).as_posix():p for k in dirs for p in tree(root/k)}
 if ref is not None:check(set(ref)==set(files),'image paths')
 n=sum(p.stat().st_size for p in files.values());check(shutil.disk_usage(dest).free>n+4*2**30,'SSD reserve')
 def one(k):
  p=files[k];h=copy(p,dest/k);val=[p.stat().st_size,h]
  if ref is not None:check(ref[k]==val,k)
  return k,val
 with ThreadPoolExecutor(4) as ex: inv=dict(ex.map(one,files))
 return inv
def mkdir(p):
 check(not p.exists(),p);p.mkdir(parents=True);chain(p)
def processcheck():
 guard()
 pid=os.getppid()
 lock=Path('C:/ReC-relatorios/_work/orq/lock-pesado.txt').read_text(encoding='utf-8-sig')
 check('pid='+str(pid) in lock.splitlines(),'run through private queue')
 check(not C.windll.shell32.IsUserAnAdmin(),'Use normal account')
def title():
 f=f25/'AB/candidata/manifest.json'
 check(sha(f)=='524b86f2bd41968e82f4e94a8949b70ea72b375cd4f4eaf61afcdbb8c88aef6d','reference metadata')
 m=read(f)
 p=Path(m['title']['file']);chain(p);check(sha(p)==m['title']['sha256'].lower(),p)
 return p
def env_for(path,base,mode,block=32,alias=0,detile=0,direct=0,profile=30,diag=False,allcompute=1,compact=0):
 env={k:v for k,v in os.environ.items() if not k.upper().startswith(('LARP_','DARNER_','CLANCY_','VKD3D_','SANT_','F3_'))}
 logs=path/'logs'
 old=read(f25/'sessoes/20261212-023215-8c6a36a06e07/logs/config.json')['environment']
 if mode=='control':
  opts={k:v for k,v in old.items()}
  opts['LARP_PSO_OBSERVATIONS']=str(logs/'costs.s25')
  opts['LARP_PSO_CATALOG']=str(base/'adaptive.f2');opts['LARP_PSO_SEED']=str(base/'first-use-seed.txt')
 else:
  opts=dict(LARP_LAZY_PIPELINES='1',LARP_WAIT_PIPELINES='1',LARP_QUAD_VARIANT_WAIT='1',LARP_PRELOAD_NO_DEPTH='drawn',
    LARP_S3_PLAN=str(base/'resident.s3'),LARP_S3_COMPUTE=str(allcompute),LARP_PIPELINE_WORKERS='6',LARP_IN_WORLD_PIPELINE_WORKERS='2',
    LARP_RT_INDEXED='1',LARP_TABLE_PAGES='staged',LARP_TEX_BLOCK_MB=str(block),LARP_ALIAS_TILED=str(alias),
    LARP_HEAP_DIRECT=str(direct),LARP_OBJECT_DIRECT='0',LARP_GPU_DETILE=str(detile),LARP_COMPACT_TEXTURES=str(compact),LARP_SUBMIT_AHEAD='0',
    LARP_ALIAS_OVERLAP_LIMIT='1',LARP_TURN_LIMIT='1',LARP_BARRIER_MERGE='0',LARP_EVENT_CAP='1')
 if diag:opts.update(LARP_TIMELINE_V2='1',LARP_TIMELINE_PATH=str(logs/'timeline.tsv'))
 opts.update(LARP_NVPROFILE_READONLY='1',LARP_RESOLUTION='1920x1080',LARP_UPSCALER='dlss',LARP_UPSCALER_SCALE='0.6666666666666666',
   LARP_DLSS_PRESET='K',LARP_XESS_FG='0',LARP_FRAME_GENERATION='off',LARP_RR='off',LARP_FRAME_RATE=str(profile),LARP_LOG='info',
   LARP_TITLE_PRESENT_RAW='1',LARP_MEM_LOG='1',LARP_CARD_TIMES='1',LARP_SHADER_REPLACE=str(base/'bin/shader-replace'),
   LARP_GAME_DIR=str(title().parent),LARP_DLSS_PATH=str(base/'bin/dlss'),LARP_STREAMLINE_DIR=str(base/'bin/streamline'),
   LARP_DATA_DIR=str(path/'data'),LARP_CACHE_DIR=str(path/'cache'),TEMP=str(path/'temp'),TMP=str(path/'temp'))
 return env|opts,opts

# Only target the verified foreground window of this job.
class KBD(C.Structure):
 _fields_=[('vk',W.WORD),('scan',W.WORD),('flags',W.DWORD),('time',W.DWORD),('extra',C.c_size_t)]
class Input(C.Structure):
 _fields_=[('kind',W.DWORD),('kbd',KBD),('padding',C.c_uint64)]
assert C.sizeof(Input)==40
def send(pid,scan,ms):
 h=w.window(pid)
 if not h or w.owner(h)!=pid:return False
 if w.getfg()!=h:w.fg(h);time.sleep(.25)
 if w.getfg()!=h or w.owner(h)!=pid:return False
 def key(up):
  x=Input(1,KBD(0,scan,8+up*2,0,0),0)
  w.check(w.U.SendInput(1,C.byref(x),C.sizeof(x))==1)
 key(False)
 try:
  stop=time.monotonic()+ms/1000
  while time.monotonic()<stop:
   if w.getfg()!=h or w.owner(h)!=pid:return False
   time.sleep(.03)
 finally:key(True)
 return True
def photo(pid,logs,name):
 import screen
 try:screen.snap(pid,logs/(name+'.png'))
 except Exception as e:mark(logs,'capture_error '+str(e))
def monitor(duration):
 pos=0;start=None;dlss=False;ready=False;buttons=0;last=-80;draws=[];actions=0;remaining='';stamp=-10;intervals=[];misses=0;walk=0
 def step(pid,logs,t):
  nonlocal pos,start,dlss,ready,buttons,last,actions,remaining,stamp,misses,walk
  with (logs/'play.err').open('rb') as f:
   f.seek(pos);buf=f.read();pos=f.tell()
  data=re.sub(r'\x1b\[[0-9;]*m','',remaining+buf.decode('utf8','replace'))
  *lines,remaining=data.split('\n')
  for l in lines:
   if m:=re.search(r'intervals raw end_unix_us=(\d+) samples_us=(\[.*?\])',l):
    intervals.append((int(m[1])/1e6,len(json.loads(m[2]))))
   if 'the title gets its input' in l:ready=True
   if 'DLSS: feature made' in l:
    if not ('render=1280x720 output=1920x1080' in l and 'preset="K"' in l and 'ray_reconstruction=false' in l):
     mark(logs,'quality mismatch '+l[:320]);return True
    if not dlss:mark(logs,'DLSS OK');dlss=True
   if m:=re.search(r'(\d+) draws/frame; dropped per frame: (\d+)',l):
    draws.append(int(m[1]))
    if len(draws)%4==0:mark(logs,l[:250])
  if t-stamp>45:
   stamp=t;photo(pid,logs,'status-%04d'%t)
   mark(logs,f'status ready={ready} dlss={dlss} recent={draws[-3:]}')
  if not dlss and (ready or (len(draws)>=4 and 'sant-control' in str(logs))) and buttons<2 and t-last>26 and len(draws)>=2:
   if max(draws[-2:])<2500 and send(pid,0x1c,170):
    buttons+=1;last=t;misses=0;mark(logs,'enter '+str(buttons))
   elif max(draws[-2:])<2500:
    misses+=1
    if misses==12 and not buttons:
     from activate import activate
     mark(logs,'focus menu '+str(activate(pid)))
    if misses>=120:
     mark(logs,'no focus');return True
  if start is None and dlss and len(draws)>=3 and min(draws[-3:])>=5000 and max(draws[-3:])<1.25*min(draws[-3:]) and sum(n for e,n in intervals[-3:] if time.time()-e<6)>=80:
   start=t;mark(logs,'sample_start');photo(pid,logs,'start')
  if start is not None:
   elapsed=t-start
   if elapsed>=duration:
    photo(pid,logs,'end');mark(logs,'sample_end');return True
   if actions<4 and elapsed>6+actions*10:
    for retry in range(3):
     if retry:time.sleep(2)
     ok=send(pid,(0x11,0x20,0x1f,0x1e)[actions],(3700,1800,3400,1800)[actions])
     if ok:break
    mark(logs,f'motion {actions} ok={ok}');actions+=1;photo(pid,logs,'move%d'%actions)
    if not ok:return True
   # Only for extended validation, after completing the common minute.
   if duration>100 and actions==4 and elapsed>=62+walk*9 and walk<12:
    scan,hold=[(0x20,2500),(0x11,6400),(0x1e,3700),(0x11,7200),(0x20,2700),(0x11,7200),
               (0x1e,3200),(0x11,6000),(0x11,7300),(0x20,3900),(0x11,7000),(0x1f,4600)][walk]
    ok=send(pid,scan,hold)
    mark(logs,f'walk {walk} sent={ok}');walk+=1;photo(pid,logs,'walk%02d'%walk)
    if not ok:return True
  return False
 return step
def verify_data(path):
 text=(path/'data/7952987A/settings.ini').read_text(encoding='utf-8-sig')
 for k,v in [('texture_detail','full'),('lighting_quality','high'),('reflection_quality','medium')]:
  check(re.search(r'(?im)^'+k+r'\s*=\s*'+v+r'\s*$',text),k)
 check(list((path/'data/7952987A/saves').rglob('manifest')),'private save')
def run(path,base,mode,duration=60,timeout=900,auto=True,**kw):
 processcheck();verify_data(path)
 exe=base/'bin/vodka.exe';chain(exe);logs=path/'logs'
 env,opts=env_for(path,base,mode,**kw)
 argv=['run',str(title()),'--execute','--console','series-x','--stream-budget','2800']
 if mode=='preload':argv=['prepare-shaders',str(title().parent),'--jobs','6']
 put(logs/'config.json',dict(exe=str(exe),sha256=sha(exe),mode=mode,env=opts,args=argv,auto=auto,duration=duration,timeout=timeout))
 mark(logs,'starting '+mode)
 observer=monitor(duration) if auto and mode!='preload' else None
 cleanup=lambda:None
 if path.name in ('s3-40','s3-diag','s3-final','s3-rua','s3-detile2','sant-control-rua','s3-rua2','s3-confirm40'):
  from street import walk
  observer,cleanup=walk(observer,path.name)
 try:code=w.run(exe,argv,path,env,logs,timeout,observer,240 if mode=='preload' else 140)
 finally:cleanup()
 guard();return code
if __name__=='__main__':
 processcheck()
 name=sys.argv[1]
 if name=='control':
  path=ssd/'sessoes/sant-control-01';base=f25/'AB/candidata'
  check(sha(base/'bin/vodka.exe')=='01aeac7fd9c03f8f7db258f1d45cc44ec7d57c5eb87ba55afcef05ba64cb4cdd','exe')
  mkdir(path);(path/'temp').mkdir();(path/'logs').mkdir()
  put(path/'inicio.json',clone(control,path,['data','cache'],read(frozen)))
  sys.exit(run(path,base,'control',timeout=550))


