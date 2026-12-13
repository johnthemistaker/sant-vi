"""Learn only finished, identified creates from the interrupted route, plus real control demand."""
from seed import *
processcheck()
base=ssd/'builds/ee54fe9-opt'
dest=ssd/'builds/ee54fe9-street'
src=ssd/'sessoes/s3-final/logs'
check(read(src/'exit.json')['before']==read(src/'exit.json')['after']==w.drs(),'drs')
check(sha(base/'resident.s3')==read(lab/'evidence/learn.json')['resident_sha256'],'seed')
check(read(src/'config.json')['sha256']==sha(base/'bin/vodka.exe'),'build')
known={row.split()[0] for row in (lab.parent/'fase2-20261212/catalog/catalog.tsv').read_text().splitlines()}
plan=dict.fromkeys((k,int(q)) for k,q in (line.split() for line in (base/'resident.s3').read_text().splitlines()[1:]))
steps={'start':len(plan)}
other=set()
def add(k,q):
 if k in known:plan[k,q]=None
 else:other.add(k)
for line in (src/'play.err').read_text(errors='replace').splitlines():
 if m:=re.search(r'S3 create key=(\w+) base=(\w+) quad=(true|false) compute=\w+ ahead=false .*ready=true',line):
  ident,k,q=m.groups()
  check((identity(k,True) if q=='true' else k)==ident,'id')
  add(k,int(q=='true'))
steps['partial_log']=len(plan)
logs=ssd/'sessoes/sant-control-rua/logs'
check('sample_end' in (logs/'events.log').read_text() and read(logs/'exit.json')['before']==read(logs/'exit.json')['after']==w.drs(),'control')
h,body=(logs/'costs.s25').read_bytes().split(b'\n',1);check(digest(body)==h.decode().split()[2],'cost')
for row in body.decode().splitlines():
 k,q,frame,*v=row.split()
 if int(frame)<2**60:add(k,int(q))
steps['control']=len(plan)
check(len(plan)<=6144,'plan')
body=''.join(f'{k} {q}\n' for k,q in plan).encode()
mkdir(dest)
for file,expected in read(base/'files.json').items():
 if file!='resident.s3':check(copy(base/file,dest/file)==expected,file)
(dest/'resident.s3').write_bytes(b'SANT3 '+digest(body).encode()+b'\n'+body)
put(dest/'files.json',{p.relative_to(dest).as_posix():sha(p) for p in tree(dest)})
put(lab/'evidence/learn-street.json',dict(steps=steps,unknown=sorted(other),sha256=sha(dest/'resident.s3')))
print(steps,other,flush=True)
