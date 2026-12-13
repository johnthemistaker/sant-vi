"""Closed private log fixtures. No launch or clone."""
from pathlib import Path
import tempfile,json,sys,os,runpy
from support import base,schema
from training import root,sha
from learn import refresh,records
def test():
 import subprocess
 env=os.environ.copy()
 verify="import sys; sys.path.insert(0,sys.argv[1]);import learn;print(learn.epoch(),len(learn.table()))"
 code=subprocess.check_output([sys.executable,'-I','-B','-c',verify,str(base/'aprendizado')],env=env).decode().strip()
 assert code==schema+' 83510',code
 with tempfile.TemporaryDirectory(dir=root/'temp') as t:
  s=Path(t)
  def fake(i,profile,complete,bad_driver=False,status=0):
   run=s/f'20261212-{i:06d}-0123456789ab';logs=run/'logs';logs.mkdir(parents=True)
   (logs/'config.json').write_text(json.dumps(dict(image=sha(base/'estado.json'),profile=profile,environment=dict(LARP_PSO_EPOCH='0'*64 if bad_driver else schema))))
   if complete:
    (logs/'exit.json').write_text(json.dumps(dict(exit=status)))
    (run/'fim.json').write_text('{}')
   (logs/'costs.s25').write_bytes((root/'evidence/trial.s25').read_bytes() if i==5 else b'invalid')
  fake(1,'A30',True)
  fake(2,'B30',False)
  fake(3,'B40',True,True)
  fake(4,'B-trace',True,status=1)
  refresh(s,s/'default.f2')
  assert sha(s/'default.f2')==sha(root/'adaptive.f2')
  fake(5,'B30',True)
  refresh(s,s/'new.f2')
  assert sha(s/'new.f2')==sha(root/'evidence/trained-test.f2')
  try:refresh(s,s/'new.f2')
  except RuntimeError:pass
  else:raise AssertionError('overwrote')
  command="import sys;sys.path.insert(0,sys.argv[1]);import learn;from pathlib import Path;p=Path(sys.argv[2]);learn.refresh(p,p/'packed.f2')"
  subprocess.check_call([sys.executable,'-I','-B','-c',command,str(base/'aprendizado'),str(s)])
  assert sha(s/'packed.f2')==sha(s/'new.f2')
 print('OK sealed index, base-only fallback, no cross-epoch, failed, unfinished or A, no overwrite')
if __name__=='__main__':test()
