from install import *
from collections import Counter
import csv
def validate():
 check(not any((dest/'partida/sessoes').iterdir()),'unexpected game session')
 oldm=verify_old();m=read(dest/'Jogar/manifesto.json')
 initial=read(work/'source.json'); inv=read(work/'snapshot.json')
 check(source()=={k:tuple(v)for k,v in inv.items()},'origin mutation')
 def same(k):
  f=old/k
  check(sha(f)==initial[k],k)
  if not k.startswith('partida/'):return 'original'
  g=dest/k
  check(not g.samefile(f) and g.stat().st_nlink==1 and g.stat().st_size==inv[k][0],g)
  if k.startswith('partida/data/'):
   check(sha(g)==initial[k]==sha(work/'backup'/k),g)
   return 'data'
  if k.startswith('partida/cache/shaders/') or '/blobs/' in k:
   b=g.read_bytes()
   check(hashlib.sha256(b).hexdigest()==initial[k],g)
   if k.endswith('warm-manifest-v1.bin'):
    check(b[:8]==b'VICMAN01' and (len(b)-40)%32==0,'manifest')
    return 'previous_manifest'
   if '/shaders/' in k:
    check(b[:4]==b'VSH1' and 0<=int.from_bytes(b[4:8],'little')<8 and 12+int.from_bytes(b[8:12],'little')<=len(b) and b[12:16]==b'DXBC',g)
    return 'vsh1'
   check(b[:8]==b'VICBLOB1' and len(b)>32 and int.from_bytes(b[8:16],'little')==len(b)-32 and blake3(b[32:]).digest()[:16]==b[16:32],g)
   return 'blobs'
  check(sha(g)==initial[k],k)
  return 'other_cache'
 with cf.ThreadPoolExecutor(3)as pool:
  counts=Counter(pool.map(same,initial))
 print(counts,flush=True)
 check(source()=={k:tuple(v)for k,v in inv.items()},'state changed')
 check(listing(dest/'partida/data').keys()==listing(old/'partida/data').keys(),'save inventory')
 cache=dest/'partida/cache'
 check(set(listing(cache))-set(listing(old/'partida/cache'))=={'pipelines/s3-cost-'+epoch+'.txt' for epoch in m['historico']['target_epochs'].values()},'cache inventory')
 check(listing(dest/'Jogar').keys()==set(m['arquivos'])|{'manifesto.json'},'candidate')
 for k,h in m['arquivos'].items():check(sha(dest/'Jogar'/k)==h,k)
 rows={}
 sourcecfg=read(cfg/'config.json')
 slow=list(csv.DictReader(open(lab.parent/'analises/20261212-141039-090117-gpu-opt-02/pso-lentos.csv',encoding='utf-8-sig')))
 slow={(t['base'],int(t['quad']=='true'))for t in slow}
 for n,profile in [('01','B'),('02','CPU')]:
  d=read(work/f'dry-{n}.json')
  check(d['profile']==profile and d['args']==sourcecfg['args'] and d['adapter']==sourcecfg['adapter'] and d['journal_found'],'dry')
  check(d['gpu']['driver']=='621.40' and d['probe']['partial']==0 and int(d['synthetic_block']['samples'])>=4,'gpu')
  env=d['env']
  for k,v in sourcecfg['env'].items():
   if k=='LARP_S3_COST_EPOCH':continue
   if ':' not in v:check(env[k]==v,k)
   elif k=='LARP_GAME_DIR':check(env[k]==v,k)
   else:check(Path(env[k]).is_relative_to(dest),k)
  check(Path(d['exe']).is_relative_to(dest) and d['sha256']==sha(Path(d['exe'])),'exe')
  check(env['LARP_S31_REFILL']=='1' and env['LARP_S31_WATCH_BATCH']==str(int(n=='02')) and not any('TIMELINE' in k for k in env),'flags')
  epoch=env['LARP_S3_COST_EPOCH']
  check(epoch==m['historico']['target_epochs'][profile] and d['journal_rows']==1439,'epoch')
  h,b=(cache/'pipelines'/f's3-cost-{epoch}.txt').read_bytes().split(b'\n',1)
  check(h.decode()==f"S3C1 {epoch} {blake3(b).hexdigest()}" and m['historico']['body_blake3']==blake3(b).hexdigest(),'journal')
  check('1 passed; 0 failed' in (work/f'test-{profile}.log').read_text(),'selector test')
  rows[profile]=dict(epoch=epoch,readings=d['probe']['samples'],matched=d['synthetic_block']['samples'],driver=d['gpu']['driver'])
 check(sha(work/'selection-B.tsv')==sha(work/'selection-CPU.tsv'),'selector mismatch')
 cat={k:t for k,v,t in (l.split()for l in (work/'catalog-B.tsv').read_text().splitlines()) if v=='1'}
 chosen={k:set()for k in ('control','refill')}
 for l in (work/'selection-B.tsv').read_text().splitlines():
  a,k,q,r=l.split()
  if k in cat:chosen[a].add((k,int(q)))
 drawn=set((cache/'pipelines/drawn-pipelines.txt').read_text().splitlines())
 quad=set((cache/'pipelines/quad-pipelines.txt').read_text().splitlines())
 native={(k,0)for k,t in cat.items() if k in drawn or k in quad or t=='compute'}|{(k,1)for k in quad if k in cat}
 stats={arm:dict(resolved=len(selection),with_history=len(selection|native),slow_selected=len(slow&selection),slow_with_history=len(slow&(selection|native)))for arm,selection in chosen.items()}
 check(slow<=chosen['refill'],'coverage')
 print(stats)
 check(verify_old()==oldm,'baseline')
 result=dict(revision=m['revisao'],exe=m['arquivos']['bin/vodka.exe'],old_revision=oldm['revisao'],checks=dict(counts),profiles=rows,selector=stats,previous_files=len(initial),new_files=len(m['arquivos'])+1,drs=drs(),free=shutil.disk_usage(dest).free)
 put(work/'audit.json',result)
 print('PASS',result)
if __name__=='__main__':validate()

