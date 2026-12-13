from session import *
import zipfile
processcheck()
n=sys.argv[1]
check(n in {'sant-control-01','sant-control-02','sant-control-warm','sant-control-rua','s3-tiled','prepare-436f08c','s3-detile2','s3-rua','s3-final','s3-confirm40','s3-replay06','s3-replay07','s3-replay08','s3-replay09','s3-replay10','s3-replay11','s3-replay12','s3-replay13','sant-control-replay07','sant-control-replay08','sant-control-replay09','sant-control-replay10','sant-control-replay11','sant-control-replay12','sant-control-replay13','s3-replay05','s3-replay03','s3-replay04','s3-replay02','s3-replay01'},'name')
root=ssd/'sessoes'/n
out=lab/'arquivo-bancada';out.mkdir(exist_ok=True)
end=read(root/'logs/exit.json')
check(end['before']==end['after'] and end['reason'] in ('close','exited'),'end')
p=out/(n+'.zip')
seen={}
def data(f):
 with f as fd:return hashlib.file_digest(fd,'sha256').hexdigest()
with zipfile.ZipFile(p,'x',allowZip64=True) as z:
 for f in tree(root/'cache'):
  key=f.relative_to(root).as_posix()
  seen[key]=sha(f);z.write(f,key)
with zipfile.ZipFile(p,'r') as z:
 check(len(seen)==len(z.namelist()) and all(data(z.open(k))==v for k,v in seen.items()),'archive')
check({f.relative_to(root).as_posix():sha(f) for f in tree(root/'cache')}==seen,'source changed')
put(out/(n+'.json'),{'archive_sha256':sha(p),'files':seen})
guard()
print(n,len(seen),p.stat().st_size,'sha256 verified')




