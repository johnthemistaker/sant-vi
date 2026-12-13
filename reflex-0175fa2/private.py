from install import *
queued()
before=verify_old()
prior=work.parent/'variantes-5c6e86d'
files=source()
seen=read(prior/'snapshot.json')
check(seen=={k:list(v) for k,v in files.items()},'manual source changed')
check(read(prior/'session.json')['name']==session,'session')
save=max((n for n in files if n.endswith('/manifest') and n.startswith('partida/data/')),key=lambda n:files[n][1])
check('/v398/' in save and 'SARC0015' in save,save)
check(not os.path.lexists(dest),'already created')
free=shutil.disk_usage(old).free
check(free>15*2**30,'space')
initial=read(prior/'hashes.json')
check(set(files)==set(initial),'inventory')
store(work/'session.json',dict(name=session,save=save,free=free))
store(work/'snapshot.json',seen);store(work/'hashes.json',initial)
for part in ('Jogar/suporte','suporte','perfis','temporarios'):(dest/part).mkdir(parents=True,exist_ok=True)
for arm in profiles:
 folder=dest/'perfis'/arm
 for sub in ('cache','data','sessoes','fila','target','temporarios'):(folder/sub).mkdir(parents=True,exist_ok=True)
 def dup(k):
  path=folder/k[8:]
  clone(old/k,path,initial[k])
  return k,path.stat().st_ino
 with cf.ThreadPoolExecutor(2) as pool:
  ids=dict(pool.map(dup,[k for k in files if k.startswith(('partida/data/','partida/cache/')) and 's3-cost-' not in k and not k.endswith(('.owner','/warm-manifest-v1.bin'))]))
 store(work/'evidence'/f'private-{arm}.json',ids)
 print(arm,save,len(ids),shutil.disk_usage(old).free,flush=True)
check(stable()==before,'source')
