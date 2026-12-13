"""Build a non-launchable experimental payload in S:. No title, driver APIs or session changes."""
from pathlib import Path
import os,sys,subprocess as sp,hashlib,json,re,struct,tempfile,stat
lab=Path(__file__).resolve().parent
src=lab/'p0'
c=Path('C:/Sant-VI-dev/fase3-20261212')
live=c/'Jogar'
ev=lab/'evidence'
def git(*args):
 return sp.check_output(['git','-C',src,*args])
rev=git('rev-parse','HEAD').decode().strip()
short=git('rev-parse','--short','HEAD').decode().strip()
built=lab/'bin'/short
pkg=lab/'experimento'/short
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def clean(p):
 for a in [p,*p.parents]:
  if os.path.lexists(a):assert not a.lstat().st_file_attributes&stat.FILE_ATTRIBUTE_REPARSE_POINT,a
def write(p,b):
 clean(p)
 p.parent.mkdir(exist_ok=True,parents=True)
 if isinstance(b,str):b=b.encode('utf8')
 if p.exists():assert p.read_bytes()==b,p
 else:
  with p.open('xb') as f:f.write(b)
def tree(folder):
 clean(folder);out={}
 for p in sorted(folder.rglob('*')):
  clean(p)
  if p.is_file():
   assert p.stat().st_nlink==1,p
   out[p.relative_to(folder).as_posix()]=sha(p)
 return out
def seal(folder,path):
 hashes=tree(folder)
 write(path,''.join(h+'  '+k+'\n' for k,h in hashes.items()))
 return len(hashes)
