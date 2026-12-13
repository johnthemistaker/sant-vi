"""Windows-only private runtime harness. Game and personal data never used as writable directories."""
import os,sys,subprocess as sp,shutil,ctypes as C,ctypes.wintypes as W,msvcrt,_winapi as win,datetime as dt,time,json,re,hashlib,stat,threading
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import watch as w
from watch import sha,mark,guard
lab=Path(__file__).resolve().parent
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
class KBD(C.Structure):
 _fields_=[('vk',W.WORD),('scan',W.WORD),('flags',W.DWORD),('time',W.DWORD),('extra',C.c_size_t)]
class Input(C.Structure):
 _fields_=[('kind',W.DWORD),('kbd',KBD),('padding',C.c_uint64)]
assert C.sizeof(Input)==40
def send(pid,scan,ms):
 h=w.window(pid)
 if not h or w.owner(h)!=pid:return False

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
     mark(logs,'menu not focused');return True
    if misses>=120:
     mark(logs,'no focus');return True
  if start is None and dlss and len(draws)>=3 and min(draws[-3:])>=5000 and max(draws[-3:])<1.25*min(draws[-3:]) and sum(n for e,n in intervals[-3:] if time.time()-e<6)>=80:
   start=t;mark(logs,'sample_start');photo(pid,logs,'start')
  return False
 return step
def verify_data(path):
 text=(path/'data/7952987A/settings.ini').read_text(encoding='utf-8-sig')
 for k,v in [('texture_detail','full'),('lighting_quality','high'),('reflection_quality','medium')]:
  check(re.search(r'(?im)^'+k+r'\s*=\s*'+v+r'\s*$',text),k)
 check(list((path/'data/7952987A/saves').rglob('manifest')),'private save')
