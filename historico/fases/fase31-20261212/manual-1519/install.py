from snapshot import *
import re,struct,subprocess as sp
sys.path.insert(0,'S:/Sant-VI-dev/auditoria-upstreams-20261212-0022Z/deps')
from blake3 import blake3
def campaign(adapter,exe,title,plan,profile,opts):
 d=dict(schema='s3-opt-v1',gpu=adapter,exe=exe,title=title,plan=plan,profile=profile,settings=opts)
 return hashlib.sha256(json.dumps(d,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def write(p,b):
 p.parent.mkdir(exist_ok=True,parents=True)
 if isinstance(b,str):b=b.encode('utf8')
 if p.exists():check(p.read_bytes()==b,p)
 else:
  with p.open('xb')as f:f.write(b)
def main(adapter):
 m=verify_old()
 check(source()=={k:tuple(v) for k,v in read(work/'snapshot.json').items()},'new source writes')
 audit=read(lab/'evidence/audit.json')
 check(audit['base']==m['revisao'] and audit['revision'].startswith('97d2813'),'build')
 cfg04=read(cfg/'config.json')
 check(adapter==cfg04['adapter'] and cfg04['sha256']==m['arquivos']['bin/vodka.exe'],'hardware/build')
 check(sha(lab/'Validar/integridade.json')=='a74b61707e1a49ec81d046b5ad4a5d2c64a28b8be93878c64b099a65e0acb9b1','kit')
 kit=read(lab/'Validar/integridade.json')
 plan=audit['plan']
 check(plan==m['arquivos']['resident.s3']==sha(lab/'Validar/B/resident.s3'),'plan')
 opts=m['perfis']['02'].copy()
 opts.update(LARP_S3_COPY_ORDER='1',LARP_S3_WATCH_SWEEP='1')
 pk=dest/'Jogar';support=dest/'suporte';support.mkdir(exist_ok=True)
 for k,h in kit.items():
  if not k.startswith('B/'):continue
  n=k[2:];f=lab/'Validar'/k
  check(sha(f)==h and (h==audit['exe'] if n=='bin/vodka.exe' else h==m['arquivos'][n]),n)
  write(pk/n,f.read_bytes())
 exe=sha(pk/'bin/vodka.exe')
 check(exe==audit['exe'] and ('VODKA-BUILD-ID:sant-31-'+audit['revision']+';').encode()in (pk/'bin/vodka.exe').read_bytes(),'candidate id')
 check('VODKA-BUILD-ID:sant-p0-'.encode()+m['revisao'].encode() in (old/'Jogar/bin/vodka.exe').read_bytes(),'old build')
 for n in ['drs.json','watch.py','fila-pesada.ps1']:
  src=old/'Jogar/suporte'/n
  b=src.read_bytes()
  if n=='watch.py':
   b=b''.join(v for v in b.splitlines(keepends=True) if b'SetForegroundWindow' not in v and b'GetForegroundWindow' not in v)
  write(pk/'suporte'/n,b)
 sampler=old/'Otimizado/suporte/nv-sample.py'
 check(sha(sampler)==kit['suporte/nv-sample.py'],'sampler')
 write(support/'nv-sample.py',sampler.read_bytes())
 title=m['jogo']['sha256']
 src_epoch=campaign(adapter,cfg04['sha256'],title,plan,'02',opts)
 check(src_epoch==cfg04['env']['LARP_S3_COST_EPOCH'],'epoch')
 for k,v in opts.items():check(cfg04['env'][k]==v,k)
 parent=dest/'partida/cache/pipelines'
 old_journal=parent/f's3-cost-{src_epoch}.txt'
 raw=old_journal.read_bytes()
 head,body=raw.split(b'\n',1)
 check(head==f'S3C1 {src_epoch} {blake3(body).hexdigest()}'.encode(),'body')
 check(0<len(body.splitlines())<=4096 and len(raw)<524288 and sha(old_journal)==sha(old/'partida/cache/pipelines'/old_journal.name),'rows')
 checks=read(work/'source.json')
 prof={};epochs={}
 for key in ['B','CPU']:
  settings=opts|{'LARP_S31_REFILL':'1','LARP_S31_WATCH_BATCH':'1' if key=='CPU' else '0','LARP_S31_COPY_ISLANDS':'0','LARP_S31_FIT':'0','LARP_S31_FIRST_USE':'0','LARP_S31_PASSES':'0','LARP_S31_SUBMIT_US':'0'}
  epoch=campaign(adapter,exe,title,plan,key,settings)
  journal=parent/f's3-cost-{epoch}.txt'
  check(epoch!=src_epoch and not ('partida/cache/pipelines/'+journal.name) in checks,'collision')
  write(journal,f'S3C1 {epoch} {blake3(body).hexdigest()}\n'.encode()+body)
  prof[key]=settings
  epochs[key]=epoch
 migration=dict(adapter=adapter,driver=read(cfg/'gpu.json')['driver'],source_build=m['revisao'],target_build=audit['revision'],source_epoch=src_epoch,target_epochs=epochs,rows=len(body.splitlines()),body_blake3=blake3(body).hexdigest(),source_sha256=sha(old_journal),plan=plan)
 write(work/'migration.json',json.dumps(migration,indent=2))
 files={k:sha(pk/k) for k in listing(pk) if k!='manifesto.json'}
 manifest=dict(revisao=audit['revision'],parent=m['revisao'],jogo=m['jogo'],perfis=prof,arquivos=files,historico=migration)
 write(pk/'manifesto.json',json.dumps(manifest,indent=2,ensure_ascii=False))
 print('runtime',exe,len(files),'epochs',epochs,'rows',migration['rows'])
if __name__=='__main__':main(sys.argv[1])