def reference():
 old=read(ev/'final-audit.json')
 m=read(live/'manifesto.json')
 assert m['revisao']=='ee54fe974ca3eb346156694cc12403431a305fd4'
 assert m['semente']=='s3-rua2' and m['perfil']=='s3-replay07'
 assert m['arquivos']['bin/vodka.exe']==old['validation']['sha256']
 assert m['arquivos']['resident.s3']==read(ev/'plan-route.json')['sha256']
 assert tree(live)==m['arquivos']|{'manifesto.json':sha(live/'manifesto.json')}
 assert len(m['arquivos'])+1==old['files']==201
 assert not sp.check_output(['git','-C',lab/'src','status','--porcelain'])
 assert sp.check_output(['git','-C',lab/'src','rev-parse','HEAD']).decode().strip()==m['revisao']
 drs=[sha(Path('C:/ProgramData/NVIDIA Corporation/Drs')/f'nvdrsdb{i}.bin') for i in (0,1)]
 assert drs==old['drs']
 runs=[]
 for tag in ['s3-replay07','s3-replay08']:
  d=c/'sessoes'/tag
  cfg=read(d/'logs/config.json');exit=read(d/'logs/exit.json')
  assert cfg['sha256']==old['validation']['sha256'] and cfg['env']['LARP_FRAME_RATE']=='30'
  assert cfg['env']['LARP_DLSS_PRESET']=='K' and cfg['env']['LARP_FRAME_GENERATION']=='off'
  assert exit['reason']=='close' and exit['exit'] in (0,1) and exit['before']==exit['after']==drs
  assert 'sample_end' in (d/'logs/events.log').read_text(encoding='utf8')
  result=read(d/'logs/route-result.json')
  assert result['ok'] and [x[0] for x in result['points']]==['caixa','palmeiras','NW3','pilares','curva']
  route=read(ev/(tag+'-route.json'))
  assert not route['errors'] and not route['discontinuities'] and not route['drops']
  assert (route['first'],route['last'])==(result['points'][0][1],result['points'][-1][1])
  runs.append(dict(session=tag,initial=sha(d/'inicio.json'),exit=exit['exit'],markers=result['points'],frames=route['frames'],seconds=route['seconds'],fps=route['fps'],over_target=sum(a[1]>a[2]-a[2]//16 for a in route['readings']),samples=len(route['readings'])))
 assert runs[0]['initial']==runs[1]['initial']
 for suffix in ['09','10']:
  assert not read(c/'sessoes'/('sant-control-replay'+suffix)/'logs/route-result.json')['ok']
 assert not (c/'sessoes/sant-control-replay11/logs/play.err').exists()
 assert sha(lab/'offline-plan/resident.s3')==read(ev/'plan-approach.json')['sha256']
 result=dict(head=m['revisao'],manifest=sha(live/'manifesto.json'),files=old['files'],route=runs,drs=drs)
 write(ev/'preservado-p0.json',json.dumps(result,indent=2))
 print('preserved',m['revisao'],runs[0]['initial'],[(r['over_target'],r['samples']) for r in runs])
 return m
def patches(base):
 assert not git('status','--porcelain')
 git('diff','--check',base,'HEAD')
 git('merge-base','--is-ancestor',base,rev)
 paths=git('diff','--name-only',base,rev).decode().splitlines()
 assert all(k.startswith('crates/larp-gpu/src/') for k in paths),paths
 assert not git('diff','--name-only',base,rev,'--','crates/larp-shader','Cargo.lock','shaders','crates/larp-gpu/src/rt*','crates/larp-gpu/src/dlss*','crates/larp-gpu/src/xess*','crates/larp-gpu/src/host/table_page.rs','crates/larp-gpu/src/cardmem.rs')
 dest=lab/'patches-p0'/short
 patch=dest/'changes.patch'
 write(patch,git('diff','--binary',base,rev))
 write(dest/'serie.mbox',git('format-patch','--stdout','--binary','--no-signature',base+'..'+rev))
 write(dest/'commits.txt',git('log','--reverse','--format=%H %s',base+'..'+rev))
 git('apply','--check','--reverse',str(patch))
 with tempfile.TemporaryDirectory(dir=lab/'temp') as tmp:
  env=os.environ|dict(GIT_INDEX_FILE=str(Path(tmp)/'verify.index'))
  def checkgit(*args):return sp.check_output(['git','-C',src,*args],env=env)
  checkgit('read-tree',base)
  checkgit('apply','--cached',str(patch))
  assert checkgit('write-tree').strip()==git('rev-parse',rev+'^{tree}').strip()
 return dict(patches=tree(dest),paths=paths)
def audit():
 m=reference()
 result=patches(m['revisao'])
 original=read(ev/'audit.json')
 qa=built/'test-p0.exe'
 pe=(built/'vodka.exe').read_bytes()
 assert pe[:2]==b'MZ' and pe[struct.unpack_from('<I',pe,60)[0]:][:6]==b'PE\0\0d\x86'
 assert ('VODKA-BUILD-ID:sant-p0-'+rev+';').encode() in pe
 options=['LARP_S3_BIND_RUNS','LARP_S3_FEED_INDEX','LARP_S3_COPY_ORDER','LARP_S3_WATCH_SWEEP','LARP_S3_FAMILIES','LARP_S3_COST_EPOCH']
 for flag in options+['LARP_RT_INDEXED','LARP_TABLE_PAGES','LARP_EVENT_CAP','Sant-VI 3: driver profile writes unavailable','Sant-VI 3: driver profile editing is unavailable','LARP_ALIAS_TILED','LARP_S3_PLAN','watch_singletons','S3C1']:
  assert flag.encode() in pe,flag
 nv='crates/larp-gpu/src/nvprofile.rs'
 assert git('show','0e09a82:'+nv)==git('show',rev+':'+nv)
 assert (src/nv).read_bytes()==(lab/'src'/nv).read_bytes()
 assert b'NvAPI_DRS_SetSetting' not in pe and b'NvAPI_DRS_SaveSettings' not in pe
 test=qa.read_bytes()
 negative=['s3_private_catalog','s3_watch_bench','s3_component_bench','s3_copy_trace','s3_binding_bench','s3_retry_and_rename','SANT_S3_COPY_SIZES','SANT_S3_FIXTURE']
 for name in negative:assert name.encode() not in pe and name.encode() in test,name
 for s in original['test_strings_absent']:assert s.encode() not in pe,s
 deps=(built/'vodka.d').read_text(encoding='utf8').replace('\\','/')
 assert 'larp-gpu/src/rt/gpu_test.rs' not in deps
 for name in ['watch/sweep.rs','pipeline/make/feedback.rs','list/thin/bindings.rs','heapfeed/components.rs','host/copy_stream.rs']:
  assert 'larp-gpu/src/'+name in deps,name
 for k,h in m['arquivos'].items():
  if not k.startswith('bin/') and k!='suporte/LICENSE':continue
  path=live/k
  if k=='bin/vodka.exe':path=built/'vodka.exe'
  if k.startswith('bin/shader-replace/'):
   path=built/'shader-replace'/path.name
   assert sha(path)==h,k
  write(pkg/k,path.read_bytes())
 assert len(original['readers'])==6
 for shader,(dxbc,h) in original['readers'].items():
  p=pkg/'bin/shader-replace'/(shader+'.compute.dxil')
  assert sha(p)==h and int.from_bytes(p.read_bytes()[4:20],'little')==int(dxbc,16)
 write(pkg/'resident.s3',(lab/'offline-plan/resident.s3').read_bytes())
 write(pkg/'OFFLINE.txt','Experimento sem validação de gameplay. Não usar com a partida privada, saves ou caches de referência. Sem atalhos de execução. Ver RELATORIO.md.\n')
 plan=read(ev/'plan-approach.json')
 profile=m['perfis']['01'].copy()
 profile.update({k:'0' for k in options if k!='LARP_S3_COST_EPOCH'})
 report=dict(revision=rev,parent=m['revisao'],status='offline-only',nvprofile_sha256=sha(src/nv),profile=profile,plan=plan,artifacts=tree(pkg),opt_in=options,driver=read(ev/'preservado-p0.json')['drs'],qa_sha256=sha(qa),abi=original['readers'],excluded=negative,**result)
 write(pkg/'manifesto-offline.json',json.dumps(report,indent=2))
 logfile=(lab/'logs'/('checks-'+short+'.log')).read_text(encoding='utf8')
 assert 'FAILED' not in logfile and 'keys=3926' in logfile and 'restored_priority=ok disk_roundtrip=ok' in logfile and 'DRS ' in logfile
 assert 'WATCH ' in logfile and 'COPY_REPLAY' in logfile and 'BIND_RUN' in logfile
 count=seal(pkg,ev/('offline-'+short+'.sha256'))
 write(ev/('audit-'+short+'.json'),json.dumps(dict(revision=rev,files=count,exe=sha(pkg/'bin/vodka.exe'),sha=sha(ev/('offline-'+short+'.sha256')),manifest=sha(pkg/'manifesto-offline.json'),reads=len(original['readers']),tests=sha(lab/'logs'/('checks-'+short+'.log'))),indent=2))
 print('verified',rev,count,sha(pkg/'bin/vodka.exe'))
if __name__=='__main__':
 if not __debug__:raise RuntimeError('Run without -O')
 if '--reference' in sys.argv:patches(reference()['revisao'])
 else:audit()
