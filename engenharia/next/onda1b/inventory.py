from pathlib import Path as P
import json,hashlib,os,sys
root=P("C:/Sant-VI-dev/Sant-VI-Next/partida/cache")
here=P(__file__).parent
def fingerprint(name):
 entries=[]
 def visit(p):
  with os.scandir(p) as files:
   for f in files:
    if f.is_dir(follow_symlinks=False):visit(f.path)
    else:
     s=f.stat(follow_symlinks=False)
     entries.append([f.path[len(str(root))+1:],s.st_size,s.st_mtime_ns,s.st_ctime_ns])
 visit(root/name)
 return dict(files=len(entries),bytes=sum(x[1] for x in entries),sha256_inventory=hashlib.sha256(json.dumps(sorted(entries)).encode()).hexdigest())
assert sys.argv[1] in ('before','after')
target=here/('inventory-'+sys.argv[1]+'.json')
if sys.argv[1]=='before':assert not target.exists()
out={name:fingerprint(name) for name in ['pipelines','shaders']}
for path in [root.parent.parent/'resident.s3',root/'pipelines/blobs/warm-manifest-v1.bin']:
 out[path.name]=hashlib.sha256(path.read_bytes()).hexdigest()
target.write_text(json.dumps(out,indent=2))
print(out)
assert out==json.loads((here/'inventory-before.json').read_text())
