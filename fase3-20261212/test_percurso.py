from replay_local import *
from percurso import offline,tape
import tempfile
from unittest.mock import patch
def tests():
 offline()
 with tempfile.TemporaryDirectory(dir=lab/'temp') as p:
  with patch.object(w,'window',return_value=42),patch.object(w,'shown',return_value=True),patch.object(w,'owner',return_value=71),patch.object(w,'getfg',return_value=42),patch.object(w.U,'SendInput',return_value=1) as send,patch.object(w.U,'mouse_event') as mouse:
   r=Recorder(71,Path(p))
   r.apply('w',20)
   assert r.held=={'w'} and sum(a.args[1] for a in mouse.call_args_list)==20
   r.apply('wd');r.apply('d')
   assert r.held=={'d'}
   with patch.object(w,'getfg',return_value=7):
    try:r.apply('w')
    except RuntimeError:pass
    else:raise AssertionError()
    r.release()
   with patch.object(w,'owner',return_value=10):assert not r.owns()
   assert send.call_count==4 and not r.held
   e=[json.loads(l) for l in (Path(p)/'route.jsonl').read_text().splitlines()]
   assert [i['event'] for i in e if 'key'in i]==['down','down','up','up']
   assert all(x['pid']==71 for x in e)
 print('PASS ownership, focus, camera, down/up, released')
if __name__=='__main__':tests()
