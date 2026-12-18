from pathlib import Path
import tempfile
src=Path(__file__).with_name('install.py').read_text(encoding='utf-8')
context={'__file__':__file__}
exec(src[:src.index('assert sys.argv')],context)
commit=src[src.index('touched=[]'):]
with tempfile.TemporaryDirectory(prefix='rollback-',dir=Path(__file__).parent) as test:
 root=Path(test).resolve()
 originals={root/str(i):('old'+str(i)).encode() for i in range(4)}
 updates={p:('replacement'+str(i)).encode() for i,p in enumerate(originals)}
 for p,data in originals.items():p.write_bytes(data)
 def dry(tag):
  if tag=='installed-dry':
   assert all(p.read_bytes()==updates[p] for p in originals)
   raise RuntimeError('injected dry failure')
  assert tag=='restored-dry' and all(p.read_bytes()==originals[p] for p in originals)
 context.update(idle=lambda:None,dry=dry,updates=updates,originals=originals,files=originals,base=root)
 try:exec(commit,context)
 except RuntimeError as e:assert str(e)=='injected dry failure'
 else:raise AssertionError('did not fail')
 assert all(p.read_bytes()==originals[p] for p in originals)
 print('Rollback to all four originals after mock dry failure: OK')
