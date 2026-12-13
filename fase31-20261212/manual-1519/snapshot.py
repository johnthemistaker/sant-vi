from pathlib import Path
import sys,os,ctypes as c,ctypes.wintypes as W,hashlib,shutil,json,datetime,msvcrt,concurrent.futures as cf
work=Path(__file__).resolve().parent
lab=work.parent
old=Path('C:/Sant-VI-dev/manual-eab701c')
dest=old.parent/'manual-97d2813'
cfg=old/'partida/sessoes/20261212-141039-090117-gpu-opt-02/logs'
def read(p):return json.loads(p.read_text('utf-8-sig'))
def put(p,d):
 with p.open('x',encoding='utf8')as f:json.dump(d,f,ensure_ascii=False,indent=1)
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def check(v,m):
 if not v:raise RuntimeError(str(m))
def safe(p):
 for x in [p,*p.parents]:
  st=x.lstat()
  check(not st.st_file_attributes&1024 and st.st_nlink==1,x)
def listing(root):
 safe(root)
 files={}
 for folder,dirs,ns in os.walk(root,onerror=lambda e:(_ for _ in ()).throw(e)):
  for n in dirs:
   p=Path(folder)/n
   check(not p.lstat().st_file_attributes&1024,p)
  for n in ns:
   p=Path(folder)/n
   st=p.lstat()
   check(not st.st_file_attributes&1024 and st.st_nlink==1,p)
   files[p.relative_to(root).as_posix()]=(st.st_size,st.st_mtime_ns,st.st_ino)
 return files
def source():
 return {k:v for sub in ['partida/data','partida/cache','Jogar','Otimizado'] for n,v in listing(old/sub).items() for k in [sub+'/'+n]}
def drs():return [sha(Path('C:/ProgramData/NVIDIA Corporation/Drs')/f'nvdrsdb{i}.bin')for i in (0,1)]
open_read=c.WinDLL('kernel32',use_last_error=True).CreateFileW
open_read.argtypes=[W.LPCWSTR,W.DWORD,W.DWORD,W.LPVOID,W.DWORD,W.DWORD,W.HANDLE];open_read.restype=W.HANDLE
def locked(p):
 h=open_read(str(p),0x80000000,1,None,3,0x80,None)
 if h==W.HANDLE(-1).value:raise OSError(c.get_last_error(),str(p))
 return os.fdopen(msvcrt.open_osfhandle(h,os.O_RDONLY|os.O_BINARY),'rb')
def copy(f,g):
 g.parent.mkdir(exist_ok=True,parents=True)
 with locked(f)as a,g.open('xb')as b:
  h=hashlib.sha256()
  while data:=a.read(1024*1024):h.update(data);b.write(data)
 check(not f.samefile(g) and sha(g)==h.hexdigest(),g)
 shutil.copystat(f,g)
 return h.hexdigest()
def verify_old():
 m=read(old/'Jogar/manifesto.json')
 check(sha(old/'Jogar/manifesto.json')=='9c799972979f36ca31a255835357028250de49d176021bece117ee3390e153c4','baseline')
 check(set(listing(old/'Jogar'))==set(m['arquivos'])|{'manifesto.json'},'previous files')
 for k,h in m['arquivos'].items():check(sha(old/'Jogar'/k)==h,k)
 check(sha(Path(m['jogo']['file']))==m['jogo']['sha256'].lower(),'title')
 check(drs()==read(cfg/'exit.json')['after']==read(cfg/'exit.json')['before'],'DRS')
 return m
if __name__=='__main__':
 queue=Path('C:/ReC-relatorios/_work/orq/lock-pesado.txt')
 check('pid='+str(os.getppid()) in queue.read_text('utf-8-sig').splitlines(),'lock')
 check(not os.path.lexists(dest),'exists')
 check(read(cfg/'exit.json')['exit']==0 and read(cfg/'exit.json')['reason']=='exited','previous exit')
 safe(old.parent)
 m=verify_old()
 files=source()
 for k in files:
  if k.startswith('partida/'):
   with locked(old/k):pass
 check(source()==files,'source not stable')
 check(shutil.disk_usage(old).free>sum(v[0]for v in files.values())+8*2**30,'space')
 print('stable',len(files),'old package verified',len(m['arquivos']),flush=True)
 dest.mkdir()
 for n in ['partida/sessoes','partida/fila','partida/target','temporarios','Jogar/suporte']:(dest/n).mkdir(parents=True,exist_ok=True)
 def one(k):
  p=old/k
  if k.startswith('partida/'):
   h=copy(p,dest/k)
   if k.startswith('partida/data/') or 's3-cost-' in k and k.endswith('.txt'):
    check(copy(p,work/'backup'/k)==h,k)
  else:h=sha(p)
  return k,h
 with cf.ThreadPoolExecutor(3)as pool:
  data=dict(pool.map(one,files,chunksize=64))
 check(source()==files,'source changed')
 check(verify_old()==m,'manifest changed')
 put(work/'source.json',data)
 put(work/'snapshot.json',files)
 print('clone verified',len(data),flush=True)
