from pathlib import Path as P
import hashlib,json,sys
root=P("C:/Sant-VI-dev/Sant-VI-Next/partida/cache")
here=P(__file__).parent
def fingerprint(name):
 h=hashlib.sha256()
 count=size=0
 for f in sorted((root/name).rglob("*")):
  if not f.is_file():continue
  rel=f.relative_to(root).as_posix().encode()
  d=f.read_bytes()
  h.update(len(rel).to_bytes(4,'little')+rel+hashlib.sha256(d).digest())
  count+=1;size+=len(d)
 return dict(files=count,bytes=size,sha256=h.hexdigest())
assert sys.argv[1] in ('before','after')
target=here/('content-'+sys.argv[1]+'.json')
if sys.argv[1]=='before':assert not target.exists()
out={name:fingerprint(name) for name in ['pipelines','shaders']}
target.write_text(json.dumps(out,indent=2))
print(out)
assert out==json.loads((here/'content-before.json').read_text())
