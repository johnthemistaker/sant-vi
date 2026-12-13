from session import *
from verify_seed import seed_ok
processcheck()
name=sys.argv[1]
check(name in ('s3-plain','s3-tiled','s3-64','s3-128','s3-compact','s3-direct','s3-detile','s3-40','s3-diag','s3-final','s3-rua'),'scope')
runpath=ssd/'sessoes'/name
src=ssd/'sessoes/s3-cold32'
seed_ok(src)
end=read(runpath/'logs/exit.json')
check(end['before']==end['after']==w.drs() and end['reason']=='close','incomplete')
check('sample_end' in (runpath/'logs/events.log').read_text(),'skipped')
check(read(runpath/'logs/config.json')['env']['LARP_CACHE_DIR']==str(runpath/'cache'),'root')
ref={k:v for k,v in read(runpath/'inicio.json').items() if k.startswith('cache/')}
pin=lab/'evidence'/'frozen3.json'
if not pin.exists():
 check(len(ref)>25000,'seed')
 put(pin,{f.relative_to(src).as_posix():[f.stat().st_size,sha(f)] for f in tree(src/'cache')})
check(ref==read(pin),'not frozen')
dst=lab/'diff-cache'/name
mkdir(dst)
out={}
for f in tree(runpath/'cache'):
 key=f.relative_to(runpath).as_posix();actual=[f.stat().st_size,sha(f)]
 if ref.get(key)!=actual:
  check(copy(f,dst/key)==actual[1],key)
 out[key]=actual
put(dst/'fim.json',out)
print(name,len(out),sum(v[0] for v in out.values()),len(out.keys()-ref.keys()),'delta verified')
