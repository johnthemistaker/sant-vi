"""Preserve the interrupted, never launched private staging cache. No fabricated exit or sample."""
from session import *
import zipfile
processcheck()
root=ssd/'sessoes/sant-control-replay11'
check(not (root/'inicio.json').exists() and not list(tree(root/'logs')) and not list(tree(root/'temp')) and not (root/'data').exists(),'not a cancelled preboot')
target=lab/'arquivo-bancada'
pin=read(target/'sant-control-warm.json')
out=target/'sant-control-replay11-preboot.zip'
check(sha(target/'sant-control-warm.zip')==pin['archive_sha256'],'read-only source')
staged={p.relative_to(root).as_posix():sha(p) for p in tree(root/'cache')}
check(staged and staged.keys()<=pin['files'].keys(),'scope')
tail=[k for k,h in staged.items() if pin['files'][k]!=h]
check(len(tail)<=1,'unexpected drift')
with zipfile.ZipFile(out,'x',allowZip64=True) as z:
 for k in staged:z.write(root/k,k)
with zipfile.ZipFile(out,'r') as z:
 check(len(staged)==len(z.namelist()),'size')
 for k,h in staged.items():
  with z.open(k) as f:check(hashlib.file_digest(f,'sha256').hexdigest()==h,k)
check({p.relative_to(root).as_posix():sha(p) for p in tree(root/'cache')}==staged,'changed')
put(target/'sant-control-replay11-preboot.json',dict(cancelled_before_boot=True,files=staged,tail=tail,archive_sha256=sha(out)))
guard()
print('PREBOOT VERIFIED',len(staged),tail,flush=True)
