from snapshot import *
import re,subprocess as sp,struct
sys.path.insert(0,str(work.parent/'auditoria-upstreams-20261212-0022Z/deps'))
from blake3 import blake3
src=work.parent/'fase3-20261212/p0'
def git(*args):return sp.check_output(['git','-C',str(src),*args]).decode().strip()
def queued():
 check('pid='+str(os.getppid()) in Path('C:/ReC-relatorios/_work/orq/lock-pesado.txt').read_text('utf-8-sig').splitlines(),'lock')
def write(p,s):
 b=s.replace('\r\n','\n').replace('\n','\r\n').encode('utf-8')
 if p.exists():check(p.read_bytes()==b,p)
 else:
  with p.open('xb') as f:f.write(b)
def clone(p,d,h):
 if d.exists():check(sha(d)==h and not p.samefile(d),d)
 else:check(copy(p,d)==h,d)
def store(p,d):
 if p.exists():check(read(p)==d,p)
 else:put(p,d)
def stable():
 check({k:list(v)for k,v in source().items()}==read(work/'snapshot.json'),'source changed')
 return verify_old()
names={'01':'Controle B - Reflex Boost','02':'B - Reflex Boost + Frame Warp EXP'}
pin='983e318e47b769edb7c51d572ff8b24f6215d02933857f259cb2bb6db1a45628'
official='4cd075c1602458f731480db39c8c84965fb15c36e77c5ecc3304a6c199a893d2'
def options(before,arm):
 return before['perfis']['B']|dict(LARP_S32_UMAD='0',LARP_S32_ISSUE='0',LARP_S31_WATCH_BATCH='0',LARP_REFLEX='boost',
 LARP_FRAME_WARP=str(int(arm=='02')),LARP_FRAME_WARP_WITH_FG='0',LARP_FRAME_WARP_MAX_DEG='1.9',
 LARP_FRAME_WARP_DLL_BLAKE3=pin,LARP_FRAME_WARP_TRACE='0')
