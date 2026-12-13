from snapshot import *
from collections import Counter
from pathlib import Path
import struct
sys.path.insert(0,str(work.parent/'auditoria-upstreams-20261212-0022Z/deps'))
from blake3 import blake3
queue=Path('C:/ReC-relatorios/_work/orq/lock-pesado.txt')
check('pid='+str(os.getppid()) in queue.read_text('utf-8-sig').splitlines(),'lock')
check(not os.path.lexists(dest),'exists')
end=read(cfg/'exit.json')
check(end['exit']==0 and end['reason']=='exited','exit')
check(sorted((old/'partida/sessoes').iterdir())[-1].name==session,'new session')
safe(old.parent)
m=verify_old()
check(m['revisao']==base and m['arquivos']['bin/vodka.exe']==read(lab/'evidence/audit.json')['exe'],'base')
files=source()
keys=[k for k in files if k.startswith(('partida/data/','partida/cache/')) and not k.endswith('.owner')]
save=max((k for k in keys if k.endswith('/manifest')),key=lambda k:files[k][1])
check('SARC0015' in save and '/v398/' in save,save)
for k in keys:
 with locked(old/k):pass
check(files==source(),'writer')
size=sum(files[k][0] for k in keys)
free=shutil.disk_usage(old).free
check(free>size*5+12*2**30,'space')
print('Checked source stable',len(files),'private files',len(keys),'bytes',size,'free',free,flush=True)
check(read(work/'snapshot.json')=={k:list(v) for k,v in files.items()},'source changed since partial seed')
check(read(work/'session.json')['save']==save,'save changed')
# dict(name=session,end=end,notes='Interferência externa informada por João. Uso qualitativo apenas. Fora do A/B.',save=save,free=free,size=size))
# Keep the source journal unmodified in S. Campaign headers will be rekeyed
# from the original body and the verified per-profile manifest.
target={};counts=Counter()
for p in sorted((lab/'gpu-matrix/095d38c/mesh-corpus').glob('*.u0-i0.dxil')):
 target[sha(p)]=p.name.split('.')[0]
def freeze(k):
 p=old/k
 with locked(p) as f:
  if '/shaders/' in k or '/blobs/' in k:
   b=f.read()
   if '/shaders/' in k:
    magic,stage,n=struct.unpack_from('<4sII',b)
    check(magic==b'VSH1' and stage<8 and 12+n<=len(b) and b[12:16]==b'DXBC',k)
    key=target.get(hashlib.sha256(b[12:12+n]).hexdigest())
    if key:print('VSH1',key,stage,k,flush=True)
   elif k=='partida/cache/pipelines/blobs/warm-manifest-v1.bin':
    check(b[:8]==b'VICMAN01' and len(b)>=40 and (len(b)-40)%32==0,k)
    check(b[8:40].hex()=='ed9651893d0fb164372232a70f9808270dc9ca415a9220eceb0c1c154b223965','prior manifest changed')
    rows=[b[i:i+16] for i in range(40,len(b),32)]
    check(rows==sorted(set(rows)) and len(rows)==6432,'manifest records')
    print('VICMAN01',len(rows),b[8:40].hex(),'archived, rebuild private index per build and mode',flush=True)
   else:
    check(b[:8]==b'VICBLOB1' and len(b)>32 and int.from_bytes(b[8:16],'little')==len(b)-32 and b[16:32]==blake3(b[32:]).digest()[:16],k)
   h=hashlib.sha256(b).hexdigest()
  else:h=hashlib.file_digest(f,'sha256').hexdigest()
 if k.endswith('/warm-manifest-v1.bin') or k.startswith('partida/data/') or 's3-cost-' in k or k.startswith('partida/sessoes/'):
  dst=work/'backup'/k
  check((sha(dst) if dst.exists() else copy(p,dst))==h,k)
 return k,h
with cf.ThreadPoolExecutor(2) as pool:initial=dict(pool.map(freeze,files))
check(files==source(),'source modified')
put(work/'hashes.json',initial)
print('Complete source hash',len(initial),save,flush=True)
dest.mkdir()
for sub in ['Jogar/suporte','suporte','temporarios','perfis']:(dest/sub).mkdir(parents=True,exist_ok=True)
private=[k for k in keys if 's3-cost-' not in k and not k.endswith('/warm-manifest-v1.bin')]
for arm in profiles:
 folder=dest/'perfis'/arm
 for sub in ('data','cache','sessoes','fila','target','temporarios'):(folder/sub).mkdir(parents=True,exist_ok=True)
 def duplicate(k):
  path=folder/k[len('partida/'):]
  check(copy(old/k,path)==initial[k],path)
  check(path.stat().st_nlink==1,path)
  return (k,path.stat().st_ino)
 with cf.ThreadPoolExecutor(2)as pool:ids=dict(pool.map(duplicate,private))
 check(source()==files,'source changed while copying')
 put(work/'evidence'/f'private-{arm}.json',ids)
 print('arm',arm,'records',len(ids),'free',shutil.disk_usage(dest).free,flush=True)
check(verify_old()==m,'prior package')
print('ready for manifest',flush=True)
