"""Replay the same observer offline, without input APIs, game processes or windows."""
from replay_local import *
from PIL import Image
from tempfile import TemporaryDirectory
from unittest.mock import patch
from types import SimpleNamespace
def test():
 for name,idx,ok in [('s3-rua2',18,True),('s3-replay02',36,False),('s3-confirm40',26,True)]:
  assert roof_clear(gray(shot(name,idx).with_suffix('.jpg')))==ok
 for n,i,expected in [(6,28,346),(5,30,462),(4,32,417),(2,30,535)]:
  actual=right_post(gray(shot('s3-replay%02d'%n,i).with_suffix('.jpg')))
  assert actual==expected,(n,i,actual)
 r=Route()
 t=[0.]
 calls=[]
 with TemporaryDirectory(dir=lab/'temp') as folder:
  r.begin=0.
  def fake():
   source='s3-rua2' if r.next<12 else ref
   at=t[0] if r.next<12 else t[0]-r.steps[-1]['at']+83.606329
   frames=r.approach['frames'] if r.next<12 else r.frames
   idx=min(frames,key=lambda j:abs(frames[j]-at))
   with Image.open(shot(source,idx)) as raw:
    return Image.fromarray(cv.convertScaleAbs(np.array(raw.convert('RGB').resize((768,432))),beta=round(t[0]*5)%9))
  def apply(keys,dx=0,source='recorded'):
   driver.held=set(keys) if keys!='idle' else set()
   calls.append((t[0],keys,dx,source))
  driver=SimpleNamespace(owns=lambda:True,snap=fake,logs=Path(folder),held=set(),apply=apply,record=lambda *a,**k:json.dumps(k),release=lambda:driver.held.clear())
  r.rec=driver
  with patch.object(time,'perf_counter',side_effect=lambda:t[0]):
   for i in range(1400):
    t[0]=i*.2
    if r.tick():break
  assert r.result and r.result['ok'] and not driver.held,r.result
  assert [v[1:3] for v in calls if v[3]=='recorded']==[(e['keys'],e['dx']) for e in r.steps]
  print('PASS',r.result)
if __name__=='__main__':test()
