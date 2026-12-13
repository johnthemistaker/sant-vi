"""Retain the exact observed approach miss. Keep both earlier frozen plans and their caches intact."""
from seed import *
from verify_seed import seed_ok
guard()
base=ssd/'builds/ee54fe9-route'
dest=lab/'offline-plan'
meta=read(lab/'evidence/plan-route.json')
check(sha(base/'resident.s3')==meta['sha256'],'parent plan')
seed_ok(ssd/'sessoes/s3-rua2')
log=(ssd/'sessoes/s3-replay07/logs/play.err').read_text(encoding='utf8',errors='replace')
keys={k for k,t,h in (r.split()for r in (lab.parent/'fase2-20261212/catalog/catalog.tsv').read_text().splitlines())if t=='G'}
new='b281512e131e4f4fba657bf70ab0bc49'
line,=[l for l in log.splitlines() if 'S3 create key='+new in l]
assert 'ahead=false' in line and 'ready=true' in line and 'quad=false' in line and new in keys
prev=(base/'resident.s3').read_bytes().split(b'\n',1)[1]
assert len(prev.splitlines())==3925 and new.encode() not in prev
body=prev+f'{new} 0\n'.encode()
mkdir(dest)
source=ssd/'sessoes/s3-rua2/cache/pipelines/created-pipelines.bin'
check(copy(source,dest/source.name)==read(ssd/'sessoes/s3-replay07/inicio.json')['cache/pipelines/created-pipelines.bin'][1],'catalog')
(dest/'resident.s3').write_bytes(b'SANT3 '+digest(body).encode()+b'\n'+body)
put(dest/'files.json',{p.relative_to(dest).as_posix():sha(p) for p in tree(dest)})
put(lab/'evidence/plan-approach.json',dict(sha256=sha(dest/'resident.s3'),original=meta['sha256'],expanded=3926,verify=meta['verify']+[new],added=[new],event=line))
guard()
print('3926',new,sha(dest/'resident.s3'))
