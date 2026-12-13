"""Private Windows process tree. Suspended creation until assigned to a kill-on-close job."""
import os,ctypes as C,ctypes.wintypes as W,time,subprocess as sp,msvcrt,_winapi as win,shutil,threading,json,hashlib
from pathlib import Path
from datetime import datetime
K=C.WinDLL('kernel32',use_last_error=True)
U=C.WinDLL('user32',use_last_error=True)
def fn(lib,name,ret,*args):
 f=getattr(lib,name);f.argtypes=args;f.restype=ret;return f
job=fn(K,'CreateJobObjectW',W.HANDLE,W.LPVOID,W.LPCWSTR)
info=fn(K,'SetInformationJobObject',W.BOOL,W.HANDLE,C.c_int,W.LPVOID,W.DWORD)
assign=fn(K,'AssignProcessToJobObject',W.BOOL,W.HANDLE,W.HANDLE)
resume=fn(K,'ResumeThread',W.DWORD,W.HANDLE)
kill=fn(K,'TerminateJobObject',W.BOOL,W.HANDLE,W.UINT)
getfg=fn(U,'GetForegroundWindow',W.HWND)
window_pid=fn(U,'GetWindowThreadProcessId',W.DWORD,W.HWND,C.POINTER(W.DWORD))
shown=fn(U,'IsWindowVisible',W.BOOL,W.HWND)
post=fn(U,'PostMessageW',W.BOOL,W.HWND,W.UINT,W.WPARAM,W.LPARAM)
fg=fn(U,'SetForegroundWindow',W.BOOL,W.HWND)
def check(v):
 if not v:raise C.WinError(C.get_last_error())
def owner(h):
 pid=W.DWORD();window_pid(h,C.byref(pid));return pid.value
def window(pid):
 found=[]
 @C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
 def read(h,_):
  if shown(h) and owner(h)==pid:
   r=W.RECT();U.GetClientRect(h,C.byref(r));found.append((r.right*r.bottom,h))
  return True
 U.EnumWindows(read,0)
 return max(found,default=(0,0))[1]
def mark(dir,msg):
 with (dir/'events.log').open('a',encoding='utf8') as f:print(datetime.now().astimezone().isoformat(),msg,file=f)
def sha(p):
 with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def drs():
 return [sha('C:/ProgramData/NVIDIA Corporation/Drs/nvdrsdb%d.bin'%i) for i in (0,1)]
def permits():
 return json.loads(Path(__file__).with_name('drs.json').read_text(encoding='utf-8-sig'))
def guard():
 if [v['Hash'].lower() for v in permits()]!=drs():raise RuntimeError('DRS mismatch')
def run(exe,args,cwd,env,logs,seconds,observer=None,stall=135):
 assert seconds>0 and seconds<=14400 and C.sizeof(W.HANDLE)==8
 guard()
 before=drs();start=datetime.now().astimezone();began=time.monotonic();status='exited';code=None
 j=job(None,None);check(j)
 limits=C.create_string_buffer(144);C.c_uint32.from_buffer(limits,16).value=0x2000
 check(info(j,9,limits,len(limits)))
 ph=th=None
 stop=threading.Event();request=threading.Event();late=[]
 def supervise():
  nonlocal status
  last=began;size=-1;closing=None;low=2**63
  while not stop.wait(.5):
   if win.WaitForSingleObject(ph,0)==0:break
   t=time.monotonic()
   try:
    free=shutil.disk_usage(cwd).free;low=min(low,free)
    n=(logs/'play.err').stat().st_size+(logs/'play.log').stat().st_size
    if n!=size:last=t;size=n
   except OSError:free=0
   if closing is None and (request.is_set() or t-began>=seconds or free<2*2**30 or t-last>stall):
    status='disk' if free<2*2**30 else 'timeout' if t-began>=seconds else 'inactive' if t-last>stall else 'close'
    closing=t;h=window(pid)
    if h and owner(h)==pid:post(h,16,0,0)
    mark(logs,f'{status} pid={pid} hwnd={h} free={free}')
   if closing is not None and (t-closing>=18 or free<2**30):
    status+='_forced';kill(j,124);break
  late.append(low)
 try:
  with open(os.devnull,'rb') as inp,(logs/'play.log').open('xb') as out,(logs/'play.err').open('xb') as err:
   handles=[msvcrt.get_osfhandle(x.fileno()) for x in (inp,out,err)]
   si=sp.STARTUPINFO();si.dwFlags=sp.STARTF_USESTDHANDLES;si.hStdInput,si.hStdOutput,si.hStdError=handles
   si.lpAttributeList={'handle_list':handles}
   for h in handles:os.set_handle_inheritable(h,True)
   try:ph,th,pid,_=win.CreateProcess(str(exe),sp.list2cmdline([str(exe),*map(str,args)]),None,None,True,sp.CREATE_NO_WINDOW|4,env,str(cwd),si)
   finally:
    for h in handles:os.set_handle_inheritable(h,False)
   if not assign(j,ph):
    win.TerminateProcess(ph,125);raise C.WinError(C.get_last_error())
   mark(logs,f'pid={pid} limit={seconds}')
   def deadline():
    if not stop.wait(seconds+25):kill(j,124)
   threading.Thread(target=deadline,daemon=True).start()
   monitor=threading.Thread(target=supervise,daemon=True);monitor.start()
   check(resume(th)!=0xffffffff)
   while win.WaitForSingleObject(ph,getattr(observer,'interval_ms',400))!=0:
    if observer and not request.is_set() and status=='exited' and observer(pid,logs,time.monotonic()-began):request.set()
   code=win.GetExitCodeProcess(ph)
   stop.set();monitor.join(timeout=3)
 finally:
  stop.set()
  win.CloseHandle(j)
  if th:win.CloseHandle(th)
  if ph:
   win.WaitForSingleObject(ph,5000)
   if code is None:code=win.GetExitCodeProcess(ph)
   win.CloseHandle(ph)
  outcome=dict(start=start.isoformat(),end=datetime.now().astimezone().isoformat(),exit=code,reason=status,free_min=min(late or [0]),before=before,after=drs())
  (logs/'exit.json').write_text(json.dumps(outcome,indent=2))
  print(outcome,flush=True)
  guard()
 return code

