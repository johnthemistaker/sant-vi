"""One derivative of the sealed 3923 plan. No imported cache or bytecode."""
from seed import *
from verify_seed import seed_ok
processcheck()
origin=ssd/'builds/ee54fe9-release'
out=ssd/'builds/ee54fe9-route'
seed_ok(ssd/'sessoes/s3-rua2')
assert sha(origin/'resident.s3')==read(lab/'evidence/final-plan.json')['sha256']
prev=(origin/'resident.s3').read_bytes().split(b'\n',1)[1]
assert len(prev.splitlines())==3923
cat={k:h for k,t,h in (r.split()for r in (lab.parent/'fase2-20261212/catalog/catalog.tsv').read_text().splitlines())if t=='G'}
detected=read(lab/'evidence/s3-replay04-partial.json')['pso']
keys=[re.search(r'key=(\w+)',l)[1] for l in detected if 'ahead=false' in l and 'ready=true' in l]
assert keys==['10199eec0965590cb71d34fc058c4b13']
family=[k for k,v in cat.items() if v==cat[keys[0]]]
assert len(family)==2
body=prev+b''.join((k+' 0\n').encode() for k in sorted(family) if (k+' 0').encode() not in prev)
assert len(body.splitlines())==3925
mkdir(out)
for file,h in read(origin/'files.json').items():
 if file!='resident.s3':check(copy(origin/file,out/file)==h,file)
(out/'resident.s3').write_bytes(b'SANT3 '+digest(body).encode()+b'\n'+body)
put(out/'files.json',{p.relative_to(out).as_posix():sha(p) for p in tree(out)})
put(lab/'evidence/plan-route.json',dict(sha256=sha(out/'resident.s3'),original=sha(origin/'resident.s3'),expanded=3925,verify=keys,added=family))
print('3925',family,sha(out/'resident.s3'))
