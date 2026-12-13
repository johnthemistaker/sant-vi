from session import *
here=lab
class Monitor:
 interval_ms=250
 def __init__(self,logs):
  self.logs=logs
  self.child=None
  self.pid=0
  self.failed=False
  self.script=here/'nv-sample.py'
  self.cmd=[sys.executable,'-I','-B','-X','utf8',str(self.script),str(logs)]
 def __enter__(self):
  with (self.logs/'gpu-errors.log').open('xb') as errors:
   self.child=sp.Popen(self.cmd+['sample'],stdin=sp.PIPE,stdout=sp.PIPE,stderr=errors,creationflags=sp.CREATE_NO_WINDOW)
  try:
   ready=threading.Event()
   def ack():
    if self.child.stdout.readline().strip()==b'ready':ready.set()
   waiter=threading.Thread(target=ack,daemon=True)
   waiter.start()
   waiter.join(15)
   if not ready.is_set():raise RuntimeError('Falha ao ler GPU. Consulte '+str(self.logs/'gpu-errors.log'))
   return self
  except BaseException:
   self.close()
   raise
 def __call__(self,pid,logs,elapsed):
  if not self.failed:
   try:
    if self.child.poll() is not None:raise RuntimeError('Coletor encerrou')
    if not self.pid:
     self.child.stdin.write((str(pid)+'\n').encode())
     self.child.stdin.flush()
     self.pid=pid
   except Exception as exc:
    self.failed=True
    try:w.mark(logs,'telemetria interrompida '+str(exc))
    except OSError:pass
  return False
 def close(self):
  try:self.child.stdin.close()
  except OSError:pass
  try:self.child.wait(timeout=6)
  except sp.TimeoutExpired:
   self.child.kill()
   self.child.wait(timeout=3)
  self.child.stdout.close()
 def __exit__(self,*args):
  try:
   self.close()
   if (self.logs/'play.err').is_file():
    with (self.logs/'gpu-errors.log').open('ab') as errors:
     sp.run(self.cmd+['summary'],stdout=sp.DEVNULL,stderr=errors,timeout=30,creationflags=sp.CREATE_NO_WINDOW,check=True)
  except Exception as exc:
   print('Conferir gpu.csv:',exc,flush=True)

