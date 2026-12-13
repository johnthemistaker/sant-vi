from pathlib import Path
import sys,os,ctypes as c,ctypes.wintypes as W,hashlib,shutil,json,datetime,msvcrt,concurrent.futures as cf
work=Path(__file__).resolve().parent
lab=work.parent/'fase32-20261212'
old=Path('C:/Sant-VI-dev/manual-5c6e86d')
dest=old.parent/'experimentos-32'
session='20261212-174050-332887-gpu-B'
cfg=old/'partida/sessoes'/session/'logs'
profiles={'01':(0,0,0),'02':(1,0,0),'03':(0,1,0),'04':(1,1,0),'05':(1,1,1)}
base='5c6e86d399a13c7b73aede3d1452e3478c1c990f'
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
 return listing(old)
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
 check(sha(old/'Jogar/manifesto.json')=='c0c06f48c61a77a2db520916dcf0d8fa0593f293125b22ac82be91971a2c471d','baseline')
 check(set(listing(old/'Jogar'))==set(m['arquivos'])|{'manifesto.json'},'previous files')
 for k,h in m['arquivos'].items():check(sha(old/'Jogar'/k)==h,k)
 check(sha(Path(m['jogo']['file']))==m['jogo']['sha256'].lower(),'title')
 check(drs()==read(cfg/'exit.json')['after']==read(cfg/'exit.json')['before'],'DRS')
 return m