def install():
 queued()
 before=stable();commit=git('rev-parse','HEAD');rev=git('rev-parse','--short','HEAD')
 check(git('merge-base','HEAD','0175fa2')==git('rev-parse','0175fa2') and not git('status','--porcelain'),'head')
 b=work/'bin'/rev/'vodka.exe'
 check(b.is_file() and sha(b)!=before['arquivos']['bin/vodka.exe'],'binary')
 check((work/f'logs/gpu-{rev}.out').is_file(),'hardware probe missing')
 hist=before['historico']
 epoch=hist['target_epochs']['B']
 original=old/'partida/cache/pipelines'/('s3-cost-'+epoch+'.txt')
 head,body=original.read_bytes().split(b'\n',1)
 checksum=blake3(body).hexdigest()
 check(head==f'S3C1 {epoch} {checksum}'.encode(),'journal')
 seen=set()
 for row in body.decode().splitlines():
  k,q,a,c,w,s=row.split()
  check(re.fullmatch('[0-9a-f]{32}',k) and q in ('0','1') and (k,q) not in seen and 0<=min(map(int,(a,c,w)))<=max(map(int,(a,c,w)))<=120000000 and 0<int(s)<2**32,'invalid row')
  seen.add((k,q))
 check(0<len(seen)<=4096 and len(body)+140<=512*1024,'journal limits')
 basecopy=dest/'Jogar'
 m={'parent':git('rev-parse','0175fa2'),'revisao':commit,'jogo':before['jogo'],'perfis':{},'arquivos':{},'historico':dict(adapter=hist['adapter'],driver=hist['driver'],source_build=base,target_build=commit,source_epoch=epoch,target_epochs={},rows=len(seen),body_blake3=checksum,source_sha256=sha(original),plan=hist['plan'])}
 for k,h in before['arquivos'].items():
  p=old/'Jogar'/k
  if k=='bin/vodka.exe':p=b;h=sha(p)
  clone(p,basecopy/k,h);m['arquivos'][k]=h
 check(set(k for k in m['arquivos'] if m['arquivos'][k]!=before['arquivos'][k])=={'bin/vodka.exe'},'non-target changes')
 dll=Path(read(work.parent/'reflex2-download-20261212/verificacao.json')['file'])
 check(sha(dll)==official and blake3(dll.read_bytes()).hexdigest()==pin,'local latewarp')
 name='bin/latewarp/nvngx_latewarp.dll'
 clone(dll,basecopy/name,official)
 m['arquivos'][name]=official
 for arm,(u,i,batch) in profiles.items():
  opts=options(before,arm)
  m['perfis'][arm]=opts
  campaign=dict(schema='s3-opt-v1',gpu=hist['adapter'],exe=sha(b),title=m['jogo']['sha256'],plan=m['arquivos']['resident.s3'],profile=arm,settings=opts)
  new_id=hashlib.sha256(json.dumps(campaign,sort_keys=True,separators=(',',':')).encode()).hexdigest()
  m['historico']['target_epochs'][arm]=new_id
  journal=dest/'perfis'/arm/'cache/pipelines'/('s3-cost-'+new_id+'.txt')
  if not journal.exists():
   with journal.open('xb') as f:f.write(f'S3C1 {new_id} {checksum}\n'.encode()+body)
  check(journal.read_bytes()==f'S3C1 {new_id} {checksum}\n'.encode()+body,'journal changed')
 check(len(set(m['historico']['target_epochs'].values()))==2,'epochs')
 store(basecopy/'manifesto.json',m)
 support=dest/'suporte'
 collector=old/'suporte/nv-sample.py'
 clone(collector,support/collector.name,'b8ae51ad70855cc040bb70eabae7630f8e6b9ba5d334a5206212e27543969348')
 l=(old/'suporte/launch.py').read_text(encoding='utf-8-sig')
 def sub(a,b):
  nonlocal l
  check(a in l,a);l=l.replace(a,b)
 sub(sha(old/'Jogar/manifesto.json'),sha(basecopy/'manifesto.json'))
 sub("state=pkg.parent/'partida'","arm=sys.argv[1]\nif arm not in ('01','02'):raise ValueError('perfil')\nstate=pkg.parent/'perfis'/arm")
 sub("state.parent/'temporarios'","state/'temporarios'")
 sub("profile=='B'","profile==arm")
 sub(base,commit)
 sub("LARP_S31_WATCH_BATCH='0'","LARP_S31_WATCH_BATCH='0',LARP_S32_UMAD='0',LARP_S32_ISSUE='0',LARP_FRAME_WARP=str(int(arm=='02')),LARP_FRAME_WARP_WITH_FG='0',LARP_REFLEX='boost',LARP_S3_COPY_ORDER='1',LARP_S3_WATCH_SWEEP='1',LARP_RT_INDEXED='1'")
 sub("variant='manual-5c6e86d-gpu'",f"variant='reflex-{rev}-'+profile")
 sub("manual 5c6e86d GPU",f"reflex {rev} GPU")
 write(support/'launch.py',l)
 start=(old/'suporte/start.ps1').read_text(encoding='utf-8-sig')
 start=start.replace("[ValidateSet('B')]","[ValidateSet('01','02')]").replace("Join-Path $root 'partida'",'Join-Path $root "perfis/$ProfileId"').replace("Join-Path $root 'temporarios'",'Join-Path $root "perfis/$ProfileId/temporarios"').replace('5c6e86d',rev)
 check('partida\'' not in start and 'perfis/$ProfileId' in start,'start')
 extra=(work/'signature.ps1').read_text(encoding='utf8')
 start=start.replace('$env:S3_OPT_ADAPTER =',extra+'\n$env:S3_OPT_ADAPTER =')
 write(support/'start.ps1',start)
 cmd=next(old.glob('01*.cmd')).read_text(encoding='utf-8-sig')
 for arm,label in names.items():
  text=cmd.replace('-ProfileId B','-ProfileId '+arm).replace('%~dp0temporarios','%~dp0perfis\\'+arm+'\\temporarios').replace('partida\\','perfis\\'+arm+'\\')
  check('-ProfileId '+arm in text and 'partida\\' not in text,'cmd')
  write(dest/f'{arm} - {label} - 40 FPS.cmd',text)
 check(stable()==before,'original')
 print('Installed',commit,sha(b),len(seen),checksum,flush=True)
if __name__=='__main__':install()
