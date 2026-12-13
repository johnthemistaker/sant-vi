from install import *
from collections import Counter
import ast
queued()
log=next((work/'logs').glob('mesh-validar-*.log')).read_text(encoding='utf8')
check('RuntimeError: package count' in log and 'seal.py", line 48' in log,'unexpected stop')
original=stable()
m=read(dest/'Jogar/manifesto.json')
initial=read(work/'hashes.json')
report={s.split(' ',2)[1]:ast.literal_eval(s.split(' ',2)[2]) for s in log.splitlines()if s.startswith('verified 0')}
check(set(report)==set(profiles) and len({v['seed_sha256'] for v in report.values()})==1,'prior checks')
seen=set();frozen=read(work/'snapshot.json')
for arm in profiles:
 p=dest/'perfis'/arm
 ids=read(work/'evidence'/f'private-{arm}.json')
 files=listing(p)
 check(len(files)==report[arm]['files'] and all(files[k[8:]][2]==id and files[k[8:]][0]==read_size for k,id,read_size in ((k,id,frozen[k][0]) for k,id in ids.items())),arm)
 check(not any((p/'sessoes').iterdir()),'profile in use')
 inode={x[2] for x in files.values()}
 check(len(inode)==len(files) and seen.isdisjoint(inode),'shared')
 seen.update(inode)
counts=Counter('shader' if k.startswith('cache/shaders/') else 'blob' if k.startswith('cache/pipelines/blobs/') else 'data' if k.startswith('data/') else 'other' for k in files if 's3-cost-' not in k)
tail=(work/'seal.py').read_text(encoding='utf8').split('seal={p.relative_to(dest)',1)[1]
exec('seal={p.relative_to(dest)'+tail)

