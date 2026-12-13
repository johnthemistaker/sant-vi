from install import *
from collections import Counter
queued()
original=stable()
m=read(dest/'Jogar/manifesto.json')
initial=read(work/'hashes.json')
ref={k[8:]:v for k,v in initial.items() if k.startswith(('partida/cache/','partida/data/')) and not k.endswith(('.owner','/warm-manifest-v1.bin')) and 's3-cost-' not in k}
check(len(ref)==31721,'seed')
counts=Counter('shader' if k.startswith('cache/shaders/') else 'blob' if '/blobs/' in k else 'data' if k.startswith('data/') else 'other' for k in ref)
seen=set();report={};frozen=read(work/'snapshot.json')
source_ids=set(x[2]for x in frozen.values())
for arm,(u,i,batch) in profiles.items():
 p=dest/'perfis'/arm
 ids=read(work/'evidence'/f'private-{arm}.json')
 files=listing(p)
 epoch=m['historico']['target_epochs'][arm]
 j='cache/pipelines/s3-cost-'+epoch+'.txt'
 check(set(files)==set(ref)|{j} and {k[8:] for k in ids}==set(ref),'paths '+arm)
 check(all(files[k][2]==ids['partida/'+k] for k in ref),'ids '+arm)
 inode={x[2] for x in files.values()}
 check(len(inode)==len(files) and inode.isdisjoint(seen|source_ids),'alias')
 seen.update(inode)
 head,body=(p/j).read_bytes().split(b'\n',1)
 check(head==f'S3C1 {epoch} {blake3(body).hexdigest()}'.encode() and blake3(body).hexdigest()==m['historico']['body_blake3'],'journal')
 def validate(k):
  check(sha(p/k)==ref[k],(arm,k))
 with cf.ThreadPoolExecutor(2)as pool:
  for _ in pool.map(validate,ref):pass
 dry=read(work/f'evidence/dry-{arm}.json')
 opts=dry['env']
 check(dry['profile']==arm and dry['sha256']==m['arquivos']['bin/vodka.exe'] and dry['journal_found'] and dry['journal_rows']==m['historico']['rows'],'dry')
 check(opts['LARP_S3_COST_EPOCH']==epoch and opts['LARP_CACHE_DIR']==str(p/'cache') and opts['LARP_DATA_DIR']==str(p/'data') and Path(opts['TEMP']).is_relative_to(p/'sessoes') and opts['TEMP']==opts['TMP'],'writable paths')
 check(dry['args'][0]=='run' and dry['args'][2:]==['--execute','--console','series-x','--stream-budget','2800'],'title args')
 check(not re.search(r'(?i)[sd]:[\\/]',json.dumps(dry)),'external dependency')
 expected=original['perfis']['B']|dict(LARP_S32_UMAD=str(u),LARP_S32_ISSUE=str(i),LARP_S31_WATCH_BATCH=str(batch))
 check(m['perfis'][arm]==expected and all(opts[k]==v for k,v in expected.items()),arm)
 check(dry['gpu']['period_ms']==250 and dry['probe']['samples']>=5 and not dry['probe']['partial'] and dry['synthetic_block']['frames']=='48','nvml')
 report[arm]=dict(files=len(files),bytes=sum(x[0]for x in files.values()),seed_sha256=hashlib.sha256(json.dumps(ref,sort_keys=True).encode()).hexdigest(),epoch=epoch,samples=dry['probe']['samples'],synthetic_block_samples=dry['synthetic_block']['samples'],command=next(dest.glob(arm+'*.cmd')).name)
 print('verified',arm,report[arm],flush=True)
check({k for k in m['perfis']['04'] if m['perfis']['04'][k]!=m['perfis']['05'][k]}=={'LARP_S31_WATCH_BATCH'},'04/05')
check(stable()==original,'original package')
with cf.ThreadPoolExecutor(2) as pool:
 for k,h in zip(initial,pool.map(lambda k:sha(old/k),initial)):check(h==initial[k],k)
check(stable()==original,'changed while checking')
seal={p.relative_to(dest).as_posix():sha(p) for d in (dest/'Jogar',dest/'suporte')for p in d.rglob('*') if p.is_file()}
for p in dest.glob('*.cmd'):seal[p.name]=sha(p)
check(len(list(dest.glob('*.cmd')))==5,'cmd count')
check(len(m['arquivos'])==len(original['arquivos'])==195 and set(m['arquivos'])==set(original['arquivos']),'manual package inventory')
check(all(seal['Jogar/'+k]==v and (k=='bin/vodka.exe' or v==original['arquivos'][k]) for k,v in m['arquivos'].items()),'manifest integrity')
check(len(seal)==204,'full package')
check(all(not re.search(r'(?i)\b[sd]:[\\/]',(dest/k).read_text(encoding='utf-8-sig'))for k in seal if k.endswith(('.ps1','.py','.cmd','.json'))),'paths')
result=dict(revision=m['revisao'],sha256=m['arquivos']['bin/vodka.exe'],profiles=report,common=counts,private_files=len(seen),original_verified=len(initial),original_unchanged=True,drs=drs(),before=read(work/'session.json')['free'],after=shutil.disk_usage(dest).free,package=seal)
put(work/'evidence/verified.json',result)
print('SEALED',len(seal),counts,len(seen),result['after'])
